# BPI 2019 data profile

Measured on the loaded file (`BPI_Challenge_2019.xes`, MD5 `4eb909242351193a61e1c15b9c3cc814`, CC BY 4.0).

| Measure | Value | Published |
|---|---|---|
| PO items (traces) | 251,734 | 251,734 |
| Purchasing documents | 76,349 | 76,349 |
| Events | 1,595,923 | 1,595,923 |
| Activities | 42 | 42 |
| Users | 607 human, 20 batch, 1 vendor placeholder (`NONE`) | 627 |
| Companies / vendors / spend areas | 4 / 1,975 / 21 | |

## Match flows

| Item category | GR-based IV | GR expected | Items | Share |
|---|---|---|---|---|
| 3-way match, invoice before GR | no | yes | 221,010 | 87.8% |
| 3-way match, invoice after GR | yes | yes | 15,182 | 6.0% |
| Consignment | no | yes | 14,498 | 5.8% |
| 2-way match | no | no | 1,044 | 0.4% |

## Most frequent activities

| Activity | Events |
|---|---|
| Record Goods Receipt | 314,097 |
| Create Purchase Order Item | 251,734 |
| Record Invoice Receipt | 228,760 |
| Vendor creates invoice | 219,919 |
| Clear Invoice | 194,393 |
| Record Service Entry Sheet | 164,975 |
| Remove Payment Block | 57,136 |
| Set Payment Block | 124 |

Payment blocks are mostly set automatically when the invoice is posted, so "Set Payment Block" (124) is far rarer than "Remove Payment Block" (57,136). Block start is therefore not observable, so a release is treated as the evidence that an invoice was blocked.

## Quality findings

- Every item has exactly one "Create Purchase Order Item".
- Within every item, file order equals time order.
- Each purchasing document has one company, vendor and document type; each vendor has one name.
- 97 events fall outside 2017-01-01 … 2019-12-31 (earliest 1948, latest 2020). They are kept and flagged `is_suspect_ts`; the dbt build warns on them.
- Values: see [MAPPING.md](MAPPING.md#values).
