# How to label the 200-item sample

Work from `labelling_sheet.md` only. For each item, write one `label_status` and one
`label_reason` in `labels.csv`, as an AP or MM consultant would judge it from the
events. Use `notes` for anything unclear. Then run `uv run python eval/rules_agreement.py`.

## Statuses and reasons

| Status | Reason | When |
|---|---|---|
| EXCEPTION | VALUE_EXCEEDS_GR | Invoice after GR flow, value basis `document`: invoiced value (invoices minus reversals) is more than 5% above received value (GRs minus GR reversals) |
| EXCEPTION | INVOICE_BEFORE_GR | Invoice after GR flow: an invoice was posted before the first goods receipt |
| EXCEPTION | CLEARED_BEFORE_GR | Invoice before GR flow: the invoice was cleared before any goods receipt |
| EXCEPTION | UNEXPECTED_INVOICE | Consignment: any invoice on the PO item |
| EXCEPTION | BLOCKED_THEN_RELEASED | A payment block was removed (MRBR). In the invoice-before-GR flow, only when the first invoice came after the first GR; a block waiting for the GR is by design |
| CLEAN | MATCHED | No exception; the last invoice was cleared after it was posted (consignment: goods received) |
| CLOSED | PO_DELETED | No exception, not completed, and the item is deleted |
| OPEN | OPEN_AT_LOG_END | No exception, not completed, not deleted |

If more than one exception applies, use the first in the table order.
