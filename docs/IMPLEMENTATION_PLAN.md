# DocFlow: Implementation Plan

Ten phases. Each ends with something you can show and a test that proves it works. Effort figures are part-time estimates, not measurements. Each phase is a GitHub milestone, and work happens on `feature/<name>` branches from `develop`.

| Phase | Name | Estimate | Ships |
|---|---|---|---|
| 0 | Setup | 0.5 wk | Repo, docs, CI skeleton |
| 1 | P2P data foundation | 1.5 wk | S/4HANA-shaped P2P tables passing the quality gate |
| 2 | Match and control rules | 1.5 wk | Every item has a status; 200-item agreement reported |
| 3 | Dashboard MVP | 1 wk | **Ship point A** |
| 4 | Process mining | 1 wk | Variants, conformance, bottlenecks |
| 5 | Prediction | 1 wk | Time-to-clear model vs. baseline |
| 6 | Order-to-cash | 1.5 wk | SD-shaped model and O2C tab |
| 7 | Grounded assistant | 1.5 wk | **Ship point B** |
| 8 | SAP integration and migration | 1 wk | OData-style API, sandbox adapter, readiness report |
| 9 | Release | 0.5 wk | README with results, recorded demo video, public repo (no hosted demo) |

Total: about 11 weeks part-time (estimate).

---

## Phase 0: Setup

**Goal:** a clean repo anyone can clone and run.

- [x] PRD, TRD, plan and decisions in `docs/`
- [x] GitHub repo with `main` and `develop`, milestones per phase
- [ ] `pyproject.toml` with uv, ruff, mypy, pytest; `make` targets (`setup`, `data`, `build`, `test`, `serve`)
- [ ] GitHub Actions: lint, type check, tests on every push
- [ ] `.env.example` with `GROQ_API_KEY`; branching and commit notes in the README

**Done when:** CI is green on an empty test suite plus one real test.

## Phase 1: P2P data foundation

**Goal:** the BPI 2019 log as S/4HANA-shaped tables you can trust.

- [ ] Confirm the BPI 2019 licence on the DOI record; pick the original or the CC BY 4.0 OCEL version (log as D-00x)
- [ ] `make data`: download, SHA-256 check, store in `data/raw/`
- [ ] Load XES with pm4py into `raw_p2p_events`
- [ ] Profile the log: list every activity with counts, every case and event attribute, the four item categories with counts. Write it to `docs/DATA_PROFILE.md`
- [ ] Answer the key question: can separate GR and invoice values be recovered from "Cumulative net worth"? Write the answer down
- [ ] dbt project: `staging/` then `sap/` models `ekko`, `ekpo`, `ekbe`, `matdoc`, `rbkp`, `rseg`, `acdoca`, `but000`, `lfa1`, `docflow`
- [ ] dbt tests: keys, parents, ordering, published totals
- [ ] `docs/MAPPING.md`: each BPI field → SAP field, with the reason
- [ ] 5,000-item sample fixture for CI
- [ ] Notebook or script: trace one PO from creation to clearing in a single SQL query

**Done when:** `dbt build` passes on full data, counts match 251,734 items and 1,595,923 events, and the trace query works.

**You learn:** EKKO/EKPO/EKBE, MATDOC vs MSEG, Business Partner vs LFA1, ACDOCA, dbt.

## Phase 2: Match and control rules

**Goal:** the source of truth for every item's status.

- [ ] `config/tolerances.yaml` with PP and DQ style keys and SAP-standard-style defaults
- [ ] One pure function per flow, returning status, reason code and evidence event IDs
- [ ] Control checks: `RETRO_PO`, `SOD_CREATE_RECEIVE`, `SOD_CREATE_INVOICE`, `CHANGE_AFTER_GR`, `CHANGE_AFTER_IR`
- [ ] Unit test per reason code with hand-built histories; property test "exactly one status"
- [ ] Run over all items; write `item_status` and `item_flags` marts
- [ ] Draw the stratified 200-item sample; label by hand from raw events in `eval/labels.csv`
- [ ] `eval/rules_agreement.py`: agreement per flow; publish disagreements and fixes
- [ ] Sensitivity run at two or three tolerance settings

**Done when:** coverage is 100%, agreement is reported per flow, and all rule tests pass.

**You learn:** invoice verification logic, GR-based IV, tolerance keys, MRBR reasons, audit controls.

## Phase 3: Dashboard MVP (ship point A)

**Goal:** a first version worth showing.

- [ ] FastAPI: `/kpis`, `/exceptions` (filters: company, vendor, spend area, month, flow, reason), `/items/{id}`
- [ ] KPIs: first-pass match rate, touchless rate (items with no manual user event), invoice-to-pay days, retro-PO share, SoD conflicts, rework rate
- [ ] React app: KPI row, exceptions by reason and vendor, filters, item drill-down timeline with the failed check highlighted
- [ ] API tests; record load times
- [ ] Docker Compose: `docker compose up` gives API and dashboard on the sample
- [ ] README v1: what it is, a screenshot, how to run, the first results

**Done when:** a stranger can clone, run one command, and click from "top vendors by exceptions" to one item's evidence.

## Phase 4: Process mining

**Goal:** show how the real process strays from the designed one.

- [ ] Variant table per flow: sequence, count, share, median throughput
- [ ] Hand-written happy-path model per flow, stored in `src/docflow/mining/models/`
- [ ] Token-based replay: fitness per item, first deviating step
- [ ] Bottleneck table: median wait between consecutive activities
- [ ] `/variants` endpoint and dashboard view (variant list, deviation points, wait times)

**Done when:** the dashboard answers "what share of 3-way items follow the happy path, and where do the rest leave it?"

**You learn:** process discovery, conformance checking, the core of Signavio/Celonis-style analysis.

## Phase 5: Prediction

**Goal:** a measured model, honest about censoring.

- [ ] Build the time-to-clear dataset with censoring flags; features known at invoice receipt only
- [ ] Time-based split: train earlier months, test the last months
- [ ] Baseline: median days by flow and spend area
- [ ] Cox model and gradient-boosted survival model
- [ ] `eval/prediction.py`: MAE and concordance index vs. baseline; results table in `eval/results/`
- [ ] `/predict/{id}` endpoint; show the estimate in the drill-down

**Done when:** the results table exists and is reproducible, whether or not the model beats the baseline (say so if it doesn't).

## Phase 6: Order-to-cash

**Goal:** the same engine on a second process.

- [ ] Download and profile the OCEL 2.0 Order Management log; write `docs/DATA_PROFILE_O2C.md`
- [ ] dbt models `vbak`, `vbap`, `likp`, `lips`, `vbrk`, `vbrp`, `but000` (customers), shared `docflow`
- [ ] Rules: late delivery against promised date (if present), order stalled at a step longer than a threshold, billing before delivery
- [ ] KPIs: order cycle time, on-time rate, stall points
- [ ] Object-centric variants (orders, items, packages)
- [ ] Dashboard O2C tab with the same filters

**Done when:** any sales order traces order → delivery → billing, and the O2C tab shows cycle time and on-time rate.

**You learn:** SD document flow (VBFA), object-centric process mining.

## Phase 7: Grounded assistant (ship point B)

**Goal:** a Joule-style assistant that cannot make things up.

- [ ] Write 10–15 short SAP MM/SD notes in `notes/` from public SAP Learning material
- [ ] Tools: `get_item_history`, `check_item`, `exception_stats`, `search_notes` (BM25)
- [ ] Tool-calling loop on the Groq API (OpenAI-compatible endpoint); key from `.env`; response cache for evaluation runs
- [ ] Answer checker: every cited ID must exist in tool results, else refuse
- [ ] `POST /ask` and the dashboard panel
- [ ] `eval/questions.jsonl`: 35 answerable, 15 unanswerable; `eval/assistant.py` scores grounding, correctness, refusals

**Done when:** evaluation results are in the README, including failures.

## Phase 8: SAP integration and migration readiness

**Goal:** show you think in S/4HANA APIs and migration projects.

- [ ] `/odata/PurchaseOrder`, `/odata/PurchaseOrderItem`, `/odata/SalesOrder` with `$filter`, `$top`, `$skip`, `$select` and S/4HANA API field names
- [ ] Sandbox adapter: fetch a purchase-order response from the SAP Business Accelerator Hub sandbox, map to `ekko`/`ekpo`, run `check`
- [ ] Migration readiness report: vendors that would fail BP conversion (missing mandatory fields, duplicates by name), open items at cut-over date, orphan documents
- [ ] (P2) Configuration advice: spend areas where tolerance changes would remove most blocks, each line linked to its items

**Done when:** the sandbox adapter has a recorded-response test, and the readiness report runs from one command.

## Phase 9: Release

- [ ] README opens with results: rule agreement, coverage, KPIs, prediction vs. baseline, assistant scores
- [ ] Architecture diagram and dbt lineage screenshot
- [ ] `docs/FAILURES.md` complete
- [ ] 3-minute demo video: one exception from KPI to evidence to assistant answer
- [ ] Dataset credits and licences; "not affiliated with SAP SE"; pm4py and scikit-survival licence notes
- [ ] Tag `v1.0.0`, make the repo public, pin it on your profile

**Done when:** the repo is public with results in the README and the demo video linked. Nothing is hosted; the project is finished at this point.

---

## Working rules

- Branch per task from `develop`; small commits that each leave the code working.
- No number goes in the README unless a script in `eval/` produces it.
- Update `docs/DECISIONS.md` whenever a choice in it changes.
