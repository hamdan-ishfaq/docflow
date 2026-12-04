# DocFlow

Procure-to-pay process checks on SAP S/4HANA-shaped data. DocFlow follows purchase-order items through their document flow, decides whether each one matched cleanly, flags control breaches (after-the-fact POs, segregation-of-duties conflicts, rework), and reports what would block a move from ECC to S/4HANA. Every finding cites the events that prove it.

- **Data:** the real BPI Challenge 2019 event log (251,734 purchase-order items), rebuilt into EKKO, EKPO, EKBE, MATDOC, RBKP/RSEG, Business Partner/CVI and ACDOCA-style tables.
- **Rules decide.** Match status and reason codes come from tested rules with SAP-style tolerance keys.
- **Migration readiness:** Business Partner conversion checks, open items at cut-over and orphan documents.

**Status:** Phase 1 (data foundation) done; phase 2 (match and control rules) next. See the [implementation plan](docs/IMPLEMENTATION_PLAN.md).

## Documents

- [Product requirements](docs/PRD.md)
- [Technical requirements](docs/TRD.md)
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Decisions](docs/DECISIONS.md)

## Data and credits

- BPI Challenge 2019, B.F. van Dongen, 4TU.ResearchData, DOI [10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1). Amounts are anonymised by the publisher.
- Order Management Object-centric Event Log in OCEL 2.0, RWTH Aachen, [Zenodo 8428112](https://zenodo.org/records/8428112). Simulated; optional order-to-cash extension.

Raw data is not stored in this repository; a download script fetches it.

Not affiliated with SAP SE. SAP and S/4HANA are trademarks of SAP SE. Table names are used to describe the data model only.
