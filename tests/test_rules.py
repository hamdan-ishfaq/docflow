"""One hand-built history per reason code and control, plus property tests."""

from datetime import UTC, datetime, timedelta

from hypothesis import given
from hypothesis import strategies as st

from docflow.rules.engine import check
from docflow.rules.model import (
    BLOCKED_THEN_RELEASED,
    CHANGE_AFTER_GR,
    CHANGE_AFTER_IR,
    CLEAN,
    CLEARED_BEFORE_GR,
    CLOSED,
    CONTROLS,
    EXCEPTION,
    FLOW_AFTER_GR,
    FLOW_BEFORE_GR,
    FLOW_CONSIGNMENT,
    FLOW_TWO_WAY,
    FLOWS,
    INVOICE_BEFORE_GR,
    MATCH_EXCEPTIONS,
    MATCHED,
    OPEN,
    OPEN_AT_LOG_END,
    PO_DELETED,
    REASON_CODES,
    RETRO_PO,
    SOD_CREATE_INVOICE,
    SOD_CREATE_RECEIVE,
    STATUSES,
    UNEXPECTED_INVOICE,
    VALUE_EXCEEDS_GR,
    Event,
    Item,
    Tolerances,
)

TOL = Tolerances(qty_pct=5.0)
T0 = datetime(2018, 3, 1, 9, 0, tzinfo=UTC)


def item(
    flow: str,
    *steps: tuple[str, str] | tuple[str, str, float],
    deleted: bool = False,
    value_basis: str = "item",
    net_value: float = 100.0,
) -> Item:
    """Build an item from (event_class, user[, value]) steps, one hour apart, ids from 1."""
    events = []
    for i, step in enumerate(steps):
        cls, user = step[0], step[1]
        value = step[2] if len(step) == 3 else net_value
        kind = "vendor" if user == "NONE" else "batch" if user.startswith("batch") else "human"
        events.append(Event(i + 1, i, cls, T0 + timedelta(hours=i), user, kind, value))
    return Item("4500000001_00010", flow, value_basis, net_value, deleted, tuple(events))


def codes(result) -> set[str]:
    return {f.code for f in result.flags}


# --- statuses without an exception -------------------------------------------------------


def test_clean_when_invoice_is_cleared_after_gr():
    r = check(
        item(FLOW_BEFORE_GR, ("po_create", "u1"), ("gr", "u2"), ("ir", "u3"), ("clear", "u4")), TOL
    )
    assert (r.status, r.reason_code, r.evidence) == (CLEAN, MATCHED, (3, 4))


def test_open_when_invoice_is_not_cleared():
    r = check(item(FLOW_BEFORE_GR, ("po_create", "u1"), ("gr", "u2"), ("ir", "u3")), TOL)
    assert (r.status, r.reason_code, r.evidence) == (OPEN, OPEN_AT_LOG_END, (3,))


def test_open_when_a_later_invoice_is_not_cleared():
    r = check(
        item(
            FLOW_BEFORE_GR,
            ("po_create", "u1"),
            ("gr", "u2"),
            ("ir", "u3"),
            ("clear", "u4"),
            ("ir", "u3"),
        ),
        TOL,
    )
    assert r.status == OPEN


def test_closed_when_deleted_before_invoicing():
    r = check(item(FLOW_BEFORE_GR, ("po_create", "u1"), ("po_delete", "u1"), deleted=True), TOL)
    assert (r.status, r.reason_code, r.evidence) == (CLOSED, PO_DELETED, (2,))


def test_consignment_is_clean_once_received():
    r = check(item(FLOW_CONSIGNMENT, ("po_create", "u1"), ("gr", "u2")), TOL)
    assert (r.status, r.reason_code) == (CLEAN, MATCHED)


def test_consignment_open_while_reversed_to_zero():
    r = check(item(FLOW_CONSIGNMENT, ("po_create", "u1"), ("gr", "u2"), ("gr_cancel", "u2")), TOL)
    assert r.status == OPEN


def test_two_way_needs_no_goods_receipt():
    r = check(item(FLOW_TWO_WAY, ("po_create", "u1"), ("ir", "u3"), ("clear", "u4")), TOL)
    assert (r.status, r.reason_code) == (CLEAN, MATCHED)


# --- match exceptions -------------------------------------------------------------------


def test_value_exceeds_gr_beyond_tolerance():
    r = check(
        item(
            FLOW_AFTER_GR,
            ("po_create", "u1"),
            ("gr", "u2", 100.0),
            ("ir", "u3", 106.0),
            value_basis="document",
        ),
        TOL,
    )
    assert (r.status, r.reason_code, r.evidence) == (EXCEPTION, VALUE_EXCEEDS_GR, (2, 3))


def test_value_within_tolerance_is_not_an_exception():
    r = check(
        item(
            FLOW_AFTER_GR,
            ("po_create", "u1"),
            ("gr", "u2", 100.0),
            ("ir", "u3", 104.0),
            ("clear", "u4"),
            value_basis="document",
        ),
        TOL,
    )
    assert r.status == CLEAN


def test_value_rule_ignores_items_without_document_values():
    r = check(
        item(
            FLOW_AFTER_GR,
            ("po_create", "u1"),
            ("gr", "u2", 100.0),
            ("ir", "u3", 300.0),
            ("clear", "u4"),
        ),
        TOL,
    )
    assert r.status == CLEAN


def test_gr_reversal_reduces_the_received_value():
    r = check(
        item(
            FLOW_AFTER_GR,
            ("po_create", "u1"),
            ("gr", "u2", 100.0),
            ("gr", "u2", 100.0),
            ("gr_cancel", "u2", 100.0),
            ("ir", "u3", 200.0),
            value_basis="document",
        ),
        TOL,
    )
    assert r.reason_code == VALUE_EXCEEDS_GR


def test_invoice_before_gr_under_gr_based_iv():
    r = check(
        item(FLOW_AFTER_GR, ("po_create", "u1"), ("ir", "u3"), ("gr", "u2"), ("clear", "u4")), TOL
    )
    assert (r.status, r.reason_code, r.evidence) == (EXCEPTION, INVOICE_BEFORE_GR, (2,))


def test_invoice_before_gr_is_allowed_in_its_own_flow():
    r = check(
        item(FLOW_BEFORE_GR, ("po_create", "u1"), ("ir", "u3"), ("gr", "u2"), ("clear", "u4")), TOL
    )
    assert r.status == CLEAN


def test_cleared_before_gr():
    r = check(
        item(FLOW_BEFORE_GR, ("po_create", "u1"), ("ir", "u3"), ("clear", "u4"), ("gr", "u2")), TOL
    )
    assert (r.status, r.reason_code, r.evidence) == (EXCEPTION, CLEARED_BEFORE_GR, (3,))


def test_cleared_with_no_gr_at_all():
    r = check(item(FLOW_BEFORE_GR, ("po_create", "u1"), ("ir", "u3"), ("clear", "u4")), TOL)
    assert r.reason_code == CLEARED_BEFORE_GR


def test_unexpected_invoice_on_consignment():
    r = check(item(FLOW_CONSIGNMENT, ("po_create", "u1"), ("gr", "u2"), ("ir", "u3")), TOL)
    assert (r.status, r.reason_code, r.evidence) == (EXCEPTION, UNEXPECTED_INVOICE, (3,))


def test_block_release_is_an_exception_under_gr_based_iv():
    r = check(
        item(
            FLOW_AFTER_GR,
            ("po_create", "u1"),
            ("gr", "u2"),
            ("ir", "u3"),
            ("block_release", "u5"),
            ("clear", "u4"),
        ),
        TOL,
    )
    assert (r.status, r.reason_code, r.evidence) == (EXCEPTION, BLOCKED_THEN_RELEASED, (4,))


def test_block_waiting_for_gr_is_by_design_when_invoice_comes_first():
    r = check(
        item(
            FLOW_BEFORE_GR,
            ("po_create", "u1"),
            ("ir", "u3"),
            ("gr", "u2"),
            ("block_release", "u5"),
            ("clear", "u4"),
        ),
        TOL,
    )
    assert r.status == CLEAN


def test_block_after_gr_is_an_exception_when_invoice_came_second():
    r = check(
        item(
            FLOW_BEFORE_GR,
            ("po_create", "u1"),
            ("gr", "u2"),
            ("ir", "u3"),
            ("block_release", "u5"),
            ("clear", "u4"),
        ),
        TOL,
    )
    assert r.reason_code == BLOCKED_THEN_RELEASED


def test_precedence_value_before_block():
    r = check(
        item(
            FLOW_AFTER_GR,
            ("po_create", "u1"),
            ("gr", "u2", 100.0),
            ("ir", "u3", 150.0),
            ("block_release", "u5"),
            value_basis="document",
        ),
        TOL,
    )
    assert r.reason_code == VALUE_EXCEEDS_GR
    assert {VALUE_EXCEEDS_GR, BLOCKED_THEN_RELEASED} <= codes(r)


# --- controls -----------------------------------------------------------------------------


def test_retro_po_when_vendor_invoiced_before_po_creation():
    r = check(
        item(FLOW_BEFORE_GR, ("vendor_invoice", "NONE"), ("po_create", "u1"), ("gr", "u2")), TOL
    )
    assert RETRO_PO in codes(r)
    assert next(f for f in r.flags if f.code == RETRO_PO).evidence == (1, 2)


def test_sod_same_person_created_and_received():
    r = check(item(FLOW_BEFORE_GR, ("po_create", "u1"), ("gr", "u1"), ("ir", "u3")), TOL)
    assert SOD_CREATE_RECEIVE in codes(r) and SOD_CREATE_INVOICE not in codes(r)


def test_sod_same_person_created_and_invoiced():
    r = check(item(FLOW_BEFORE_GR, ("po_create", "u1"), ("gr", "u2"), ("ir", "u1")), TOL)
    assert SOD_CREATE_INVOICE in codes(r)


def test_sod_ignores_batch_users():
    r = check(item(FLOW_BEFORE_GR, ("po_create", "batch_01"), ("gr", "batch_01")), TOL)
    assert SOD_CREATE_RECEIVE not in codes(r)


def test_change_after_gr_and_after_ir():
    r = check(
        item(
            FLOW_BEFORE_GR,
            ("po_create", "u1"),
            ("gr", "u2"),
            ("ir", "u3"),
            ("po_change_price", "u1"),
        ),
        TOL,
    )
    assert {CHANGE_AFTER_GR, CHANGE_AFTER_IR} <= codes(r)


def test_change_before_gr_is_not_rework():
    r = check(item(FLOW_BEFORE_GR, ("po_create", "u1"), ("po_change_qty", "u1"), ("gr", "u2")), TOL)
    assert CHANGE_AFTER_GR not in codes(r)


def test_controls_do_not_change_the_status():
    r = check(
        item(FLOW_BEFORE_GR, ("po_create", "u1"), ("gr", "u1"), ("ir", "u1"), ("clear", "u4")),
        TOL,
    )
    assert r.status == CLEAN and {SOD_CREATE_RECEIVE, SOD_CREATE_INVOICE} <= codes(r)


# --- properties ---------------------------------------------------------------------------

CLASSES = [
    "gr",
    "gr_cancel",
    "ir",
    "ir_cancel",
    "subsequent_ir",
    "clear",
    "block_release",
    "vendor_invoice",
    "po_change_price",
    "po_change_qty",
    "po_delete",
]
step = st.tuples(st.sampled_from(CLASSES), st.sampled_from(["u1", "u2", "batch_01", "NONE"]))


@given(
    flow=st.sampled_from(FLOWS),
    before=st.lists(step, max_size=3),
    after=st.lists(step, max_size=12),
    deleted=st.booleans(),
    document=st.booleans(),
    values=st.lists(st.floats(0, 1000), min_size=16, max_size=16),
)
def test_every_item_gets_exactly_one_valid_status(flow, before, after, deleted, document, values):
    steps = [*before, ("po_create", "u1"), *after]
    built = item(flow, *steps, deleted=deleted, value_basis="document" if document else "item")
    built = Item(
        built.case_id,
        built.flow,
        built.value_basis,
        built.net_value,
        built.is_deleted,
        tuple(
            Event(e.event_id, e.seq, e.cls, e.ts, e.user, e.user_kind, values[i])
            for i, e in enumerate(built.events)
        ),
    )
    all_ids = {e.event_id for e in built.events}

    r = check(built, TOL)

    assert r.status in STATUSES and r.reason_code in REASON_CODES
    assert (r.status == EXCEPTION) == (r.reason_code in MATCH_EXCEPTIONS)
    assert r.evidence and set(r.evidence) <= all_ids
    assert all(f.code in (*MATCH_EXCEPTIONS, *CONTROLS) for f in r.flags)
    assert all(set(f.evidence) <= all_ids for f in r.flags)
    if r.status == EXCEPTION:
        assert r.flags[0].code == r.reason_code
