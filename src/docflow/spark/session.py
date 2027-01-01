"""One local Spark session, capped for a laptop and using the Java runtime from jdk4py."""

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import jdk4py
from delta import configure_spark_with_delta_pip
from pyspark.sql import SparkSession

from docflow.paths import DATA_DIR

DRIVER_MEMORY = os.environ.get("DOCFLOW_SPARK_MEMORY", "3g")
CORES = os.environ.get("DOCFLOW_SPARK_CORES", "4")


# The jdk4py runtime is trimmed and lacks this optional SIMD module, but Spark 4 always
# asks for it and the JVM refuses to start. The wrapper drops that one argument.
JAVA_WRAPPER = """#!/usr/bin/env bash
args=()
for a in "$@"; do [[ $a == --add-modules=jdk.incubator.vector ]] || args+=("$a"); done
exec "{java}" "${{args[@]}}"
"""


def _java_home(root: Path) -> Path:
    home = root / "java"
    wrapper = home / "bin" / "java"
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    wrapper.write_text(JAVA_WRAPPER.format(java=jdk4py.JAVA))
    wrapper.chmod(0o755)
    return home


def start() -> SparkSession:
    local_dir = DATA_DIR / "spark-tmp"
    local_dir.mkdir(parents=True, exist_ok=True)
    os.environ["JAVA_HOME"] = str(_java_home(local_dir))
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    builder = (
        SparkSession.builder.master(f"local[{CORES}]")
        .appName("docflow")
        .config("spark.driver.memory", DRIVER_MEMORY)
        .config("spark.local.dir", str(local_dir))
        .config("spark.sql.shuffle.partitions", "8")
        # the dbt profile builds the DuckDB side in UTC; months must agree
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
    )
    # adds the Delta jar from Maven Central, cached after the first run
    spark = configure_spark_with_delta_pip(builder).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


@contextmanager
def session() -> Iterator[SparkSession]:
    spark = start()
    try:
        yield spark
    finally:
        spark.stop()
