"""Rounding and medians as DuckDB does them, for columns that must match to the last digit."""

from decimal import ROUND_HALF_UP, Decimal

from pyspark.sql import Column
from pyspark.sql import functions as F


def half_up(value: float | None, places: int) -> float | None:
    """Half away from zero on the exact binary value: 22.95 is a shade below, so 22.9."""
    if value is None:
        return None
    return float(Decimal(value).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP))


def exact_median(name: str) -> Column:
    """0.5*low + 0.5*high of the two middle values.

    F.median computes low + (high - low) * 0.5, which can differ in the last bit.
    """
    low = f"percentile_disc(0.5) within group (order by {name})"
    high = f"percentile_disc(0.5) within group (order by {name} desc)"
    return F.expr(f"0.5D * {low} + 0.5D * {high}")


def exact_round(column: Column, places: int) -> Column:
    """The one UDF of the pipeline.

    Spark's round() first turns a double into its shortest decimal text, so 22.95
    (really 22.9499...) becomes 23.0 where DuckDB says 22.9. No built-in column
    function sees the exact binary value.
    """
    return F.udf(half_up, "double")(column, F.lit(places))
