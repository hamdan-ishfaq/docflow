# DocFlow in PySpark

The same item statuses as the DuckDB build, computed with PySpark DataFrames, for a client whose history no longer fits on one machine.

## What it does

| Layer | Content |
|---|---|
| Bronze | Cases and events as delivered, one partition per batch |
| Silver | Typed and deduplicated rows. Bad rows go to `silver/quarantine` with a reason and the original row |
| Gold | `item_status`, `item_flags`, `mart_items`, `kpi_vendor`, `kpi_spend_area` |

Tables are Delta Lake under `data/spark/`. Silver and gold are partitioned into 8 buckets by purchasing document. Loading a batch again replaces it, so reruns do not create duplicates. A new batch rebuilds only the buckets it touches; a large batch touches all of them. KPI tables are always recomputed.

The five match rules and five controls are Spark window and column expressions in `src/docflow/spark/rules.py`. No rule uses a Python UDF. The one UDF in the pipeline rounds reported days and percentages: Spark rounds 22.95 (binary 22.9499...) to 23.0, DuckDB to 22.9. The activity map, tolerance file and reason codes are shared with the DuckDB build.

## When to use it, and when not

Use DuckDB for this log. 1.6 million events fit on a laptop, dbt gives tests and lineage, and there is no Java to install. Spark starts slowly and adds a second copy of the rules that has to be kept equal to the first.

Spark is worth it when the data does not fit on one machine, when the client already runs Databricks or another Spark platform, or when the history must be loaded in batches into shared tables.

## How to run

```bash
uv sync --group spark      # PySpark, Delta Lake and a Java 21 runtime (jdk4py); no system Java
export DOCFLOW_DB=data/sample.duckdb
make sample build SAMPLE=1 # the DuckDB side of the comparison
make spark spark-parity
```

The jdk4py runtime lacks the optional `jdk.incubator.vector` module that Spark 4 asks for, so `session.py` starts Java through a small wrapper that drops that argument. The wrapper needs bash (Linux or macOS).

The first Spark start downloads the Delta jar from Maven Central, so it needs a network.

Full data, after `make build`:

```bash
uv run python -m docflow.spark.export --db data/docflow.duckdb --out data/export
uv run --group spark python -m docflow.spark --input data/export --output data/spark-full
uv run --group spark python -m docflow.spark.parity --db data/docflow.duckdb --gold data/spark-full
```

Settings: `DOCFLOW_SPARK_MEMORY` (default 3g) and `DOCFLOW_SPARK_CORES` (default 4).

## Parity

The check compares every column of `item_status`, `item_flags` and `mart_items` with no rounding, including evidence event IDs, and both KPI tables against the same aggregation in DuckDB. Any difference fails the command.

| Data | Items | Flags | Result |
|---|---|---|---|
| Committed sample | 5,000 | 1,355 | identical in all five tables |
| Full log (251,734 items, 1,595,923 events) | 251,734 | 58,504 | identical in all five tables, no rows quarantined |

Full run, measured once on 2027-01-01 on a 12-thread, 14 GB laptop with `local[4]` and 3g driver memory:

| Step | Wall time |
|---|---|
| Export from DuckDB | under 1 s |
| Bronze, silver and gold | 60 s |
| Parity check | 24 s |

## Limits

- One local machine. Nothing here was run on a cluster.
- A re-delivered event or case replaces the earlier one. Deletions in the source are seen only if the whole batch is delivered again.
- Duplicates are detected inside one bucket, and a vendor renamed in a later batch keeps its old name in buckets that batch does not touch.
- A case with no creation event is quarantined. The DuckDB build would fail its tests on it.
