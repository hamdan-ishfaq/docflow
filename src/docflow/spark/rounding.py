"""Rounding as DuckDB does it, for columns that must match to the last digit."""

from decimal import ROUND_HALF_UP, Decimal

from pyspark.sql import Column
from pyspark.sql import functions as F


def half_up(value: float | None, places: int) -> float | None:
    """Half away from zero on the exact binary value: 22.95 is a shade below, so 22.9."""
    if value is None:
        return None
    return float(Decimal(value).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP))


def exact_round(column: Column, places: int) -> Column:
    """The one UDF of the pipeline.

    Spark's round() first turns a double into its shortest decimal text, so 22.95
    (really 22.9499...) becomes 23.0 where DuckDB says 22.9. No built-in column
    function sees the exact binary value.
    """
    return F.udf(half_up, "double")(column, F.lit(places))
