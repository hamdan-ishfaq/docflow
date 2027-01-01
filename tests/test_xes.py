from datetime import UTC, datetime

import duckdb

from docflow.ingest.xes import iter_traces, load_bpi2019

XES = """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1849.2016">
  <global scope="trace"><string key="concept:name" value="UNKNOWN"/></global>
  <string key="concept:name" value="log name must not leak into traces"/>
  <trace>
    <string key="concept:name" value="4500000001_00010"/>
    <string key="Purchasing Document" value="4500000001"/>
    <string key="Item" value="00010"/>
    <boolean key="GR-Based Inv. Verif." value="true"/>
    <boolean key="Goods Receipt" value="true"/>
    <string key="Item Category" value="3-way match, invoice after GR"/>
    <event>
      <string key="concept:name" value="Create Purchase Order Item"/>
      <string key="User" value="user_001"/>
      <float key="Cumulative net worth (EUR)" value="120.5"/>
      <date key="time:timestamp" value="2018-01-02T13:53:00.000Z"/>
    </event>
    <event>
      <string key="concept:name" value="Record Goods Receipt"/>
      <string key="User" value="user_002"/>
      <float key="Cumulative net worth (EUR)" value="120.5"/>
      <date key="time:timestamp" value="2018-01-05T08:00:00.000Z"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="4500000002_00010"/>
    <event>
      <string key="concept:name" value="Create Purchase Order Item"/>
      <date key="time:timestamp" value="2018-02-01T00:00:00.000Z"/>
    </event>
  </trace>
</log>
"""


def test_iter_traces_separates_trace_and_event_attributes(tmp_path):
    path = tmp_path / "log.xes"
    path.write_text(XES, encoding="utf-8")

    first, second = list(iter_traces(path))

    assert first.attributes["concept:name"] == "4500000001_00010"
    assert first.attributes["GR-Based Inv. Verif."] is True
    assert [e["concept:name"] for e in first.events] == [
        "Create Purchase Order Item",
        "Record Goods Receipt",
    ]
    assert first.events[0]["Cumulative net worth (EUR)"] == 120.5
    assert first.events[1]["time:timestamp"] == datetime(2018, 1, 5, 8, tzinfo=UTC)
    assert len(second.events) == 1


def test_load_bpi2019_assigns_global_event_ids_in_file_order(tmp_path):
    path = tmp_path / "log.xes"
    path.write_text(XES, encoding="utf-8")
    con = duckdb.connect()

    assert load_bpi2019(path, con) == (2, 3)

    rows = con.execute(
        "select event_id, case_id, event_seq, activity from raw_p2p_events order by event_id"
    ).fetchall()
    assert rows == [
        (0, "4500000001_00010", 0, "Create Purchase Order Item"),
        (1, "4500000001_00010", 1, "Record Goods Receipt"),
        (2, "4500000002_00010", 0, "Create Purchase Order Item"),
    ]
    assert con.execute(
        "select item_category, gr_based_iv from raw_p2p_cases where item = '00010'"
    ).fetchone() == ("3-way match, invoice after GR", True)
