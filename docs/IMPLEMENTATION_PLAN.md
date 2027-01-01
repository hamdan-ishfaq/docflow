# DocFlow: Implementation Plan

Re-cut on 2026-12-04 after the scope change in D-008. Each phase ends with something you can show and a test that proves it works. Effort figures are part-time estimates, not measurements. Work happens on `feature/<name>` branches from `develop`.

| Phase | Name | Estimate | Ships |
|---|---|---|---|
| 0 | Setup | done | Repo, docs, CI |
| 1 | P2P data foundation | done | S/4HANA-shaped P2P tables passing the quality gate |
| 2 | Match and control rules | 1.5 wk | Every item has a status; 200-item agreement reported |
| 3 | Migration readiness | 1 wk | Readiness report for a cut-over date |
| 4 | API and dashboard | 1 wk | **Ship point A** |
| 5 | OData API and configuration advice | 1 wk | **Ship point B** (optional) |
| 6 | Release | 0.5 wk | README with results, demo video, public repo |

Remaining: about 4–5 weeks part-time to ship point A (estimate). Certification study (C_TS452) runs alongside and takes priority over phase 5.

---

## Phase 0: Setup

- [x] PRD, TRD, plan and decisions in `docs/`
- [x] GitHub repo with `main` and `develop`
- [x] `pyproject.toml` with uv, ruff, pytest
- [x] GitHub Actions: lint, format, tests on every push
- [x] Add mypy to the project and CI
- [ ] Branching and commit notes in the README

## Phase 1: P2P data foundation

- [x] Confirm the BPI 2019 licence (CC BY 4.0)
- [x] Download with the publisher's MD5 check into `data/raw/`
- [x] Stream the XES into `raw_p2p_cases` and `raw_p2p_events`
- [x] Profile the log in `docs/DATA_PROFILE.md`
- [x] Answer the value question: per-document values exist for only 4,632 items (1.8%); see `docs/MAPPING.md`
- [x] dbt `staging/` and `sap/` models: `ekko`, `ekpo`, `ekbe`, `matdoc`, `rbkp`, `rseg`, `acdoca`, `but000`, `lfa1`, `cvi_vend_link`, `docflow`
- [x] dbt tests: keys, parents, ordering, published totals
- [x] `docs/MAPPING.md`
- [x] Trace one PO item from creation to clearing (`python -m docflow.trace`)
- [x] 5,000-item sample fixture and `dbt build` on it in CI
- [x] Trace output: break timestamp ties by document order (PO create before GR)

**Done when:** `dbt build` passes on full data and counts match 251,734 items and 1,595,923 events. **Met on 2026-12-04** (55 pass, 1 expected warning).

## Phase 2: Match and control rules

**Goal:** the source of truth for every item's status.

- [x] `config/tolerances.yaml` with the DQ tolerance key (PP dropped: FAILURES.md F-002)
- [x] One pure function per rule, returning status, reason code and evidence event IDs; value rules only on `value_basis = 'document'`
- [x] Control checks: `RETRO_PO`, `SOD_CREATE_RECEIVE`, `SOD_CREATE_INVOICE`, `CHANGE_AFTER_GR`, `CHANGE_AFTER_IR`
- [x] Unit test per reason code with hand-built histories; property test "exactly one status"
- [x] Run over all items; write `item_status` and `item_flags` marts (inside `dbt build`)
- [x] Draw the stratified 200-item sample (`eval/labelling_sheet.md`, blind)
- [ ] **Label by hand** from raw events in `eval/labels.csv` (author's task; guide in `eval/LABELLING.md`)
- [x] `eval/rules_agreement.py`: agreement per flow and disagreements (runs once labels exist)
- [ ] Publish agreement results and any rule fixes
- [x] Sensitivity run at DQ 0%, 5%, 10% (`eval/results/rules.md`)

**Done when:** coverage is 100%, agreement is reported per flow, and all rule tests pass.

**You learn:** invoice verification logic, GR-based IV, tolerance keys, MRBR reasons, audit controls.

## Phase 3: Migration readiness

**Goal:** the report a conversion team runs before cut-over.

- [x] Pick the default cut-over date from the data; record it in DECISIONS.md (D-009: 2019-01-01, 6-month window)
- [x] Business Partner checks: `BP_DUPLICATE_NAME`, `BP_MISSING_NAME`, `BP_INACTIVE`; data-gap section for mandatory BP/CVI fields absent from the log
- [x] Open items: `OPEN_PO`, `GR_NOT_INVOICED`, `INVOICED_NOT_RECEIVED`, `OPEN_AP_ITEM`, `STALE_PO`
- [x] Orphans: `ORPHAN_GR_CANCEL`, `ORPHAN_CLEARING`, `ACTIVITY_AFTER_DELETE`
- [x] `mig_findings` mart and `python -m docflow.migration --cutover YYYY-MM-DD` writing Markdown and CSV to `reports/`
- [x] Unit test per finding type
- [x] Results with follow-up after cut-over (`eval/results/migration.md`)
- [ ] **Hand-check** 20 findings per type in `eval/migration_check_sheet.md` (author's task)

**Done when:** one command produces the report on full data and every finding links to its events.

**You learn:** BP/CVI conversion, cut-over planning, GR/IR and open-item handling.

## Phase 4: API and dashboard (ship point A)

- [x] FastAPI: `/kpis`, `/exceptions` (filters: company, vendor, spend area, month, flow, reason), `/items/{id}`, `/migration`
- [x] KPIs: first-pass match rate, touchless rate, invoice-to-clear days, retro-PO share, SoD conflicts
- [x] ~~React, one screen~~ replaced by Power BI (D-010): `make powerbi` writes the workbook; `powerbi/README.md` is the page-by-page guide
- [ ] **Build the Power BI report** in the browser from the guide and save the four screenshots to `docs/img/` (author's task)
- [x] API tests; record load times (`eval/results/speed.md`)
- [ ] ~~Docker Compose~~ dropped: `make` covers the same steps
- [x] README v1: what it is, a screenshot, how to run, first results

**Done when:** a stranger can clone, run one command, and click from "top vendors by exceptions" to one item's evidence.

## Phase 5: OData API and configuration advice (ship point B, optional)

- [x] `/odata/PurchaseOrder`, `/odata/PurchaseOrderItem` with `$filter`, `$top`, `$skip`, `$select`, `$orderby`, `$inlinecount` and S/4HANA API field names (rule results as `YY1_` fields)
- [x] Configuration advice: `mart_config_advice` ranks spend area and flow by blocked item-days, with tolerance and GR-based IV advice (Power BI page 4)

**Done when:** OData endpoints have tests against the sample, and the advice table is reproducible from a script.

## Phase 5c: Case study (2026-12-21)

Reframes the repo around the documents a consultant hands a client.

- [x] README leads with deliverables and findings
- [x] `docs/case-study/PROCESS_REVIEW.md`: five findings with configuration recommendations
- [x] `docs/case-study/MIGRATION_PACKAGE.md` and `python -m docflow.migration.cockpit` (Migration Cockpit-shaped staging files)
- [x] `docs/case-study/TEST_SCRIPTS.md`: UAT scripts tied to real items (not yet executed)
- [x] Trace shows every event, its SAP transaction and the rule evidence
- [x] DuckDB memory and temp-spill caps on every connection (a runaway join filled ~350 GiB of temp)
- [ ] Run the test scripts in an S/4HANA training system and add screenshots (needs system access)

## Phase 6: Release

- [ ] README opens with results: rule agreement, coverage, KPIs, migration findings
- [ ] Architecture diagram and dbt lineage screenshot
- [ ] `docs/FAILURES.md` complete
- [ ] 3-minute demo video: one exception from KPI to evidence, then the migration report
- [ ] Dataset credits and licences; "not affiliated with SAP SE"
- [ ] Tag `v1.0.0`, make the repo public

## Deferred (P2, see D-008)

SAP sandbox adapter, process-mining variants, order-to-cash model. Prediction is dropped. The assistant was dropped here and added later in D-011.

---

## Working rules

- Branch per task from `develop`; small commits that each leave the code working.
- No number goes in the README unless a script in `eval/` produces it.
- Update `docs/DECISIONS.md` whenever a choice in it changes.
