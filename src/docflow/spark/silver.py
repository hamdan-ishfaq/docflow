"""Silver: typed and deduplicated rows. Rejected rows are kept, each with a reason."""

import csv
from pathlib import Path

from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from docflow.paths import ROOT
from docflow.rules.model import FLOWS
from docflow.spark import lake, schemas

ACTIVITY_MAP_CSV = ROOT / "dbt" / "seeds" / "activity_map.csv"


def activity_map(spark: SparkSession) -> DataFrame:
    """The dbt seed, so both builds classify activities from one file."""
    with ACTIVITY_MAP_CSV.open(newline="") as f:
        rows = [
            (r["activity"], r["event_class"], r["sap_transaction"], r["is_manual_touch"] == "true")
            for r in csv.DictReader(f)
        ]
    return spark.createDataFrame(rows, schemas.ACTIVITY_MAP)


def _reason(*checks: tuple[Column, str]) -> Column:
    """The first failing check's name, or null when the row is good."""
    return F.coalesce(*[F.when(failed, F.lit(name)) for failed, name in checks])


def _blank(name: str) -> Column:
    return F.col(name).isNull() | (F.trim(name) == "")


def _dedupe(df: DataFrame, key: str) -> DataFrame:
    """Mark all but the latest delivery of each key as duplicates. Keeps earlier reasons."""
    latest = Window.partitionBy(key, "reason").orderBy(
        F.col("ingested_at").desc(), *[F.col(c).desc() for c in df.columns]
    )
    repeat = F.col("reason").isNull() & (F.row_number().over(latest) > 1)
    return df.withColumn("reason", F.when(repeat, "duplicate").otherwise(F.col("reason")))


def clean(cases: DataFrame, events: DataFrame, activities: DataFrame) -> dict[str, DataFrame]:
    """Split bronze rows into good cases, good events and a quarantine."""
    flow_ok = F.coalesce(F.col("item_category").isin(*FLOWS), F.lit(False))
    cases = _dedupe(
        cases.withColumn(
            "reason",
            _reason(
                (_blank("case_id"), "missing_case_id"),
                (_blank("purchasing_document") | _blank("item"), "missing_po_item"),
                (_blank("vendor"), "missing_vendor"),
                (~flow_ok, "unknown_match_flow"),
            ),
        ),
        "case_id",
    )

    classed = events.join(F.broadcast(activities), "activity", "left")
    classed = _dedupe(
        classed.withColumn(
            "reason",
            _reason(
                (F.col("event_id").isNull() | F.col("event_seq").isNull(), "missing_event_id"),
                (_blank("case_id"), "missing_case_id"),
                (F.col("event_ts").isNull(), "missing_timestamp"),
                (_blank("user_id"), "missing_user"),
                (F.col("event_class").isNull(), "unknown_activity"),
            ),
        ),
        "event_id",
    )

    # dbt builds ekpo from cases joined to their creation event; do the same, visibly
    good_cases = cases.where("reason is null")
    created = classed.where("reason is null and event_class = 'po_create'")
    created = created.select("case_id").distinct().withColumn("created", F.lit(True))
    cases = cases.join(created, "case_id", "left").withColumn(
        "reason",
        F.coalesce("reason", F.when(F.col("created").isNull(), F.lit("no_po_create"))),
    )
    good_cases = cases.where("reason is null")
    known = good_cases.select("case_id").withColumn("known", F.lit(True))
    classed = classed.join(known, "case_id", "left").withColumn(
        "reason", F.coalesce("reason", F.when(F.col("known").isNull(), F.lit("unknown_case")))
    )

    user_kind = (
        F.when(F.col("user_id") == "NONE", "vendor")
        .when(F.col("user_id").like("batch%"), "batch")
        .otherwise("human")
    )
    good_events = classed.where("reason is null").withColumn("user_kind", user_kind)

    def rejected(df: DataFrame, source: str, names: list[str]) -> DataFrame:
        return df.where("reason is not null").select(
            F.lit(source).alias("source"),
            "case_id",
            "reason",
            "batch_id",
            F.to_json(F.struct(*names)).alias("row"),
        )

    return {
        "cases": good_cases.select(*schemas.CASES.names),
        "events": good_events.select(
            *schemas.EVENTS.names, "event_class", "is_manual_touch", "user_kind"
        ),
        "quarantine": rejected(cases, "cases", schemas.CASES.names).unionByName(
            rejected(classed, "events", schemas.EVENTS.names)
        ),
    }


def build(spark: SparkSession, root: Path, buckets: list[int]) -> None:
    def bronze(name: str) -> DataFrame:
        df = lake.read(spark, root, f"bronze/{name}")
        return df.where(lake.bucket_of(F.col("case_id")).isin(buckets))

    tables = clean(bronze("cases"), bronze("events"), activity_map(spark))
    for name, df in tables.items():
        with_bucket = df.withColumn("bucket", lake.bucket_of(F.col("case_id")))
        lake.write(with_bucket, root, f"silver/{name}", "bucket", buckets)
