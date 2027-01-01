"""Export the DuckDB raw tables to parquet, as input for the Spark pipeline.

uv run python -m docflow.spark.export [--db FILE] [--out DIR]

The database is opened read-only. This step needs DuckDB only, not Spark.
"""

import argparse
from pathlib import Path

import duckdb

from docflow.paths import DATA_DIR, DB_PATH, DUCKDB_CONFIG

TABLES = {"cases": "raw_p2p_cases", "events": "raw_p2p_events"}


def export(db: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(db), read_only=True, config=DUCKDB_CONFIG) as con:
        for name, table in TABLES.items():
            con.execute(f"copy {table} to '{out / f'{name}.parquet'}' (format parquet)")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m docflow.spark.export", description=__doc__)
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--out", type=Path, default=DATA_DIR / "export")
    args = parser.parse_args()
    export(args.db, args.out)
    print(f"raw tables of {args.db} -> {args.out}")


if __name__ == "__main__":
    main()
