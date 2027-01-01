"""Bronze: cases and events exactly as delivered, one partition per batch."""

import re
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import StructType

from docflow.spark import lake, schemas

SOURCES = {"cases": schemas.CASES, "events": schemas.EVENTS}


def read_delivery(spark: SparkSession, path: Path, schema: StructType) -> DataFrame:
    """Read one delivered parquet file, refusing a file whose columns differ."""
    found = set(spark.read.parquet(str(path)).columns)
    if found != set(schema.names):
        raise ValueError(f"{path}: columns differ from the schema: {found ^ set(schema.names)}")
    return spark.read.schema(schema).parquet(str(path))


def ingest(spark: SparkSession, src: Path, root: Path, batch: str) -> list[int]:
    """Store a batch (replacing an earlier load of it) and return the buckets it touches."""
    if not re.fullmatch(r"[\w.-]+", batch):
        raise ValueError(f"batch id {batch!r}: use letters, digits, '.', '-' and '_'")
    touched: set[int] = set()
    for name, schema in SOURCES.items():
        table = f"bronze/{name}"
        # a re-delivered batch may drop rows, so the old version's buckets are rebuilt too
        if (root / table).exists():
            old = lake.read(spark, root, table).where(F.col("batch_id") == batch)
            touched |= _buckets(old)
        delivery = read_delivery(spark, src / f"{name}.parquet", schema)
        touched |= _buckets(delivery)
        stamped = delivery.withColumn("batch_id", F.lit(batch)).withColumn(
            "ingested_at", F.current_timestamp()
        )
        lake.write(stamped, root, table, "batch_id", [batch])
    return sorted(touched)


def _buckets(df: DataFrame) -> set[int]:
    rows = df.select(lake.bucket_of(F.col("case_id")).alias("b")).distinct().collect()
    return {r["b"] for r in rows}  # at most lake.BUCKETS values
