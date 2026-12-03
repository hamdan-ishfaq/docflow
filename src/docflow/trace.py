"""Trace one PO item from creation to clearing across the S/4HANA-shaped tables.

Run: uv run python -m docflow.trace 4507015073 00001
"""

import sys

import duckdb

from docflow.paths import DB_PATH

TRACE_SQL = """
select 'EKPO' as tbl, created_at as happened_at, 'PO item created by ' || created_by as detail
from ekpo where ebeln = $ebeln and ebelp = $ebelp
union all
select 'EKBE ' || vgabe || shkzg, posted_at,
       event_class || ' doc ' || belnr || ' by ' || ernam
from ekbe where ebeln = $ebeln and ebelp = $ebelp
union all
select 'ACDOCA', augdt::timestamptz, 'cleared, clearing doc ' || augbl
from acdoca where ebeln = $ebeln and ebelp = $ebelp
order by happened_at, tbl
"""


def trace(con: duckdb.DuckDBPyConnection, ebeln: str, ebelp: str) -> list[tuple]:
    return con.execute(TRACE_SQL, {"ebeln": ebeln, "ebelp": ebelp}).fetchall()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        con.execute("set TimeZone = 'UTC'")
        rows = trace(con, *argv)
    if not rows:
        print(f"no PO item {argv[0]}/{argv[1]}")
        return 1
    for tbl, happened_at, detail in rows:
        print(f"{happened_at:%Y-%m-%d %H:%M}  {tbl:<9} {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
