"""OData-style endpoints against the 5,000-item sample."""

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


def get(client, entity, **params):
    res = client.get(f"/odata/{entity}", params={f"${k}": v for k, v in params.items()})
    return res


def test_items_use_s4hana_field_names_and_v2_envelope(client):
    body = get(client, "PurchaseOrderItem", top=2).json()
    first = body["d"]["results"][0]
    assert {
        "PurchaseOrder",
        "PurchaseOrderItem",
        "InvoiceIsGoodsReceiptBased",
        "YY1_MatchStatus",
    } <= set(first)
    assert first["__metadata"]["uri"].endswith(
        f"/odata/PurchaseOrderItem(PurchaseOrder='{first['PurchaseOrder']}',"
        f"PurchaseOrderItem='{first['PurchaseOrderItem']}')"
    )


def test_filter_select_and_count(client):
    body = get(
        client,
        "PurchaseOrderItem",
        filter="YY1_MatchStatus eq 'EXCEPTION' and InvoiceIsGoodsReceiptBased eq true",
        select="PurchaseOrder,YY1_ReasonCode",
        inlinecount="allpages",
        top=5,
    ).json()["d"]
    assert int(body["__count"]) > 0
    assert all(set(r) == {"PurchaseOrder", "YY1_ReasonCode", "__metadata"} for r in body["results"])


def test_paging_does_not_overlap(client):
    a = get(client, "PurchaseOrder", top=3, select="PurchaseOrder").json()["d"]["results"]
    b = get(client, "PurchaseOrder", top=3, skip=3, select="PurchaseOrder").json()["d"]["results"]
    assert not {r["PurchaseOrder"] for r in a} & {r["PurchaseOrder"] for r in b}


def test_datetime_filter_and_orderby(client):
    rows = get(
        client,
        "PurchaseOrder",
        filter="CreationDate ge datetime'2018-06-01T00:00:00'",
        orderby="CreationDate desc",
        top=10,
    ).json()["d"]["results"]
    dates = [r["CreationDate"] for r in rows]
    assert dates == sorted(dates, reverse=True) and min(dates) >= "2018-06-01"


def test_quotes_in_values_are_bound_not_injected(client):
    res = get(client, "PurchaseOrder", filter="Supplier eq 'x'' or ''1''=''1'")
    assert res.status_code == 200 and res.json()["d"]["results"] == []


@pytest.mark.parametrize(
    "params",
    [
        {"filter": "Nope eq 'x'"},
        {"filter": "Supplier like 'x'"},
        {"filter": "Supplier eq 'x'; drop table ekko"},
        {"select": "PurchaseOrder,Nope"},
        {"orderby": "CreationDate; drop"},
    ],
)
def test_bad_queries_are_rejected(client, params):
    assert get(client, "PurchaseOrder", **params).status_code == 400
