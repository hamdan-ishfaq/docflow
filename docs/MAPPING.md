# BPI 2019 → S/4HANA-shaped model

The BPI Challenge 2019 log is an event log, not SAP tables. This page records how each table is rebuilt and why. The SQL lives in `dbt/models/sap/`; activity definitions live in `dbt/seeds/activity_map.csv`.

## Activities

Each of the 42 activities is mapped to an event class, the SAP transaction that would record it, and whether it is a manual touch. A manual touch is a person correcting or unblocking a document after the PO exists: PO changes, deletions, blocks, reversals and payment-block changes. Touch counts feed the touchless rate.

| Event class | Activities | Transaction |
|---|---|---|
| `po_create` | Create Purchase Order Item | ME21N |
| `po_change_price`, `po_change_qty`, `po_change_other` | Change Price, Change Quantity, other Change … | ME22N / ME29N |
| `po_delete`, `po_block`, `po_reactivate` | Delete / Block / Reactivate Purchase Order Item | ME22N |
| `gr`, `gr_cancel` | Record / Cancel Goods Receipt | MIGO (101 / 102) |
| `ses` | Record Service Entry Sheet | ML81N |
| `ir`, `ir_cancel` | Record / Cancel Invoice Receipt | MIRO / MR8M |
| `subsequent_ir`, `subsequent_ir_cancel` | Record / Cancel Subsequent Invoice | MIRO / MR8M |
| `block_set`, `block_release` | Set / Remove Payment Block | MRBR |
| `clear` | Clear Invoice | F110 |
| `vendor_invoice`, `vendor_debit_memo` | Vendor creates invoice / debit memo | (vendor side) |
| `srm` | SRM: … (shopping-cart events from SAP SRM) | SRM |

## Tables

| Table | Grain | Key fields and sources | Choice made |
|---|---|---|---|
| `ekko` | Purchasing document | EBELN = Purchasing Document; BUKRS = Company; BSART = Document Type; LIFNR = Vendor | Header values taken from items; a test fails if items of one document disagree |
| `ekpo` | PO item | EBELP = Item; PSTYP = Item Type; WEPOS = Goods Receipt; WEBRE = GR-Based Inv. Verif.; MATKL = Spend area (material group analogue); NETWR = value at creation | LOEKZ = L when the last deletion is not followed by a reactivation |
| `ekbe` | GR, invoice, subsequent debit or reversal event | VGABE 1/2/3, BEWTP E/Q/N, SHKZG S/H | WRBTR filled only for items with per-document values (see below) |
| `matdoc` | Goods movement | BWART 101 / 102 | S/4HANA stores goods movements in MATDOC; MKPF/MSEG are compatibility views |
| `rbkp`, `rseg` | Supplier invoice | BLART RE; TBTKZ X for subsequent debits | The log does not link a reversal to its invoice, so `is_reversal` replaces STBLG |
| `acdoca` | Vendor clearing line | AUGBL / AUGDT from Clear Invoice; KOART K | Reduced universal journal: clearing references the PO item, because the log does not say which invoice was cleared |
| `but000`, `lfa1`, `cvi_vend_link` | Vendor | PARTNER = LIFNR = Vendor | Business Partner is the leading object; LFA1 stays in sync through CVI. BP numbers equal vendor numbers (same number range), the simplest CVI setup |
| `docflow` | Document link | VBELV (PO item) → VBELN (GR, invoice or clearing) | Modelled on SD's VBFA so P2P and O2C share one flow table |

## Values

Events carry "Cumulative net worth (EUR)". In 247,102 of 251,734 items (98.2%) every event carries the same number: the PO item's net value. For those items GR and invoice amounts cannot be recovered, so `value_basis = 'item'` and `ekbe.wrbtr` is null. In the other 4,632 items the value changes between events and is read as the document amount (`value_basis = 'document'`). Match rules use values only where `value_basis = 'document'`; everywhere else they use the order and count of documents.

Amounts are anonymised by the publisher with a linear transform, so ratios hold but absolute euro figures are not real.

## Users

`user_kind` is `human` (607 users), `batch` (20 users named `batch_*`) or `vendor` (user `NONE`, used for vendor-side events). Segregation-of-duties checks and touch metrics count people only.
