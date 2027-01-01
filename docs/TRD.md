# DocFlow: Technical Requirements

Read with [PRD.md](PRD.md). Decisions behind the choices here are in [DECISIONS.md](DECISIONS.md). Scope was narrowed on 2026-12-04 to procure-to-pay rules, controls and migration readiness (D-008). D-011 added the PySpark pipeline ([SPARK.md](SPARK.md)) and the web app ([web/](../web/README.md)).

## 1. Data sources

| Dataset | Process | Real or simulated | Size | Licence | Use |
|---|---|---|---|---|---|
| [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) (4TU) | Procure-to-pay | Real, amounts anonymised by a linear transform | 1,595,923 events, 251,734 items, 76,349 purchasing documents, 42 activities, 627 users (607 human, 20 batch), 4 companies, 1,975 vendors, 21 spend areas | CC BY 4.0 | Main source (XES) |
| [Order Management, OCEL 2.0](https://zenodo.org/records/8428112) (RWTH Aachen) | Order-to-cash | Simulated (CPN Tools) | 11 event types, 6 object types | CC BY 4.0 | P2 only; downloaded but not loaded |
| [Procure-to-Pay, OCEL 2.0](https://zenodo.org/records/8412920) (RWTH Aachen) | Procure-to-pay | Simulated from SAP transactions | Small | Confirm on Zenodo | P2: second test set for the rules |

**Rules for data.** Raw files are never committed. `python -m docflow.ingest.download` fetches each file, checks it against the MD5 the publisher lists, and writes to `data/raw/` (gitignored). The README credits each dataset as its licence requires.

## 2. Target model: S/4HANA-shaped (built)

The log is not SAP tables, so DocFlow rebuilds them. Table names follow S/4HANA, not ECC. Every mapping choice is in [MAPPING.md](MAPPING.md); the measured profile is in [DATA_PROFILE.md](DATA_PROFILE.md).

| DocFlow table | S/4HANA object | Built from |
|---|---|---|
| `ekko` | PO header | Purchasing Document, Document Type, Company (→ BUKRS), Vendor (→ LIFNR) |
| `ekpo` | PO item | Item, Item Type (→ PSTYP), GR-Based Inv. Verif. (→ WEBRE), Goods Receipt (→ WEPOS), spend area (→ MATKL analogue), deletion flag (→ LOEKZ) |
| `ekbe` | PO history | One row per GR, invoice, subsequent debit or reversal (VGABE, BEWTP, SHKZG) |
| `matdoc` | Material document (replaces MKPF/MSEG) | Goods receipts (BWART 101) and reversals (102) |
| `rbkp`, `rseg` | Supplier invoice header and item | Invoice receipts, subsequent debits, cancellations |
| `acdoca` (lite) | Vendor clearing line | Clear Invoice events: AUGBL, AUGDT |
| `but000`, `lfa1`, `cvi_vend_link` | Business Partner, vendor, CVI link | Vendor ID and name; BP number = vendor number |
| `docflow` | Document flow (like SD's VBFA) | PO item → GR, invoice, clearing links |

**Phase 1 findings that shape the rules**

- **Values:** in 247,102 items (98.2%) every event carries the PO item's net value, so GR and invoice amounts cannot be recovered (`value_basis = 'item'`). Only 4,632 items carry per-document values (`value_basis = 'document'`). Value and tolerance rules apply only to those; all other items are checked on the order and count of documents. The README says so.
- **Flows:** 3-way invoice before GR 87.8%, 3-way invoice after GR 6.0%, consignment 5.8%, 2-way 0.4%.
- **Payment blocks:** "Set Payment Block" is almost never logged (124) while "Remove Payment Block" is common (57,136), so block start is not observable; a release is treated as evidence that the invoice was blocked.
- **Vendor master:** the log holds only a vendor number and name per vendor. Address, tax number, bank details, payment terms and reconciliation account are absent.
- **Timestamps:** 97 events fall outside 2017–2019; they are kept, flagged `is_suspect_ts`, and the build warns.

## 3. Architecture

```
 data/raw (XES)                                              Power BI report (browser)
      │                                                               │
      ▼                                                               ▼
 ingest (streaming XML → pyarrow)  ──►  raw_* tables  ──►  dbt models  ──►  FastAPI
                                                          │ staging         │ /kpis /exceptions /items/{id}
                                                          │ sap (EKKO…)     │ /migration
                                                          │ marts           │ /odata/... (P1)
                                                          ▼                 │
                                        rules engine (Python) ──────────────┤
                                        migration checks (SQL + Python) ────┘
                                        all reading/writing one DuckDB file
```

The rules engine is the only component that sets an item's status. Migration checks read the SAP-shaped tables and the rule results; they never change a status.

## 4. Stack

| Layer | Choice |
|---|---|
| Language, packaging | Python 3.12, uv, ruff, mypy (strict on `rules/`), pytest |
| Ingestion | Own streaming XES parser (ElementTree + pyarrow); no pm4py needed |
| Storage, transforms | DuckDB file; dbt-core with dbt-duckdb for staging → SAP-shaped → marts, with dbt tests as the data-quality gate |
| API | FastAPI, Pydantic v2 |
| Dashboard | Power BI service (browser), fed by `powerbi/DocFlow.xlsx` from `python -m docflow.powerbi`; build guide in `powerbi/README.md` (D-010) |
| Ops | Makefile; GitHub Actions (lint, format, type check, tests, dbt build on a sample). Every DuckDB connection and the dbt profile cap memory at 4 GB and temp spill at 20 GiB (`DOCFLOW_MEMORY_LIMIT`, `DOCFLOW_MAX_TEMP`). Docker Compose was planned and not built: `make` covers the same steps |

## 5. Components

### 5.1 Ingestion (built)

- Stream the XES trace by trace into `raw_p2p_cases` and `raw_p2p_events`, values unchanged and typed by XES tag. Memory stays flat.
- Ingestion does no cleaning. All shaping happens in dbt so it is versioned and tested.

### 5.2 dbt models and data-quality gate (built)

- `staging/`: typed, renamed raw columns. `sap/`: the tables in section 2. `marts/`: rule results, KPIs, exceptions and migration findings for the API.
- Tests that stop the build: unique and not-null keys; consistent document headers; every `ekbe` row has an `ekpo` parent; events in time order within an item; one PO-create per item; one name per vendor; row counts equal the published totals.
- dbt docs give a lineage graph from raw event to KPI; it is linked from the README.

### 5.3 Match and control rules

Pure functions: `check(item_history, tolerances) -> Result(status, reason_code, evidence_event_ids, flags)`. They run inside `dbt build` as the Python model `rule_results`, so rule output gets the same tests and lineage as the SQL models. The DQ tolerance (named after the SAP tolerance key) lives in `config/tolerances.yaml` and applies only to `value_basis = 'document'` items.

Statuses: `CLEAN` (completed, no exception), `EXCEPTION`, `OPEN` (not completed at log end), `CLOSED` (deleted before completion). Match exceptions, in precedence order:

| Flow (dataset label) | Rule | Basis | Reason code |
|---|---|---|---|
| 3-way, invoice after GR (WEBRE = X) | Invoiced value ≤ received value, within DQ | Value, document-basis items only | `VALUE_EXCEEDS_GR` |
| 3-way, invoice after GR | No invoice before the first GR | Sequence | `INVOICE_BEFORE_GR` |
| 3-way, invoice before GR | Invoice may come first but must not clear before a GR | Sequence | `CLEARED_BEFORE_GR` |
| Consignment | No invoice at PO-item level | Sequence | `UNEXPECTED_INVOICE` |
| Any (invoice-before-GR: only if the first invoice came after the first GR) | Payment block released (MRBR) | Sequence | `BLOCKED_THEN_RELEASED` |

There is no invoice-above-PO-value rule: the logged item value is a per-delivery value, not the order total (FAILURES.md, F-002). Without an exception the item is `CLEAN`/`MATCHED` once its last invoice is cleared (consignment: once goods are received), else `CLOSED`/`PO_DELETED` if deleted, else `OPEN`/`OPEN_AT_LOG_END`.

Control checks, on all flows:

| Check | Rule | Code |
|---|---|---|
| After-the-fact PO | Vendor invoice or invoice receipt dated before the PO item was created | `RETRO_PO` |
| Segregation of duties | Same human user created the PO item and recorded its GR or invoice (batch and vendor users excluded) | `SOD_CREATE_RECEIVE`, `SOD_CREATE_INVOICE` |
| Rework | Price or quantity changed after GR or invoice | `CHANGE_AFTER_GR`, `CHANGE_AFTER_IR` |

Every reason code has a unit test with a hand-built history. Hypothesis property tests check that each item gets exactly one status and that all evidence IDs belong to the item. Results land in `item_status` (one row per item) and `item_flags` (one row per item and code).

### 5.4 Migration readiness

Run: `python -m docflow.migration --cutover YYYY-MM-DD`. Only events on or before the cut-over date count. Output: the `mig_findings` mart (finding type, object key, evidence event IDs) and a Markdown and CSV report in `reports/`.

| Area | Check | Finding |
|---|---|---|
| Business Partner conversion | Same normalised name under more than one vendor number | `BP_DUPLICATE_NAME` (merge or keep decision) |
| | Blank or placeholder vendor name | `BP_MISSING_NAME` |
| | No PO activity in the inactivity window (default 6 months) before cut-over | `BP_INACTIVE` (do not migrate; archive) |
| | Mandatory BP/CVI fields absent from the source (address, tax number, bank, payment terms, reconciliation account) | Listed once as a data gap: cannot be checked from this log, and would block CVI in a real project |
| Open items at cut-over | GR expected, none posted | `OPEN_PO` |
| | GR posted, no invoice | `GR_NOT_INVOICED` (GR/IR balance) |
| | Invoice posted, no GR, in a 3-way flow | `INVOICED_NOT_RECEIVED` |
| | Invoice posted, not cleared | `OPEN_AP_ITEM` |
| | Not completed, not deleted, no event in the inactivity window | `STALE_PO` (close before migration) |
| Orphan / inconsistent documents | GR reversal with no earlier GR on the item | `ORPHAN_GR_CANCEL` |
| | Clearing with no invoice on the item | `ORPHAN_CLEARING` |
| | Any event after the item's final deletion | `ACTIVITY_AFTER_DELETE` |

Defaults: cut-over 2019-01-01, inactivity window 6 months (D-009). Checks are SQL run from Python with the cut-over as a parameter, unit tested on hand-built tables. Because the log continues after the cut-over, `eval/migration_report.py` also reports the share of each open-item finding resolved later in the log.

### 5.5 API

- Internal: `GET /kpis`, `/exceptions` (filters: company, vendor, spend area, month, flow, reason, flag code), `/items`, `/items/{id}`, `/migration`, `/filters`.
- P1, S/4HANA-style: `GET /odata/PurchaseOrder`, `/odata/PurchaseOrderItem` with `$filter`, `$top`, `$skip`, `$select` and S/4HANA API field names (`PurchaseOrder`, `PurchaseOrderItem`, `Supplier`, `CompanyCode`). A subset that follows the pattern, not a full OData implementation; the README says so.
- P2 sandbox adapter: maps a response from the SAP Business Accelerator Hub sandbox purchase-order API into `ekko`/`ekpo` and runs `check` on it. The key stays in `.env`.

### 5.6 Dashboard (Power BI, D-010)

- `python -m docflow.powerbi` writes `powerbi/DocFlow.xlsx`: one named Excel table per sheet (`Items`, `Flags`, `Events`, `Migration`, `ConfigAdvice`), with 0/1 KPI columns so every card is a plain Sum or Average. A test checks that the first-pass column reproduces the `/kpis` value.
- The report is built by hand in the Power BI service in a browser, following `powerbi/README.md`, which gives the expected value of every visual. Four pages: match and controls, document-flow drill-through with the rule evidence highlighted, migration readiness, configuration advice.
- It does not read from the API; the API stays for OData-style access.

### 5.7 Migration Cockpit export

- `python -m docflow.migration.cockpit [--cutover YYYY-MM-DD]` writes `reports/cockpit_<date>/`: `supplier.csv`, `open_purchase_order.csv`, `supplier_open_item.csv`, shaped after the Migration Cockpit objects *Supplier*, *Purchase order (only open PO)* and *Supplier open item*, plus `cockpit_summary.md`.
- Selection: suppliers with a PO before cut-over minus `BP_INACTIVE`; PO items with an open-balance finding minus `STALE_PO`; every `OPEN_AP_ITEM`. Columns the templates need but the log lacks are written empty and listed as gaps.

### 5.8 Trace

- `python -m docflow.trace <PO> <item>` prints the item's status and reason, every event with its SAP transaction and user, the events each rule cites as evidence (`<- CODE`), and the item's flags.

## 6. Repository layout

```
docflow/
  src/docflow/
    ingest/       download and XES loader
    rules/        match and control rules (pure functions)
    migration/    readiness checks and report
    api/          FastAPI app, internal and OData-style routes
  dbt/            dbt project: staging, sap, marts, tests
  config/         tolerances.yaml, settings
  eval/           labelled sample, evaluation scripts, results
  reports/        generated migration reports (gitignored)
  powerbi/        Excel export for Power BI, build guide, measures, theme
  tests/
  docs/           PRD, TRD, plan, decisions, mapping, data profile, failure log
  data/           raw/ and *.duckdb are gitignored
```

## 7. Testing and CI

- Unit tests for every rule, reason code and migration finding; property tests for "exactly one status".
- dbt tests on a 5,000-item sample committed as a fixture (derived data, allowed by CC BY 4.0 with credit).
- API tests with httpx against the sample database.
- CI on every push: ruff, mypy, pytest, `dbt build` on the sample. Full-data runs happen locally.

## 8. Evaluation

Every number in the README comes from a script in `eval/`.

1. **Rules:** 200 items, stratified 50 per flow, labelled by hand from raw events. Agreement per flow; disagreements published with what changed.
2. **Coverage and quality:** counts at each pipeline step against published totals; rows rejected by each test.
3. **Tolerance sensitivity:** first-pass match rate at DQ 0%, 5% and 10% (document-value items only).
4. **Migration findings:** counts per finding type at the cut-over date; 20 findings per type checked by hand against the raw events.
5. **Failure log:** `docs/FAILURES.md`, kept as you go.

## 9. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Log is not raw SAP tables | Mapping is approximate | Call tables "S/4HANA-shaped"; document each choice in MAPPING.md |
| GR and invoice values missing for 98.2% of items | Value and tolerance rules cover few items | Sequence rules for the rest; report both bases separately and say so |
| Vendor master has only number and name | BP conversion checks are thin | Run what the data supports; list the missing mandatory fields as a data gap, as a real readiness report would |
| Anonymised amounts | No real euro figures | Report shares, ratios and days only |
| Scope drifting back to AI features | Ship point A slips | Non-goals in the PRD; new features need a DECISIONS entry |
| Time taken from certification study | Weaker application overall | Ship point A is the stopping point. P1 (OData, configuration advice) was built anyway because it was quick; P2 waits until after C_TS452 |
