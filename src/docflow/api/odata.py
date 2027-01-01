"""Read-only endpoints shaped like the S/4HANA purchase-order OData V2 service.

Entity and field names follow API_PURCHASEORDER_PROCESS_SRV (A_PurchaseOrder,
A_PurchaseOrderItem). DocFlow's own results are exposed as YY1_ fields, the
prefix S/4HANA uses for custom fields. This is a subset that follows the
pattern, not a full OData implementation:

    $filter   Field op value [and Field op value ...], op in eq ne gt ge lt le;
              values are 'text', numbers, true/false or datetime'YYYY-MM-DDThh:mm:ss'
    $select   comma-separated fields       $orderby  Field [asc|desc]
    $top      at most 1000                 $skip     offset
    $inlinecount=allpages adds __count
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any

import duckdb
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from docflow.api.db import cursor, rows

router = APIRouter(prefix="/odata", tags=["odata"])
Cursor = Annotated[duckdb.DuckDBPyConnection, Depends(cursor)]


@dataclass(frozen=True)
class EntitySet:
    name: str  # entity type, e.g. A_PurchaseOrder
    source: str  # SQL relation
    fields: dict[str, str]  # OData field -> SQL expression
    key: tuple[str, ...]


PURCHASE_ORDER = EntitySet(
    "A_PurchaseOrder",
    "ekko h left join lfa1 v on v.lifnr = h.lifnr",
    {
        "PurchaseOrder": "h.ebeln",
        "CompanyCode": "h.bukrs",
        "PurchaseOrderType": "h.bsart",
        "Supplier": "h.lifnr",
        "SupplierName": "v.name1",
        "CreationDate": "h.aedat",
        "CreatedByUser": "h.ernam",
        "YY1_ItemCount": "h.item_count",
    },
    ("PurchaseOrder",),
)

PURCHASE_ORDER_ITEM = EntitySet(
    "A_PurchaseOrderItem",
    "ekpo p join item_status s using (case_id)",
    {
        "PurchaseOrder": "p.ebeln",
        "PurchaseOrderItem": "p.ebelp",
        "PurchaseOrderItemCategory": "p.pstyp",
        "MaterialGroup": "p.matkl",
        "GoodsReceiptIsExpected": "coalesce(p.wepos, false)",
        "InvoiceIsGoodsReceiptBased": "coalesce(p.webre, false)",
        "PurchasingDocumentDeletionCode": "coalesce(p.loekz, '')",
        "YY1_MatchFlow": "p.match_flow",
        "YY1_MatchStatus": "s.status",
        "YY1_ReasonCode": "s.reason_code",
    },
    ("PurchaseOrder", "PurchaseOrderItem"),
)

_TERM = re.compile(
    r"\s*(?P<field>[A-Za-z_][A-Za-z0-9_]*)\s+(?P<op>eq|ne|gt|ge|lt|le)\s+"
    r"(?P<value>'(?:[^']|'')*'|datetime'[^']+'|-?\d+(?:\.\d+)?|true|false)\s*$"
)
_OPS = {"eq": "=", "ne": "<>", "gt": ">", "ge": ">=", "lt": "<", "le": "<="}


def _value(raw: str) -> object:
    if raw.startswith("datetime'"):
        return datetime.fromisoformat(raw[len("datetime'") : -1])
    if raw.startswith("'"):
        return raw[1:-1].replace("''", "'")
    if raw in ("true", "false"):
        return raw == "true"
    return float(raw) if "." in raw else int(raw)


def parse_filter(expr: str, entity: EntitySet) -> tuple[str, list[object]]:
    """Turn `$filter` into a WHERE clause. Fields are looked up, values are bound."""
    clauses, params = [], []
    for term in re.split(r"\s+and\s+", expr.strip()):
        m = _TERM.match(term)
        if not m:
            raise HTTPException(400, f"unsupported $filter term: {term!r}")
        field = m["field"]
        if field not in entity.fields:
            raise HTTPException(400, f"unknown field {field!r} on {entity.name}")
        clauses.append(f"{entity.fields[field]} {_OPS[m['op']]} ?")
        params.append(_value(m["value"]))
    return " and ".join(clauses), params


def _query(
    cur: duckdb.DuckDBPyConnection,
    request: Request,
    entity: EntitySet,
    filter_: str | None,
    select: str | None,
    orderby: str | None,
    top: int,
    skip: int,
    inlinecount: str | None,
) -> dict[str, Any]:
    fields = list(entity.fields)
    if select:
        fields = [f.strip() for f in select.split(",") if f.strip()]
        unknown = [f for f in fields if f not in entity.fields]
        if unknown:
            raise HTTPException(400, f"unknown $select fields: {', '.join(unknown)}")
    where, params = parse_filter(filter_, entity) if filter_ else ("true", [])
    order = ", ".join(entity.fields[k] for k in entity.key)
    if orderby:
        m = re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)(?:\s+(asc|desc))?\s*", orderby)
        if not m or m[1] not in entity.fields:
            raise HTTPException(400, f"unsupported $orderby: {orderby!r}")
        order = f"{entity.fields[m[1]]} {m[2] or 'asc'}, {order}"
    cols = ", ".join(f'{entity.fields[f]} as "{f}"' for f in fields)
    results = rows(
        cur,
        f"select {cols} from {entity.source} where {where} order by {order} limit ? offset ?",
        [*params, top, skip],
    )
    base = str(request.base_url).rstrip("/") + router.prefix
    path = entity.name.removeprefix("A_")
    for r in results:
        for k, v in r.items():
            if hasattr(v, "isoformat"):
                r[k] = v.isoformat()
        meta: dict[str, str] = {"type": f"API_PURCHASEORDER_PROCESS_SRV.{entity.name}Type"}
        if all(k in r for k in entity.key):
            keys = ",".join(f"{k}='{r[k]}'" for k in entity.key)
            meta["uri"] = f"{base}/{path}({keys})"
        r["__metadata"] = meta
    body: dict[str, Any] = {"results": results}
    if inlinecount == "allpages":
        [count] = rows(cur, f"select count(*) as n from {entity.source} where {where}", params)
        body["__count"] = str(count["n"])
    return {"d": body}


def _route(entity: EntitySet, path: str) -> None:
    def handler(
        cur: Cursor,
        request: Request,
        filter_: Annotated[str | None, Query(alias="$filter")] = None,
        select: Annotated[str | None, Query(alias="$select")] = None,
        orderby: Annotated[str | None, Query(alias="$orderby")] = None,
        top: Annotated[int, Query(alias="$top", ge=1, le=1000)] = 100,
        skip: Annotated[int, Query(alias="$skip", ge=0)] = 0,
        inlinecount: Annotated[str | None, Query(alias="$inlinecount")] = None,
    ) -> dict[str, Any]:
        return _query(cur, request, entity, filter_, select, orderby, top, skip, inlinecount)

    handler.__doc__ = f"{entity.name}: OData V2 style query (subset)."
    router.add_api_route(f"/{path}", handler, methods=["GET"], name=entity.name)


_route(PURCHASE_ORDER, "PurchaseOrder")
_route(PURCHASE_ORDER_ITEM, "PurchaseOrderItem")
