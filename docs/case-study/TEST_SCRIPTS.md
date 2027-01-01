# Test scripts for the recommended configuration

User acceptance tests for the changes proposed in [PROCESS_REVIEW.md](PROCESS_REVIEW.md), written to be run in an S/4HANA quality system. Each script reproduces a pattern found in the log; the "Seen in the log" line names a real item you can trace with `python -m docflow.trace <PO> <item>`.

Status: **written, not yet executed** (no system access yet). Each script has a result column to fill in when it is run.

---

## TS-01 Invoice before goods receipt is blocked, then released automatically

**Covers:** F1, automatic release (MRBR / RM08RELEASE)
**Seen in the log:** PO 4507000261 item 00010 (`BLOCKED_THEN_RELEASED`, Packaging, invoice before GR): invoice posted by a batch job an hour after the goods receipt, block released by hand 28 days later
**Preconditions:** material with a purchasing info record; vendor without GR-based IV; tolerance key DQ active for the company code.

| # | Step | Transaction | Expected result | Result |
|---|---|---|---|---|
| 1 | Create a PO for 100 PC | ME21N | PO saved; GR-based IV not set on the item | |
| 2 | Post an invoice for 100 PC before any goods receipt | MIRO | Invoice posted, blocked for payment (quantity variance) | |
| 3 | Check the block | MRBR | Invoice listed as blocked, reason: quantity | |
| 4 | Post the goods receipt for 100 PC | MIGO, movement type 101 | Material document created | |
| 5 | Run automatic release | MRBR "Release automatically" or the RM08RELEASE background job | Invoice released without manual action | |
| 6 | Run the payment proposal | F110 | Invoice included in the payment run | |

## TS-02 GR-based IV stops payment before the goods arrive

**Covers:** F2, WEBRE default in the vendor's purchasing data
**Seen in the log:** PO 4507001238 item 00140 (`CLEARED_BEFORE_GR`)

| # | Step | Transaction | Expected result | Result |
|---|---|---|---|---|
| 1 | Set GR-based IV in the vendor's purchasing data | BP (supplier role, purchasing view) | Indicator saved | |
| 2 | Create a PO for that vendor | ME21N | GR-based IV is set on the item by default | |
| 3 | Try to post an invoice before the goods receipt | MIRO | No quantity to invoice: the system refers to the missing goods receipt | |
| 4 | Post the goods receipt for 60 of 100 PC, then invoice | MIGO 101, MIRO | Only 60 PC can be invoiced against the GR | |

## TS-03 Invoice above the received quantity is blocked (tolerance key DQ)

**Covers:** F1, tolerance key DQ (the rule DocFlow checks as `VALUE_EXCEEDS_GR`)
**Seen in the log:** PO 4507009921 item 00380 (`VALUE_EXCEEDS_GR`, Packaging, GR-based IV): two goods receipts of 138 (276 received), invoices of 138 and then 276 (414 invoiced, 50% over). The second invoice was blocked and released in MRBR; it looks like the full amount billed again

| # | Step | Transaction | Expected result | Result |
|---|---|---|---|---|
| 1 | Check the DQ (and PP) limits for the company code | OMR6 | Limits match the agreed values (DocFlow assumes 5% for DQ) | |
| 2 | PO for 100 PC with GR-based IV; goods receipt for 100 PC | ME21N, MIGO 101 | Documents posted | |
| 3 | Invoice 104 PC (4% above, inside a 5% limit) | MIRO | Posted, not blocked | |
| 4 | Invoice a further 6 PC (total 110, 10% above) | MIRO | Posted, blocked for payment (quantity variance) | |
| 5 | Release manually with a reason | MRBR | Released; the release is recorded on the invoice | |

## TS-04 PO creator cannot post the goods receipt

**Covers:** F3, segregation of duties (M_BEST_BSA, M_MSEG_BWA)
**Seen in the log:** PO 2000000000 item 00001 (`SOD_CREATE_RECEIVE`, CAPEX & SOCS)

| # | Step | Transaction | Expected result | Result |
|---|---|---|---|---|
| 1 | As a buyer role user, create a PO | ME21N | PO saved | |
| 2 | Same user tries a goods receipt for that PO | MIGO 101 | Refused: no authorisation for movement type 101 | |
| 3 | A warehouse role user posts the goods receipt | MIGO 101 | Material document created | |

## TS-05 Invoice without a PO goes to the exception report

**Covers:** F4, "no PO, no pay"
**Seen in the log:** PO 2000000009 item 00001 (`RETRO_PO`)

| # | Step | Transaction | Expected result | Result |
|---|---|---|---|---|
| 1 | Receive a vendor invoice with no PO reference | MIRO (or the inbound invoice channel) | Invoice cannot be posted to a PO; parked or routed to purchasing | |
| 2 | Run the monthly exception report | Report agreed in the workshop | The invoice is listed with vendor and received date | |
| 3 | Buyer creates the PO, then the invoice is posted | ME21N, MIRO | The item shows the PO created after the invoice date and counts in the after-the-fact KPI | |
