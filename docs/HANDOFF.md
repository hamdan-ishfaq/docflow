# DocFlow: Handoff

State of the project on **2026-12-21**, for whoever picks it up next (including the author after a break). Read this first, then [README.md](../README.md).

## 1. What DocFlow is

A P2P process review and S/4HANA conversion-readiness case study, built as a portfolio project for an entry-level **SAP MM functional consultant** role. It rebuilds the real BPI Challenge 2019 purchasing log (251,734 PO items, 1,595,923 events) into S/4HANA-shaped tables, gives every PO item one match status with an SAP-style reason code, flags control breaches, and turns the results into the documents a consultant hands a client: a process review with configuration recommendations, a migration package and test scripts.

Out of scope (D-008): ML, LLM assistants, live SAP connection, hosted demo. Not affiliated with SAP SE.

## 2. Status

| Area | State |
|---|---|
| Data model, rules, controls, migration checks, API, OData | Done, tested |
| Case study documents (`docs/case-study/`) | Done: process review, migration package, test scripts |
| Migration Cockpit-shaped export | Done (`make cockpit`) |
| Trace with rule evidence | Done |
| Blind 200-item labelling | **Not started** (author's task) |
| Migration hand-check, 20 per type | **Not started** (author's task) |
| Power BI report and screenshots | **Not built** (needs a work or school Microsoft account) |
| Test scripts run in an SAP system | **Not run** (needs system access) |
| Release (merge to main, tag, public) | Not started |

Checks on 2026-12-21: ruff and mypy clean, **81 tests pass with no warnings**, dbt build on full data PASS=73 WARN=1 (the expected 97 suspect timestamps) out of 74 nodes (19 models, 1 seed, 54 tests).

## 3. Branches

- Work is on **`feature/case-study`** (from `develop`), committed locally, **not pushed**. Open a PR into `develop` when it has been reviewed.
- PRs #1–#9 are merged into `develop`. **`main` still points at the first commit**; merging `develop` → `main` is part of the release.
- GitHub repo `hamdan-ishfaq/docflow` is private. No tags.

## 4. Running it

uv lives in `~/envs/main/bin` on the dev machine (`export PATH="$HOME/envs/main/bin:$PATH"`).

```bash
make setup data load build migration cockpit powerbi   # or `make all`
make test lint
uv run python -m docflow.trace 4507009921 00380        # demo item
```

**Memory:** every DuckDB connection and the dbt profile are capped at 4 GB of memory (`DOCFLOW_MEMORY_LIMIT`) and 20 GiB of temp spill (`DOCFLOW_MAX_TEMP`). A full dbt build peaks at about 1.5 GB. Run heavy steps one at a time; DuckDB also allows only one writer. In SQL, never join tables with `= any(list)` or `list_contains(list, other.col)`: unnest the list and join on equality (see section 7).

## 5. Key results (full data)

| Measure | Result |
|---|---|
| First-pass match rate | 78.3% |
| Touchless rate | 69.1% |
| Median days invoice → clearing | 42.1 (blocked 50.8, matched 38.8) |
| Blocked then released (MRBR) | 39,741 items; 73% of releases by hand, by 10 users |
| Paid before goods receipt | 654 items |
| PO creator also received goods | 5,149 items, 47 users |
| After-the-fact POs | 3,693 (605 of them on limit items, possibly by design) |
| Cockpit export at 2019-01-01 | 1,708 suppliers, 27,313 open PO items, 36,176 supplier open items |

Sources: `eval/results/rules.md`, `eval/results/migration.md`, `reports/cockpit_2019-01-01/cockpit_summary.md`.

## 6. Demo items

| Item | Shows |
|---|---|
| 4507009921 / 00380 | `VALUE_EXCEEDS_GR`: 276 received, 414 invoiced, second invoice blocked and released |
| 4507000261 / 00010 | `BLOCKED_THEN_RELEASED`, invoice before GR, released by hand after 28 days |
| 4507001238 / 00140 | `CLEARED_BEFORE_GR`: paid before any goods receipt |
| 2000000000 / 00001 | `SOD_CREATE_RECEIVE`: same user created the PO and posted the GR |
| 2000000009 / 00001 | `RETRO_PO`: vendor invoice a week before the PO |

## 7. Fixed on 2026-12-21

- **Machine crash, root cause:** the cockpit export's open-item query matched evidence IDs with `e.event_id = any(f.evidence_event_ids)`. DuckDB cannot hash-join that, compared every finding with every event, and spilled about 349 GiB to temp before failing. With three agents running at once, each able to take 80% of RAM, the laptop went down. Fix: unnest and join on equality (0.5 s, 218 MB), plus the memory and temp caps above.
- **Test warning:** Starlette 1.10's TestClient prefers `httpx2`; the dev dependency moved from `httpx` to `httpx2`.
- **Trace:** it read only EKPO/EKBE/ACDOCA, so payment-block releases and PO changes never showed. It now lists every event with its transaction and marks the rule evidence.
- **Doc drift:** TRD dashboard and stack sections, PRD scope, DATA_PROFILE prediction line, README numbers (now all from `eval/`).
- **New known issue F-004:** `VALUE_EXCEEDS_GR` may partly fire on price changes after GR. Left unchanged until the blind labelling is done.

## 8. Next steps, in order

1. **Label the 200-item sample blind** (`eval/LABELLING.md`, `eval/labels.csv`; all rows empty). Then `uv run python eval/rules_agreement.py`, publish agreement per flow, and resolve F-004.
2. **Hand-check 20 findings per migration type** (`eval/migration_check_sheet.md`).
3. **Build the Power BI report** from `powerbi/README.md`; save four screenshots to `docs/img/` and link the overview in the README.
4. **Get SAP system access** (C_TS452 preparation) and run `docs/case-study/TEST_SCRIPTS.md`, with screenshots.
5. Review `feature/case-study`, push, PR into `develop`.
6. Release: demo video, merge to `main`, tag `v1.0.0`, make public.

C_TS452 study comes before any optional work. Career and LinkedIn material stays outside the repo.

## 9. Working rules

- Branch per task from `develop`; small commits; PRs into `develop`. No AI attribution anywhere.
- No number in the README unless a script in `eval/` produces it.
- Update `docs/DECISIONS.md` when a choice changes; log what did not work in `docs/FAILURES.md`.
- Raw data is never committed.
