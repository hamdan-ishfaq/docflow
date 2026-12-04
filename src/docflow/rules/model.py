"""Types shared by the rules: an item's history in, a status and flags out."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

FLOW_AFTER_GR = "3-way match, invoice after GR"
FLOW_BEFORE_GR = "3-way match, invoice before GR"
FLOW_TWO_WAY = "2-way match"
FLOW_CONSIGNMENT = "Consignment"
FLOWS = (FLOW_BEFORE_GR, FLOW_AFTER_GR, FLOW_CONSIGNMENT, FLOW_TWO_WAY)

# Statuses. Every item gets exactly one.
CLEAN = "CLEAN"  # completed with no exception
EXCEPTION = "EXCEPTION"  # a match rule failed
OPEN = "OPEN"  # not completed when the log ends
CLOSED = "CLOSED"  # deleted before it completed
STATUSES = (CLEAN, EXCEPTION, OPEN, CLOSED)

# Match exceptions, in precedence order: the first one hit becomes the status reason.
VALUE_EXCEEDS_GR = "VALUE_EXCEEDS_GR"
INVOICE_BEFORE_GR = "INVOICE_BEFORE_GR"
CLEARED_BEFORE_GR = "CLEARED_BEFORE_GR"
UNEXPECTED_INVOICE = "UNEXPECTED_INVOICE"
BLOCKED_THEN_RELEASED = "BLOCKED_THEN_RELEASED"
MATCH_EXCEPTIONS = (
    VALUE_EXCEEDS_GR,
    INVOICE_BEFORE_GR,
    CLEARED_BEFORE_GR,
    UNEXPECTED_INVOICE,
    BLOCKED_THEN_RELEASED,
)

# Reasons for the other statuses.
MATCHED = "MATCHED"
OPEN_AT_LOG_END = "OPEN_AT_LOG_END"
PO_DELETED = "PO_DELETED"

# Control flags: reported alongside the status, never instead of it.
RETRO_PO = "RETRO_PO"
SOD_CREATE_RECEIVE = "SOD_CREATE_RECEIVE"
SOD_CREATE_INVOICE = "SOD_CREATE_INVOICE"
CHANGE_AFTER_GR = "CHANGE_AFTER_GR"
CHANGE_AFTER_IR = "CHANGE_AFTER_IR"
CONTROLS = (RETRO_PO, SOD_CREATE_RECEIVE, SOD_CREATE_INVOICE, CHANGE_AFTER_GR, CHANGE_AFTER_IR)

REASON_CODES = (*MATCH_EXCEPTIONS, MATCHED, OPEN_AT_LOG_END, PO_DELETED)

INVOICES = ("ir", "subsequent_ir")
INVOICE_REVERSALS = ("ir_cancel", "subsequent_ir_cancel")
PO_CHANGES = ("po_change_price", "po_change_qty")  # used by the rework controls


@dataclass(frozen=True)
class Event:
    event_id: int
    seq: int
    cls: str
    ts: datetime
    user: str
    user_kind: str  # human, batch or vendor
    value: float | None


@dataclass(frozen=True)
class Item:
    case_id: str
    flow: str
    value_basis: str  # 'document' when event values are per document, else 'item'
    net_value: float | None
    is_deleted: bool
    events: tuple[Event, ...]  # in file order, which equals time order


@dataclass(frozen=True)
class Tolerances:
    qty_pct: float  # DQ upper limit, percent

    @classmethod
    def load(cls, path: Path) -> "Tolerances":
        raw = yaml.safe_load(path.read_text())
        return cls(qty_pct=float(raw["DQ"]["upper_pct"]))


@dataclass(frozen=True)
class Finding:
    code: str
    evidence: tuple[int, ...]


@dataclass(frozen=True)
class Result:
    case_id: str
    status: str
    reason_code: str
    evidence: tuple[int, ...]
    flags: tuple[Finding, ...] = field(default=())
