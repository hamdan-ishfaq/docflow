"""The Power BI workbook: one named Excel table per sheet, row counts equal to the marts."""

import re
import zipfile

import duckdb

from docflow.powerbi.__main__ import TABLES, export


def test_workbook_has_one_table_per_mart(sample_db, tmp_path):
    out = tmp_path / "DocFlow.xlsx"
    counts = export(sample_db, out)
    assert list(counts) == [name for name, _ in TABLES]

    with zipfile.ZipFile(out) as z:
        tables = {}
        for f in z.namelist():
            if f.startswith("xl/tables/"):
                xml = z.read(f).decode()
                name = re.search(r' name="([^"]+)"', xml)[1]
                last_row = int(re.search(r' ref="A1:[A-Z]+(\d+)"', xml)[1])
                tables[name] = last_row - 1
    assert tables == {n: max(c, 1) for n, c in counts.items()}

    with duckdb.connect(str(sample_db), read_only=True) as con:
        [[items]] = con.execute("select count(*) from mart_items").fetchall()
        [[findings]] = con.execute("select count(*) from mig_findings").fetchall()
    assert counts["Items"] == items and counts["Migration"] == findings
    assert counts["Events"] > 0 and counts["Flags"] > 0


def test_first_pass_column_reproduces_the_kpi(sample_db, tmp_path):
    from docflow.powerbi.__main__ import TABLES

    sql = dict(TABLES)["Items"]
    with duckdb.connect(str(sample_db), read_only=True) as con:
        con.execute("create temp table names (code varchar, kind varchar, name varchar)")
        [[col_avg]] = con.execute(f'select avg("First Pass Clean") from ({sql})').fetchall()
        [[kpi]] = con.execute(
            "select avg((status = 'CLEAN')::int) from mart_items"
            " where flow <> 'Consignment' and status in ('CLEAN', 'EXCEPTION')"
        ).fetchall()
    assert col_avg == kpi
