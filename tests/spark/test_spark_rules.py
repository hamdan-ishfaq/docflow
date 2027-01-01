"""Every rule on a tiny hand-made history, then Spark against the Python engine."""

import random
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("pyspark")
pytestmark = pytest.mark.spark

from docflow.rules.engine import check  # noqa: E402
from docflow.rules.model import (  # noqa: E402
    FLOW_AFTER_GR,
    FLOW_BEFORE_GR,
    FLOW_CONSIGNMENT,
    FLOW_TWO_WAY,
    FLOWS,
    Event,
    Item,
    Tolerances,
)
from docflow.spark import gold  # noqa: E402

TOL = Tolerances(qty_pct=5.0)
T0 = datetime(2018, 3, 1, 9, 0, tzinfo=UTC)
MANUAL = {"po_change_price", "po_change_qty", "po_delete", "ir_cancel", "block_release"}
EVENT_COLUMNS = (
    "event_id long, case_id string, event_seq int, event_class string, is_manual_touch boolean, "
    "event_ts timestamp, user_id string, user_kind string, net_worth_eur double"
)

Step = tuple[str, str] | tuple[str, str, float]

# name: (flow, steps, status, reason_code, flags)
PO = ("po_create", "anna")
GR, IR, PAY = ("gr", "ben"), ("ir", "carl"), ("clear", "dora")
CASES: dict[str, tuple[str, list[Step], str, str, set[str]]] = {
    "matched": (FLOW_AFTER_GR, [PO, GR, IR, PAY], "CLEAN", "MATCHED", set()),
    "value_exceeds_gr": (
        FLOW_AFTER_GR,
        [PO, ("gr", "ben", 100.0), ("ir", "carl", 106.0)],
        "EXCEPTION",
        "VALUE_EXCEEDS_GR",
        {"VALUE_EXCEEDS_GR"},
    ),
    "value_within_tolerance": (
        FLOW_AFTER_GR,
        [PO, ("gr", "ben", 100.0), ("ir", "carl", 105.0)],
        "OPEN",
        "OPEN_AT_LOG_END",
        set(),
    ),
    "invoice_before_gr": (
        FLOW_AFTER_GR,
        [PO, IR, GR, PAY],
        "EXCEPTION",
        "INVOICE_BEFORE_GR",
        {"INVOICE_BEFORE_GR"},
    ),
    "cleared_before_gr": (
        FLOW_BEFORE_GR,
        [PO, IR, PAY],
        "EXCEPTION",
        "CLEARED_BEFORE_GR",
        {"CLEARED_BEFORE_GR"},
    ),
    "consignment_invoice": (
        FLOW_CONSIGNMENT,
        [PO, GR, IR],
        "EXCEPTION",
        "UNEXPECTED_INVOICE",
        {"UNEXPECTED_INVOICE"},
    ),
    "consignment_received": (FLOW_CONSIGNMENT, [PO, GR], "CLEAN", "MATCHED", set()),
    "blocked_then_released": (
        FLOW_TWO_WAY,
        [PO, IR, ("block_release", "eve"), PAY],
        "EXCEPTION",
        "BLOCKED_THEN_RELEASED",
        {"BLOCKED_THEN_RELEASED"},
    ),
    "block_waiting_for_gr_is_by_design": (
        FLOW_BEFORE_GR,
        [PO, IR, GR, ("block_release", "eve"), PAY],
        "CLEAN",
        "MATCHED",
        set(),
    ),
    "deleted": (FLOW_TWO_WAY, [PO, ("po_delete", "anna")], "CLOSED", "PO_DELETED", set()),
    "reactivated": (
        FLOW_TWO_WAY,
        [PO, ("po_delete", "anna"), ("po_reactivate", "anna")],
        "OPEN",
        "OPEN_AT_LOG_END",
        set(),
    ),
    "retro_po": (
        FLOW_TWO_WAY,
        [("vendor_invoice", "NONE"), PO],
        "OPEN",
        "OPEN_AT_LOG_END",
        {"RETRO_PO"},
    ),
    "sod_receive": (
        FLOW_TWO_WAY,
        [PO, ("gr", "anna")],
        "OPEN",
        "OPEN_AT_LOG_END",
        {"SOD_CREATE_RECEIVE"},
    ),
    "sod_invoice": (
        FLOW_TWO_WAY,
        [PO, ("ir", "anna"), PAY],
        "CLEAN",
        "MATCHED",
        {"SOD_CREATE_INVOICE"},
    ),
    "batch_user_is_no_sod": (
        FLOW_TWO_WAY,
        [("po_create", "batch_1"), ("gr", "batch_1")],
        "OPEN",
        "OPEN_AT_LOG_END",
        set(),
    ),
    "change_after_gr": (
        FLOW_TWO_WAY,
        [PO, GR, ("po_change_price", "anna")],
        "OPEN",
        "OPEN_AT_LOG_END",
        {"CHANGE_AFTER_GR"},
    ),
    "change_after_ir": (
        FLOW_TWO_WAY,
        [PO, IR, ("po_change_qty", "anna"), PAY],
        "CLEAN",
        "MATCHED",
        {"CHANGE_AFTER_IR"},
    ),
}


def history(case_id: str, flow: str, steps: list[Step], first_id: int) -> Item:
    """The Python engine's view of a history, steps one hour apart."""
    events = []
    for seq, step in enumerate(steps):
        cls, user = step[0], step[1]
        value = step[2] if len(step) == 3 else 100.0
        kind = "vendor" if user == "NONE" else "batch" if user.startswith("batch") else "human"
        events.append(Event(first_id + seq, seq, cls, T0 + timedelta(hours=seq), user, kind, value))
    deletes = [e.ts for e in events if e.cls == "po_delete"]
    revivals = [e.ts for e in events if e.cls == "po_reactivate"]
    deleted = bool(deletes) and (not revivals or max(revivals) < max(deletes))
    basis = "document" if len({e.value for e in events}) > 1 else "item"
    return Item(case_id, flow, basis, 100.0, deleted, tuple(events))


def evaluate(spark, items: list[Item]) -> dict[str, tuple]:
    """case_id -> (status, reason, evidence, {code: evidence}) from Spark."""
    cases = spark.createDataFrame(
        [(i.case_id, i.flow) for i in items], "case_id string, item_category string"
    )
    events = spark.createDataFrame(
        [
            (
                e.event_id,
                i.case_id,
                e.seq,
                e.cls,
                e.cls in MANUAL,
                e.ts,
                e.user,
                e.user_kind,
                e.value,
            )
            for i in items
            for e in i.events
        ],
        EVENT_COLUMNS,
    )
    return {
        r["case_id"]: (
            r["outcome"]["status"],
            r["outcome"]["reason_code"],
            tuple(r["outcome"]["evidence_event_ids"]),
            {f["code"]: tuple(f["evidence_event_ids"]) for f in r["flags"]},
        )
        for r in gold.evaluate(cases, events, TOL).collect()
    }


def expected(item: Item) -> tuple:
    r = check(item, TOL)
    return (r.status, r.reason_code, r.evidence, {f.code: f.evidence for f in r.flags})


ITEMS = [
    history(name, flow, steps, 100 * n) for n, (name, (flow, steps, *_)) in enumerate(CASES.items())
]


@pytest.fixture(scope="module")
def results(spark):
    return evaluate(spark, ITEMS)


@pytest.mark.parametrize("item", ITEMS, ids=list(CASES))
def test_rule(results, item):
    status, reason, evidence, flags = results[item.case_id]
    _, _, want_status, want_reason, want_flags = CASES[item.case_id]
    assert (status, reason, set(flags)) == (want_status, want_reason, want_flags)
    assert (status, reason, evidence, flags) == expected(item)


def test_random_histories_agree_with_the_python_engine(spark):
    rng = random.Random(2019)
    classes = (
        "gr gr_cancel ir ir_cancel subsequent_ir subsequent_ir_cancel clear vendor_invoice "
        "block_set block_release po_delete po_reactivate po_change_price po_change_qty"
    ).split()
    users = ("anna", "ben", "batch_1", "NONE")
    items = []
    for n in range(600):
        steps: list[Step] = [
            (rng.choice(classes), rng.choice(users), rng.choice((100.0, 100.0, 5.0, 105.01)))
            for _ in range(rng.randint(0, 9))
        ]
        steps.insert(rng.randint(0, len(steps)), ("po_create", rng.choice(users), 100.0))
        items.append(history(f"r{n}", rng.choice(FLOWS), steps, 20 * n))
    got = evaluate(spark, items)
    assert {i.case_id: got[i.case_id] for i in items} == {i.case_id: expected(i) for i in items}
