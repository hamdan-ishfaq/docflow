"""Gold: item status and flags, the item mart, and KPIs by vendor and spend area."""

from pathlib import Path

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

from docflow.paths import CONFIG_DIR
from docflow.rules.model import (
    CLEAN,
    CLOSED,
    CONTROLS,
    EXCEPTION,
    FLOW_CONSIGNMENT,
    MATCH_EXCEPTIONS,
    MATCHED,
    OPEN,
    OPEN_AT_LOG_END,
    PO_DELETED,
    SOD_CREATE_INVOICE,
    SOD_CREATE_RECEIVE,
    Tolerances,
)
from docflow.spark import lake, rules
from docflow.spark.rounding import exact_median, exact_round


def _outcome(status: str, reason: str, ids: Column) -> Column:
    return F.struct(
        F.lit(status).alias("status"),
        F.lit(reason).alias("reason_code"),
        ids.alias("evidence_event_ids"),
    )


def _completion() -> Column:
    """Status of an item with no match exception."""
    consignment = F.col("match_flow") == FLOW_CONSIGNMENT
    received = consignment & (F.col("net_gr_count") > 0)
    paid = (
        ~consignment
        & (F.col("net_inv_count") > 0)
        & F.coalesce(F.col("last_clear_seq") > F.col("last_inv_seq"), F.lit(False))
    )
    deleted = F.col("last_delete_at").isNotNull() & F.coalesce(
        F.col("last_reactivate_at") < F.col("last_delete_at"), F.lit(True)
    )
    return (
        F.when(received, _outcome(CLEAN, MATCHED, rules.evidence("last_gr_id")))
        .when(paid, _outcome(CLEAN, MATCHED, rules.evidence("last_inv_id", "last_clear_id")))
        .when(deleted, _outcome(CLOSED, PO_DELETED, rules.evidence("last_delete_id")))
        .otherwise(_outcome(OPEN, OPEN_AT_LOG_END, rules.evidence("last_event_id")))
    )


def evaluate(cases: DataFrame, events: DataFrame, tol: Tolerances) -> DataFrame:
    """One row per item: facts, status, reason, evidence and every flag hit."""
    items = cases.select("case_id", F.col("item_category").alias("match_flow")).join(
        rules.history(events), "case_id"
    )
    found = rules.findings(tol)
    flags = F.array_compact(
        F.array(
            *[
                F.when(
                    ids.isNotNull(),
                    F.struct(
                        F.lit(code).alias("code"),
                        F.lit("match" if code in MATCH_EXCEPTIONS else "control").alias("kind"),
                        ids.alias("evidence_event_ids"),
                    ),
                )
                for code, ids in found.items()
            ]
        )
    )
    exception = F.coalesce(
        *[
            F.when(found[code].isNotNull(), _outcome(EXCEPTION, code, found[code]))
            for code in MATCH_EXCEPTIONS
        ]
    )
    return items.withColumn("flags", flags).withColumn(
        "outcome", F.coalesce(exception, _completion())
    )


def _minute(name: str) -> Column:
    return F.floor(F.unix_timestamp(name) / 60)


def tables(cases: DataFrame, events: DataFrame, tol: Tolerances) -> dict[str, DataFrame]:
    """item_status, item_flags and mart_items, column for column as the dbt marts."""
    evaluated = evaluate(cases, events, tol)
    # EKKO and LFA1: one company and vendor per purchasing document, one name per vendor
    headers = cases.groupBy("purchasing_document").agg(
        F.min("company").alias("company"), F.min("vendor").alias("vendor")
    )
    vendors = cases.groupBy("vendor").agg(F.min("vendor_name").alias("vendor_name"))
    wide = (
        cases.drop("company", "vendor", "vendor_name")
        .join(headers, "purchasing_document")
        .join(vendors, "vendor")
        .join(evaluated.drop("match_flow"), "case_id")
        .join(
            events.where("event_class = 'po_create'")
            .groupBy("case_id")
            .agg(F.min_by("event_ts", "event_seq").alias("created_at")),
            "case_id",
        )
    )
    # DuckDB's date_diff('minute') counts minute boundaries, not whole 60-second spans
    days = (_minute("cleared_after_ir_at") - _minute("first_ir_at")) / 1440.0
    keys = [
        F.col("case_id"),
        F.col("purchasing_document").alias("ebeln"),
        F.col("item").alias("ebelp"),
    ]
    return {
        "item_status": wide.select(
            *keys,
            F.col("item_category").alias("match_flow"),
            "outcome.*",
        ),
        "item_flags": wide.select("case_id", F.explode("flags").alias("f")).select(
            "case_id", "f.code", "f.kind", "f.evidence_event_ids"
        ),
        "mart_items": wide.select(
            *keys,
            "company",
            "vendor",
            "vendor_name",
            "spend_area",
            F.date_format("created_at", "yyyy-MM").alias("month"),
            F.col("item_category").alias("flow"),
            "item_type",
            "outcome.status",
            "outcome.reason_code",
            F.sort_array(F.transform("flags", lambda f: f["code"])).alias("flag_codes"),
            "manual_touches",
            (F.col("manual_touches") == 0).alias("is_touchless"),
            exact_round(days, 1).alias("invoice_to_clear_days"),
        ),
    }


def kpis(mart: DataFrame, *by: str) -> DataFrame:
    """The headline KPIs of the API's /kpis, grouped."""

    def count(when: Column) -> Column:
        return F.count(F.when(when, 1))

    def has(*codes: str) -> Column:
        return F.arrays_overlap("flag_codes", F.array(*[F.lit(c) for c in codes]))

    status, invoiced = F.col("status"), F.col("flow") != FLOW_CONSIGNMENT
    first_pass = (
        100.0
        * count((status == CLEAN) & invoiced)
        / F.nullif(count(status.isin(CLEAN, EXCEPTION) & invoiced), F.lit(0))
    )
    assert {SOD_CREATE_RECEIVE, SOD_CREATE_INVOICE} <= set(CONTROLS)
    return mart.groupBy(*by).agg(
        F.count(F.lit(1)).alias("items"),
        count(status == CLEAN).alias("clean"),
        count(status == EXCEPTION).alias("exceptions"),
        count(status == OPEN).alias("open"),
        count(status == CLOSED).alias("closed"),
        exact_round(first_pass, 1).alias("first_pass_match_rate"),
        exact_round(100.0 * F.avg(F.col("is_touchless").cast("int")), 1).alias("touchless_rate"),
        exact_median("invoice_to_clear_days").alias("invoice_to_clear_days_median"),
        exact_round(100.0 * F.avg(has("RETRO_PO").cast("int")), 2).alias("retro_po_share"),
        count(has(SOD_CREATE_RECEIVE, SOD_CREATE_INVOICE)).alias("sod_conflicts"),
    )


KPI_TABLES = {"kpi_vendor": "vendor", "kpi_spend_area": "spend_area"}


def build(spark: SparkSession, root: Path, buckets: list[int]) -> None:
    tol = Tolerances.load(CONFIG_DIR / "tolerances.yaml")

    def silver(name: str) -> DataFrame:
        return lake.read(spark, root, f"silver/{name}").where(F.col("bucket").isin(buckets))

    for name, df in tables(silver("cases"), silver("events"), tol).items():
        with_bucket = df.withColumn("bucket", lake.bucket_of(F.col("case_id")))
        lake.write(with_bucket, root, f"gold/{name}", "bucket", buckets)
    # KPIs cross buckets, so they are always recomputed from the whole mart
    mart = lake.read(spark, root, "gold/mart_items")
    for name, column in KPI_TABLES.items():
        lake.overwrite(kpis(mart, column), root, f"gold/{name}")
