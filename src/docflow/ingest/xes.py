"""Stream an IEEE XES event log into DuckDB without loading it into memory.

The BPI 2019 file is ~730 MB of XML. It is parsed trace by trace and written in
batches, so memory stays flat regardless of file size. Nothing is cleaned here:
values land exactly as published, typed by their XES tag. Shaping happens in dbt.
"""

import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import duckdb
import pyarrow as pa

BATCH_EVENTS = 200_000


Value = datetime | float | int | bool | str
Attrs = dict[str, Value]


def _typed(tag: str, value: str) -> Value:
    if tag == "date":
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    if tag == "float":
        return float(value)
    if tag == "int":
        return int(value)
    if tag == "boolean":
        return value == "true"
    return value


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


@dataclass
class Trace:
    attributes: Attrs = field(default_factory=dict)
    events: list[Attrs] = field(default_factory=list)


def iter_traces(path: Path) -> Iterator[Trace]:
    """Yield one Trace per <trace>, with its attributes and events in file order."""
    trace: Trace | None = None
    event: Attrs | None = None
    for kind, elem in ET.iterparse(path, events=("start", "end")):
        tag = _local(elem.tag)
        if kind == "start":
            if tag == "trace":
                trace = Trace()
            elif tag == "event":
                event = {}
            continue
        if trace is None:
            continue  # log-level attributes, extensions, globals
        if tag == "event" and event is not None:
            trace.events.append(event)
            event = None
            elem.clear()
        elif tag == "trace":
            yield trace
            trace = None
            elem.clear()
        elif "key" in elem.attrib:
            target = event if event is not None else trace.attributes
            target[elem.attrib["key"]] = _typed(tag, elem.attrib.get("value", ""))


CASE_SCHEMA = pa.schema(
    [
        ("case_id", pa.string()),
        ("purchasing_document", pa.string()),
        ("item", pa.string()),
        ("item_type", pa.string()),
        ("gr_based_iv", pa.bool_()),
        ("goods_receipt", pa.bool_()),
        ("source_system", pa.string()),
        ("doc_category_name", pa.string()),
        ("company", pa.string()),
        ("spend_classification", pa.string()),
        ("spend_area", pa.string()),
        ("sub_spend_area", pa.string()),
        ("vendor", pa.string()),
        ("vendor_name", pa.string()),
        ("document_type", pa.string()),
        ("item_category", pa.string()),
    ]
)

CASE_KEYS = {
    "case_id": "concept:name",
    "purchasing_document": "Purchasing Document",
    "item": "Item",
    "item_type": "Item Type",
    "gr_based_iv": "GR-Based Inv. Verif.",
    "goods_receipt": "Goods Receipt",
    "source_system": "Source",
    "doc_category_name": "Purch. Doc. Category name",
    "company": "Company",
    "spend_classification": "Spend classification text",
    "spend_area": "Spend area text",
    "sub_spend_area": "Sub spend area text",
    "vendor": "Vendor",
    "vendor_name": "Name",
    "document_type": "Document Type",
    "item_category": "Item Category",
}

EVENT_SCHEMA = pa.schema(
    [
        ("event_id", pa.int64()),
        ("case_id", pa.string()),
        ("event_seq", pa.int32()),
        ("activity", pa.string()),
        ("event_ts", pa.timestamp("us", tz="UTC")),
        ("user_id", pa.string()),
        ("net_worth_eur", pa.float64()),
    ]
)


def load_bpi2019(xes_path: Path, con: duckdb.DuckDBPyConnection) -> tuple[int, int]:
    """Load the BPI 2019 log into raw_p2p_cases and raw_p2p_events. Returns (cases, events).

    event_id is the event's position in the file, so every event has a stable ID
    that rules and the assistant can cite.
    """
    for table, schema in (("raw_p2p_cases", CASE_SCHEMA), ("raw_p2p_events", EVENT_SCHEMA)):
        con.register("empty", schema.empty_table())
        con.execute(f"create or replace table {table} as select * from empty")
        con.unregister("empty")

    cases: list[dict[str, object]] = []
    events: list[dict[str, object]] = []
    n_cases = n_events = 0

    def flush() -> None:
        for table, rows, schema in (
            ("raw_p2p_cases", cases, CASE_SCHEMA),
            ("raw_p2p_events", events, EVENT_SCHEMA),
        ):
            if rows:
                con.register("batch", pa.Table.from_pylist(rows, schema=schema))
                con.execute(f"insert into {table} select * from batch")
                con.unregister("batch")
                rows.clear()

    for trace in iter_traces(xes_path):
        attrs = trace.attributes
        case_id = attrs["concept:name"]
        cases.append({col: attrs.get(key) for col, key in CASE_KEYS.items()})
        for seq, ev in enumerate(trace.events):
            events.append(
                {
                    "event_id": n_events,
                    "case_id": case_id,
                    "event_seq": seq,
                    "activity": ev.get("concept:name"),
                    "event_ts": ev.get("time:timestamp"),
                    "user_id": ev.get("User"),
                    "net_worth_eur": ev.get("Cumulative net worth (EUR)"),
                }
            )
            n_events += 1
        n_cases += 1
        if len(events) >= BATCH_EVENTS:
            flush()
    flush()
    return n_cases, n_events
