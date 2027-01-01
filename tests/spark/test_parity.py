"""Spark gold on the 5,000-item sample equals the DuckDB build."""

import pytest

pytest.importorskip("pyspark")
pytestmark = pytest.mark.spark

from docflow.paths import SAMPLE_DIR  # noqa: E402
from docflow.spark import bronze, gold, parity, silver  # noqa: E402


def test_sample_parity(spark, sample_db, tmp_path):
    buckets = bronze.ingest(spark, SAMPLE_DIR, tmp_path, "sample")
    silver.build(spark, tmp_path, buckets)
    gold.build(spark, tmp_path, buckets)
    assert parity.check(spark, sample_db, tmp_path) == 0


def test_compare_reports_differences(spark):
    schema = "case_id string, status string"
    expected = spark.createDataFrame([("a", "OPEN"), ("b", None), ("c", "OPEN")], schema)
    actual = spark.createDataFrame([("a", "CLEAN"), ("b", None), ("d", "OPEN")], schema)
    assert parity.compare(expected, actual, ["case_id"]) == {
        "missing in Spark": 1,
        "extra in Spark": 1,
        "status": 1,
        "repeated keys": 0,
    }
