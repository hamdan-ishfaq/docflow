"""Migration Cockpit-shaped staging files, built from the readiness findings.

In an ECC to S/4HANA project, consultants fill the Migration Cockpit staging templates
per migration object. This module produces three of them from `mig_findings` at one
cut-over date. Columns that real templates require but the BPI 2019 log lacks are
written empty and listed as gaps: they must come from the legacy system.

Run: uv run python -m docflow.migration.cockpit [--cutover 2019-01-01]
Needs `python -m docflow.migration` run first for the same cut-over date.
"""

import argparse
import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from docflow.paths import DB_PATH, DUCKDB_CONFIG, ROOT

Row = dict[str, str]

GAP_NOTE = "not in the source log: must come from the legacy system"
AMOUNT_NOTE = "amount anonymised in source; take from AP sub-ledger"


@dataclass(frozen=True)
class CockpitObject:
    file: str
    title: str
    columns: tuple[str, ...]
    gap_columns: tuple[str, ...]


SUPPLIER = CockpitObject(
    "supplier.csv",
    "Supplier",
    (
        "PARTNER", "LIFNR", "NAME_ORG1", "BU_GROUP", "STREET", "CITY", "POST_CODE1",
        "COUNTRY", "TAXNUM", "BANK_ACCOUNT", "ZTERM", "AKONT", "MIGRATION_NOTE",
    ),
    (
        "BU_GROUP", "STREET", "CITY", "POST_CODE1", "COUNTRY", "TAXNUM", "BANK_ACCOUNT",
        "ZTERM", "AKONT",
    ),
)  # fmt: skip
OPEN_PO = CockpitObject(
    "open_purchase_order.csv",
    "Purchase order (only open PO)",
    (
        "EBELN", "EBELP", "BUKRS", "BSART", "LIFNR", "PSTYP", "MATKL", "WEPOS", "WEBRE",
        "NETWR", "OPEN_REASON", "MENGE", "MEINS", "NETPR", "EINDT", "WERKS", "MATNR",
    ),
    ("MENGE", "MEINS", "NETPR", "EINDT", "WERKS", "MATNR"),
)  # fmt: skip
OPEN_ITEM = CockpitObject(
    "supplier_open_item.csv",
    "Supplier open item (FI-AP)",
    ("BUKRS", "LIFNR", "EBELN", "EBELP", "INVOICE_DATE", "AMOUNT", "AMOUNT_NOTE", "ZTERM"),
    ("AMOUNT", "ZTERM"),
)
OBJECTS = (SUPPLIER, OPEN_PO, OPEN_ITEM)


def _rows(
    con: duckdb.DuckDBPyConnection, sql: str, cutover: date, columns: tuple[str, ...]
) -> list[Row]:
    result = con.execute(sql, {"cutover": cutover}).fetchall()
    return [
        {
            col: ("" if val is None else str(val).lower() if isinstance(val, bool) else str(val))
            for col, val in zip(columns, rec, strict=True)
        }
        for rec in result
    ]


def supplier_rows(con: duckdb.DuckDBPyConnection, cutover: date) -> list[Row]:
    """Vendors with a PO item before the cut-over, except those flagged BP_INACTIVE.

    A vendor whose first PO item comes after the cut-over is created in S/4HANA, not
    migrated from the legacy system.
    """
    sql = """
    select v.lifnr, v.lifnr, v.name1,
           (select 'duplicate name: decide merge or keep (same name as '
                   || array_to_string(f.related_vendors, ', ') || ')'
            from mig_findings f
            where f.finding = 'BP_DUPLICATE_NAME' and f.object_key = v.lifnr
              and f.cutover_date = $cutover)
    from lfa1 v
    where exists (
        select 1 from ekko h join ekpo p on p.ebeln = h.ebeln
        where h.lifnr = v.lifnr and p.created_at < $cutover)
      and not exists (
        select 1 from mig_findings f
        where f.finding = 'BP_INACTIVE' and f.object_key = v.lifnr and f.cutover_date = $cutover)
    order by v.lifnr
    """
    base = ("PARTNER", "LIFNR", "NAME_ORG1", "MIGRATION_NOTE")
    return [{c: r.get(c, "") for c in SUPPLIER.columns} for r in _rows(con, sql, cutover, base)]


def open_po_rows(con: duckdb.DuckDBPyConnection, cutover: date) -> list[Row]:
    """PO items with an open-balance finding, minus items to be closed as STALE_PO."""
    sql = """
    with f as (
        select object_key,
               list_sort(list(distinct finding) filter (
                   where finding in ('OPEN_PO', 'GR_NOT_INVOICED', 'INVOICED_NOT_RECEIVED')
               )) as reasons
        from mig_findings
        where cutover_date = $cutover
        group by object_key
        having bool_or(finding in ('OPEN_PO', 'GR_NOT_INVOICED', 'INVOICED_NOT_RECEIVED'))
           and not bool_or(finding = 'STALE_PO')
    )
    select p.ebeln, p.ebelp, h.bukrs, h.bsart, h.lifnr, p.pstyp, p.matkl, p.wepos, p.webre,
           p.netwr, array_to_string(f.reasons, ';')
    from f
    join ekpo p on f.object_key = p.ebeln || '/' || p.ebelp
    join ekko h on h.ebeln = p.ebeln
    order by p.ebeln, p.ebelp
    """
    base = (
        "EBELN", "EBELP", "BUKRS", "BSART", "LIFNR", "PSTYP", "MATKL", "WEPOS", "WEBRE",
        "NETWR", "OPEN_REASON",
    )  # fmt: skip
    return [{c: r.get(c, "") for c in OPEN_PO.columns} for r in _rows(con, sql, cutover, base)]


def open_item_rows(con: duckdb.DuckDBPyConnection, cutover: date) -> list[Row]:
    """One row per OPEN_AP_ITEM finding, dated by the last invoice event before cut-over."""
    sql = """
    -- Unnest the evidence IDs and join on equality: a correlated `= any(list)` against
    -- the event table cannot use a hash join and compares every finding with every event.
    with f as (
        select object_key, unnest(evidence_event_ids) as event_id
        from mig_findings
        where finding = 'OPEN_AP_ITEM' and cutover_date = $cutover
    ),
    dated as (
        select f.object_key, max(e.event_ts::date) filter (where e.event_ts < $cutover) as inv
        from f
        left join stg_p2p_events e on e.event_id = f.event_id
        group by f.object_key
    )
    select h.bukrs, h.lifnr, p.ebeln, p.ebelp, d.inv
    from dated d
    join ekpo p on d.object_key = p.ebeln || '/' || p.ebelp
    join ekko h on h.ebeln = p.ebeln
    order by p.ebeln, p.ebelp
    """
    base = ("BUKRS", "LIFNR", "EBELN", "EBELP", "INVOICE_DATE")
    rows = [{c: r.get(c, "") for c in OPEN_ITEM.columns} for r in _rows(con, sql, cutover, base)]
    for r in rows:
        r["AMOUNT_NOTE"] = AMOUNT_NOTE
    return rows


def _has_gap(obj: CockpitObject, row: Row) -> bool:
    return any(row[c] == "" for c in obj.gap_columns)


def summary(results: list[tuple[CockpitObject, list[Row]]], cutover: date) -> str:
    """Markdown summary: files, row counts, rows with gaps and the gap columns."""
    lines = [
        f"# Migration Cockpit export, cut-over {cutover}",
        "",
        "Staging files shaped after Migration Cockpit objects, built from the readiness findings.",
        "",
        "| File | Object | Rows | Rows with gaps |",
        "|---|---|---:|---:|",
    ]
    for obj, rows in results:
        gaps = sum(_has_gap(obj, r) for r in rows)
        lines.append(f"| {obj.file} | {obj.title} | {len(rows):,} | {gaps:,} |")
    lines += ["", "## Gap columns", ""]
    for obj, _ in results:
        lines.append(f"**{obj.title}** ({obj.file})")
        lines += [f"- {col}: {GAP_NOTE}" for col in obj.gap_columns]
        lines.append("")
    return "\n".join(lines)


def write_cockpit(
    con: duckdb.DuckDBPyConnection, cutover: date, out_dir: Path
) -> list[tuple[CockpitObject, list[Row]]]:
    """Write the three CSV files and cockpit_summary.md into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results = [
        (SUPPLIER, supplier_rows(con, cutover)),
        (OPEN_PO, open_po_rows(con, cutover)),
        (OPEN_ITEM, open_item_rows(con, cutover)),
    ]
    for obj, rows in results:
        with (out_dir / obj.file).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=obj.columns)
            writer.writeheader()
            writer.writerows(rows)
    (out_dir / "cockpit_summary.md").write_text(summary(results, cutover))
    return results


def main() -> None:
    from docflow.migration.__main__ import DEFAULT_CUTOVER

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cutover", type=date.fromisoformat, default=DEFAULT_CUTOVER)
    args = parser.parse_args()
    out_dir = ROOT / "reports" / f"cockpit_{args.cutover:%Y-%m-%d}"
    with duckdb.connect(str(DB_PATH), read_only=True, config=DUCKDB_CONFIG) as con:
        con.execute("set TimeZone = 'UTC'")
        results = write_cockpit(con, args.cutover, out_dir)
    for obj, rows in results:
        print(f"  {obj.file:<28} {len(rows):>9,} rows")
    print(f"-> {out_dir}")


if __name__ == "__main__":
    main()
