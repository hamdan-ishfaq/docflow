"""Run bronze -> silver -> gold over one delivery of cases.parquet and events.parquet.

uv run --group spark python -m docflow.spark [--input DIR] [--output DIR] [--batch ID]

Rerunning a batch replaces it. Only the buckets the batch touches are rebuilt.
"""

import argparse
import time
from pathlib import Path

from docflow.paths import DATA_DIR, SAMPLE_DIR
from docflow.spark import bronze, gold, lake, silver
from docflow.spark.session import session

OUTPUT = DATA_DIR / "spark"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m docflow.spark", description=__doc__)
    parser.add_argument("--input", type=Path, default=SAMPLE_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--batch", help="batch id (default: the input directory's name)")
    args = parser.parse_args(argv)
    start = time.perf_counter()
    with session() as spark:
        batch = args.batch or args.input.resolve().name
        buckets = bronze.ingest(spark, args.input, args.output, batch)
        silver.build(spark, args.output, buckets)
        gold.build(spark, args.output, buckets)
        items = lake.read(spark, args.output, "gold/item_status").count()
        rejected = lake.read(spark, args.output, "silver/quarantine").count()
    print(
        f"batch={batch} buckets={len(buckets)}/{lake.BUCKETS} items={items} "
        f"quarantined={rejected} in {time.perf_counter() - start:.0f}s -> {args.output}"
    )


if __name__ == "__main__":
    main()
