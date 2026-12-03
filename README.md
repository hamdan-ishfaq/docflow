# DocFlow

Supply chain process intelligence on SAP S/4HANA-shaped data. DocFlow follows purchase orders and sales orders through their document flow, finds where the process breaks (three-way-match exceptions, after-the-fact POs, segregation-of-duties conflicts, stalled orders), and explains each case with the events that prove it.

- **Source-to-pay:** real event log from the BPI Challenge 2019 (251,734 purchase-order items), rebuilt into EKKO, EKPO, EKBE, MATDOC, RBKP/RSEG, Business Partner and ACDOCA-style tables.
- **Order-to-cash:** simulated OCEL 2.0 Order Management log, rebuilt into VBAK/VBAP, LIKP/LIPS, VBRK/VBRP and VBFA-style tables.
- **Rules decide, the model explains.** A rules engine sets every status; an assistant explains it and cites the events.

**Status:** Phase 0 (setup). See the [implementation plan](docs/IMPLEMENTATION_PLAN.md).

## Documents

- [Product requirements](docs/PRD.md)
- [Technical requirements](docs/TRD.md)
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Decisions](docs/DECISIONS.md)

## Data and credits

- BPI Challenge 2019, B.F. van Dongen, 4TU.ResearchData, DOI [10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1). Amounts are anonymised by the publisher.
- Order Management Object-centric Event Log in OCEL 2.0, RWTH Aachen, [Zenodo 8428112](https://zenodo.org/records/8428112). Simulated.

Raw data is not stored in this repository; a download script fetches it.

Not affiliated with SAP SE. SAP and S/4HANA are trademarks of SAP SE. Table names are used to describe the data model only.
