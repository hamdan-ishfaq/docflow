"""Write the web app's seed file from the built DuckDB sample.

Run, after loading the sample and running dbt build (see .github/workflows/ci.yml):
    uv run python -m docflow.webexport           # write the file
    uv run python -m docflow.webexport --check   # fail if the committed file is stale

The seed holds the sample items, their events, flags, evidence and config advice,
plus the full-data KPIs parsed from eval/results. It carries no amounts.
"""

import argparse
import gzip
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import duckdb

from docflow.paths import DB_PATH, DUCKDB_CONFIG, ROOT

OUT = ROOT / "web" / "seed" / "seed.json.gz"
RULES_MD = ROOT / "eval" / "results" / "rules.md"

ITEMS_SQL = """
with ev as (
    select case_id,
           count(*) as event_count,
           min(event_ts) filter (where event_class in ('ir', 'subsequent_ir')) as invoiced_at,
           min(event_ts) filter (where event_class = 'block_release') as released_at
    from stg_p2p_events group by case_id
)
select m.case_id, m.ebeln, m.ebelp, m.company, m.vendor, m.vendor_name, m.spend_area, m.month,
       m.flow, m.status, m.reason_code, m.flag_codes, m.is_touchless, m.invoice_to_clear_days,
       strftime(ev.invoiced_at, '%Y-%m-%dT%H:%M:%SZ') as invoiced_at,
       case when ev.released_at >= ev.invoiced_at
            then round(date_diff('minute', ev.invoiced_at, ev.released_at) / 1440.0, 1)
       end as blocked_days,
       ev.event_count
from mart_items m join ev using (case_id)
order by m.case_id
"""

EVENTS_SQL = """
select event_id, case_id, event_seq, strftime(event_ts, '%Y-%m-%dT%H:%M:%SZ') as ts,
       activity, event_class, coalesce(sap_transaction, '') as tx,
       coalesce(user_id, '') as user_id, user_kind, is_suspect_ts
from stg_p2p_events
order by case_id, event_ts, event_seq, event_id
"""

# One row per (item, event, code), the same union that docflow.trace highlights.
EVIDENCE_SQL = """
select distinct case_id, event_id, code from (
    select case_id, unnest(evidence_event_ids) as event_id, reason_code as code
    from item_status where status = 'EXCEPTION'
    union all
    select case_id, unnest(evidence_event_ids), code from item_flags
)
order by case_id, event_id, code
"""

FLAGS_SQL = "select case_id, code, kind from item_flags order by case_id, code"

ADVICE_SQL = """
select spend_area, flow, items, blocked_items, round(median_days_blocked, 1) as median_days_blocked,
       paid_before_gr, block_rate_pct, tolerance_advice, gr_iv_advice
from mart_config_advice order by spend_area, flow
"""


def table(con: duckdb.DuckDBPyConnection, sql: str) -> dict[str, Any]:
    cur = con.execute(sql)
    return {"columns": [d[0] for d in cur.description], "rows": [list(r) for r in cur.fetchall()]}


def full_data_kpis(markdown: str) -> dict[str, Any]:
    """Read the published full-data figures. Fails loudly if the report changes shape."""

    def find(pattern: str) -> str:
        match = re.search(pattern, markdown)
        if match is None:
            raise ValueError(f"eval/results/rules.md no longer matches {pattern!r}")
        return match.group(1).replace(",", "")

    reasons = re.findall(
        r"^\| (CLEAN|EXCEPTION|OPEN|CLOSED) \| (\w+) \| ([\d,]+) \| ([\d.]+) \|$",
        markdown,
        re.MULTILINE,
    )
    if not reasons:
        raise ValueError("no status reason table in eval/results/rules.md")
    # The median table has its own heading; the status table also names these reasons.
    medians = markdown.partition("### Median days from invoice to clearing by reason code")[2]

    def median_of(reason: str) -> float:
        match = re.search(rf"^\| {reason} \| [\d,]+ \| ([\d.]+) \|$", medians, re.MULTILINE)
        if match is None:
            raise ValueError(f"no median for {reason} in eval/results/rules.md")
        return float(match.group(1))

    return {
        "source": "eval/results/rules.md",
        "items": int(find(r"Items with a status: \*\*([\d,]+) of")),
        "firstPassMatchPct": float(find(r"First-pass match rate[^*]*\*\*([\d.]+)%\*\*")),
        "touchlessPct": float(find(r"Touchless rate[^*]*\*\*([\d.]+)%\*\*")),
        "medianDaysToClear": float(find(r"over items that have both: \*\*([\d.]+)\*\*")),
        "medianDaysBlocked": median_of("BLOCKED_THEN_RELEASED"),
        "medianDaysMatched": median_of("MATCHED"),
        "reasons": [
            {"status": s, "reason": r, "items": int(n.replace(",", "")), "sharePct": float(p)}
            for s, r, n, p in reasons
        ],
    }


def guided_case(items: dict[str, Any]) -> str:
    """A typical blocked invoice, chosen by rule so it is not hand picked.

    Packaging, invoice after the goods receipt, no control flags, a short history,
    and the wait closest to the median wait of such items.
    """
    rows = [dict(zip(items["columns"], r, strict=True)) for r in items["rows"]]
    pool = [
        r
        for r in rows
        if r["reason_code"] == "BLOCKED_THEN_RELEASED"
        and r["flow"] == "3-way match, invoice before GR"
        and r["spend_area"] == "Packaging"
        and r["flag_codes"] == ["BLOCKED_THEN_RELEASED"]
        and r["blocked_days"] is not None
        and r["event_count"] == 6
    ]
    if not pool:
        raise ValueError("no item fits the guided run")
    middle = statistics.median(r["blocked_days"] for r in pool)
    best = min(pool, key=lambda r: (abs(r["blocked_days"] - middle), r["case_id"]))
    return str(best["case_id"])


def export(con: duckdb.DuckDBPyConnection, markdown: str) -> dict[str, Any]:
    con.execute("set TimeZone = 'UTC'")
    items = table(con, ITEMS_SQL)
    return {
        "items": items,
        "events": table(con, EVENTS_SQL),
        "evidence": table(con, EVIDENCE_SQL),
        "flags": table(con, FLAGS_SQL),
        "advice": table(con, ADVICE_SQL),
        "guidedCaseId": guided_case(items),
        "fullData": full_data_kpis(markdown),
    }


def write(seed: dict[str, Any], out: Path = OUT) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(seed, separators=(",", ":"), ensure_ascii=False).encode()
    # mtime=0 keeps the file byte-identical when the data has not changed.
    out.write_bytes(gzip.compress(payload, mtime=0))
    return out.stat().st_size


def differences(seed: dict[str, Any], committed: Path = OUT) -> list[str]:
    """What the committed seed says differently from this export, one line per part.

    The web app and its tool server answer from the committed file, so a rule or
    model change that is not exported would leave them giving the old answers.
    Content is compared, not bytes: compression differs between zlib versions.
    """
    old = json.loads(gzip.decompress(committed.read_bytes()))
    new = json.loads(json.dumps(seed))
    found = []
    for key in sorted(old.keys() | new.keys()):
        was, now = old.get(key), new.get(key)
        if was == now:
            continue
        if not (isinstance(was, dict) and isinstance(now, dict) and "rows" in now):
            found.append(f"{key}: the value differs")
        elif was.get("columns") != now["columns"]:
            found.append(f"{key}: the columns differ")
        else:
            # Rows as text, so that repeated rows are counted and lists can be compared.
            before = Counter(json.dumps(r) for r in was["rows"])
            after = Counter(json.dumps(r) for r in now["rows"])
            gone, added = (before - after).total(), (after - before).total()
            if gone or added:
                found.append(f"{key}: {gone} rows only in the file, {added} only in the build")
            else:
                found.append(f"{key}: the same rows in another order")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write or check the web app's seed file.")
    parser.add_argument("--check", action="store_true", help="compare, do not write")
    args = parser.parse_args(argv)
    with duckdb.connect(str(DB_PATH), read_only=True, config=DUCKDB_CONFIG) as con:
        seed = export(con, RULES_MD.read_text())
    if args.check:
        stale = differences(seed, OUT)
        for line in stale:
            print(line, file=sys.stderr)
        if stale:
            print(f"{OUT} is stale: run `python -m docflow.webexport`", file=sys.stderr)
            return 1
        print(f"{OUT} is in step with the build")
        return 0
    size = write(seed)
    print(
        f"items={len(seed['items']['rows'])} events={len(seed['events']['rows'])} "
        f"guided={seed['guidedCaseId']} bytes={size} -> {OUT}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
