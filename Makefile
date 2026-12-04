# DocFlow pipeline. `make all` goes from nothing to a built database.
UV  ?= uv
DBT  = $(UV) run dbt --no-use-colors
DBT_ARGS = --project-dir dbt --profiles-dir dbt

.PHONY: setup data load sample build migration web serve test lint all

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

web:              ## build the dashboard into web/dist (needs Node 20+)
	cd web && npm ci && npm run build

serve:            ## API and dashboard on http://localhost:8000 (API docs at /docs)
	$(UV) run uvicorn docflow.api.app:app --port 8000

test:             ## unit tests
	$(UV) run pytest -q

lint:             ## ruff and mypy
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy

all: setup data load build migration web
