"""DocFlow API. Reads only; every status shown comes from the rules engine.

Run: uv run uvicorn docflow.api.app:app --reload
"""

from typing import Annotated, Any, Literal

import duckdb
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from docflow.api.db import cursor, rows
from docflow.api.filters import Filters, filters
from docflow.api.odata import router as odata_router
from docflow.migration.checks import FINDINGS
from docflow.paths import ROOT

app = FastAPI(title="DocFlow", version="0.1.0", description=__doc__)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
app.include_router(odata_router)

Cursor = Annotated[duckdb.DuckDBPyConnection, Depends(cursor)]
Filtered = Annotated[Filters, Depends(filters)]

# Group-by keys the dashboard may ask for, mapped to columns (never user text in SQL).
GROUPS = {
    "reason": ("reason_code", "reason_code"),
    "vendor": ("vendor", "any_value(vendor_name)"),
    "company": ("company", "company"),
    "spend_area": ("spend_area", "spend_area"),
    "month": ("month", "month"),
    "flow": ("flow", "flow"),
}

CONTROL_CODES = (
    "RETRO_PO",
    "SOD_CREATE_RECEIVE",
    "SOD_CREATE_INVOICE",
    "CHANGE_AFTER_GR",
    "CHANGE_AFTER_IR",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/filters")
def filter_values(cur: Cursor) -> dict[str, list[Any]]:
    """Values for the dashboard's filter dropdowns."""
    out: dict[str, list[Any]] = {}
    for key, column in (
        ("company", "company"),
        ("spend_area", "spend_area"),
        ("month", "month"),
        ("flow", "flow"),
        ("reason", "reason_code"),
    ):
        out[key] = [
            r[column]
            for r in rows(
                cur,
                f"select distinct {column} from mart_items where {column} is not null order by 1",
            )
        ]
    out["code"] = [r["code"] for r in rows(cur, "select distinct code from item_flags order by 1")]
    return out


@app.get("/kpis")
def kpis(cur: Cursor, f: Filtered) -> dict[str, Any]:
    """Headline KPIs for the filtered items."""
    where, params = f.where()
    sod = ", ".join(f"'{c}'" for c in CONTROL_CODES if c.startswith("SOD"))
    [row] = rows(
        cur,
        f"""
        select
            count(*) as items,
            count(*) filter (where status = 'CLEAN') as clean,
            count(*) filter (where status = 'EXCEPTION') as exceptions,
            count(*) filter (where status = 'OPEN') as open,
            count(*) filter (where status = 'CLOSED') as closed,
            round(100.0 * count(*) filter (where status = 'CLEAN' and flow <> 'Consignment')
                  / nullif(count(*) filter (where status in ('CLEAN', 'EXCEPTION')
                                            and flow <> 'Consignment'), 0), 1)
                as first_pass_match_rate,
            round(100.0 * avg(is_touchless::int), 1) as touchless_rate,
            median(invoice_to_clear_days) as invoice_to_clear_days_median,
            round(100.0 * avg(list_contains(flag_codes, 'RETRO_PO')::int), 2) as retro_po_share,
            count(*) filter (where list_has_any(flag_codes, [{sod}])) as sod_conflicts
        from mart_items where {where}
        """,
        params,
    )
    return row


@app.get("/exceptions")
def exceptions(
    cur: Cursor,
    f: Filtered,
    by: Literal["reason", "vendor", "company", "spend_area", "month", "flow"] = "reason",
    kind: Literal["status", "control"] = "status",
    limit: int = Query(10, ge=1, le=100),
) -> list[dict[str, Any]]:
    """Exception counts grouped by one dimension.

    kind=status counts items whose status is EXCEPTION; kind=control counts items
    with any control flag (or the one named in `code`).
    """
    column, label = GROUPS[by]
    where, params = f.where()
    if kind == "status":
        cond = "status = 'EXCEPTION'"
    else:
        codes = ", ".join(f"'{c}'" for c in CONTROL_CODES)
        cond = f"list_has_any(flag_codes, [{codes}])"
    if kind == "control" and by == "reason":
        # group control flags by their own code
        return rows(
            cur,
            f"""
            select code as key, code as label, count(*) as items
            from mart_items, unnest(flag_codes) as t(code)
            where {where} and code in ({", ".join(f"'{c}'" for c in CONTROL_CODES)})
            group by 1, 2 order by items desc limit ?
            """,
            [*params, limit],
        )
    return rows(
        cur,
        f"""
        select {column} as key, {label} as label, count(*) as items
        from mart_items where {where} and {cond}
        group by {column} order by items desc, key limit ?
        """,
        [*params, limit],
    )


@app.get("/items")
def items(
    cur: Cursor,
    f: Filtered,
    status: Literal["CLEAN", "EXCEPTION", "OPEN", "CLOSED"] | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """Filtered item list for the drill-down table."""
    where, params = f.where()
    if status:
        where += " and status = ?"
        params.append(status)
    [total] = rows(cur, f"select count(*) as n from mart_items where {where}", params)
    page = rows(
        cur,
        f"""
        select case_id, ebeln, ebelp, company, vendor, vendor_name, spend_area, month, flow,
               status, reason_code, flag_codes
        from mart_items where {where}
        order by case_id limit ? offset ?
        """,
        [*params, limit, offset],
    )
    return {"total": total["n"], "items": page}


@app.get("/items/{case_id}")
def item(cur: Cursor, case_id: str) -> dict[str, Any]:
    """One item's header, status, flags and full event timeline.

    Each event lists the reason or flag codes it is evidence for, so the
    dashboard can highlight the failed check.
    """
    found = rows(cur, "select * from mart_items where case_id = ?", [case_id])
    if not found:
        raise HTTPException(404, f"no PO item {case_id}")
    head = found[0]
    status = rows(cur, "select evidence_event_ids from item_status where case_id = ?", [case_id])[0]
    flags = rows(
        cur,
        "select code, kind, evidence_event_ids from item_flags where case_id = ? order by code",
        [case_id],
    )
    evidence: dict[int, list[str]] = {}
    for event_id in status["evidence_event_ids"]:
        evidence.setdefault(event_id, []).append(head["reason_code"])
    for flag in flags:
        for event_id in flag["evidence_event_ids"]:
            codes = evidence.setdefault(event_id, [])
            if flag["code"] not in codes:
                codes.append(flag["code"])
    events = rows(
        cur,
        """
        select event_id, event_ts, activity, event_class, sap_transaction, user_id, user_kind,
               net_worth_eur as value, is_suspect_ts
        from stg_p2p_events where case_id = ? order by event_seq
        """,
        [case_id],
    )
    for e in events:
        e["evidence_for"] = evidence.get(e["event_id"], [])
    return {
        **head,
        "status_evidence": status["evidence_event_ids"],
        "flags": flags,
        "events": events,
    }


@app.get("/migration")
def migration(
    cur: Cursor,
    finding: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """Readiness findings: counts per type, and a page of findings (optionally one type)."""
    try:
        summary = rows(
            cur,
            "select finding, object_type, count(*) as count, any_value(cutover_date) as cutover "
            "from mig_findings group by 1, 2 order by 1",
        )
    except duckdb.CatalogException as exc:
        raise HTTPException(503, "run `python -m docflow.migration` first") from exc
    cutover = summary[0]["cutover"] if summary else None
    seen = {s["finding"] for s in summary}
    for code, (area, _) in FINDINGS.items():  # a check that finds nothing is a result too
        if code not in seen:
            kind = "VENDOR" if area == "Business Partner" else "PO_ITEM"
            summary.append({"finding": code, "object_type": kind, "count": 0, "cutover": cutover})
    for s in summary:
        s["area"], s["meaning"] = FINDINGS.get(s["finding"], ("", ""))
    order = list(FINDINGS)
    summary.sort(key=lambda s: order.index(s["finding"]) if s["finding"] in order else len(order))
    where, params = ("finding = ?", [finding]) if finding else ("true", [])
    page = rows(
        cur,
        f"select finding, object_type, object_key, lifnr, evidence_event_ids, related_vendors "
        f"from mig_findings where {where} order by finding, object_key limit ? offset ?",
        [*params, limit, offset],
    )
    return {"summary": summary, "findings": page}


# The built dashboard (web/dist), served last so API routes win.
_WEB = ROOT / "web" / "dist"
if _WEB.is_dir():
    app.mount("/", StaticFiles(directory=_WEB, html=True), name="web")
