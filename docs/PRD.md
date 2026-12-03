# DocFlow: Product Requirements

DocFlow follows purchase orders and sales orders through their SAP document flow, finds where the process breaks, and explains each case with the events that prove it.

- **Source-to-pay (real data):** the BPI Challenge 2019 event log, 251,734 purchase-order items from a multinational coatings company, rebuilt into S/4HANA-shaped tables. It finds three-way-match exceptions, after-the-fact POs, rework and segregation-of-duties conflicts.
- **Order-to-cash (simulated data):** the OCEL 2.0 Order Management log, rebuilt into SD-shaped tables (order, delivery, billing, document flow). It measures order cycle time, on-time delivery and where orders stall.
- **One model, one engine:** both processes land in the same document-flow model, so one rules engine, one process-mining layer, one dashboard and one assistant cover both.

This is a learning and portfolio project, not a product. It is not affiliated with SAP SE. P2P amounts are anonymised by the dataset publisher; O2C data is simulated.

## 1. Why this problem

### Business demand

| Signal | Figure | Why it matters | Source |
|---|---|---|---|
| AP performance gap | Top performers process an invoice for $2.78 in 3.1 days; average is $10.89 and 10.9 days (Ardent Partners, 2025) | Match exceptions are the main driver of that gap | [Corpay](https://www.corpay.com/it/resources/blog/ap-team-productivity-benchmarks) |
| Automation ceiling | Average touchless invoice rate is 60% (Hackett Group, 2025) | About 4 in 10 invoices still need a person | [Corpay](https://www.corpay.com/sv/resources/blog/accounts-payable-kpis) |
| S/4HANA migration wave | ECC mainstream maintenance ends 31 Dec 2027; 39% of ECC customers had moved by end of 2024 (Gartner) | Migration projects need process analysis and clean data now | [BMC](https://www.bmc.com/blogs/sap-ecc-2027-job-scheduling-readiness/), [CIO](https://www.cio.com/article/4000543/) |
| Process mining growth | $1.4B in 2024, projected $21.9B by 2030; procurement the largest application at 22.3% (Grand View Research) | Procurement is where companies apply process analytics first. Forecasts vary widely between firms: read as direction | [Grand View Research](https://www.grandviewresearch.com/industry-analysis/process-mining-software-market-report) |

### Hiring demand

Checked against job postings in December 2026:

- **S/4HANA MM roles** ask for procurement and inventory, vendor master data, integration with FI, SD, PP and EWM, and S/4HANA data migration ([Fujitsu](https://www.jobs.global.fujitsu.com/job/SAP-S4HANA-MM-Senior-Functional-Consultant-6080/6080-en_US), [HCLTech](https://careers.hcltech.com/job/SAP-S4HANA-Materials-Management-Product-Specialist/1363961355/)).
- **Supply chain analyst roles** list ERP, SQL and BI tools as near-universal, with Python, forecasting and S&OP as common extras ([LHH](https://www.lhh.com/us/en/insights/job-descriptions/supply-chain-analyst/), [Insight Global](https://insightglobal.com/jobs/find_a_job/texas/irving/supply-chain-analyst-ai-data/job-530018/)).
- **Process mining** rarely appears as a requirement in analyst postings. DocFlow treats it as the differentiator. SQL, data modelling and SAP process knowledge are the baseline, so they get the most care.

### What SAP already does

S/4HANA blocks invoices for price, quantity, date and quality variances, and releases them through MRBR ([SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/releasing-blocked-invoices-1)). SD shows one order's document flow. Neither answers the questions DocFlow does: which exceptions keep recurring, for which vendors, spend areas and users, how far the real process strays from the designed one, and what it costs in days.

## 2. Users

| User | Their question | What DocFlow gives them |
|---|---|---|
| AP clerk | Why is this invoice stuck, and what do I do? | Item explanation: which check failed, the evidence, the usual fix |
| Buyer | Which of my POs cause invoice problems? | Exceptions by buyer, vendor and pattern (price change after PO, partial GR, retro PO) |
| Procurement / AP lead | Where is P2P leaking, and is it improving? | First-pass match rate, touchless rate, invoice-to-pay days, by company, spend area and month |
| Order management lead | Which orders ship late, and where do they wait? | Order cycle time, on-time rate, stall points by product and customer group |
| Internal auditor | Are controls followed? | After-the-fact POs, segregation-of-duties conflicts, each with evidence |
| SAP functional consultant / migration team | What should change in configuration or data before go-live? | Tolerance and GR-based IV evidence; migration readiness checks on vendor and open-item data |

## 3. Goals and non-goals

**Goals**

1. Give every P2P item exactly one match status and reason, under its own matching flow (3-way invoice after GR, 3-way invoice before GR, 2-way, consignment).
2. Flag control breaches: after-the-fact POs and segregation-of-duties conflicts.
3. Show how the real process differs from the designed one, per flow, for P2P and O2C.
4. Measure cycle times and on-time performance, and show where they concentrate.
5. Estimate how long an open invoice will take to clear, with a measured baseline.
6. Answer "why is this item stuck?" using the item's own events, never a guess.
7. Expose the data through APIs shaped like S/4HANA's, and show the same checks working on an SAP sandbox API response.

**Non-goals**

- No connection to a live SAP system and no writes back to SAP.
- No invoice OCR, no planning (demand forecasting, MRP, IBP): planning lives in a separate project.
- No hosted or always-on demo, and no user management or multi-tenancy. The finished deliverable is the repo running locally plus a recorded demo video.
- The language model never decides a status. Rules decide; the model explains.
- No absolute money savings. P2P amounts are anonymised, so DocFlow reports shares, ratios and days.

## 4. Features

P0 makes the project credible. P1 makes it stand out. P2 only if time allows.

| Pri | Module | Feature | Done when |
|---|---|---|---|
| P0 | Foundation | S/4HANA-shaped P2P model: EKKO, EKPO, EKBE, MATDOC, RBKP/RSEG, Business Partner, ACDOCA-lite | Any PO item traces PO → GR → invoice → clearing in one SQL query |
| P0 | Foundation | Data-quality gate on every load | Counts match the published totals; a failed check stops the load |
| P0 | Source-to-pay | Match rules engine with SAP-style reason codes | Every item has one status; agreement with a 200-item hand-labelled sample is reported |
| P0 | Source-to-pay | Control checks: after-the-fact PO, segregation of duties | Each flag lists the events behind it |
| P0 | Dashboard | KPIs, exceptions by reason, vendor, company, spend area, month | "Top 10 vendors by exception count" in one click |
| P0 | Dashboard | Item drill-down: document-flow timeline with the failed check highlighted | Any item ID opens its full history |
| P1 | Process mining | Variants, happy-path conformance, rework and bottleneck views | Top variants with their share; where items leave the happy path |
| P1 | Prediction | Invoice time-to-clear, survival model | Beats a median-by-segment baseline on a time-based test split |
| P1 | Order-to-cash | SD-shaped model (VBAK/VBAP, LIKP/LIPS, VBRK/VBRP, VBFA) from OCEL 2.0 | Any order traces order → delivery → billing |
| P1 | Order-to-cash | Cycle time, on-time rate, stall points, object-centric variants | Dashboard tab with the same filters as P2P |
| P1 | Assistant | "Why is this stuck?" with cited events and rule codes | Every claim cites an event or rule; declines when data is missing |
| P1 | Integration | OData-style read API shaped like S/4HANA purchase-order and sales-order APIs | Endpoints, field names and paging follow the S/4HANA API pattern |
| P2 | Integration | Adapter for the SAP Business Accelerator Hub sandbox | The match engine runs on a sandbox purchase-order response |
| P2 | Migration | Readiness report: BP conversion checks, open-item quality, orphan documents | Each finding links to the rows behind it |
| P2 | Source-to-pay | Configuration advice (tolerance keys, GR-based IV) | Each line links to the items behind it |
| P2 | Prediction | Exception risk at PO creation | Calibrated; beats the vendor's historical rate |

## 5. Success metrics

Targets are set once a baseline is measured. Every number comes from a script in the repo.

| Metric | How it is measured |
|---|---|
| Rule agreement | Agreement with a 200-item stratified, hand-labelled sample, per flow |
| Coverage | Share of the 251,734 items that get a status (target: all) |
| Prediction quality | MAE in days and concordance index on the last months, against the median baseline |
| Assistant grounding | Share of answers whose every claim cites a real event or rule, on a fixed 50-question set |
| Assistant refusals | Share of unanswerable questions correctly declined |
| Speed | Seconds to load the main view and one drill-down |

## 6. Skills this demonstrates

| Area | Where |
|---|---|
| SAP MM / invoice verification | Match engine, reason codes, tolerance settings |
| SAP SD / order-to-cash | O2C model and document flow |
| S/4HANA data model and migration | MATDOC, Business Partner, ACDOCA; readiness report |
| Internal control / audit | Retro POs, segregation of duties |
| Data engineering | Raw-to-model pipeline with tests and lineage |
| Process mining | Variants, conformance, object-centric views |
| Analytics | KPI dashboard by business unit and month |
| Applied ML | Survival model, time split, baseline |
| Grounded AI | Tool-calling assistant with citations and an evaluation set |
| Integration | S/4HANA-style OData API, SAP sandbox adapter |

## 7. Scope guard

- **Ship point A (end of phase 3):** P2P model, rules, controls, dashboard. Worth showing on its own.
- **Ship point B (end of phase 7):** process mining, prediction, O2C, assistant.
- If time runs short, cut in this order: P2 features, then O2C, then prediction. Never cut tests or the evaluation.
