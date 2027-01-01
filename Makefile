# DocFlow pipeline. `make all` goes from nothing to a built database.
UV  ?= uv
DBT  = $(UV) run dbt --no-use-colors
DBT_ARGS = --project-dir dbt --profiles-dir dbt

.PHONY: setup data load sample build migration cockpit powerbi serve test lint spark spark-parity all

setup:            ## install dependencies
	$(UV) sync --locked

data:             ## download the raw logs and verify checksums
	$(UV) run python -m docflow.ingest.download

load:             ## stream the BPI 2019 log into DuckDB
	$(UV) run python -m docflow.ingest

sample:           ## load the committed 5,000-item sample instead of the full log
	$(UV) run python -m docflow.ingest.sample load

build:            ## seed, model and test with dbt
	$(DBT) build $(DBT_ARGS) $(if $(SAMPLE),--vars '{full_data: false}')

migration:        ## readiness report (CUTOVER=YYYY-MM-DD to override)
	$(UV) run python -m docflow.migration $(if $(CUTOVER),--cutover $(CUTOVER))

cockpit:          ## Migration Cockpit staging CSVs (CUTOVER=YYYY-MM-DD to override; after migration)
	$(UV) run python -m docflow.migration.cockpit $(if $(CUTOVER),--cutover $(CUTOVER))

powerbi:          ## write powerbi/DocFlow.xlsx for the Power BI service (after build and migration)
	$(UV) run python -m docflow.powerbi

spark:            ## PySpark pipeline into data/spark (INPUT=dir; default: the committed sample)
	$(UV) run --group spark python -m docflow.spark $(if $(INPUT),--input $(INPUT))

spark-parity:     ## compare Spark gold with the DuckDB build of the same data (DOCFLOW_DB)
	$(UV) run --group spark python -m docflow.spark.parity

serve:            ## API on http://localhost:8000 (docs at /docs)
	$(UV) run uvicorn docflow.api.app:app --port 8000

test:             ## unit tests
	$(UV) run pytest -q

lint:             ## ruff and mypy
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy

all: setup data load build migration cockpit powerbi
