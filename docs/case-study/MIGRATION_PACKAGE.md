# ECC → S/4HANA conversion: readiness and migration package

**Cut-over date:** 2019-01-01 (start of the fiscal year; inactivity window 6 months, decision D-009)
**Run:** `make migration cockpit` (or `CUTOVER=YYYY-MM-DD make migration cockpit`)
**Outputs:** `reports/migration_<date>.md|csv` (findings) and `reports/cockpit_<date>/` (staging files)

Only events on or before the cut-over count. Because the log continues after it, the report can also show which open items were really still open: the follow-up a conversion team sees in its first weeks after go-live.

## 1. Readiness findings

| Area | Finding | Count | Resolved later in the log | Action before cut-over |
|---|---|---|---|---|
| Business Partner | `BP_DUPLICATE_NAME` | 126 vendors | | Decide merge or keep before CVI; agree the leading record |
| Business Partner | `BP_MISSING_NAME` | 0 | | None |
| Business Partner | `BP_INACTIVE` | 247 vendors | | Do not migrate; block centrally and archive |
| Open items | `OPEN_PO` | 15,119 items | 46.1% | Migrate as open PO |
| Open items | `GR_NOT_INVOICED` | 14,938 items | 42.0% | Migrate; reconcile the GR/IR account |
| Open items | `INVOICED_NOT_RECEIVED` | 328 items | 43.0% | Migrate; reconcile the GR/IR account |
| Open items | `OPEN_AP_ITEM` | 36,176 items | 45.5% | Migrate as supplier open item |
| Open items | `STALE_PO` | 3,013 items | **5.1%** | Close in ECC (deletion flag or delivery-completed indicator) instead of migrating |
| Orphan documents | `ORPHAN_GR_CANCEL` | 1,061 items | | Investigate: a GR reversal with no GR |
| Orphan documents | `ORPHAN_CLEARING` | 382 items | | Investigate: clearing with no invoice |
| Orphan documents | `ACTIVITY_AFTER_DELETE` | 415 items | | Investigate: postings after deletion |

Source: [`eval/results/migration.md`](../../eval/results/migration.md). Only 5.1% of stale POs saw any activity after cut-over, against 42–46% of other open items, so the 6-month window separates dead orders from live ones well.

**Data gap that would block CVI in a real project:** the log has only vendor number and name. Address, tax number, bank details, payment terms and reconciliation account are mandatory for the Business Partner and its supplier role, and must come from the legacy system.

## 2. Migration Cockpit staging files

`python -m docflow.migration.cockpit` writes one CSV per migration object, shaped after the S/4HANA Migration Cockpit staging templates, plus `cockpit_summary.md`. Columns the real templates need but the log lacks are written empty and listed, so the gaps show up before the load and not during it.

| File | Migration object | Rows (2019-01-01) | Selection |
|---|---|---|---|
| `supplier.csv` | Supplier (Business Partner, supplier role) | 1,708 | 1,955 vendors with a PO before cut-over, minus 247 inactive. Duplicate names carry a merge-or-keep note |
| `open_purchase_order.csv` | Purchase order (only open PO) | 27,313 | 30,057 items with an open-balance finding, minus 2,744 stale items closed in ECC |
| `supplier_open_item.csv` | Supplier open item (FI-AP) | 36,176 | Every `OPEN_AP_ITEM`, dated by the last invoice before cut-over |

20 vendors first appear after the cut-over: they are created new in S/4HANA, not migrated.

**Gap columns** (empty, must be filled from the legacy system):

- Supplier: BU_GROUP, STREET, CITY, POST_CODE1, COUNTRY, TAXNUM, BANK_ACCOUNT, ZTERM, AKONT
- Open PO: MENGE, MEINS, NETPR, EINDT, WERKS, MATNR
- Supplier open item: AMOUNT (anonymised in the source; take from the AP sub-ledger), ZTERM

The files follow the shape of the templates. They are not the XML templates themselves, which depend on the release and must be downloaded from the Migration Cockpit project in the target system.

## 3. Cut-over checklist (P2P part)

1. **T-8 weeks:** decide the 126 duplicate vendors; block and archive the 247 inactive ones.
2. **T-6 weeks:** close the stale POs in ECC; investigate the 1,858 orphan and post-deletion items.
3. **T-4 weeks:** first trial load of the three staging files into the quality system. Fill the gap columns from ECC (LFA1/LFB1/LFBK, EKPO, BSIK).
4. **T-2 weeks:** reconcile GR/IR and AP open items against the ECC balances.
5. **Cut-over weekend:** freeze postings; rerun `make migration cockpit` with the final date; load; reconcile counts against this report.
6. **After go-live:** follow up the open items. In this log about 45% of them cleared within the following year.
