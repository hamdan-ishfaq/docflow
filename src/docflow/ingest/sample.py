"""Build and load the 5,000-item sample used by CI and tests.

Build (needs the full raw tables): uv run python -m docflow.ingest.sample build
Load into DOCFLOW_DB:              uv run python -m docflow.ingest.sample load

The sample is stratified by match flow so every rule path is exercised, and
picked by a hash of the case ID so it is the same on every run. Event IDs are
kept from the full load, so a sample event can be found in the full data.
Derived from BPI Challenge 2019 (CC BY 4.0, B.F. van Dongen, 4TU.ResearchData).
"""

import sys
from pathlib import Path

import duckdb

from docflow.paths import DB_PATH, DUCKDB_CONFIG, SAMPLE_DIR

# Items per match flow; small flows are over-represented on purpose.
PER_FLOW = {
    "3-way match, invoice before GR": 3000,
    "3-way match, invoice after GR": 1200,
    "Consignment": 500,
    "2-way match": 300,
}


def build(con: duckdb.DuckDBPyConnection, out_dir: Path = SAMPLE_DIR) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    picks = " union all ".join(
        f"(select case_id from raw_p2p_cases where item_category = '{flow}'"
        f" order by hash(case_id), case_id limit {n})"
        for flow, n in PER_FLOW.items()
    )
    con.execute(f"create or replace temp table sample_ids as {picks}")
    con.execute(
        "copy (select * from raw_p2p_cases where case_id in (select case_id from sample_ids)"
        f" order by case_id) to '{out_dir / 'cases.parquet'}' (format parquet)"
    )
    con.execute(
        "copy (select * from raw_p2p_events where case_id in (select case_id from sample_ids)"
        f" order by event_id) to '{out_dir / 'events.parquet'}' (format parquet)"
    )
    row = con.execute("select count(*) from sample_ids").fetchone()
    return row[0] if row else 0


def load(con: duckdb.DuckDBPyConnection, src_dir: Path = SAMPLE_DIR) -> tuple[int, int]:
    con.execute(
        f"create or replace table raw_p2p_cases as select * from '{src_dir / 'cases.parquet'}'"
    )
    con.execute(
        f"create or replace table raw_p2p_events as select * from '{src_dir / 'events.parquet'}'"
    )
    counts = [
        con.execute(f"select count(*) from {t}").fetchall()[0][0]
        for t in ("raw_p2p_cases", "raw_p2p_events")
    ]
    return counts[0], counts[1]


def main(argv: list[str]) -> int:
    if argv not in (["build"], ["load"]):
        print(__doc__)
        return 2
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DB_PATH), config=DUCKDB_CONFIG) as con:
        if argv == ["build"]:
            print(f"sample items={build(con)} written to {SAMPLE_DIR}")
        else:
            cases, events = load(con)
            print(f"raw_p2p_cases={cases} raw_p2p_events={events} loaded into {DB_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
