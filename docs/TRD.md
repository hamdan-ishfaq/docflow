# DocFlow: Technical Requirements

Read with [PRD.md](PRD.md). Decisions behind the choices here are in [DECISIONS.md](DECISIONS.md).

## 1. Data sources

| Dataset | Process | Real or simulated | Size | Licence | Use |
|---|---|---|---|---|---|
| [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) (4TU) | Purchase-to-pay | Real, amounts anonymised by a linear transform | 1,595,923 events, 251,734 items, 76,349 purchase documents, 42 activities, 627 users (607 human, 20 batch) | Confirm on the DOI record in phase 1 | Main P2P source (XES) |
| [BPI Challenge 2019 (OCEL)](https://data.4tu.nl/datasets/46a7e15b-10c7-4ab2-988d-ee67d8ea515a) (4TU) | Purchase-to-pay | Same data, object-centric | Same | CC BY 4.0 | Object-centric P2P views; fallback source if the original licence is restrictive |
| [Order Management, OCEL 2.0](https://zenodo.org/records/8428112) (RWTH Aachen) | Order-to-cash | Simulated (CPN Tools) | 11 event types, 6 object types | CC BY 4.0 (per MaRDI catalogue; confirm on Zenodo) | O2C module (SQLite) |
| [Procure-to-Pay, OCEL 2.0](https://zenodo.org/records/8412920) (RWTH Aachen) | Purchase-to-pay | Simulated from SAP transactions (ME21N, MIGO, invoice posting) | Small | Confirm on Zenodo | Second test set for the rules engine (P2) |

**Rules for data.** Raw files are never committed. `make data` downloads each file, checks its SHA-256 against `data/checksums.txt`, and writes to `data/raw/` (gitignored). The README credits each dataset as its licence requires.

## 2. Target model: S/4HANA-shaped

The logs are not SAP tables, so DocFlow rebuilds them. Table names follow S/4HANA, not ECC. Columns keep the SAP field name and a readable alias (`ebeln as po_number`). Each mapping choice is written down in `docs/MAPPING.md` in phase 1.

### Source-to-pay

| DocFlow table | S/4HANA object | Built from |
|---|---|---|
| `ekko` | PO header | Purchasing Document, Document Type, Doc. Category name, Company (→ BUKRS), Vendor |
| `ekpo` | PO item | Item, Item Type (→ PSTYP), GR-Based Inv. Verif. (→ WEBRE), Goods Receipt (→ WEPOS), Item Category, spend texts (→ material group analogue) |
| `ekbe` | PO history | One row per GR, invoice or reversal event: movement/posting type, date, user, cumulative net value |
| `matdoc` | Material document (replaces MKPF/MSEG in S/4HANA) | Goods-receipt events, movement type 101, reversal 102 |
| `rbkp`, `rseg` | Supplier invoice header and item | Invoice-receipt events, vendor-created invoices, cancellations, payment-block events |
| `acdoca` (lite) | Universal journal line, vendor open item | Clear Invoice events: clearing document and clearing date |
| `but000`, `lfa1` | Business Partner is the leading object in S/4HANA; LFA1 still exists and is kept in sync through Customer-Vendor Integration (CVI) | Vendor ID and name, BP role FLVN01, BP-to-vendor link |
| `docflow` | Generic document flow (like SD's VBFA, applied to P2P) | Predecessor → successor links between PO item, GR, invoice, clearing |

**Field facts to verify in phase 1, not assume.** The activity list (expected to include Create Purchase Order Item, Vendor creates invoice, Record Goods Receipt, Record Invoice Receipt, Remove Payment Block, Change Price, Change Quantity, Clear Invoice, Cancel Invoice Receipt, Delete Purchase Order Item) and the event attributes (timestamp, user, Cumulative net worth (EUR)). The key open question: **can separate GR and invoice values be recovered from the cumulative value?** If not, value rules fall back to sequence rules, and the README says so.

### Order-to-cash

| DocFlow table | S/4HANA object | Built from OCEL 2.0 objects |
|---|---|---|
| `vbak`, `vbap` | Sales order header and item | orders, items |
| `likp`, `lips` | Outbound delivery header and item | packages, shipments |
| `vbrk`, `vbrp` | Billing document | invoice / payment events (as available in the log) |
| `kna1` / `but000` | Customer as Business Partner | customers |
| `docflow` | Document flow (VBFA) | Same table as P2P, with a process column |

O2C objects and events are listed from the loaded file in phase 6 before the mapping is fixed.

## 3. Architecture

```
 data/raw (XES, OCEL)                                   React dashboard
        │                                                     │
        ▼                                                     ▼
 ingest (pm4py, sqlite)  ──►  raw_* tables  ──►  dbt models  ──►  FastAPI  ◄── assistant (tool calls only)
                                                  │  staging         │  /kpis /exceptions /items/{id}
                                                  │  sap (EKKO…)     │  /variants /predict/{id} /ask
                                                  │  marts           │  /odata/... (S/4HANA-style)
                                                  ▼                  │
                                      rules engine (Python) ─────────┤
                                      process mining (pm4py) ────────┤
                                      prediction (scikit-survival) ──┘
                                      all reading/writing one DuckDB file
```

The rules engine is the only component that sets an item's status. The prediction model trains on its output. The assistant reaches data only through API tools, so it cannot contradict the rules.

## 4. Stack

| Layer | Choice |
|---|---|
| Language, packaging | Python 3.12, uv, ruff, mypy (strict on `rules/`), pytest |
| Storage, transforms | DuckDB file; dbt-core with dbt-duckdb for staging → SAP-shaped → marts, with dbt tests as the data-quality gate |
| Event logs, process mining | pm4py (XES parsing, discovery, conformance) |
| Prediction | scikit-survival (survival models), scikit-learn |
| API | FastAPI, Pydantic v2 |
| Assistant | Groq API (free tier) through its OpenAI-compatible endpoint; model name set in config; plain tool-calling loop |
| Dashboard | React, Vite, TypeScript, TanStack Query, Recharts |
| Ops | Docker Compose, GitHub Actions (lint, type check, tests, dbt build on a sample) |

## 5. Components

### 5.1 Ingestion

- Parse XES with pm4py; load OCEL 2.0 from SQLite. Write events unchanged to `raw_p2p_events` and `raw_o2c_*`.
- Ingestion does no cleaning. All shaping happens in dbt so it is versioned and tested.

### 5.2 dbt models and data-quality gate

- `staging/`: typed, renamed raw columns. `sap/`: the tables in section 2. `marts/`: KPI and exception tables for the API.
- Tests that stop the build: unique and not-null keys; one `ekko` row per purchasing document; every `ekbe` row has an `ekpo` parent; event timestamps ordered within an item; row counts equal the published totals (251,734 items, 1,595,923 events).
- dbt docs give a lineage graph from raw event to KPI; it is linked from the README.

### 5.3 Match and control rules

Pure functions: `check(item_history, tolerances) -> Result(status, reason_code, evidence_event_ids)`. One function per flow. Tolerances are named after SAP tolerance keys (PP price variance, DQ quantity variance) and live in `config/tolerances.yaml`.

| Flow (dataset label) | Rule | Reason codes |
|---|---|---|
| 3-way match, invoice after GR (WEBRE = X) | Each invoice follows a GR; cumulative invoice ≤ cumulative GR ≤ PO value, within tolerance | `INVOICE_BEFORE_GR`, `VALUE_EXCEEDS_GR`, `VALUE_EXCEEDS_PO` |
| 3-way match, invoice before GR | Invoice may come first but must not clear before GR | `CLEARED_BEFORE_GR`, `VALUE_EXCEEDS_PO` |
| 2-way match (WEPOS = blank) | Cumulative invoice ≤ PO value | `VALUE_EXCEEDS_PO` |
| Consignment | No invoice at PO item level | `UNEXPECTED_INVOICE` |
| Any | Still open when the log ends | `OPEN_AT_LOG_END` |

Control checks, on all flows:

| Check | Rule | Code |
|---|---|---|
| After-the-fact PO | Vendor invoice or invoice receipt dated before the PO item was created | `RETRO_PO` |
| Segregation of duties | Same human user created the PO item and recorded its GR or invoice (batch users excluded) | `SOD_CREATE_RECEIVE`, `SOD_CREATE_INVOICE` |
| Rework | Price or quantity changed after GR or invoice | `CHANGE_AFTER_GR`, `CHANGE_AFTER_IR` |

Every reason code has a unit test with a hand-built history. Hypothesis property tests check that each item gets exactly one status.

### 5.4 Process mining

- Variants per flow and per O2C object type: sequence, item count, share, median throughput.
- Happy-path reference model per flow (written by hand from SAP's standard process, stored as BPMN or Petri net). Token-based replay gives fitness per item and the step where it deviates.
- Bottlenecks: median waiting time between consecutive activities.
- O2C: object-centric views (orders vs. items vs. packages) through pm4py's OCEL support.

### 5.5 Prediction: invoice time-to-clear

- Target: days from Record Invoice Receipt to Clear Invoice. Items not cleared by log end are censored, not dropped.
- Features, all known at invoice receipt: flow, company, spend area, vendor's past exception rate (from earlier data only), PO value band (relative), number of GRs so far, human vs. batch user, month, open reason codes.
- Models: median-by-segment baseline; Cox proportional hazards; gradient-boosted survival model.
- Split by time: train on earlier months, test on the last months. Report MAE (on uncensored test items) and concordance index.

### 5.6 Assistant

- Tools: `get_item_history(item_id)`, `check_item(item_id)`, `exception_stats(filters)` (fixed, parameterised SQL; the model never writes SQL), `search_notes(query)`.
- Notes: a short set of SAP MM/SD notes written for this repo from public SAP Learning material (MRBR, blocking reasons, GR-based IV, tolerance keys, document flow), searched with BM25. No vector database needed at this size.
- Every answer cites event IDs or rule codes. If tools return nothing, it says so.
- Output is checked after generation: every cited ID must exist in the tool results, or the answer is replaced with a refusal.
- Provider: Groq, called with the OpenAI client at Groq's OpenAI-compatible base URL. The key is read from `GROQ_API_KEY` in `.env` (gitignored). Only the question and tool results are sent, and those come from public, anonymised or simulated data.
- Free-tier rate limits: the evaluation script throttles requests and caches responses by prompt hash, so reruns don't spend quota.

### 5.7 API

- Internal: `GET /kpis`, `/exceptions`, `/items/{id}`, `/variants`, `/predict/{id}`, `POST /ask`.
- S/4HANA-style: `GET /odata/PurchaseOrder`, `/odata/PurchaseOrderItem`, `/odata/SalesOrder` with `$filter`, `$top`, `$skip`, `$select` and S/4HANA API field names (e.g. `PurchaseOrder`, `PurchaseOrderItem`, `Supplier`, `CompanyCode`). This is a subset that follows the pattern, not a full OData implementation, and the README says so.
- P2 sandbox adapter: maps a response from the SAP Business Accelerator Hub sandbox purchase-order API into `ekko`/`ekpo` and runs `check` on it. Needs a free api.sap.com account; the key stays in `.env`.

### 5.8 Dashboard

- Views: overview KPIs; exceptions (by reason, vendor, company, spend area, month); item drill-down timeline; variants; O2C tab; assistant panel.
- Reads only from the API. Built as a static bundle.

## 6. Repository layout

```
docflow/
  src/docflow/
    ingest/       XES and OCEL loaders
    rules/        match and control rules (pure functions)
    mining/       variants, conformance, bottlenecks
    predict/      survival models and baseline
    assistant/    tools, notes search, answer checker
    api/          FastAPI app, internal and OData-style routes
  dbt/            dbt project: staging, sap, marts, tests
  config/         tolerances.yaml, settings
  notes/          SAP MM/SD notes for the assistant
  eval/           labelled sample, question set, evaluation scripts, results
  web/            React dashboard
  tests/
  docs/           PRD, TRD, plan, decisions, mapping, failure log
  data/           checksums.txt only; raw/ and *.duckdb are gitignored
```

## 7. Testing and CI

- Unit tests for every rule and reason code; property tests for "exactly one status".
- dbt tests on a 5,000-item sample committed as a fixture (derived data, small, allowed by CC BY 4.0 with credit).
- API tests with httpx against the sample database.
- CI on every push: ruff, mypy, pytest, `dbt build` on the sample. Full-data runs happen locally.

## 8. Evaluation

Every number in the README comes from a script in `eval/`.

1. **Rules:** 200 items, stratified 50 per flow, labelled by hand from raw events. Agreement per flow; disagreements published with what changed.
2. **Coverage and quality:** counts at each pipeline step against published totals; rows rejected by each test.
3. **Tolerance sensitivity:** match rate at two or three tolerance settings.
4. **Prediction:** baseline vs. models on the time-based test months.
5. **Assistant:** 50 questions, 35 answerable and 15 not (unknown item, outside P2P/O2C). Score grounding, correctness against the rules engine, and refusals.
6. **Failure log:** `docs/FAILURES.md`, kept as you go.

## 9. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Logs are not raw SAP tables | Mapping is approximate | Call tables "S/4HANA-shaped"; document each choice in MAPPING.md |
| GR and invoice values not separable | Value rules weaker | Verify in phase 1; fall back to sequence rules and say so |
| Anonymised amounts | No real euro figures | Report shares, ratios and days only |
| O2C data is simulated | Findings are not real-world | Label it everywhere; use it to show the engine generalises |
| Original BPI 2019 licence restrictive | Cannot publish derived sample | Switch to the CC BY 4.0 OCEL derivative |
| pm4py (AGPL-3.0) and scikit-survival (GPL-3.0) are copyleft | Copyleft on the combined work | Repo source is public; note both in the README |
| Groq free-tier limits or model changes | Assistant evaluation stalls | Throttle and cache; model name in config, not code |
| Scope creep | Nothing finished | Ship points A and B; cut order in the PRD |
