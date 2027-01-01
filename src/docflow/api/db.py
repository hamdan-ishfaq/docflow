"""One read-only DuckDB connection per process, a cursor per request."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Any

import duckdb

from docflow import paths


@lru_cache(maxsize=1)
def _connection() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(paths.DB_PATH), read_only=True, config=paths.DUCKDB_CONFIG)
    con.execute("set TimeZone = 'UTC'")
    return con


def cursor() -> Iterator[duckdb.DuckDBPyConnection]:
    cur = _connection().cursor()
    try:
        yield cur
    finally:
        cur.close()


def rows(
    cur: duckdb.DuckDBPyConnection, sql: str, params: list[Any] | None = None
) -> list[dict[str, Any]]:
    result = cur.execute(sql, params or [])
    names = [d[0] for d in result.description or []]
    return [dict(zip(names, r, strict=True)) for r in result.fetchall()]


def reset() -> None:
    """Drop the cached connection (tests point DOCFLOW_DB elsewhere)."""
    _connection.cache_clear()
