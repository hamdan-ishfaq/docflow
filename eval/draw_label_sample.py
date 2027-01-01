"""Draw the 200-item stratified sample for hand labelling (50 per match flow).

Run once: uv run python eval/draw_label_sample.py
Writes eval/labels.csv (labels empty) and eval/labelling_sheet.md (raw events
only). The sheet never shows the rules' answer, so labelling stays blind.
Rerunning refuses to overwrite labels that have been filled in.
"""

import csv
import sys

from common import EVAL_DIR, connect

PER_FLOW = 50
MAX_EVENTS_SHOWN = 80
LABELS = EVAL_DIR / "labels.csv"
SHEET = EVAL_DIR / "labelling_sheet.md"
FIELDS = ["case_id", "match_flow", "label_status", "label_reason", "notes"]


def main() -> int:
    if LABELS.exists():
        with LABELS.open() as f:
            if any(row["label_status"].strip() for row in csv.DictReader(f)):
                print(f"{LABELS} already has labels; not overwriting.")
                return 1
    con = connect()
    picks = con.execute(
        f"""
        select case_id, match_flow from (
            select case_id, match_flow,
                   row_number() over (partition by match_flow order by hash(case_id || 'label'))
                       as rn
            from ekpo)
        where rn <= {PER_FLOW} order by match_flow, case_id
        """
    ).fetchall()
    with LABELS.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for case_id, flow in picks:
            w.writerow({"case_id": case_id, "match_flow": flow})

    out = [
        "# Labelling sheet (blind)",
        "",
        "Label each item in `labels.csv` from its events below, using the definitions in",
        "`eval/LABELLING.md`. Do not look at `item_status` until every row is labelled.",
        "",
    ]
    for case_id, flow in picks:
        head = con.execute(
            "select value_basis, coalesce(loekz, '') from ekpo where case_id = ?", [case_id]
        ).fetchall()[0]
        events = con.execute(
            """
            select event_id, strftime(event_ts, '%Y-%m-%d %H:%M'), event_class, user_id,
                   user_kind, net_worth_eur
            from stg_p2p_events where case_id = ? order by event_seq
            """,
            [case_id],
        ).fetchall()
        out += [
            f"## {case_id}",
            "",
            f"Flow: {flow} · value basis: {head[0]} · deleted flag: {head[1] or 'no'}",
            "",
            "| event | time (UTC) | class | user | kind | value |",
            "|---|---|---|---|---|---|",
        ]
        out += [
            f"| {e[0]} | {e[1]} | {e[2]} | {e[3]} | {e[4]} | {e[5]} |"
            for e in events[:MAX_EVENTS_SHOWN]
        ]
        if len(events) > MAX_EVENTS_SHOWN:
            out.append(f"\n{len(events) - MAX_EVENTS_SHOWN} more events not shown.")
        out.append("")
    SHEET.write_text("\n".join(out))
    print(f"{len(picks)} items written to {LABELS} and {SHEET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
