# DocFlow

Procure-to-pay checks on SAP S/4HANA-shaped data. DocFlow rebuilds a real purchasing event log into S/4HANA tables, decides whether every purchase-order item matched cleanly, flags control breaches, and reports what an ECC to S/4HANA conversion would trip over at cut-over. Every finding links to the events that prove it.

- **Data:** the real BPI Challenge 2019 event log (251,734 PO items, 1,595,923 events from a multinational coatings company), rebuilt into EKKO, EKPO, EKBE, MATDOC, RBKP/RSEG, Business Partner/CVI and ACDOCA-style tables with dbt.
- **Rules decide.** One status per item with an SAP-style reason code (`BLOCKED_THEN_RELEASED`, `CLEARED_BEFORE_GR`, `VALUE_EXCEEDS_GR`, ...), plus audit controls: after-the-fact POs, segregation of duties and rework.
- **Migration readiness:** Business Partner conversion checks, open items at cut-over (open POs, GR/IR balances, vendor open items) and orphan documents.

## Results

All numbers come from scripts in [`eval/`](eval) on the full log.

| Measure | Result | Source |
|---|---|---|
| Items with a status | 251,734 of 251,734 | [rules.md](eval/results/rules.md) |
| First-pass match rate (invoiced items cleared with no exception) | 78.3% | [rules.md](eval/results/rules.md) |
| Touchless rate (no manual touch by a person) | 69.1% | dashboard / `mart_items` |
| Median days from invoice to clearing | 42.1 | dashboard / `mart_items` |
| Items blocked for payment and released (MRBR) | 39,741 | [rules.md](eval/results/rules.md) |
| Segregation-of-duties conflicts (creator also received goods) | 5,149 | [rules.md](eval/results/rules.md) |
| After-the-fact POs | 3,693 (1.5%) | [rules.md](eval/results/rules.md) |
| Vendors sharing a name with another vendor number | 126 | [migration.md](eval/results/migration.md) |
| Vendor open items at cut-over 2019-01-01 | 36,176 | [migration.md](eval/results/migration.md) |
| Stale POs to close before migration (5.1% see any later activity) | 3,013 | [migration.md](eval/results/migration.md) |
| Spend area with most blocked item-days (Packaging, invoice before GR) | 240,652 | `mart_config_advice` |

**Not yet measured:** agreement of the rules with a 200-item hand-labelled sample. The blind sample is drawn ([`eval/labelling_sheet.md`](eval/labelling_sheet.md)); the agreement script reports once the labels are in.

**What did not work** is logged in [FAILURES.md](docs/FAILURES.md). The main one: the log's values cannot support an invoice-above-PO-value check, so that rule was removed rather than reported with false hits.

## Run it

Needs Python 3.12 with [uv](https://docs.astral.sh/uv/). The dashboard is built in the Power BI service in a browser, so it works on Linux too.

```bash
make setup      # install Python dependencies
make data       # download BPI 2019 (about 700 MB) and check the publisher's MD5
make load       # stream the XES log into DuckDB (about 20 s)
make build      # dbt: staging, S/4HANA-shaped tables, rules, marts and 72 checks
make migration  # readiness report as of 2019-01-01 (CUTOVER=YYYY-MM-DD to change)
make powerbi    # powerbi/DocFlow.xlsx for the Power BI dashboard (guide: powerbi/README.md)
make serve      # read-only API and OData endpoints on http://localhost:8000 (docs at /docs)
```

No time for the full download? `make sample` loads the committed 5,000-item sample instead; then run `make build SAMPLE=1`.

DuckDB allows one process to write at a time, so stop `make serve` before `make build` or `make migration`.

## Dashboard

Four Power BI pages: match and control KPIs with click-to-filter bars, a drill-through to one item's document flow with the rule evidence marked, migration readiness at cut-over, and configuration advice. Build them from [`powerbi/README.md`](powerbi/README.md), which gives the expected value of every visual.

Other entry points:

```bash
uv run python -m docflow.trace 4507015073 00001   # one PO item from creation to clearing
uv run python eval/rules_report.py                # regenerate eval/results/rules.md
make test lint                                    # pytest, ruff, mypy
```

## How it is built

```
data/raw (XES) ─► ingest ─► raw tables ─► dbt: staging ─► S/4HANA-shaped tables ─► rules (Python model) ─► marts
                                                                                        │
                                          migration checks (cut-over parameter) ◄───────┤
                                                                                        ▼
                                     Excel export ─► Power BI   ·   FastAPI (read-only, OData-style)
```

| Path | What |
|---|---|
| [`dbt/models/sap/`](dbt/models/sap) | EKKO, EKPO, EKBE, MATDOC, RBKP, RSEG, ACDOCA, BUT000, LFA1, CVI_VEND_LINK, document flow |
| [`src/docflow/rules/`](src/docflow/rules) | Match rules and controls as pure functions, one unit test per reason code |
| [`src/docflow/migration/`](src/docflow/migration) | Readiness checks as of a cut-over date |
| [`src/docflow/api/`](src/docflow/api) | Read-only API: KPIs, exceptions, item drill-down, migration findings, `/odata/PurchaseOrder` and `/odata/PurchaseOrderItem` |
| [`powerbi/`](powerbi) | Excel export for Power BI, page-by-page build guide, measures, theme |
| [`docs/MAPPING.md`](docs/MAPPING.md) | Each BPI field mapped to its SAP field, with the reason |

## Documents

- [Product requirements](docs/PRD.md) · [Technical requirements](docs/TRD.md) · [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Decisions](docs/DECISIONS.md) · [Failure log](docs/FAILURES.md) · [Data profile](docs/DATA_PROFILE.md) · [Mapping](docs/MAPPING.md)

## Data and credits

- BPI Challenge 2019, B.F. van Dongen, 4TU.ResearchData, DOI [10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0. Amounts are anonymised by the publisher, so DocFlow reports shares, ratios and days, never euro savings. A 5,000-item derived sample is committed for CI.
- Order Management Object-centric Event Log in OCEL 2.0, RWTH Aachen, [Zenodo 8428112](https://zenodo.org/records/8428112), CC BY 4.0. Simulated; downloaded for an optional order-to-cash extension, not used yet.

Not affiliated with SAP SE. SAP and S/4HANA are trademarks of SAP SE. Table names are used to describe the data model only.
