"""The Excel model, recalculated by LibreOffice, must equal Python in every scenario."""
import openpyxl
import pytest

from src.budgeting.plan import budget_2011
from src.reporting.excel_check import errors, largest_gap, recalculated, soffice
from src.reporting.excel_model import NAMES, build
from src.reporting.excel_scenarios import LEVER_ROW
from src.scenario_planning.scenarios import run
from src.financial_modeling.drivers import assumptions

pytestmark = [pytest.mark.usefixtures("classified"), pytest.mark.skipif(not soffice(), reason="LibreOffice not installed")]
CUSTOM = {"revenue_growth": .03, "demand": -.04, "volume": .02, "price": .05, "elasticity": -.8, "cogs": .03, "inflation": .02,
          "marketing": -.1, "hires": 3, "hire_month": 4, "opex": .05, "capex": .2}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    path = tmp_path_factory.mktemp("excel") / "model.xlsx"
    return path, build(path)


def test_sheets_and_live_formulas(built):
    wb = openpyxl.load_workbook(built[0])
    assert wb.sheetnames == list(NAMES.values()) and len(wb.sheetnames) == 18
    for name in ("Income Statement", "Balance Sheet", "Cash Flow Statement"):
        cells = [c for r in wb[name].iter_rows(min_row=6, min_col=4) for c in r if c.value is not None]
        typed = [c.value for c in cells if not str(c.value).startswith("=")]
        assert set(typed) <= {0}        # only the zero dividends before November


@pytest.mark.parametrize("name", ["Base", "Upside", "Downside", "Custom"])
def test_excel_equals_python(built, tmp_path, name):
    path, model = built
    wb = openpyxl.load_workbook(path)
    ws = wb[NAMES["N"]]
    ws["B3"] = name
    for k, v in CUSTOM.items():
        ws[f"G{LEVER_ROW[k]}"] = v
    wb.save(tmp_path / "s.xlsx")
    book = recalculated(tmp_path / "s.xlsx")
    levers = CUSTOM if name == "Custom" else assumptions()["scenarios"][name]
    assert errors(book) == []
    assert largest_gap(book, model, 0, budget_2011().statements) < 0.01     # the budget ignores scenarios
    assert largest_gap(book, model, 1, run(levers).statements) < 0.01
    assert book[NAMES["Z"]][f"C{model.row['Z', 'overall']}"].value == "PASS"


def test_override_flows_through_to_cash(built, tmp_path):
    path, model = built
    wb = openpyxl.load_workbook(path)
    wb[NAMES["O"]][f"{model.col(1, 3)}{model.row['O', 'override']}"] = 1_000_000
    wb.save(tmp_path / "o.xlsx")
    assert largest_gap(recalculated(tmp_path / "o.xlsx"), model, 1, run({}, {3: 1_000_000}).statements) < 0.01
