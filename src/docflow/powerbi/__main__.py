"""Write powerbi/DocFlow.xlsx: one Excel table per sheet, ready to upload to Power BI.

Run after `make build` and `make migration`: uv run python -m docflow.powerbi

Power BI's Excel import reads named Excel tables and links them on matching column
names, so every table that refers to an item uses the same `Item ID` column.
Events are limited to items with an exception or a flag (the ones worth
drilling into), which keeps the sheet under Excel's 1,048,576-row limit.

The 0/1 columns let every KPI work as a plain Sum or Average, so the report
needs no DAX: "First Pass Clean" is blank outside the first-pass base
(consignment and open or deleted items), so its Average is the match rate.
"""

import sys
from pathlib import Path
from typing import Any

import duckdb
import xlsxwriter

from docflow.paths import DB_PATH, DUCKDB_CONFIG, ROOT

OUT = ROOT / "powerbi" / "DocFlow.xlsx"
EXCEL_ROW_LIMIT = 1_048_575

NAMES = {
    "BLOCKED_THEN_RELEASED": ("match", "Blocked, then released (MRBR)"),
    "CLEARED_BEFORE_GR": ("match", "Cleared before goods receipt"),
    "VALUE_EXCEEDS_GR": ("match", "Invoiced above received value"),
    "INVOICE_BEFORE_GR": ("match", "Invoice before GR under GR-based IV"),
    "UNEXPECTED_INVOICE": ("match", "Invoice on consignment"),
    "RETRO_PO": ("control", "After-the-fact PO"),
    "SOD_CREATE_RECEIVE": ("control", "Same person created and received"),
    "SOD_CREATE_INVOICE": ("control", "Same person created and invoiced"),
    "CHANGE_AFTER_GR": ("control", "Price/qty changed after GR"),
    "CHANGE_AFTER_IR": ("control", "Price/qty changed after invoice"),
    "MATCHED": ("status", "Matched and cleared"),
    "OPEN_AT_LOG_END": ("status", "Open at log end"),
    "PO_DELETED": ("status", "Deleted before completion"),
}

# (sheet / table name, SQL). Column aliases become Power BI field names.
TABLES: list[tuple[str, str]] = [
    (
        "Items",
        """
        select case_id as "Item ID", ebeln as "PO", ebelp as "PO Item", company as "Company",
               vendor as "Vendor", vendor_name as "Vendor Name",
               coalesce(nullif(spend_area, ''), '(none)') as "Spend Area",
               strptime(month, '%Y-%m')::date as "PO Month", flow as "Match Flow",
               item_type as "Item Type", status as "Status", reason_code as "Reason Code",
               names.name as "Reason",
               is_touchless::int as "Is Touchless", manual_touches as "Manual Touches",
               invoice_to_clear_days as "Invoice To Clear Days",
               list_contains(flag_codes, 'RETRO_PO')::int as "Is Retro PO",
               list_has_any(flag_codes, ['SOD_CREATE_RECEIVE', 'SOD_CREATE_INVOICE'])::int
                   as "Is SoD Conflict",
               list_contains(flag_codes, 'BLOCKED_THEN_RELEASED')::int as "Is Blocked",
               list_has_any(flag_codes, ['CHANGE_AFTER_GR', 'CHANGE_AFTER_IR'])::int
                   as "Is Rework",
               (status = 'EXCEPTION')::int as "Is Exception",
               case when flow <> 'Consignment' and status in ('CLEAN', 'EXCEPTION')
                    then (status = 'CLEAN')::int end as "First Pass Clean"
        from mart_items left join names on names.code = reason_code
        order by case_id
        """,
    ),
    (
        "Flags",
        """
        select f.case_id as "Item ID", f.code as "Code", names.name as "Flag", f.kind as "Kind"
        from item_flags f left join names on names.code = f.code
        order by 1, 2
        """,
    ),
    (
        "Events",
        """
        with ev_codes as (
            select case_id, unnest(evidence_event_ids) as event_id, reason_code as code
            from item_status
            union
            select case_id, unnest(evidence_event_ids), code from item_flags
        ),
        evidence as (
            select event_id, string_agg(code, ', ' order by code) as codes
            from ev_codes group by event_id
        )
        select e.case_id as "Item ID", e.event_id as "Event ID", e.event_seq as "Seq",
               e.event_ts::timestamp as "Time", e.activity as "Activity",
               e.sap_transaction as "SAP Transaction", e.user_id as "User",
               e.user_kind as "User Kind", e.net_worth_eur as "Value",
               coalesce(v.codes, '') as "Evidence For"
        from stg_p2p_events e
        join mart_items m using (case_id)
        left join evidence v using (event_id)
        where m.status = 'EXCEPTION' or len(m.flag_codes) > 0
        order by e.case_id, e.event_seq
        """,
    ),
    (
        "Migration",
        """
        select finding as "Finding", findings.area as "Area", findings.name as "Finding Name",
               findings.meaning as "Meaning", object_type as "Object Type",
               object_key as "Object", lifnr as "Vendor",
               array_to_string(evidence_event_ids, ', ') as "Evidence Events",
               array_to_string(related_vendors, ', ') as "Same Name As",
               cutover_date as "Cut-over"
        from mig_findings left join findings on findings.code = finding
        order by finding, object_key
        """,
    ),
    (
        "ConfigAdvice",
        """
        select spend_area as "Spend Area", flow as "Match Flow", items as "Items",
               blocked_items as "Blocked Items", block_rate_pct as "Block Rate %",
               round(median_days_blocked, 1) as "Median Days Blocked",
               blocked_item_days as "Blocked Item Days", paid_before_gr as "Paid Before GR",
               coalesce(tolerance_advice, '') as "Tolerance Advice",
               coalesce(gr_iv_advice, '') as "GR-based IV Advice"
        from mart_config_advice order by blocked_item_days desc
        """,
    ),
]


def _lookups(con: duckdb.DuckDBPyConnection) -> None:
    from docflow.migration.checks import FINDINGS

    con.execute("create temp table names (code varchar, kind varchar, name varchar)")
    con.executemany(
        "insert into names values (?, ?, ?)", [(c, k, n) for c, (k, n) in NAMES.items()]
    )
    short = {
        "BP_DUPLICATE_NAME": "Same name, several vendor numbers",
        "BP_MISSING_NAME": "Vendor without a name",
        "BP_INACTIVE": "Inactive vendor (archive)",
        "OPEN_PO": "Open PO, goods not received",
        "GR_NOT_INVOICED": "Received, not invoiced (GR/IR)",
        "INVOICED_NOT_RECEIVED": "Invoiced, not received (GR/IR)",
        "OPEN_AP_ITEM": "Vendor open item, not cleared",
        "STALE_PO": "Stale PO (close first)",
        "ORPHAN_GR_CANCEL": "GR reversal without a GR",
        "ORPHAN_CLEARING": "Clearing without an invoice",
        "ACTIVITY_AFTER_DELETE": "Postings after deletion",
    }
    con.execute(
        "create temp table findings (code varchar, area varchar, name varchar, meaning varchar)"
    )
    con.executemany(
        "insert into findings values (?, ?, ?, ?)",
        [(c, a, short.get(c, c), m) for c, (a, m) in FINDINGS.items()],
    )


def _write(book: Any, name: str, con: duckdb.DuckDBPyConnection, sql: str) -> int:
    result = con.execute(sql)
    headers = [d[0] for d in result.description or []]
    data = result.fetchall()
    if len(data) > EXCEL_ROW_LIMIT:
        raise SystemExit(f"{name}: {len(data):,} rows exceed Excel's limit")
    sheet = book.add_worksheet(name)
    date_fmt = book.add_format({"num_format": "yyyy-mm-dd"})
    time_fmt = book.add_format({"num_format": "yyyy-mm-dd hh:mm"})
    columns = []
    for i, h in enumerate(headers):
        sample = next((r[i] for r in data if r[i] is not None), None)
        fmt = None
        if sample is not None and type(sample).__name__ == "datetime":
            fmt = time_fmt
        elif sample is not None and type(sample).__name__ == "date":
            fmt = date_fmt
        columns.append({"header": h, **({"format": fmt} if fmt else {})})
        sheet.set_column(i, i, max(10, min(40, len(h) + 4)), fmt)
    last_row = max(len(data), 1)
    sheet.add_table(
        0,
        0,
        last_row,
        len(headers) - 1,
        {
            "name": name,
            "columns": columns,
            "data": [list(r) for r in data],
            "style": "Table Style Light 1",
        },
    )
    return len(data)


def export(db: Path, out: Path) -> dict[str, int]:
    """Write the workbook; returns rows per table."""
    out.parent.mkdir(exist_ok=True)
    with duckdb.connect(str(db), read_only=True, config=DUCKDB_CONFIG) as con:
        con.execute("set TimeZone = 'UTC'")
        try:
            con.execute("select 1 from mig_findings limit 1")
        except duckdb.CatalogException:
            raise SystemExit(
                "Run `make migration` first: the Migration sheet needs mig_findings."
            ) from None
        _lookups(con)
        book = xlsxwriter.Workbook(str(out), {"remove_timezone": True})
        counts = {name: _write(book, name, con, sql) for name, sql in TABLES}
        book.close()
    return counts


def main() -> int:
    counts = export(DB_PATH, OUT)
    print(f"{OUT} ({OUT.stat().st_size / 1e6:.0f} MB)")
    for name, n in counts.items():
        print(f"  {name:<13} {n:>9,} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
