import gzip
import json
from copy import deepcopy

import pytest

from docflow.webexport import OUT, RULES_MD, differences, full_data_kpis, write


def test_full_data_kpis_come_from_the_published_report():
    kpis = full_data_kpis(RULES_MD.read_text())
    assert kpis["source"] == "eval/results/rules.md"
    assert kpis["items"] == sum(r["items"] for r in kpis["reasons"])
    # From the median-days table, not the status table that repeats the reason names.
    assert (kpis["medianDaysBlocked"], kpis["medianDaysMatched"]) == (50.8, 38.8)


def test_a_changed_report_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        full_data_kpis("# Rule results")


def test_the_seed_check_compares_content_and_names_what_changed(tmp_path):
    seed = json.loads(gzip.decompress(OUT.read_bytes()))
    out = tmp_path / "seed.json.gz"
    write(seed, out)
    assert differences(seed, out) == []

    changed = deepcopy(seed)
    columns = changed["items"]["columns"]
    changed["items"]["rows"][0][columns.index("status")] = "EXCEPTION"
    del changed["events"]["rows"][-1]
    assert differences(changed, out) == [
        "events: 1 rows only in the file, 0 only in the build",
        "items: 1 rows only in the file, 1 only in the build",
    ]
