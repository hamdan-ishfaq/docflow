"""Trace one PO item: its events in time order, with the rule evidence marked.

Run: uv run python -m docflow.trace 4507001238 00010
"""

import sys

import duckdb

from docflow.paths import DB_PATH, DUCKDB_CONFIG

HEADER_SQL = """
select case_id, ebeln, ebelp, vendor_name, spend_area, flow, status, reason_code
from mart_items where ebeln = $ebeln and ebelp = $ebelp
"""

# Events of one case. Ties within a minute keep case order (event_seq): the PO
# creation comes first, then the history in posting order, then clearing.
EVENTS_SQL = """
select event_id, event_ts, coalesce(sap_transaction, '') as sap_transaction, activity,
       coalesce(user_id, '') as user_id, user_kind, event_seq
from stg_p2p_events where case_id = $case_id
order by event_ts, event_seq, event_id
"""

# Evidence is unnested into rows so the join is a plain equality (a list-contains
# join cannot be hashed in DuckDB and spills heavily on the full event table).
EVIDENCE_SQL = """
with marks as (
    select unnest(evidence_event_ids) as event_id, reason_code as code
    from item_status where case_id = $case_id and reason_code is not null
    union all
    select unnest(evidence_event_ids), code from item_flags where case_id = $case_id
)
select event_id, code from marks order by event_id, code
"""

FLAGS_SQL = "select code, kind from item_flags where case_id = $case_id order by code"

Event = tuple[int, object, str, str, str, str, int]


def item_header(con: duckdb.DuckDBPyConnection, ebeln: str, ebelp: str) -> dict[str, str] | None:
    cur = con.execute(HEADER_SQL, {"ebeln": ebeln, "ebelp": ebelp})
    row = cur.fetchone()
    if row is None:
        return None
    return {d[0]: ("" if v is None else str(v)) for d, v in zip(cur.description, row, strict=True)}


def events(con: duckdb.DuckDBPyConnection, case_id: str) -> list[Event]:
    return con.execute(EVENTS_SQL, {"case_id": case_id}).fetchall()


def evidence(con: duckdb.DuckDBPyConnection, case_id: str) -> dict[int, list[str]]:
    marks: dict[int, list[str]] = {}
    for event_id, code in con.execute(EVIDENCE_SQL, {"case_id": case_id}).fetchall():
        codes = marks.setdefault(event_id, [])
        if code not in codes:
            codes.append(code)
    return marks


def flags(con: duckdb.DuckDBPyConnection, case_id: str) -> list[tuple[str, str]]:
    return con.execute(FLAGS_SQL, {"case_id": case_id}).fetchall()


def render(
    ebeln: str,
    ebelp: str,
    header: dict[str, str] | None,
    rows: list[Event],
    marks: dict[int, list[str]],
    flag_rows: list[tuple[str, str]],
) -> list[str]:
    lines: list[str] = []
    if header:
        lines.append(f"PO {header['ebeln']}/{header['ebelp']}  {header['vendor_name']}")
        lines.append(f"Spend area: {header['spend_area']}  Match flow: {header['flow']}")
        reason = f"  Reason: {header['reason_code']}" if header["reason_code"] else ""
        lines.append(f"Status: {header['status']}{reason}")
        lines.append("")
    else:
        lines.append(f"PO {ebeln}/{ebelp} is not in mart_items, events only")
        lines.append("")
    for event_id, ts, txn, activity, user, _kind, _seq in rows:
        line = f"{ts:%Y-%m-%d %H:%M}  {txn:<6} {activity:<36} {user:<12}"
        if event_id in marks:
            line += "  <- " + ", ".join(marks[event_id])
        lines.append(line.rstrip())
    if flag_rows:
        lines.append("")
        lines.append("Flags:")
        lines.extend(f"  {code} ({kind})" for code, kind in flag_rows)
    return lines


def trace(con: duckdb.DuckDBPyConnection, ebeln: str, ebelp: str) -> list[str]:
    """Return the printable trace lines, or an empty list if the item is unknown."""
    header = item_header(con, ebeln, ebelp)
    case_id = header["case_id"] if header else f"{ebeln}_{ebelp}"
    rows = events(con, case_id)
    if not header and not rows:
        return []
    return render(ebeln, ebelp, header, rows, evidence(con, case_id), flags(con, case_id))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    with duckdb.connect(str(DB_PATH), read_only=True, config=DUCKDB_CONFIG) as con:
        con.execute("set TimeZone = 'UTC'")
        lines = trace(con, *argv)
    if not lines:
        print(f"no PO item {argv[0]}/{argv[1]}")
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
