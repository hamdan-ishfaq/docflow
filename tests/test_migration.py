"""One hand-built case per migration finding type, on tiny SAP-shaped tables."""

from datetime import date

import duckdb
import pytest

from docflow.migration.checks import FINDINGS, Params, findings

CUTOVER = date(2019, 1, 1)
AFTER_GR = "3-way match, invoice after GR"
BEFORE_GR = "3-way match, invoice before GR"

# item -> (flow, GR expected, vendor, [(event class, date), ...]); event ids are assigned in order
ITEMS: dict[str, tuple[str, bool, str, list[tuple[str, str]]]] = {
    "open_po": (BEFORE_GR, True, "V1", [("po_create", "2018-11-01")]),
    "gr_not_invoiced": (AFTER_GR, True, "V1", [("po_create", "2018-11-01"), ("gr", "2018-11-05")]),
    "invoiced_not_received": (
        BEFORE_GR,
        True,
        "V1",
        [("po_create", "2018-11-01"), ("ir", "2018-11-03")],
    ),
    "open_ap": (
        BEFORE_GR,
        True,
        "V1",
        [("po_create", "2018-11-01"), ("gr", "2018-11-02"), ("ir", "2018-11-03")],
    ),
    "cleared": (
        BEFORE_GR,
        True,
        "V1",
        [
            ("po_create", "2018-11-01"),
            ("gr", "2018-11-02"),
            ("ir", "2018-11-03"),
            ("clear", "2018-12-01"),
        ],
    ),
    "cleared_after_cutover": (
        BEFORE_GR,
        True,
        "V1",
        [
            ("po_create", "2018-11-01"),
            ("gr", "2018-11-02"),
            ("ir", "2018-11-03"),
            ("clear", "2019-02-01"),
        ],
    ),
    "stale": (
        BEFORE_GR,
        True,
        "V2",
        [("po_create", "2018-02-01"), ("gr", "2018-02-05")],
    ),
    "orphan_gr_cancel": (
        BEFORE_GR,
        True,
        "V1",
        [("po_create", "2018-11-01"), ("gr_cancel", "2018-11-02"), ("gr", "2018-11-03")],
    ),
    "orphan_clearing": (
        BEFORE_GR,
        True,
        "V1",
        [("po_create", "2018-11-01"), ("gr", "2018-11-02"), ("clear", "2018-11-03")],
    ),
    "deleted_then_posted": (
        BEFORE_GR,
        True,
        "V1",
        [("po_create", "2018-11-01"), ("po_delete", "2018-11-02"), ("gr", "2018-11-03")],
    ),
    "deleted_then_reactivated": (
        BEFORE_GR,
        True,
        "V1",
        [
            ("po_create", "2018-11-01"),
            ("po_delete", "2018-11-02"),
            ("po_reactivate", "2018-11-03"),
            ("gr", "2018-11-04"),
            ("ir", "2018-11-05"),
            ("clear", "2018-11-06"),
        ],
    ),
    "consignment_received": (
        "Consignment",
        True,
        "V1",
        [("po_create", "2018-02-01"), ("gr", "2018-02-02")],
    ),
    "created_after_cutover": (BEFORE_GR, True, "V1", [("po_create", "2019-02-01")]),
}
VENDORS = [("V1", "vendor_0001"), ("V2", "vendor_0002"), ("V3", "Vendor_0001 "), ("V4", None)]


@pytest.fixture
def con():
    con = duckdb.connect()
    con.execute("set TimeZone = 'UTC'")
    con.execute("create table lfa1 (lifnr varchar, name1 varchar)")
    con.executemany("insert into lfa1 values (?, ?)", VENDORS)
    con.execute("create table ekko (ebeln varchar, lifnr varchar)")
    con.execute(
        "create table ekpo (case_id varchar, ebeln varchar, ebelp varchar, match_flow varchar,"
        " wepos boolean, created_at timestamptz)"
    )
    con.execute(
        "create table stg_p2p_events (case_id varchar, event_id bigint, event_seq int,"
        " event_class varchar, event_ts timestamptz)"
    )
    event_id = 0
    for case_id, (flow, wepos, vendor, events) in ITEMS.items():
        con.execute("insert into ekko values (?, ?)", [case_id, vendor])
        con.execute(
            "insert into ekpo values (?, ?, '00010', ?, ?, ?::timestamptz)",
            [case_id, case_id, flow, wepos, events[0][1]],
        )
        for seq, (cls, day) in enumerate(events):
            event_id += 1
            con.execute(
                "insert into stg_p2p_events values (?, ?, ?, ?, ?::timestamptz)",
                [case_id, event_id, seq, cls, day],
            )
    # V3 and V4 need an active item to be checked at all
    for vendor in ("V3", "V4"):
        case_id = f"vendor_{vendor}"
        event_id += 1
        con.execute("insert into ekko values (?, ?)", [case_id, vendor])
        con.execute(
            "insert into ekpo values (?, ?, '00010', ?, true, '2018-12-01')",
            [case_id, case_id, BEFORE_GR],
        )
        con.execute(
            "insert into stg_p2p_events values (?, ?, 0, 'po_create', '2018-12-01')",
            [case_id, event_id],
        )
    return con


def found(con, code: str) -> set[str]:
    rows = findings(con, Params(CUTOVER)).fetchall()
    return {r[2].split("/")[0] for r in rows if r[0] == code}


def test_open_po(con):
    # open when net receipts are zero: no GR yet, or a reversal cancels the only GR;
    # an invoiced item still waiting for its GR counts too; V3/V4 helpers also wait
    assert found(con, "OPEN_PO") == {
        "open_po",
        "invoiced_not_received",
        "orphan_gr_cancel",
        "vendor_V3",
        "vendor_V4",
    }


def test_gr_not_invoiced_excludes_consignment(con):
    assert found(con, "GR_NOT_INVOICED") == {"gr_not_invoiced", "stale", "orphan_clearing"}


def test_invoiced_not_received(con):
    assert found(con, "INVOICED_NOT_RECEIVED") == {"invoiced_not_received"}


def test_open_ap_item_counts_clearings_before_cutover_only(con):
    assert found(con, "OPEN_AP_ITEM") == {
        "invoiced_not_received",
        "open_ap",
        "cleared_after_cutover",
    }


def test_stale_po_skips_completed_consignment(con):
    assert found(con, "STALE_PO") == {"stale"}


def test_orphan_gr_cancel(con):
    assert found(con, "ORPHAN_GR_CANCEL") == {"orphan_gr_cancel"}


def test_orphan_clearing(con):
    assert found(con, "ORPHAN_CLEARING") == {"orphan_clearing"}


def test_activity_after_delete_ignores_reactivated_items(con):
    assert found(con, "ACTIVITY_AFTER_DELETE") == {"deleted_then_posted"}


def test_items_created_after_cutover_are_ignored(con):
    rows = findings(con, Params(CUTOVER)).fetchall()
    assert not any(r[2].startswith("created_after_cutover") for r in rows)


def test_duplicate_vendor_names_normalise_case_and_spaces(con):
    rows = [r for r in findings(con, Params(CUTOVER)).fetchall() if r[0] == "BP_DUPLICATE_NAME"]
    assert {(r[2], tuple(r[5])) for r in rows} == {("V1", ("V3",)), ("V3", ("V1",))}


def test_missing_vendor_name(con):
    assert found(con, "BP_MISSING_NAME") == {"V4"}


def test_inactive_vendor(con):
    assert found(con, "BP_INACTIVE") == {"V2"}


def test_every_finding_type_has_a_test_case(con):
    rows = findings(con, Params(CUTOVER)).fetchall()
    assert {r[0] for r in rows} == set(FINDINGS)
