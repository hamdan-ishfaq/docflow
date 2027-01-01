"""Delta tables in one directory, partitioned so a rerun replaces instead of appends."""

from collections.abc import Iterable
from pathlib import Path

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

BUCKETS = 8


def bucket_of(case_id: Column) -> Column:
    """Partition of an item. All items of a purchasing document (case_id "PO_item")
    land together, so a bucket can be rebuilt without reading the others."""
    document = F.coalesce(F.substring_index(case_id, "_", 1), F.lit(""))
    return F.pmod(F.crc32(document), F.lit(BUCKETS)).cast("int")


def read(spark: SparkSession, root: Path, table: str) -> DataFrame:
    return spark.read.format("delta").load(str(root / table))


def write(df: DataFrame, root: Path, table: str, partition: str, values: Iterable[object]) -> None:
    """Atomically replace the given partitions of a table with `df`."""
    quoted = ", ".join(f"'{v}'" if isinstance(v, str) else str(v) for v in values)
    (
        df.write.format("delta")
        .mode("overwrite")
        .option("replaceWhere", f"{partition} in ({quoted})")
        .partitionBy(partition)
        .save(str(root / table))
    )


def overwrite(df: DataFrame, root: Path, table: str) -> None:
    df.write.format("delta").mode("overwrite").save(str(root / table))
