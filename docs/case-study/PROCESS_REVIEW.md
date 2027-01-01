# P2P process review: findings and configuration recommendations

**Client:** a multinational coatings and paints manufacturer (BPI Challenge 2019 log, anonymised by the publisher)
**Scope:** procure-to-pay for 251,734 purchase-order items created January 2018 to January 2019, with events to December 2019
**Prepared as:** the review an SAP MM consultant hands the procurement and AP leads before a configuration workshop

Every number below comes from a script in [`eval/`](../../eval) or a model in [`dbt/models/marts/`](../../dbt/models/marts). Every finding can be traced to its events with `python -m docflow.trace <PO> <item>`.

## 1. Summary

| | Result | What it means |
|---|---|---|
| First-pass match rate | **78.3%** of invoiced items cleared with no exception | About 1 in 5 invoiced items needs someone to step in |
| Touchless rate | **69.1%** of items had no manual touch | Close to the 60% industry average reported by the Hackett Group (PRD section 1) |
| Payment blocks released (MRBR) | **39,741** items (15.8%) | The largest exception by far: 98% of all exceptions |
| Days to pay | Median **50.8 days** from invoice to clearing when blocked, against **38.8** when matched | Blocked invoices are paid about **12 days** later (an association; the log cannot separate the block from other causes) |
| Invoice paid before goods arrived | **654** items | Money left before the goods were received |
| Segregation of duties | **5,149** items where the PO creator also posted the goods receipt, by 47 users | An audit finding |
| After-the-fact POs | **3,693** items (1.5%) with the invoice dated before the PO | A purchasing-policy finding |

The company effectively runs on one company code: `companyID_0000` holds 250,686 of the 251,734 items.

## 2. How the process runs today

| Match flow (item setup) | Items | Share | Median days invoice → clearing |
|---|---|---|---|
| 3-way match, invoice before GR (no GR-based IV) | 221,010 | 87.8% | 42.9 |
| 3-way match, invoice after GR (GR-based IV, WEBRE = X) | 15,182 | 6.0% | 26.3 |
| Consignment | 14,498 | 5.8% | — (no invoice per item) |
| 2-way match (limit items, no GR) | 1,044 | 0.4% | 5.2 |

The standard path is ME21N (PO) → MIGO 101 (goods receipt) → MIRO (invoice) → F110 (payment run, clearing). In this company **88% of items do not use GR-based invoice verification**, so an invoice can be posted before the goods arrive. When the invoice quantity is ahead of the received quantity, invoice verification blocks it for payment and someone releases it later in MRBR. That one setup choice drives most of the exceptions below.

## 3. Findings

### F1. Payment blocks are mostly released by hand

- 39,741 items were blocked for payment and released. Block reasons are not in the log, so the release is the evidence: "Set Payment Block" is logged 124 times against 57,136 releases, because invoice verification sets the block automatically when the invoice posts.
- **73% of releases (41,694 of 57,136) were done by people**, by just 10 users. The other 15,442 came from a batch job.
- Blocked items take a median 50.8 days to clear, against 38.8 for matched items.
- Concentration by spend area (invoice-before-GR flow): Packaging 21,637 blocked items (22.5% block rate, 240,652 blocked item-days), Sales 8,498 (13.5%), Trading & End Products 2,528 (11.8%).
- Concentration by vendor: `vendor_0508` has 61.1% of its 1,910 items blocked, `vendor_0393` 42.7% of 2,550, `vendor_0104` 39.0% of 9,822.

**Recommendation**
1. **Schedule automatic release.** Run MRBR's "release automatically" option (report RM08RELEASE) as a background job several times a day. It releases invoices whose blocking reason no longer applies, for example when the goods receipt has since been posted. In an invoice-before-GR process that is the common case, and today 10 people do it by hand.
2. **Review the tolerance keys** in *Logistics Invoice Verification → Invoice Block → Set Tolerance Limits* (OMR6) for the company code: DQ (quantity variance), PP (price variance) and BD (small differences). Bring the actual block reasons from RBKP/RSEG to the workshop; this log does not carry them.
3. **Fix the cause at the top vendors.** A block rate of 40–60% at one vendor usually means the PO price or unit is wrong, not the invoice. Check the purchasing info records or contracts (ME12 / ME32K) for `vendor_0508`, `vendor_0393` and `vendor_0104`. Consider vendor-specific tolerances only after the master data is right.

**Do not** expect GR-based invoice verification alone to remove the blocks: Packaging items that already use it are blocked at 23.4%, the same rate as those that do not.

### F2. Invoices paid before the goods arrived

- 654 items in the invoice-before-GR flow were **cleared (paid) before any goods receipt**. Trading & End Products has 278 of them, Sales 151, Packaging 115.

**Recommendation:** set the GR-based IV indicator (WEBRE) as the default in the vendor's purchasing data (LFM1) or in the info record for those spend areas' vendors, so new POs carry it. Then MIRO cannot invoice more than has been received, and nothing is paid before the goods arrive.

### F3. Segregation of duties: PO creator also receives the goods

- 5,149 items (2.0%) where the same person created the PO item and posted its goods receipt; 47 users are involved. Batch and vendor users are excluded.
- Most are in CAPEX & SOCS (1,332), Trading & End Products (1,239) and Logistics (866).

**Recommendation:** separate PO creation (authorization object M_BEST_BSA, ME21N) from goods receipt (M_MSEG_BWA for movement type 101, MIGO) in the role design. For capital and service purchases, where the requester often confirms receipt, a compensating control is acceptable: a monthly review of these items by someone outside purchasing.

### F4. After-the-fact POs

- 3,693 items (1.5%) have a vendor invoice dated before the PO item was created: the order was raised to cover an invoice that already existed.
- Trading & End Products has 1,472 of them.
- **Caveat:** 605 are 2-way limit items, 58% of all limit items. Limit (blanket) orders are often created after the fact by design, so this part may be expected behaviour. Confirm with the business before calling it a breach.

**Recommendation:** a "no PO, no pay" rule for Trading & End Products, with a monthly exception report of invoices received without a PO. Exclude limit items from the KPI once the business confirms the practice.

### F5. Price and quantity changes after receipt or invoice

- 5,771 items had their price or quantity changed after the goods receipt, and 3,450 after the invoice. Packaging leads both (2,116 and 1,239).

**Recommendation:** changes after receipt usually mean the PO price was not known when the order was placed. Maintain prices in contracts or info records for the main Packaging vendors, so the PO is right from the start and fewer invoices are blocked (link to F1).

## 4. Data limits

- The log is an event log, rebuilt into S/4HANA-shaped tables ([MAPPING.md](../MAPPING.md)); it is not an extract of the SAP tables.
- Per-document amounts exist for only 4,632 items (1.8%), so value checks cover only those. There is no PO quantity, unit price, delivery date or plant.
- Block reasons are not logged; recommendation F1 asks for them from the client system.
- Amounts are anonymised by the publisher, so this review gives shares, counts and days, never money.

## 5. Next steps

1. Workshop with AP and purchasing: confirm the block reasons and the limit-PO practice (F1, F4).
2. Configure and test the automatic release and the WEBRE default in the quality system. Test cases: [TEST_SCRIPTS.md](TEST_SCRIPTS.md).
3. Role redesign proposal to the authorisation team (F3).
4. Migration readiness for the S/4HANA conversion: [MIGRATION_PACKAGE.md](MIGRATION_PACKAGE.md).
