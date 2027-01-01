"""One Spark session for all Spark tests. Modules skip themselves without pyspark."""

import pytest


@pytest.fixture(scope="session")
def spark():
    from docflow.spark.session import session

    with session() as s:
        yield s
