"""Explicit schemas for everything the pipeline reads."""

from pyspark.sql.types import (
    BooleanType,
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)


def _schema(*fields: tuple[str, object]) -> StructType:
    return StructType([StructField(name, kind) for name, kind in fields])  # type: ignore[arg-type]


STR, BOOL = StringType(), BooleanType()

CASES = _schema(
    ("case_id", STR),
    ("purchasing_document", STR),
    ("item", STR),
    ("item_type", STR),
    ("gr_based_iv", BOOL),
    ("goods_receipt", BOOL),
    ("source_system", STR),
    ("doc_category_name", STR),
    ("company", STR),
    ("spend_classification", STR),
    ("spend_area", STR),
    ("sub_spend_area", STR),
    ("vendor", STR),
    ("vendor_name", STR),
    ("document_type", STR),
    ("item_category", STR),
)

EVENTS = _schema(
    ("event_id", LongType()),
    ("case_id", STR),
    ("event_seq", IntegerType()),
    ("activity", STR),
    ("event_ts", TimestampType()),
    ("user_id", STR),
    ("net_worth_eur", DoubleType()),
)

ACTIVITY_MAP = _schema(
    ("activity", STR),
    ("event_class", STR),
    ("sap_transaction", STR),
    ("is_manual_touch", BOOL),
)
