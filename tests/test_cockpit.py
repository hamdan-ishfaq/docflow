"""Cockpit export on hand-built findings and SAP-shaped tables."""

import csv
from datetime import date

import duckdb
import pytest

from docflow.migration.cockpit import (
    OBJECTS,
    open_item_rows,
    open_po_rows,
    supplier_rows,
    write_cockpit,
)

CUTOVER = date(2019, 1, 1)

# (finding, object_type, object_key, lifnr, evidence, related)
FINDINGS = [
    ("BP_INACTIVE", "VENDOR", "V2", "V2", [], []),
    ("BP_DUPLICATE_NAME", "VENDOR", "V1", "V1", [], ["V3"]),
    ("BP_DUPLICATE_NAME", "VENDOR", "V3", "V3", [], ["V1"]),
    ("OPEN_PO", "PO_ITEM", "4500/00010", "V1", [1], []),
    ("GR_NOT_INVOICED", "PO_ITEM", "4501/00010", "V1", [2], []),
    ("INVOICED_NOT_RECEIVED", "PO_ITEM", "4502/00010", "V3", [3], []),
    ("OPEN_PO", "PO_ITEM", "4503/00010", "V1", [4], []),
    ("STALE_PO", "PO_ITEM", "4503/00010", "V1", [4], []),
    ("OPEN_AP_ITEM", "PO_ITEM", "4502/00010", "V3", [3, 5], []),
]


@pytest.fixture
def con():
    con = duckdb.connect()
    con.execute("set TimeZone = 'UTC'")
    con.execute("create table lfa1 (lifnr varchar, name1 varchar)")
    con.executemany(
        "insert into lfa1 values (?, ?)",
        [("V1", "Acme"), ("V2", "Dormant"), ("V3", "acme"), ("V4", "Solo"), ("V5", "New")],
    )
    con.execute("create table ekko (ebeln varchar, bukrs varchar, bsart varchar, lifnr varchar)")
    con.execute(
        "create table ekpo (ebeln varchar, ebelp varchar, pstyp varchar, matkl varchar,"
        " wepos boolean, webre boolean, netwr double, created_at timestamptz)"
    )
    # V5's only PO item is created after the cut-over: it is not a legacy vendor.
    for i, (vendor, created) in enumerate(
        [("V1", "2018-06-01"), ("V1", "2018-06-01"), ("V3", "2018-06-01"), ("V1", "2018-06-01"),
         ("V2", "2018-01-01"), ("V4", "2018-06-01"), ("V5", "2019-02-01")]
    ):  # fmt: skip
        ebeln = f"450{i}"
        con.execute("insert into ekko values (?, 'C1', 'NB', ?)", [ebeln, vendor])
        con.execute(
            "insert into ekpo values (?, '00010', '0', 'GOODS', true, true, 10.5, ?::timestamptz)",
            [ebeln, created],
        )
    con.execute(
        "create table stg_p2p_events (event_id bigint, event_class varchar, event_ts timestamptz)"
    )
    con.executemany(
        "insert into stg_p2p_events values (?, ?, ?::timestamptz)",
        [(3, "gr", "2018-10-01"), (5, "ir", "2018-12-15"), (6, "ir", "2019-03-01")],
    )
    con.execute(
        "create table mig_findings (finding varchar, object_type varchar, object_key varchar,"
        " lifnr varchar, evidence_event_ids bigint[], related_vendors varchar[],"
        " cutover_date date)"
    )
    for f in FINDINGS:
        con.execute("insert into mig_findings values (?, ?, ?, ?, ?, ?, ?)", [*f, CUTOVER])
    return con


def test_inactive_vendor_excluded(con):
    rows = supplier_rows(con, CUTOVER)
    assert [r["LIFNR"] for r in rows] == ["V1", "V3", "V4"]
    assert rows[0]["PARTNER"] == "V1"
    assert rows[0]["NAME_ORG1"] == "Acme"


def test_vendor_first_seen_after_cutover_excluded(con):
    assert "V5" not in [r["LIFNR"] for r in supplier_rows(con, CUTOVER)]


def test_duplicate_name_note(con):
    notes = {r["LIFNR"]: r["MIGRATION_NOTE"] for r in supplier_rows(con, CUTOVER)}
    assert notes["V1"] == "duplicate name: decide merge or keep (same name as V3)"
    assert notes["V4"] == ""


def test_stale_po_excluded_from_open_pos(con):
    rows = open_po_rows(con, CUTOVER)
    assert [r["EBELN"] for r in rows] == ["4500", "4501", "4502"]
    assert {r["EBELN"]: r["OPEN_REASON"] for r in rows}["4500"] == "OPEN_PO"
    assert rows[0]["NETWR"] == "10.5"
    assert rows[0]["WEPOS"] == "true"


def test_reasons_are_joined(con):
    con.execute(
        "insert into mig_findings values ('OPEN_PO', 'PO_ITEM', '4502/00010', 'V3', [3], [], ?)",
        [CUTOVER],
    )
    reasons = {r["EBELN"]: r["OPEN_REASON"] for r in open_po_rows(con, CUTOVER)}
    assert reasons["4502"] == "INVOICED_NOT_RECEIVED;OPEN_PO"


def test_gap_columns_present_and_empty(con):
    for obj, rows in (
        (OBJECTS[0], supplier_rows(con, CUTOVER)),
        (OBJECTS[1], open_po_rows(con, CUTOVER)),
        (OBJECTS[2], open_item_rows(con, CUTOVER)),
    ):
        assert rows
        for row in rows:
            assert list(row) == list(obj.columns)
            assert all(row[c] == "" for c in obj.gap_columns)


def test_open_ap_item_row(con):
    rows = open_item_rows(con, CUTOVER)
    assert len(rows) == 1
    row = rows[0]
    assert (row["BUKRS"], row["LIFNR"], row["EBELN"], row["EBELP"]) == ("C1", "V3", "4502", "00010")
    assert row["INVOICE_DATE"] == "2018-12-15"  # the 2019-03 invoice is after cut-over
    assert row["AMOUNT"] == ""
    assert row["AMOUNT_NOTE"] == "amount anonymised in source; take from AP sub-ledger"


def test_write_cockpit_files(con, tmp_path):
    write_cockpit(con, CUTOVER, tmp_path)
    for name in ("supplier.csv", "open_purchase_order.csv", "supplier_open_item.csv"):
        with (tmp_path / name).open(newline="") as fh:
            assert list(csv.DictReader(fh))
    text = (tmp_path / "cockpit_summary.md").read_text()
    assert "supplier_open_item.csv" in text
    assert "not in the source log: must come from the legacy system" in text
