import duckdb

from docflow.trace import events, evidence, flags, item_header, trace

CASE = "4500000001_00010"


def make_db(event_rows: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("set TimeZone = 'UTC'")
    con.execute(
        "create table stg_p2p_events as select event_id, case_id, event_seq, activity,"
        " sap_transaction, event_ts::timestamptz as event_ts, user_id, user_kind from (values "
        + event_rows
        + ") t(event_id, case_id, event_seq, activity, sap_transaction,"
        " event_ts, user_id, user_kind)"
    )
    con.execute(
        "create table mart_items as select '4500000001_00010' case_id, '4500000001' ebeln,"
        " '00010' ebelp, 'Acme GmbH' vendor_name, 'IT' spend_area, '3-way match' flow,"
        " 'EXCEPTION' status, 'BLOCKED_THEN_RELEASED' reason_code"
    )
    con.execute(
        "create table item_status as select '4500000001_00010' case_id,"
        " 'BLOCKED_THEN_RELEASED' reason_code, [3]::bigint[] evidence_event_ids"
    )
    con.execute(
        "create table item_flags as select * from (values"
        " ('4500000001_00010','BLOCKED_THEN_RELEASED','match',[3]::bigint[]),"
        " ('4500000001_00010','SOD_CREATE_RECEIVE','control',[2]::bigint[]))"
        " t(case_id, code, kind, evidence_event_ids)"
    )
    return con


C = "'4500000001_00010'"
EVENTS = ", ".join(
    [
        f"(3,{C},3,'Remove Payment Block','MRBR','2018-01-03 09:14:00+00','user_006','human')",
        f"(2,{C},2,'Record Goods Receipt','MIGO','2018-01-01 08:00:00+00','user_002','human')",
        f"(1,{C},1,'Create PO Item','ME21N','2018-01-01 08:00:00+00','user_001','human')",
        "(9,'other_00010',1,'Create PO Item','ME21N','2018-01-01 08:00:00+00','u9','human')",
    ]
)


def test_events_put_po_creation_first_when_a_gr_shares_its_minute():
    con = make_db(EVENTS)

    rows = events(con, CASE)

    assert [r[0] for r in rows] == [1, 2, 3]
    assert all(r[0] != 9 for r in rows)


def test_evidence_and_flags_mark_the_release_event():
    con = make_db(EVENTS)

    assert evidence(con, CASE) == {3: ["BLOCKED_THEN_RELEASED"], 2: ["SOD_CREATE_RECEIVE"]}
    assert flags(con, CASE) == [
        ("BLOCKED_THEN_RELEASED", "match"),
        ("SOD_CREATE_RECEIVE", "control"),
    ]


def test_trace_prints_header_marker_and_flags():
    con = make_db(EVENTS)

    header = item_header(con, "4500000001", "00010")
    assert header is not None
    assert header["status"] == "EXCEPTION"
    assert header["reason_code"] == "BLOCKED_THEN_RELEASED"

    lines = trace(con, "4500000001", "00010")
    text = "\n".join(lines)

    assert "Acme GmbH" in lines[0]
    assert "Status: EXCEPTION  Reason: BLOCKED_THEN_RELEASED" in text
    release = next(line for line in lines if "Remove Payment Block" in line)
    assert release.startswith("2018-01-03 09:14  MRBR")
    assert release.endswith("<- BLOCKED_THEN_RELEASED")
    receipt = next(line for line in lines if "Record Goods Receipt" in line)
    assert receipt.endswith("<- SOD_CREATE_RECEIVE")
    assert lines.index(next(x for x in lines if "Create PO" in x)) < lines.index(receipt)
    assert lines[-2:] == ["  BLOCKED_THEN_RELEASED (match)", "  SOD_CREATE_RECEIVE (control)"]


def test_unknown_item_returns_nothing():
    con = make_db(EVENTS)

    assert trace(con, "4500000001", "00020") == []
    assert item_header(con, "4500000001", "00020") is None


def test_item_missing_from_mart_prints_events_only():
    con = make_db(EVENTS)
    con.execute("delete from mart_items")

    lines = trace(con, "4500000001", "00010")

    assert "not in mart_items" in lines[0]
    assert any("Remove Payment Block" in line for line in lines)
