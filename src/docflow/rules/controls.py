"""Control checks for internal audit. They flag an item; they never set its status."""

from collections.abc import Callable

from docflow.rules.history import events_of, first, ids
from docflow.rules.model import (
    CHANGE_AFTER_GR,
    CHANGE_AFTER_IR,
    INVOICES,
    PO_CHANGES,
    RETRO_PO,
    SOD_CREATE_INVOICE,
    SOD_CREATE_RECEIVE,
    Finding,
    Item,
)

Control = Callable[[Item], Finding | None]


def retro_po(item: Item) -> Finding | None:
    """After-the-fact PO: the vendor invoiced before the PO item existed."""
    created = first(item, "po_create")
    if created is None:
        return None
    early = [e for e in events_of(item, "vendor_invoice", *INVOICES) if e.ts < created.ts]
    return Finding(RETRO_PO, ids(created, *early)) if early else None


def _same_person(item: Item, code: str, *classes: str) -> Finding | None:
    created = first(item, "po_create")
    if created is None or created.user_kind != "human":
        return None
    hits = [e for e in events_of(item, *classes) if e.user == created.user]
    return Finding(code, ids(created, *hits)) if hits else None


def sod_create_receive(item: Item) -> Finding | None:
    """Segregation of duties: the person who created the PO item also received the goods."""
    return _same_person(item, SOD_CREATE_RECEIVE, "gr")


def sod_create_invoice(item: Item) -> Finding | None:
    """Segregation of duties: the person who created the PO item also posted its invoice."""
    return _same_person(item, SOD_CREATE_INVOICE, *INVOICES)


def _changed_after(item: Item, code: str, *classes: str) -> Finding | None:
    anchor = first(item, *classes)
    if anchor is None:
        return None
    later = [e for e in events_of(item, *PO_CHANGES) if e.seq > anchor.seq]
    return Finding(code, ids(anchor, *later)) if later else None


def change_after_gr(item: Item) -> Finding | None:
    """Rework: price or quantity changed after goods were received."""
    return _changed_after(item, CHANGE_AFTER_GR, "gr")


def change_after_ir(item: Item) -> Finding | None:
    """Rework: price or quantity changed after the invoice was posted."""
    return _changed_after(item, CHANGE_AFTER_IR, *INVOICES)


CONTROL_CHECKS: tuple[Control, ...] = (
    retro_po,
    sod_create_receive,
    sod_create_invoice,
    change_after_gr,
    change_after_ir,
)
