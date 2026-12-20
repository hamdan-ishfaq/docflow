"""Filesystem locations shared by the pipeline."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
# DOCFLOW_DB lets CI and tests point the pipeline at a sample database; dbt reads the same variable.
DB_PATH = Path(os.environ.get("DOCFLOW_DB", DATA_DIR / "docflow.duckdb"))
SAMPLE_DIR = ROOT / "tests" / "fixtures" / "p2p_sample"
CONFIG_DIR = ROOT / "config"
# DuckDB takes up to 80% of RAM per process by default; several processes on one laptop
# can then exhaust memory. Every connection uses these caps; dbt reads the same variables.
DUCKDB_CONFIG: dict[str, str | bool | int | float | list[str]] = {
    "memory_limit": os.environ.get("DOCFLOW_MEMORY_LIMIT", "4GB"),
    "threads": int(os.environ.get("DOCFLOW_THREADS", "4")),
    # Spill to disk is unlimited by default: a runaway join once filled ~350 GiB.
    "max_temp_directory_size": os.environ.get("DOCFLOW_MAX_TEMP", "20GiB"),
}
