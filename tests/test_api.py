"""API tests against the 5,000-item sample, built once per run by the sample_db fixture."""

import pytest
from fastapi.testclient import TestClient

from docflow import paths
from docflow.api import db
from docflow.api.app import app


@pytest.fixture(scope="module")
def client(sample_db):
    original = paths.DB_PATH
    paths.DB_PATH = sample_db
    db.reset()
    yield TestClient(app)
    paths.DB_PATH = original
    db.reset()


def test_kpis_cover_every_sample_item(client):
    k = client.get("/kpis").json()
    assert k["items"] == 5000
    assert 0 < k["first_pass_match_rate"] < 100
    assert 0 < k["touchless_rate"] < 100
    assert k["invoice_to_clear_days_median"] > 0
    assert k["clean"] + k["exceptions"] + k["open"] + k["closed"] == k["items"]


def test_kpis_respect_filters(client):
    all_items = client.get("/kpis").json()["items"]
    one_flow = client.get("/kpis", params={"flow": "2-way match"}).json()["items"]
    assert one_flow == 300 < all_items


def test_bad_month_is_rejected(client):
    assert client.get("/kpis", params={"month": "2018-1"}).status_code == 422


def test_exceptions_by_reason_add_up_to_exception_count(client):
    total = client.get("/kpis").json()["exceptions"]
    by_reason = client.get("/exceptions", params={"by": "reason", "limit": 100}).json()
    assert sum(r["items"] for r in by_reason) == total


def test_top_vendors_by_exceptions_are_sorted(client):
    top = client.get("/exceptions", params={"by": "vendor", "limit": 10}).json()
    counts = [r["items"] for r in top]
    assert counts == sorted(counts, reverse=True) and len(top) <= 10
    assert all(r["label"].startswith("vendor_") for r in top)


def test_control_flags_grouped_by_code(client):
    controls = client.get("/exceptions", params={"by": "reason", "kind": "control"}).json()
    assert {r["key"] for r in controls} <= {
        "RETRO_PO",
        "SOD_CREATE_RECEIVE",
        "SOD_CREATE_INVOICE",
        "CHANGE_AFTER_GR",
        "CHANGE_AFTER_IR",
    }


def test_unknown_group_is_rejected(client):
    assert client.get("/exceptions", params={"by": "drop table"}).status_code == 422


def test_drill_down_highlights_the_evidence(client):
    page = client.get("/items", params={"status": "EXCEPTION", "limit": 1}).json()
    assert page["total"] > 0
    case_id = page["items"][0]["case_id"]

    detail = client.get(f"/items/{case_id}").json()

    assert detail["status"] == "EXCEPTION"
    highlighted = [e for e in detail["events"] if detail["reason_code"] in e["evidence_for"]]
    assert {e["event_id"] for e in highlighted} == set(detail["status_evidence"])


def test_unknown_item_is_404(client):
    assert client.get("/items/nope").status_code == 404


def test_migration_summary_and_page(client):
    body = client.get("/migration", params={"finding": "OPEN_PO", "limit": 5}).json()
    assert any(s["finding"] == "OPEN_PO" for s in body["summary"])
    assert body["findings"] and all(f["finding"] == "OPEN_PO" for f in body["findings"])
    assert all(s["area"] and s["meaning"] for s in body["summary"])
    assert len(body["summary"]) == 11  # zero-count findings are listed too


def test_filter_values(client):
    values = client.get("/filters").json()
    assert len(values["flow"]) == 4 and "BLOCKED_THEN_RELEASED" in values["code"]
