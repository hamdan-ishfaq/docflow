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
