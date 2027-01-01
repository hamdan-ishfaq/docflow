"""Quarantine, deduplication, reruns and an incremental batch on a tiny delivery."""

from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

pytest.importorskip("pyspark")
pytestmark = pytest.mark.spark

from docflow.ingest.xes import CASE_SCHEMA, EVENT_SCHEMA  # noqa: E402
from docflow.spark import bronze, gold, lake, silver  # noqa: E402
from docflow.spark.rounding import exact_median, half_up  # noqa: E402

A, B = "4500000001_00010", "4500000002_00010"


def case(case_id: str, **changes: object) -> dict:
    row = {
        "case_id": case_id,
        "purchasing_document": case_id.split("_")[0],
        "item": "00010",
        "vendor": "vendor_1",
        "vendor_name": "One",
        "company": "co",
        "spend_area": "Packaging",
        "item_category": "2-way match",
    }
    return row | changes


def event(event_id: int, case_id: str, seq: int, activity: str) -> dict:
    return {
        "event_id": event_id,
        "case_id": case_id,
        "event_seq": seq,
        "activity": activity,
        "event_ts": datetime(2018, 3, 1, 9, seq, tzinfo=UTC),
        "user_id": "user_1",
        "net_worth_eur": 10.0,
    }


def deliver(path: Path, cases: list[dict], events: list[dict]) -> Path:
    path.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(cases, schema=CASE_SCHEMA), path / "cases.parquet")
    pq.write_table(pa.Table.from_pylist(events, schema=EVENT_SCHEMA), path / "events.parquet")
    return path


def run(spark, src: Path, root: Path) -> None:
    buckets = bronze.ingest(spark, src, root, src.name)
    silver.build(spark, root, buckets)
    gold.build(spark, root, buckets)


def statuses(spark, root: Path) -> list[tuple[str, str]]:
    rows = lake.read(spark, root, "gold/item_status").collect()
    return sorted((r["case_id"], r["status"]) for r in rows)


def test_bad_rows_reruns_and_a_later_batch(spark, tmp_path):
    create = "Create Purchase Order Item"
    first = deliver(
        tmp_path / "day1",
        [case(A), case(A), case(B, vendor=""), case("4500000003_00010")],
        [
            event(1, A, 0, create),
            event(1, A, 0, create),
            event(2, A, 1, "Record Invoice Receipt"),
            event(3, A, 2, "Invented activity"),
            event(4, "9999999999_00010", 0, create),
        ],
    )
    root = tmp_path / "lake"
    run(spark, first, root)
    run(spark, first, root)  # a rerun must not add anything

    assert statuses(spark, root) == [(A, "OPEN")]
    assert lake.read(spark, root, "bronze/events").count() == 5
    rejected = lake.read(spark, root, "silver/quarantine").collect()
    assert sorted((r["source"], r["reason"]) for r in rejected) == [
        ("cases", "duplicate"),
        ("cases", "missing_vendor"),
        ("cases", "no_po_create"),
        ("events", "duplicate"),
        ("events", "unknown_activity"),
        ("events", "unknown_case"),
    ]

    second = deliver(tmp_path / "day2", [], [event(5, A, 3, "Clear Invoice")])
    run(spark, second, root)
    run(spark, second, root)

    assert statuses(spark, root) == [(A, "CLEAN")]
    assert lake.read(spark, root, "gold/mart_items").count() == 1
    [kpi] = lake.read(spark, root, "gold/kpi_vendor").collect()
    assert (kpi["items"], kpi["clean"]) == (1, 1)


def test_a_file_with_other_columns_is_refused(spark, tmp_path):
    pq.write_table(pa.table({"case_id": ["x"]}), tmp_path / "cases.parquet")
    with pytest.raises(ValueError, match="columns differ"):
        bronze.ingest(spark, tmp_path, tmp_path / "lake", "bad")


def test_rounding_matches_duckdb():
    values = [m / 1440 for m in range(0, 20_000, 72)] + [6.25, 0.125, -2.5]
    rows = duckdb.execute(
        "select round(v, 1), round(v, 2) from (select unnest(?::double[]) as v)", [values]
    ).fetchall()
    assert rows == [(half_up(v, 1), half_up(v, 2)) for v in values]


def test_median_matches_duckdb(spark):
    groups = {"even": [0.1, 22.1, 22.2, 90.3], "odd": [5.0, 1.0, 3.0], "one": [7.5]}
    rows = [(group, v) for group, values in groups.items() for v in values]
    got = spark.createDataFrame(rows, "g string, v double").groupBy("g").agg(exact_median("v"))
    sql = "select median(v) from (select unnest(?::double[]) as v)"
    want = {g: duckdb.execute(sql, [v]).fetchone() for g, v in groups.items()}
    assert {r[0]: (r[1],) for r in got.collect()} == want
