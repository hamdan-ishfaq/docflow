"""Match rules per flow, following SAP logistics invoice verification.

Each rule returns a Finding with the events that prove it, or None. The value
rule runs only when the item's events carry per-document values; the others use
the order of documents, which every item has. There is no invoice-above-PO-value
rule: the logged item value is a per-delivery value, not the order total, so it
cannot be compared with an invoice (docs/FAILURES.md, F-002).
"""

from collections.abc import Callable

from docflow.rules.history import events_of, first, ids, net_count, net_value
from docflow.rules.model import (
    BLOCKED_THEN_RELEASED,
    CLEARED_BEFORE_GR,
    FLOW_AFTER_GR,
    FLOW_BEFORE_GR,
    FLOW_CONSIGNMENT,
    INVOICE_BEFORE_GR,
    INVOICE_REVERSALS,
    INVOICES,
    UNEXPECTED_INVOICE,
    VALUE_EXCEEDS_GR,
    Finding,
    Item,
    Tolerances,
)

Rule = Callable[[Item, Tolerances], Finding | None]


def value_exceeds_gr(item: Item, tol: Tolerances) -> Finding | None:
    """GR-based IV: invoiced value above the received value plus the DQ tolerance."""
    if item.flow != FLOW_AFTER_GR or item.value_basis != "document":
        return None
    received = net_value(item, ("gr",), ("gr_cancel",))
    invoiced = net_value(item, INVOICES, INVOICE_REVERSALS)
    if received <= 0 or invoiced <= received * (1 + tol.qty_pct / 100):
        return None
    return Finding(VALUE_EXCEEDS_GR, ids(*events_of(item, "gr", *INVOICES)))


def invoice_before_gr(item: Item, tol: Tolerances) -> Finding | None:
    """GR-based IV: an invoice may only be posted against a received quantity."""
    if item.flow != FLOW_AFTER_GR:
        return None
    first_gr = first(item, "gr")
    early = [e for e in events_of(item, *INVOICES) if first_gr is None or e.seq < first_gr.seq]
    return Finding(INVOICE_BEFORE_GR, ids(*early)) if early else None


def cleared_before_gr(item: Item, tol: Tolerances) -> Finding | None:
    """Invoice before GR is allowed, but payment must wait for the goods receipt."""
    if item.flow != FLOW_BEFORE_GR:
        return None
    first_clear, first_gr = first(item, "clear"), first(item, "gr")
    if first_clear is None or (first_gr is not None and first_gr.seq < first_clear.seq):
        return None
    return Finding(CLEARED_BEFORE_GR, ids(first_clear))


def unexpected_invoice(item: Item, tol: Tolerances) -> Finding | None:
    """Consignment is settled outside the PO item, so it should carry no invoice."""
    if item.flow != FLOW_CONSIGNMENT:
        return None
    invoices = events_of(item, *INVOICES)
    return Finding(UNEXPECTED_INVOICE, ids(*invoices)) if invoices else None


def blocked_then_released(item: Item, tol: Tolerances) -> Finding | None:
    """An invoice was blocked for payment and released (MRBR).

    "Set Payment Block" is rarely logged because S/4HANA sets the block at
    posting, so a release is the evidence of a block. In the invoice-before-GR
    flow a block that waits for the goods receipt is by design, so releases there
    count only when the first invoice arrived after the first GR.
    """
    releases = events_of(item, "block_release")
    if not releases:
        return None
    if item.flow == FLOW_BEFORE_GR:
        first_ir, first_gr = first(item, *INVOICES), first(item, "gr")
        if first_ir is None or first_gr is None or first_ir.seq < first_gr.seq:
            return None
    return Finding(BLOCKED_THEN_RELEASED, ids(*events_of(item, "block_set"), *releases))


# Precedence order: the first rule that fires sets the item's reason code.
MATCH_RULES: tuple[Rule, ...] = (
    value_exceeds_gr,
    invoice_before_gr,
    cleared_before_gr,
    unexpected_invoice,
    blocked_then_released,
)


def has_net_invoice(item: Item) -> bool:
    return net_count(item, INVOICES, INVOICE_REVERSALS) > 0
