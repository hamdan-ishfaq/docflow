from datetime import UTC, datetime

import duckdb

from docflow.trace import trace


def test_trace_orders_po_history_and_clearing_by_time():
    con = duckdb.connect()
    con.execute("set TimeZone = 'UTC'")
    con.execute(
        "create table ekpo as select '4500000001' ebeln, '00010' ebelp,"
        " timestamptz '2018-01-01 08:00:00+00' created_at, 'user_1' created_by"
    )
    con.execute(
        "create table ekbe as select * from (values"
        " ('4500000001','00010','2','S', timestamptz '2018-01-03 08:00:00+00','ir',11,'user_3'),"
        " ('4500000001','00010','1','S', timestamptz '2018-01-02 08:00:00+00','gr',10,'user_2'))"
        " t(ebeln, ebelp, vgabe, shkzg, posted_at, event_class, belnr, ernam)"
    )
    con.execute(
        "create table acdoca as select '4500000001' ebeln, '00010' ebelp,"
        " date '2018-01-10' augdt, 12 augbl"
    )

    rows = trace(con, "4500000001", "00010")

    assert [r[0] for r in rows] == ["EKPO", "EKBE 1S", "EKBE 2S", "ACDOCA"]
    assert rows[-1][1] == datetime(2018, 1, 10, tzinfo=UTC)
    assert trace(con, "4500000001", "00020") == []


def test_trace_puts_po_creation_first_when_a_gr_shares_its_minute():
    con = duckdb.connect()
    con.execute("set TimeZone = 'UTC'")
    con.execute(
        "create table ekpo as select '4500000001' ebeln, '00010' ebelp,"
        " timestamptz '2018-01-01 08:00:00+00' created_at, 'user_1' created_by"
    )
    con.execute(
        "create table ekbe as select * from (values"
        " ('4500000001','00010','1','S', timestamptz '2018-01-01 08:00:00+00','gr',11,'b'),"
        " ('4500000001','00010','1','S', timestamptz '2018-01-01 08:00:00+00','gr',10,'b'))"
        " t(ebeln, ebelp, vgabe, shkzg, posted_at, event_class, belnr, ernam)"
    )
    con.execute("create table acdoca (ebeln varchar, ebelp varchar, augdt date, augbl bigint)")

    rows = trace(con, "4500000001", "00010")

    assert [r[0] for r in rows] == ["EKPO", "EKBE 1S", "EKBE 1S"]
    assert [r[2] for r in rows[1:]] == ["gr doc 10 by b", "gr doc 11 by b"]
