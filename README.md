# DocFlow: P2P process review and S/4HANA conversion readiness

A procure-to-pay review of a real company, done the way an SAP MM consultant would do it: trace every purchase-order item through its document flow, find where invoices get stuck and controls break, recommend the configuration to change, and prepare the migration package for an ECC to S/4HANA conversion.

The data is the **BPI Challenge 2019** event log from a multinational coatings and paints manufacturer: 251,734 PO items and 1,595,923 events, rebuilt into S/4HANA-shaped tables (EKKO, EKPO, EKBE, MATDOC, RBKP/RSEG, ACDOCA, Business Partner/CVI).

Around the analysis there are four pieces of engineering:

- **[Web app](web/README.md)** (Next.js, TypeScript, PostgreSQL): a work queue for the person who handles blocked invoices, with the events that prove each problem and an approval step.
- **AI assistant** in that app: it calls typed tools and can only propose an action. Code writes every fact it shows, and the model chooses which facts answer the question. In an earlier version the model wrote the sentences and cited real events for false claims ([D-011](docs/DECISIONS.md)).
- **Tool server** in that app (MCP, off by default): a support inbox can ask why a supplier's invoice is not paid ([below](#connect-to-nexus)).
- **[PySpark pipeline](docs/SPARK.md)** (Delta Lake, bronze, silver and gold): the same rules on Spark, compared with the DuckDB build column by column. Identical on all 251,734 items.

```bash
cd web && npm ci && npm run dev   # http://localhost:3000, no account, key or database needed
```

## Deliverables

| Document | What a client would get |
|---|---|
| [Process review](docs/case-study/PROCESS_REVIEW.md) | How the P2P process runs, five findings with evidence, and the configuration to review for each (tolerance keys, MRBR automatic release, GR-based IV, SoD roles) |
| [Migration package](docs/case-study/MIGRATION_PACKAGE.md) | Readiness findings at cut-over, staging files shaped after the Migration Cockpit objects (Supplier, open POs, supplier open items) and a P2P cut-over checklist |
| [Test scripts](docs/case-study/TEST_SCRIPTS.md) | UAT scripts for each recommended change, each tied to a real item from the log |
| [Power BI report](powerbi/README.md) | KPIs, exceptions, drill-through to an item's events, migration and configuration-advice pages (build guide with the expected value of every visual) |

## Main findings

- **78.3%** of invoiced items match first time; **69.1%** of items are touchless.
- **88%** of items do not use GR-based invoice verification, so invoices often arrive before the goods and are blocked. **39,741 items** were blocked and released in MRBR, **73% of releases by hand** by 10 people. Blocked invoices are paid a median **50.8 days** after posting, against 38.8 for matched ones. Recommendation: schedule MRBR automatic release, review OMR6 tolerances, fix prices at the vendors with 40–60% block rates.
- **654** items were paid before any goods receipt. Recommendation: GR-based IV as the default for those vendors.
- **5,149** items where the PO creator also posted the goods receipt (47 users), and **3,693** after-the-fact POs.
- At a 2019-01-01 cut-over: **1,708** suppliers to migrate (247 inactive left behind, 126 duplicate names to decide), **27,313** open PO items after closing **2,744** stale ones, **36,176** supplier open items.

## One item, end to end

```
$ python -m docflow.trace 4507009921 00380
PO 4507009921/00380  vendor_0257
Spend area: Packaging  Match flow: 3-way match, invoice after GR
Status: EXCEPTION  Reason: VALUE_EXCEEDS_GR

2018-02-14 17:00  ME21N  Create Purchase Order Item           user_147
2018-02-27 11:25  MIGO   Record Goods Receipt                 batch_06      <- VALUE_EXCEEDS_GR
2018-02-28 13:45  MIGO   Record Goods Receipt                 batch_06      <- VALUE_EXCEEDS_GR
2018-02-28 22:59         Vendor creates invoice               NONE
2018-03-14 14:53  MIRO   Record Invoice Receipt               user_013      <- VALUE_EXCEEDS_GR
2018-04-26 09:14  F110   Clear Invoice                        user_002
2018-06-12 03:52  MIRO   Record Invoice Receipt               user_001      <- VALUE_EXCEEDS_GR
2018-06-14 08:32  MRBR   Remove Payment Block                 user_023      <- BLOCKED_THEN_RELEASED
2018-06-14 13:01  F110   Clear Invoice                        user_002

Flags:
  BLOCKED_THEN_RELEASED (match)
  VALUE_EXCEEDS_GR (match)
```

Two goods receipts of 138 (276 received), then invoices of 138 and 276 (414 invoiced): the second invoice bills the full amount again, is blocked for payment (the log does not record why) and released two days later.

## Results and where they come from

Every number comes from a script in [`eval/`](eval) on the full log.

| Measure | Result | Source |
|---|---|---|
| Items with a status | 251,734 of 251,734 | [rules.md](eval/results/rules.md) |
| First-pass match rate | 78.3% | [rules.md](eval/results/rules.md) |
| Touchless rate | 69.1% | [rules.md](eval/results/rules.md) |
| Median days invoice → clearing | 42.1 (blocked 50.8, matched 38.8) | [rules.md](eval/results/rules.md) |
| Blocked and released (MRBR) | 39,741 | [rules.md](eval/results/rules.md) |
| PO creator also received goods | 5,149 | [rules.md](eval/results/rules.md) |
| After-the-fact POs | 3,693 (1.5%) | [rules.md](eval/results/rules.md) |
| Vendor open items at cut-over 2019-01-01 | 36,176 | [migration.md](eval/results/migration.md) |
| Stale POs to close before migration (5.1% see later activity) | 3,013 | [migration.md](eval/results/migration.md) |

**Not yet measured:** agreement of the rules with a 200-item blind, hand-labelled sample ([`eval/labelling_sheet.md`](eval/labelling_sheet.md)). **Known issue:** `VALUE_EXCEEDS_GR` (27 items) may partly fire on price changes rather than over-invoicing ([F-004](docs/FAILURES.md)).

## Data limits

The log is an event log, not SAP tables, and amounts are anonymised. Per-document values exist for only 1.8% of items, and there is no PO quantity, unit price, delivery date, plant or payment-block reason. The review reports shares, counts and days, never money, and says where a recommendation needs data from the client system. Details: [MAPPING.md](docs/MAPPING.md), [FAILURES.md](docs/FAILURES.md).

## How the analysis was built

```
BPI 2019 (XES) ─► ingest ─► dbt: staging ─► S/4HANA-shaped tables ─► rules ─► marts ─► Power BI (Excel export)
                                                                       │
                                     migration checks + Cockpit export ┘        FastAPI with OData-style endpoints
```

Python 3.12, DuckDB, dbt (19 models, 54 data-quality and rule tests), PySpark with Delta Lake, FastAPI, Next.js with TypeScript, PostgreSQL, Power BI. Rules are pure Python functions with a unit test per reason code; every finding keeps the IDs of the events that prove it.

```bash
make setup      # install dependencies (uv)
make data       # download BPI 2019 (~700 MB) and check the publisher's MD5
make load       # stream the log into DuckDB
make build      # dbt: tables, rules, marts and tests
make migration  # readiness findings at 2019-01-01 (CUTOVER=YYYY-MM-DD to change)
make cockpit    # Migration Cockpit-shaped staging files
make powerbi    # powerbi/DocFlow.xlsx for the Power BI report
make spark spark-parity   # the same rules on Spark, checked against DuckDB (docs/SPARK.md)
make test lint  # pytest, ruff, mypy
```

No time for the download? `make sample` loads a committed 5,000-item sample; then `make build SAMPLE=1`. DuckDB is capped at 4 GB of memory per process (`DOCFLOW_MEMORY_LIMIT`), and allows one writer at a time.

## Connect to NEXUS

[NEXUS](https://github.com/hamdan-ishfaq/NEXUS) is a support inbox whose agents read a business's own systems over MCP. DocFlow can be one of those systems: a supplier writes "why have I not been paid for order 4508076346?", and the agents look the order up. The facts come from the 5,000-item sample, which is a 2018-2019 log, and no SAP system is connected.

Start the web app with a token (16 characters or more; without one `/api/mcp` answers 404):

```bash
cd web
DOCFLOW_MCP_TOKEN=<random token> npm run dev
```

Then give NEXUS (API and worker) in `backend/.env`:

```bash
MCP_SERVERS='[{"business_id": "<your business id>", "name": "DocFlow", "url": "http://127.0.0.1:3000/api/mcp", "token": "<the same token>", "read": ["lookup_purchase_order", "explain_invoice_block"]}]'
```

NEXUS accepts a token over plain `http` only with `ENVIRONMENT=development` or `test`; otherwise use the `https` address of the deployed app. `MCP_SERVERS` replaces the NEXUS demo's sample shop for that business.

| Tool | Arguments | Answer |
|---|---|---|
| `lookup_purchase_order` | `supplier_number`, `purchase_order` | up to 10 items: paid or not, invoice and payment dates |
| `explain_invoice_block` | the same, and optionally `item` | facts about payment block, goods receipt, invoice and payment, with the event IDs that prove them |

Both only read, and answers stay under 2,000 characters, where NEXUS cuts them. There is no tool that acts: releasing a block stays in the web app, with a person.

**What is checked and what is not.** The token proves that the caller is your inbox. It does not prove which supplier wrote the message. The supplier number and the order must belong together, and an order of another supplier gets the same answer as one that does not exist, but anyone who knows both numbers gets the facts. A real system would take the supplier number from a verified sender (the e-mail address in the vendor master), which this data does not have, so keep a person approving every reply. Suppliers are not told user IDs, segregation-of-duties findings or anything about other suppliers. Requests are limited to 120 a minute per address; without `DATABASE_URL` that count is kept by each server instance on its own.

## Documents

[Handoff](docs/HANDOFF.md) · [Product requirements](docs/PRD.md) · [Technical requirements](docs/TRD.md) · [Decisions](docs/DECISIONS.md) · [Failure log](docs/FAILURES.md) · [Mapping](docs/MAPPING.md) · [Data profile](docs/DATA_PROFILE.md) · [Plan](docs/IMPLEMENTATION_PLAN.md)

## Data and credits

- BPI Challenge 2019, B.F. van Dongen, 4TU.ResearchData, DOI [10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0. Amounts are anonymised by the publisher. A 5,000-item derived sample is committed for CI.
- Order Management Object-centric Event Log in OCEL 2.0, RWTH Aachen, [Zenodo 8428112](https://zenodo.org/records/8428112), CC BY 4.0. Simulated; downloaded by `make data` for an optional order-to-cash extension, not used yet.

Not affiliated with SAP SE. SAP and S/4HANA are trademarks of SAP SE. Table and transaction names are used to describe the data model only.
