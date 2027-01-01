"""Decide one status per item, and run the rules over the whole database."""

from collections.abc import Iterator
from typing import Any

import duckdb
import pyarrow as pa

from docflow.rules.controls import CONTROL_CHECKS
from docflow.rules.history import ids, last, net_count
from docflow.rules.match import MATCH_RULES, has_net_invoice
from docflow.rules.model import (
    CLEAN,
    CLOSED,
    EXCEPTION,
    FLOW_CONSIGNMENT,
    INVOICES,
    MATCHED,
    OPEN,
    OPEN_AT_LOG_END,
    PO_DELETED,
    Event,
    Finding,
    Item,
    Result,
    Tolerances,
)


def _completion(item: Item) -> Result:
    """Status for an item with no match exception."""
    if item.flow == FLOW_CONSIGNMENT:
        if net_count(item, ("gr",), ("gr_cancel",)) > 0:
            return Result(item.case_id, CLEAN, MATCHED, ids(last(item, "gr")))
    else:
        last_invoice, last_clear = last(item, *INVOICES), last(item, "clear")
        if (
            has_net_invoice(item)
            and last_invoice is not None
            and last_clear is not None
            and last_clear.seq > last_invoice.seq
        ):
            return Result(item.case_id, CLEAN, MATCHED, ids(last_invoice, last_clear))
    if item.is_deleted:
        deletion = last(item, "po_delete") or item.events[-1]
        return Result(item.case_id, CLOSED, PO_DELETED, ids(deletion))
    return Result(item.case_id, OPEN, OPEN_AT_LOG_END, ids(item.events[-1]))


def check(item: Item, tol: Tolerances) -> Result:
    """Exactly one status per item, plus every match exception and control flag hit."""
    exceptions = [f for rule in MATCH_RULES if (f := rule(item, tol)) is not None]
    controls = [f for control in CONTROL_CHECKS if (f := control(item)) is not None]
    flags = tuple(exceptions + controls)
    if exceptions:
        top = exceptions[0]
        return Result(item.case_id, EXCEPTION, top.code, top.evidence, flags)
    done = _completion(item)
    return Result(done.case_id, done.status, done.reason_code, done.evidence, flags)


ITEMS_SQL = """
select p.case_id, p.match_flow, p.value_basis, p.netwr,
       coalesce(p.loekz = 'L', false) as deleted,
       list(struct_pack(event_id := e.event_id, seq := e.event_seq, cls := e.event_class,
                        ts := e.event_ts, usr := e.user_id, kind := e.user_kind,
                        val := e.net_worth_eur) order by e.event_seq) as events
from rules_ekpo p
join rules_events e using (case_id)
group by all
"""

RESULT_SCHEMA = pa.schema(
    [
        ("case_id", pa.string()),
        ("status", pa.string()),
        ("reason_code", pa.string()),
        ("evidence_event_ids", pa.list_(pa.int64())),
        (
            "flags",
            pa.list_(pa.struct([("code", pa.string()), ("evidence", pa.list_(pa.int64()))])),
        ),
    ]
)


def _items(con: duckdb.DuckDBPyConnection) -> Iterator[Item]:
    reader = con.sql(ITEMS_SQL).to_arrow_reader(100_000)
    for batch in reader:
        for row in batch.to_pylist():
            yield Item(
                case_id=row["case_id"],
                flow=row["match_flow"],
                value_basis=row["value_basis"],
                net_value=row["netwr"],
                is_deleted=row["deleted"],
                events=tuple(
                    Event(e["event_id"], e["seq"], e["cls"], e["ts"], e["usr"], e["kind"], e["val"])
                    for e in row["events"]
                ),
            )


def _row(r: Result) -> dict[str, Any]:
    return {
        "case_id": r.case_id,
        "status": r.status,
        "reason_code": r.reason_code,
        "evidence_event_ids": list(r.evidence),
        "flags": [{"code": f.code, "evidence": list(f.evidence)} for f in r.flags],
    }


def run(
    con: duckdb.DuckDBPyConnection,
    ekpo: duckdb.DuckDBPyRelation,
    events: duckdb.DuckDBPyRelation,
    tol: Tolerances,
) -> pa.Table:
    """Run every rule over every item. Inputs are the ekpo and stg_p2p_events relations."""
    con.register("rules_ekpo", ekpo.select("case_id, match_flow, value_basis, netwr, loekz"))
    con.register(
        "rules_events",
        events.select(
            "case_id, event_id, event_seq, event_class, event_ts, user_id, user_kind, net_worth_eur"
        ),
    )
    try:
        rows = [_row(check(item, tol)) for item in _items(con)]
    finally:
        con.unregister("rules_ekpo")
        con.unregister("rules_events")
    return pa.Table.from_pylist(rows, schema=RESULT_SCHEMA)


__all__ = ["Finding", "check", "run"]
