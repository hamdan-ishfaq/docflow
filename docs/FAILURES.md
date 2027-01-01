# Failure log

What did not work, what it taught, and what changed. Kept as the project goes.

## F-001: per-document values are rarer than `value_basis` suggests
**Date:** 2026-12-04 · **Phase:** 2

`value_basis = 'document'` marks items whose events carry more than one distinct value (4,632 items). Reading those values as document amounts and summing invoices flagged 1,891 items as invoiced above the PO value. Inspection showed two artifacts. In service items the creation value is only the planned value: unplanned services are invoiced against a limit, so invoices of about 11 times that value are normal. In many standard items every event repeats the item value and one event shows a multiple of it, so summing invoices counted the same value twice.

**Changed:** value comparisons use received against invoiced value under GR-based IV only (`VALUE_EXCEEDS_GR`, 27 items at 5% DQ), and each hit was checked by hand on a sample of three.

## F-002: no invoice-above-PO-value rule
**Date:** 2026-12-04 · **Phase:** 2

After F-001, the rule compared each single invoice with the PO item value: 102 hits. In the ones inspected, the invoice equalled the number of goods receipts times the logged item value (2 × 3,968; 4 × 1,826): the logged value behaves as a per-delivery value, not the order total. The PO value an invoice must stay under cannot be recovered from the log.

**Changed:** `VALUE_EXCEEDS_PO` and the PP tolerance key were removed. An SAP system holds the PO quantity and price separately, so this check belongs on real EKPO data (for example the sandbox adapter), not on this log.

## F-003: some rules never fire on this log
**Date:** 2026-12-04 · **Phase:** 2

`INVOICE_BEFORE_GR` (GR-based IV flow), `UNEXPECTED_INVOICE` (consignment) and `SOD_CREATE_INVOICE` find no items. The first two match how the publisher describes the flows; the third means no PO creator also posted the invoice. The rules stay: they are tested on hand-built histories, and a rule that finds nothing is a result the README reports.

## F-004: `VALUE_EXCEEDS_GR` may fire on price changes, not over-invoicing
**Date:** 2026-12-21 · **Phase:** 2

Tracing the demo item 2000000030/00001 showed a service item whose price was changed in ME22N after the goods receipt; the later invoices carry the new price while the GR value keeps the old one. Of the 27 `VALUE_EXCEEDS_GR` items, 11 also have `CHANGE_AFTER_GR` and 18 are service items, where F-001 found the logged values least reliable. Standard items with no price change, such as 4507009921/00380 (two GRs of 138, invoices of 138 and 276), look like genuine over-invoicing.

**Not changed yet:** the rule stays as it is until the blind 200-item labelling is done, so the labels are not shaped by this finding. If the labels agree, the rule will exclude items with a price change between GR and invoice, or compare against the value after the change. The demo and test scripts use 4507009921/00380.
