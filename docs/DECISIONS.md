# Decisions

## D-001: Product scope
**Date:** 2026-12-03 · **Status:** Superseded by D-008

**Context:** The first draft (MatchPoint) covered P2P exceptions only. Earlier projects already cover P2P exception triage on simulated data. This one needs to add real process data, process mining, order-to-cash, audit controls and S/4HANA data-model depth.

| Option | Good | Bad | Effort |
|---|---|---|---|
| P2P exceptions only (MatchPoint) | Real data, fully specified, small | Repeats earlier work; one process only | ~4–6 wk (estimate) |
| End-to-end document flow: P2P (real) + O2C (simulated) on one model | Two processes, one engine; adds process mining, controls, O2C | Larger; O2C data is simulated | ~11 wk (estimate), two ship points |
| ECC → S/4HANA migration toolkit | Close to paid project work | All data synthetic; hard to demo visually | ~6 wk (estimate) |

**Decision:** End-to-end document flow, with migration readiness as a P2 module.
**Why:** It keeps the strongest part of the first draft (a real SAP P2P log) and adds what is missing elsewhere, with clear ship points so it can stop early.
**Why not the others:** P2P only repeats existing work. A migration toolkit alone has no real data to stand on.
**Consequences:** O2C findings must be labelled as simulated. The data model must be generic enough for both processes (shared `docflow` table).
**Revisit if:** Phase 3 slips past twice its estimate: then O2C is cut.

## D-002: Storage and transformation
**Date:** 2026-12-03 · **Status:** Accepted

**Context:** About 1.6M events, single user, local-first, must run in CI and on a free demo host. The data model is the part reviewers read most, so it should be visible SQL with tests and lineage.

| Option | Good | Bad | Effort |
|---|---|---|---|
| DuckDB + dbt-core | One file, no server, fast columnar queries; dbt gives tests, docs and lineage | No concurrent writers; dbt is new to learn | Low–medium |
| PostgreSQL + SQLAlchemy | Familiar, server-grade | Needs a running server in CI and demo; transforms hidden in Python | Medium |
| pandas only | Simplest start | No SQL model to show; tests ad hoc; slow joins at this size | Low at first, high later |

**Decision:** DuckDB + dbt-core (dbt-duckdb).
**Why:** The SAP-shaped model becomes readable SQL with built-in tests and a lineage graph, at zero hosting cost.
**Why not the others:** Postgres adds a server for no gain at this size. pandas hides the model.
**Consequences:** One writer at a time; the API opens the file read-only.
**Revisit if:** The demo needs concurrent writes (e.g. saved user annotations): move marts to Postgres.

## D-003: Dashboard
**Date:** 2026-12-03 · **Status:** Superseded by D-010

**Context:** The dashboard is the first thing a reviewer clicks. It needs filters, a drill-down timeline and an assistant panel.

| Option | Good | Bad | Effort |
|---|---|---|---|
| React + Vite + TypeScript | Full control; static build; matches earlier React work | More code | Medium |
| Streamlit | Fastest to build | Looks generic; rerun model makes drill-down and chat clumsy; needs a Python host | Low |

**Decision:** React + Vite + TypeScript, reading only from the API.
**Why:** The drill-down and assistant panel are the demo; they need real UI control.
**Why not Streamlit:** Faster at first, but the result looks like every other notebook demo.
**Consequences:** API contracts must be stable; typed client generated from the OpenAPI schema.
**Revisit if:** Phase 3 runs more than a week over: ship a Streamlit view first and port later.

## D-004: Process mining library
**Date:** 2026-12-03 · **Status:** Deferred by D-008 (process mining is P2; ingestion uses an own XES parser)

**Context:** Needs XES and OCEL 2.0 parsing, variants, token-based replay and object-centric views.

| Option | Good | Bad | Effort |
|---|---|---|---|
| pm4py | Standard library; XES, OCEL 2.0, conformance built in | AGPL-3.0 | Low |
| Own SQL for everything | No licence question | Rebuilding conformance checking is a project of its own | High |

**Decision:** pm4py for parsing, conformance and OCEL; plain SQL in dbt for variants and wait times.
**Why:** Conformance checking is not worth rebuilding; variants are simple and clearer in SQL.
**Why not own SQL only:** Too much effort for no visible gain.
**Consequences:** Repo source stays public, which meets AGPL for the demo; the README notes the licence.
**Revisit if:** The code is ever reused in a closed-source setting.

## D-005: Assistant design
**Date:** 2026-12-03 · **Status:** Deferred by D-008 (no assistant in scope); provider choice superseded by D-007

**Context:** The assistant explains statuses; it must never decide them or invent evidence. Must run at zero cost.

| Option | Good | Bad | Effort |
|---|---|---|---|
| Plain tool-calling loop, OpenAI-compatible client, Ollama default | Few moving parts; any provider; free locally | Write own loop and checks | Low |
| LangGraph agent | Graph state, retries built in | Extra framework for four tools | Medium |
| RAG over item text | Simple | Model reads raw data and can contradict the rules | Low |

**Decision:** Plain tool-calling loop with an answer checker that rejects any citation not in the tool results.
**Why:** Four tools and one step of reasoning do not need a graph framework; the checker is what makes it trustworthy.
**Why not the others:** LangGraph adds weight without a need here. RAG over raw data breaks "rules decide".
**Consequences:** Notes search uses BM25; no vector store.
**Revisit if:** The assistant needs multi-step plans (e.g. compare two vendors over several queries).

## D-006: Raw data handling
**Date:** 2026-12-03 · **Status:** Accepted

**Context:** Datasets are hundreds of MB; one licence is still unconfirmed.

| Option | Good | Bad | Effort |
|---|---|---|---|
| Download script with checksums; commit only a small derived sample | Small repo; licence-safe; reproducible | Needs a download step | Low |
| Commit raw files (Git LFS) | One clone has everything | Large repo; licence risk | Low |

**Decision:** Download script with SHA-256 checks; commit only a 5,000-item derived sample for CI, after the licence is confirmed.
**Why:** Reproducible and safe.
**Why not LFS:** Size and licence risk for no real benefit.
**Consequences:** CI runs on the sample; full-data results come from local runs.
**Revisit if:** The licence turns out to forbid derived samples: generate the CI fixture synthetically.

## D-007: LLM provider for the assistant
**Date:** 2026-12-03 · **Status:** Deferred by D-008 (no assistant in scope); supersedes the Ollama default in D-005

**Context:** The assistant only needs to work for development, evaluation and a recorded demo; nothing is hosted. A local model on a 6 GB GPU limits model size and tool-calling quality.

| Option | Good | Bad | Effort |
|---|---|---|---|
| Groq API, free tier, OpenAI-compatible endpoint | Larger models with tool calling; fast; no local GPU load; same client code | Rate limits; needs a key and network; model list changes | Low |
| Local model through Ollama | Offline, no key, no limits | Small models on 6 GB; weaker tool calling | Low |

**Decision:** Groq through the OpenAI client at Groq's OpenAI-compatible base URL. Key in `GROQ_API_KEY` (`.env`, gitignored); model name in config.
**Why:** Better tool calling for the same zero cost, and the plain loop from D-005 does not change.
**Why not Ollama:** Model quality on 6 GB would weaken the grounding results the evaluation reports.
**Consequences:** Evaluation runs are throttled and cached to stay within free-tier limits. Only questions and tool results from public, anonymised or simulated data leave the machine.
**Revisit if:** Free-tier limits block the 50-question evaluation, or the chosen model is withdrawn.

## D-008: Narrow scope to SAP process and migration work
**Date:** 2026-12-04 · **Status:** Accepted (supersedes D-001); the limits on an assistant and a web app were lifted by D-011

**Context:** The first scope covered prediction, process mining, an assistant and two processes. The SAP work (process knowledge, S/4HANA migration, OData) is what makes the analysis useful to a client, and Phase 1 is done.

| Option | Good | Bad | Effort |
|---|---|---|---|
| Keep D-001 scope (P2P + O2C, mining, prediction, assistant) | Broad | ~11 wk; most of it is not SAP process work | ~11 wk (estimate) |
| P2P rules + controls + migration readiness + one-screen dashboard; OData P1 | Every feature maps to functional or migration work; uses the finished data model | One process only; less visual | ~4–5 wk (estimate) |
| Stop after Phase 1 | No more time spent | No rules and no migration checks | 0 |

**Decision:** The second option. Migration readiness moves from P2 to P0. Prediction and the assistant are dropped; process mining and O2C become P2.
**Why:** It is the shortest path to something an SAP consultant recognises and can use.
**Why not the others:** The original scope spends most of its time outside the process. Stopping now leaves only a data model.
**Consequences:** pm4py, scikit-survival and Groq are no longer dependencies; D-004, D-005 and D-007 are deferred. The plan is re-cut into fewer phases.
**Revisit if:** The project needs a work tool or larger data.

## D-009: Migration cut-over date and inactivity window
**Date:** 2026-12-04 · **Status:** Accepted

**Context:** The readiness report needs a default cut-over date and a window for "inactive" vendors and "stale" POs. PO items are created from January 2018 to January 2019; later events run to December 2019.

| Option | Good | Bad |
|---|---|---|
| Cut-over 2019-01-01, 6-month window | Start of a fiscal year, the usual go-live; nearly every item exists; the log continues after it, so findings can be followed up | A 12-month window would cover the whole log and find nothing |
| Cut-over 2018-10-01 | Quarter start; more items in flight | Two fifths of the items do not exist yet |
| 12-month window | Common in real archiving rules | Only about 13 months of history before the cut-over |

**Decision:** 2019-01-01 with a 6-month window; both are command-line options.
**Why:** It matches how conversions are usually scheduled, and the data after the cut-over shows the window works: 5.1% of stale POs see any later activity, against 42–46% of other open items.
**Consequences:** Results are labelled with the cut-over date; the README quotes this one.
**Revisit if:** A longer log is used: move to 12 months.

## D-010: Power BI replaces the React dashboard
**Date:** 2026-12-04 · **Status:** Accepted · **Supersedes:** D-003

**Context:** The React dashboard was built and merged (PR #7). The author wants the dashboard in Power BI instead: SAP functional and analyst teams report in Power BI. The author works on Linux, where Power BI Desktop does not run.

| Option | Good | Bad |
|---|---|---|
| Power BI service in the browser, fed by an Excel export | Runs on Linux; the tool those teams already use | Needs a work or school Microsoft account; the report is built by hand, so it is not in CI; screenshots stand in for a live demo |
| Power BI Desktop with a .pbip project in the repo | Report as code, reviewable | Needs Windows, which the author does not have |
| Keep React | Already done and tested | Not what those teams use; two dashboards to keep in step if both stay |

**Decision:** Remove the React app. `python -m docflow.powerbi` writes `powerbi/DocFlow.xlsx` (one named Excel table per sheet); `powerbi/README.md` is the build guide with the expected value of every visual. The FastAPI and OData endpoints stay.
**Why:** A report belongs in the tool its readers already use.
**Consequences:** KPI logic now lives in the export's 0/1 columns as well as in `/kpis`; a test checks that the first-pass column reproduces the KPI. The guide lists expected numbers so a hand-built report can be checked.
**Revisit if:** The author gets Windows: move the report into a .pbip project in the repo.

## D-011: Add a PySpark pipeline and a web app with an assistant
**Date:** 2027-01-01 · **Status:** Accepted (lifts the assistant and web app limits of D-008; the Power BI decision D-010 stays)

**Context:** The review shows what went wrong over a year. Two things were missing: a tool for the person who handles one blocked invoice today, and a way to run the same rules when the history does not fit on one machine.

| Option | Good | Bad |
|---|---|---|
| Keep the reports only | Nothing to maintain | No way to act on a finding; DuckDB is the only engine |
| Web app and PySpark pipeline next to the DuckDB build | A work tool with approvals; the rules run on Spark and are checked against DuckDB | A second copy of the rules, kept equal by a parity check in CI |
| Replace DuckDB with Spark | One engine | Slower and heavier for data that fits on a laptop |

**Decision:** The second option. The web app (Next.js, TypeScript, PostgreSQL) reads the same item statuses. Its assistant calls typed tools and can only propose; a person approves, and every action is simulated.
**Why the model does not write the answer:** In the first version the model wrote sentences and cited events, and code checked that the events existed. In a live test it cited real events for two false claims: that an invoice came before the goods, and that the price differed. Now code writes every fact from the data and the model only chooses which facts answer the question.
**Consequences:** Two engines must agree: `make spark-parity` compares every column and fails on any difference. The assistant cannot say anything that is not already a fact in the code.
**Revisit if:** A question needs a fact the tools do not offer: add the fact, do not loosen the rule.

## D-012: A read-only tool server inside the web app, and a check on the web seed
**Date:** 2027-01-02 · **Status:** Accepted

**Context:** A supplier who asks "why have I not been paid?" writes to a support inbox, not to accounts payable. The facts that answer it are already in the web app.

| Option | Good | Bad |
|---|---|---|
| A route in the web app | Same data, services and counter; one deployment | Adds the MCP SDK to the app |
| A separate Python server on DuckDB | Reads the full log | Writes the fact sentences a second time; needs its own hosting |

**Decision:** The first option: `/api/mcp`, off unless a token is set, with two look-ups and no action.
**Why no action:** A proposal belongs to one browser visitor, so a proposal from the inbox would reach nobody. A shared list on a public demo would let anyone approve it. NEXUS has its own approval step.
**Seed check:** The app answers from the committed `web/seed/seed.json.gz`, which CI rewrote and never compared. `docflow.webexport --check` now fails when it differs from the build.
**Consequences:** The token identifies the inbox, not the supplier. A change to rules or models needs a new export in the same commit.
**Revisit if:** There is a verified sender to take the supplier number from.
