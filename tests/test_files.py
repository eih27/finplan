import shutil

import openpyxl
import pytest

from src.data.load import year
from src.model.engine import LEVERS, SCENARIOS, checks, outlook, total
from src.reports.quarterly import AVAILABLE, pdf, summary, watch
from src.reports.workbook import PATH, calculated
from src.validation import run_all


def test_every_check_passes():
    t = run_all()
    assert len(t) == 20 and (t["Result"] == "PASS").all()


def test_saved_workbook_has_no_errors():
    wb = openpyxl.load_workbook(PATH, data_only=True)
    bad = [f"{ws.title}!{c.coordinate}" for ws in wb for r in ws.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith("#")]
    live = sum(isinstance(c.value, str) and c.value.startswith("=") for ws in openpyxl.load_workbook(PATH) for r in ws.iter_rows() for c in r)
    assert not bad and live > 1400


@pytest.mark.skipif(not shutil.which("soffice"), reason="needs LibreOffice")
@pytest.mark.parametrize("name", ["Upside", "Downside", "Yours"])
def test_excel_scenarios_match_python(name, tmp_path):
    own = {k: .01 * (i + 1) for i, k in enumerate(LEVERS)}
    wb = openpyxl.load_workbook(PATH)
    wb["Scenarios"]["B4"] = name
    for i, k in enumerate(LEVERS):
        wb["Scenarios"][f"E{7 + i}"] = own[k]
    wb.save(tmp_path / "in.xlsx")
    ws = openpyxl.load_workbook(calculated(tmp_path / "in.xlsx", tmp_path / "out.xlsx"), data_only=True)["Scenarios"]
    t = total(outlook(SCENARIOS.get(name, own)).loc[year(2027)])
    assert [ws[f"B{r}"].value for r in (18, 19, 21)] == pytest.approx([t["revenue"], t["operating_income"], t["cash"]], abs=.001)


@pytest.mark.parametrize("q", AVAILABLE)
def test_report_for_every_quarter(q):
    text = " ".join(summary(q) + watch(q))
    assert "nan" not in text and "$-" not in text and pdf(q)[:4] == b"%PDF"


def test_checks_catch_a_broken_statement():
    o = outlook().copy()
    before = outlook().iloc[0]
    o.loc["2027Q2", "cash"] += 5
    o.loc["2027Q2", "total_assets"] += 5
    assert checks(o, before)["Assets = liabilities + equity"] == pytest.approx(5)
