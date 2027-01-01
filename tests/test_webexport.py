import pytest

from docflow.webexport import RULES_MD, full_data_kpis


def test_full_data_kpis_come_from_the_published_report():
    kpis = full_data_kpis(RULES_MD.read_text())
    assert kpis["source"] == "eval/results/rules.md"
    assert kpis["items"] == sum(r["items"] for r in kpis["reasons"])
    # From the median-days table, not the status table that repeats the reason names.
    assert (kpis["medianDaysBlocked"], kpis["medianDaysMatched"]) == (50.8, 38.8)


def test_a_changed_report_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        full_data_kpis("# Rule results")
