"""Shared fixtures. `sample_db` builds the CI sample end to end once per test run."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def sample_db(tmp_path_factory) -> Path:
    """Sample loaded, `dbt build` run and migration findings written, in a temp database."""
    db = tmp_path_factory.mktemp("db") / "sample.duckdb"
    env = {**os.environ, "DOCFLOW_DB": str(db)}

    def run(*args: str) -> None:
        subprocess.run(args, cwd=ROOT, env=env, check=True, capture_output=True)

    run(sys.executable, "-m", "docflow.ingest.sample", "load")
    dbt = str(Path(sys.executable).parent / "dbt")
    run(
        dbt,
        "build",
        "--project-dir",
        "dbt",
        "--profiles-dir",
        "dbt",
        "--vars",
        "{full_data: false}",
        "--quiet",
    )
    run(sys.executable, "-m", "docflow.migration")
    return db
