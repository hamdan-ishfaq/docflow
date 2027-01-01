"""Load the raw event logs into DuckDB.

Run: uv run python -m docflow.ingest
"""

import time

import duckdb

from docflow.ingest.xes import load_bpi2019
from docflow.paths import DB_PATH, DUCKDB_CONFIG, RAW_DIR


def main() -> None:
    start = time.perf_counter()
    with duckdb.connect(str(DB_PATH), config=DUCKDB_CONFIG) as con:
        cases, events = load_bpi2019(RAW_DIR / "BPI_Challenge_2019.xes", con)
    print(f"raw_p2p_cases={cases} raw_p2p_events={events} in {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
