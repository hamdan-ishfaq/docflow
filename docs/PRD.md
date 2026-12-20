# DocFlow: Product Requirements

DocFlow follows purchase-order items through their S/4HANA document flow, decides whether each one matched cleanly, flags control breaches, and reports what would block a move from ECC to S/4HANA. Every finding links to the events that prove it.

- **Source-to-pay on real data:** the BPI Challenge 2019 event log, 251,734 purchase-order items from a multinational coatings company, rebuilt into S/4HANA-shaped tables (EKKO, EKPO, EKBE, MATDOC, RBKP/RSEG, Business Partner, ACDOCA-lite).
- **Match and control rules:** three-way-match status per item with SAP-style reason codes, after-the-fact POs, segregation-of-duties conflicts and rework.
- **Migration readiness:** the checks an S/4HANA conversion team runs before cut-over: vendor data that would fail Business Partner conversion, open items at the cut-over date, and orphan documents.

This is a learning and portfolio project, not a product. It is not affiliated with SAP SE. Amounts are anonymised by the dataset publisher.

## 1. Why this problem

### Who it is for

DocFlow is a portfolio project for an entry-level **SAP functional consultant role (MM first; SD and Ariba next)** at an SAP implementation partner. It is built to show, in an interview, functional understanding of procure-to-pay in S/4HANA, backed by the author's data background. It is not meant to show AI or ML skills; other projects already do that.

### Hiring evidence

Checked against job postings and company pages in December 2026, with Systems Limited (Pakistan, SAP Gold Partner) as the reference employer:

| Finding | Evidence | What it means for DocFlow |
|---|---|---|
| Fresh graduates enter through a general one-year Management Trainee programme open to IT, technology, business and management graduates; hiring is a test (aptitude, technical) plus interviews | [Systems Limited trainees](https://www.systemsltd.com/trainees), [Glassdoor interview reports](https://www.glassdoor.com/Interview/Systems-Limited-Interview-Questions-E134601.htm) | A project does not get a fresh graduate hired. It helps in interviews and in being placed in the SAP practice and the right module |
| SAP posts are for experienced hires: FICO (8–10 yrs, two full S/4HANA cycles), ABAP (5–6 yrs), BW, PS/PM; 60–70% onsite travel, Middle East experience preferred | [FICO](https://freehire.me/jobs/sap-fico-consultant-systems-limited-eb5lplwk), [ABAP](https://freehire.me/jobs/sap-abap-consultant-systems-limited-mtjziebo) | No public fresher SAP posting to copy, so the senior posts show what the practice values |
| Even the ABAP post asks for **understanding of FI, MM and SD processes**, S/4HANA **greenfield/brownfield** projects, and **OData** | [ABAP](https://freehire.me/jobs/sap-abap-consultant-systems-limited-mtjziebo) | Process knowledge comes first. Migration and OData are worth building; ML is not |
| The practice's work is S/4HANA implementation, ECC → S/4HANA conversion (e.g. Wafi Energy, RISE, five months) and managed services | [SAP alliance](https://www.systemsltd.com/sap-alliance), [Wafi Energy case study](https://www.systemsltd.com/case-studies/wafi-energy-sap-s4hana-conversion) | Junior functional staff typically start on data migration, testing and support, so migration readiness moves from "nice to have" to core |
| S/4HANA MM roles elsewhere ask for procurement and inventory, vendor master data, FI integration and S/4HANA data migration | [Fujitsu](https://www.jobs.global.fujitsu.com/job/SAP-S4HANA-MM-Senior-Functional-Consultant-6080/6080-en_US), [HCLTech](https://careers.hcltech.com/job/SAP-S4HANA-Materials-Management-Product-Specialist/1363961355/) | Same priorities outside Pakistan |
| Entry-level SAP programmes elsewhere require no prior SAP experience; certification is a plus | [SAP Young Professionals](https://www.sap.com/mena/training-certification/digital-skills-center.html) | The project complements a certification (C_TS452, S/4HANA Sourcing and Procurement); it does not replace one |

**Conclusion:** the features that matter for this audience are the ones a functional consultant would recognise: match logic, tolerance keys, GR-based invoice verification, controls, Business Partner conversion and cut-over data. Prediction, an LLM assistant and deep process mining do not appear in any of these postings, so they are out of scope (section 3).

### Business demand

| Signal | Figure | Why it matters | Source |
|---|---|---|---|
| S/4HANA migration wave | ECC mainstream maintenance ends 31 Dec 2027; 39% of ECC customers had moved by end of 2024 (Gartner) | Conversion projects need clean data and process analysis now | [BMC](https://www.bmc.com/blogs/sap-ecc-2027-job-scheduling-readiness/), [CIO](https://www.cio.com/article/4000543/) |
| AP performance gap | Top performers process an invoice for $2.78 in 3.1 days; average is $10.89 and 10.9 days (Ardent Partners, 2025) | Match exceptions are the main driver of that gap | [Corpay](https://www.corpay.com/it/resources/blog/ap-team-productivity-benchmarks) |
| Automation ceiling | Average touchless invoice rate is 60% (Hackett Group, 2025) | About 4 in 10 invoices still need a person | [Corpay](https://www.corpay.com/sv/resources/blog/accounts-payable-kpis) |

### What SAP already does

S/4HANA blocks invoices for price, quantity, date and quality variances, and releases them through MRBR ([SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/releasing-blocked-invoices-1)). It does not answer which exceptions keep recurring, for which vendors, spend areas and users, or which open items and vendor records will cause trouble at cut-over. DocFlow does, on a real log.

## 2. Users

The users below are the roles a functional consultant works with; the demo is told from their point of view.

| User | Their question | What DocFlow gives them |
|---|---|---|
| SAP functional consultant / migration team | What must be cleaned or closed before go-live, and which configuration causes the most blocks? | Migration readiness report; exceptions by reason code and tolerance setting |
| AP clerk | Why is this invoice stuck? | Item view: which check failed and the events behind it |
| Buyer | Which of my POs cause invoice problems? | Exceptions by buyer, vendor and pattern (price change after GR, retro PO) |
| Procurement / AP lead | Where is P2P leaking? | First-pass match rate, touchless rate, invoice-to-clear days by company, spend area and month |
| Internal auditor | Are controls followed? | After-the-fact POs and segregation-of-duties conflicts, each with evidence |

## 3. Goals and non-goals

**Goals**

1. Give every P2P item exactly one match status and reason, under its own matching flow (3-way invoice after GR, 3-way invoice before GR, 2-way, consignment).
2. Flag control breaches: after-the-fact POs, segregation-of-duties conflicts and rework.
3. Report migration readiness for a chosen cut-over date: vendor master issues, open items by type, orphan documents.
4. Show KPIs and exceptions in a Power BI report, with a drill-through to any item's document flow (D-010).
5. Expose purchase-order data through an API shaped like S/4HANA's OData purchase-order service.

**Non-goals**

- No connection to a live SAP system and no writes back to SAP.
- No ML prediction and no LLM assistant. They do not appear in the target postings, and the author's other projects already show AI work.
- No order-to-cash in the first release. The author's internship already covers SD; O2C is optional later work (P2).
- No invoice OCR and no planning (demand forecasting, MRP, IBP).
- No hosted demo and no user management. The deliverable is the repo running locally plus a recorded demo video.
- No absolute money savings. Amounts are anonymised, so DocFlow reports shares, ratios and days.

## 4. Features

P0 is the first release. P1 is worth adding once P0 is shown. P2 only if time allows.

| Pri | Module | Feature | Done when |
|---|---|---|---|
| P0 | Foundation | S/4HANA-shaped P2P model: EKKO, EKPO, EKBE, MATDOC, RBKP/RSEG, Business Partner/CVI, ACDOCA-lite, document flow | Any PO item traces PO → GR → invoice → clearing in one SQL query (**done**) |
| P0 | Foundation | Data-quality gate on every load | Counts match the published totals; a failed check stops the build (**done**) |
| P0 | Source-to-pay | Match rules with SAP-style reason codes and tolerance settings | Every item has one status; agreement with a 200-item hand-labelled sample is reported |
| P0 | Source-to-pay | Control checks: after-the-fact PO, segregation of duties, rework | Each flag lists the events behind it |
| P0 | Migration | Readiness report for a cut-over date: Business Partner conversion checks, open items by type, orphan documents | One command produces the report; each finding links to its rows |
| P0 | Dashboard | Power BI report: KPIs, exceptions by reason and vendor, slicers, drill-through to the item's events | "Top 10 vendors by exception count" and one item's evidence in two clicks |
| P1 | Integration | OData-style read API: `PurchaseOrder`, `PurchaseOrderItem` with S/4HANA API field names | `$filter`, `$top`, `$skip`, `$select` work and follow the S/4HANA API pattern |
| P1 | Source-to-pay | Configuration advice: spend areas where a tolerance or GR-based IV change would remove most blocks | Each line links to the items behind it |
| P2 | Integration | Adapter for the SAP Business Accelerator Hub sandbox purchase-order API | The match rules run on a sandbox response |
| P2 | Process mining | Variant table and happy-path share per flow, in SQL | Top variants with their share |
| P2 | Order-to-cash | SD-shaped model (VBAK/VBAP, LIKP/LIPS, VBRK/VBRP) from the OCEL 2.0 Order Management log | Any order traces order → delivery → billing |

## 5. Success metrics

Every number comes from a script in the repo.

| Metric | How it is measured |
|---|---|
| Rule agreement | Agreement with a 200-item stratified, hand-labelled sample, per flow |
| Coverage | Share of the 251,734 items that get a status (target: all) |
| Migration findings | Count of each finding type at the chosen cut-over date, with a hand check of 20 findings per type |
| Tolerance sensitivity | First-pass match rate at two or three tolerance settings |
| Speed | Seconds to load the main view and one drill-down |

## 6. Skills this demonstrates

Ordered by weight for an SAP functional role.

| Area | Where |
|---|---|
| SAP MM: procure-to-pay, invoice verification | Match rules, reason codes, tolerance keys, GR-based IV, MRBR-style blocks |
| S/4HANA data model | MATDOC vs MKPF/MSEG, Business Partner and CVI, ACDOCA, document flow; `MAPPING.md` |
| S/4HANA migration | Readiness report: BP conversion, open items at cut-over, orphan documents |
| Internal control / audit | Retro POs, segregation of duties, rework |
| Integration | S/4HANA-style OData API |
| SQL and data modelling | dbt staging → SAP-shaped tables with tests and lineage |
| Reporting | KPI and exception dashboard |

## 7. Scope guard

- **Ship point A (about 4–5 weeks part-time, estimate):** match and control rules, migration readiness, a Power BI report on top of the finished data model. This is the release to show in interviews.
- **Ship point B (optional):** OData API and configuration advice. Both were built before ship point A was finished; nothing more is added before C_TS452.
- If time runs short, cut in this order: P2, then configuration advice, then the OData API. Never cut tests, the hand-labelled evaluation or migration readiness.
- Time saved goes to the C_TS452 certification, not to new features.
