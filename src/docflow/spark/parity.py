"""Fail on any difference between the Spark gold tables and the DuckDB build.

uv run --group spark python -m docflow.spark.parity [--db FILE] [--gold DIR]

Compares item_status, item_flags and mart_items column by column (null-safe, no
rounding), and the KPI tables against the same aggregation in DuckDB.
"""

import argparse
import sys
import tempfile
from pathlib import Path

import duckdb
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from docflow.paths import DATA_DIR, DB_PATH, DUCKDB_CONFIG
from docflow.spark import lake
from docflow.spark.session import session

KEYS = {
    "item_status": ["case_id"],
    "item_flags": ["case_id", "code"],
    "mart_items": ["case_id"],
    "kpi_vendor": ["vendor"],
    "kpi_spend_area": ["spend_area"],
}

KPI_SQL = """
select {by},
    count(*) as items,
    count(*) filter (where status = 'CLEAN') as clean,
    count(*) filter (where status = 'EXCEPTION') as exceptions,
    count(*) filter (where status = 'OPEN') as open,
    count(*) filter (where status = 'CLOSED') as closed,
    round(100.0::double * count(*) filter (where status = 'CLEAN' and flow <> 'Consignment')
          / nullif(count(*) filter (where status in ('CLEAN', 'EXCEPTION')
                                    and flow <> 'Consignment'), 0), 1) as first_pass_match_rate,
    round(100.0::double * avg(is_touchless::int), 1) as touchless_rate,
    median(invoice_to_clear_days)::double as invoice_to_clear_days_median,
    round(100.0::double * avg(list_contains(flag_codes, 'RETRO_PO')::int), 2) as retro_po_share,
    count(*) filter (where list_has_any(flag_codes,
        ['SOD_CREATE_RECEIVE', 'SOD_CREATE_INVOICE'])) as sod_conflicts
from mart_items group by {by}
"""


def export_expected(db: Path, out: Path) -> None:
    """Write DuckDB's side of the comparison to parquet, reading the database only."""
    queries = {name: f"select * from {name}" for name in KEYS if not name.startswith("kpi_")}
    queries |= {
        f"kpi_{by}": KPI_SQL.format(by=column)
        for by, column in (("vendor", "vendor"), ("spend_area", "spend_area"))
    }
    with duckdb.connect(str(db), read_only=True, config=DUCKDB_CONFIG) as con:
        con.execute("set TimeZone = 'UTC'")
        for name, sql in queries.items():
            con.execute(f"copy ({sql}) to '{out / f'{name}.parquet'}' (format parquet)")


def compare(expected: DataFrame, actual: DataFrame, keys: list[str]) -> dict[str, int]:
    """Count of differing rows per column, plus missing, extra and repeated keys."""
    columns = [c for c in expected.columns if c not in keys]
    absent = [c for c in expected.columns if c not in actual.columns]
    if absent:
        return {f"column {c} absent": 1 for c in absent}

    def side(df: DataFrame, tag: str) -> DataFrame:
        return df.select(*keys, F.struct(*[F.col(c) for c in columns] or [F.lit(0)]).alias(tag))

    joined = side(expected, "e").join(side(actual, "a"), keys, "full")
    both = F.col("e").isNotNull() & F.col("a").isNotNull()
    counts = joined.agg(
        F.count(F.when(F.col("a").isNull(), 1)).alias("missing in Spark"),
        F.count(F.when(F.col("e").isNull(), 1)).alias("extra in Spark"),
        *[
            F.count(F.when(both & ~F.col(f"e.{c}").eqNullSafe(F.col(f"a.{c}")), 1)).alias(c)
            for c in columns
        ],
    ).first()
    assert counts is not None
    result: dict[str, int] = counts.asDict()
    result["repeated keys"] = actual.groupBy(*keys).count().where("count > 1").count()
    return result


def check(spark: SparkSession, db: Path, gold: Path) -> int:
    """Print one line per table. Returns the number of differences."""
    total = 0
    (DATA_DIR / "spark-tmp").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DATA_DIR / "spark-tmp") as tmp:
        export_expected(db, Path(tmp))
        for name, keys in KEYS.items():
            expected = spark.read.parquet(f"{tmp}/{name}.parquet")
            actual = lake.read(spark, gold, f"gold/{name}")
            diffs = compare(expected, actual, keys)
            bad = {column: n for column, n in diffs.items() if n}
            total += sum(bad.values())
            columns = len(expected.columns) - len(keys)
            print(
                f"{name}: {expected.count()} rows (DuckDB), {actual.count()} (Spark), "
                f"{columns} columns, {'differences ' + str(bad) if bad else 'identical'}"
            )
    return total


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m docflow.spark.parity", description=__doc__)
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--gold", type=Path, default=DATA_DIR / "spark")
    args = parser.parse_args()
    with session() as spark:
        total = check(spark, args.db, args.gold)
    print("PARITY OK" if total == 0 else f"PARITY FAILED: {total} differences")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
