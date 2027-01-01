"""Run the migration readiness checks and write the report.

Run: uv run python -m docflow.migration [--cutover 2019-01-01] [--inactive-months 6]
Writes the mig_findings table and reports/migration_<date>.md and .csv.
"""

import argparse
from datetime import date

import duckdb

from docflow.migration.checks import FINDINGS, Params, findings
from docflow.migration.report import render
from docflow.paths import DB_PATH, DUCKDB_CONFIG, ROOT

DEFAULT_CUTOVER = date(2019, 1, 1)  # start of a fiscal year, the usual go-live; see D-009


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cutover", type=date.fromisoformat, default=DEFAULT_CUTOVER)
    parser.add_argument("--inactive-months", type=int, default=6)
    args = parser.parse_args()
    params = Params(args.cutover, args.inactive_months)

    out_dir = ROOT / "reports"
    out_dir.mkdir(exist_ok=True)
    stem = out_dir / f"migration_{params.cutover:%Y-%m-%d}"
    with duckdb.connect(str(DB_PATH), config=DUCKDB_CONFIG) as con:
        con.execute("set TimeZone = 'UTC'")
        findings(con, params).to_table("mig_findings_new")
        con.execute(
            "create or replace table mig_findings as select *, $cutover::date as cutover_date "
            "from mig_findings_new order by finding, object_key",
            {"cutover": params.cutover},
        )
        con.execute("drop table mig_findings_new")
        con.execute(f"copy mig_findings to '{stem}.csv' (header)")
        counts = dict(
            con.execute("select finding, count(*) from mig_findings group by 1").fetchall()
        )
        examples = {
            code: [
                r[0]
                for r in con.execute(
                    "select object_key from mig_findings where finding = ? "
                    "order by hash(object_key) limit 3",
                    [code],
                ).fetchall()
            ]
            for code in FINDINGS
        }
    stem.with_suffix(".md").write_text(render(params, counts, examples))
    total = sum(counts.values())
    print(f"{total:,} findings as of {params.cutover} -> {stem}.md, {stem}.csv, table mig_findings")
    for code in FINDINGS:
        print(f"  {code:<22} {counts.get(code, 0):>7,}")


if __name__ == "__main__":
    main()
