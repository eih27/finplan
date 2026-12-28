"""KPIs, the year-end outlook, the management report and its files, and the validation table."""
from io import BytesIO

import openpyxl
import pytest

import src.forecasting.rolling as rolling
import src.validation as validation
from src.budgeting.plan import budget_2011, make_budget, ratios
from src.financial_modeling.drivers import assumptions
from src.financial_modeling.engine import integrity_checks
from src.financial_modeling.history import actuals, opening_for
from src.reporting.kpis import BALANCES, health, kpis, rollup
from src.reporting.management_report import build
from src.reporting.report_files import cell, to_excel, to_pdf

pytestmark = pytest.mark.usefixtures("classified")
CASE = assumptions()["cases"]["budget_2011"]


def test_quarters_add_up_and_balances_take_the_last_month():
    s = actuals(2011)
    q, y = rollup(s, "Quarter"), rollup(s, "Year")
    flows = [c for c in s if c not in BALANCES]
    assert (q[flows].sum() - s[flows].sum()).abs().max() < 0.01
    assert q["cash"].tolist() == pytest.approx(s.loc[[3, 6, 9, 12], "cash"].tolist()) and y["cash"].item() == s.at[12, "cash"]


def test_kpis_with_zero_revenue_are_blank_not_infinite():
    s = actuals(2011) * 0
    k = kpis(s)
    assert k["Net revenue"] == 0 and k["Gross margin"] != k["Gross margin"] and cell(k["Gross margin"], "pct") == ""


def test_health_flags_low_cash():
    s = actuals(2011).copy()
    assert health(s).at["Lowest month-end cash", "ok"]
    s.loc[9, "cash"] = 100_000
    assert not health(s).at["Lowest month-end cash", "ok"]


def test_same_drivers_give_the_approved_budget():
    same = make_budget(CASE, {}, -ratios(2010)["returns"]).statements
    assert (same - budget_2011().statements).abs().max().max() < 0.01


def test_budget_editor_levers():
    base = budget_2011().statements
    busy = make_budget(CASE, {3: 0.10}).statements
    assert busy.at[3, "units"] == pytest.approx(base.at[3, "units"] * 1.10) and busy.at[4, "units"] == pytest.approx(base.at[4, "units"])
    more = make_budget(CASE, return_rate=0.05).statements
    assert -more["returns"].sum() / more["gross_sales"].sum() == pytest.approx(0.05)
    none = make_budget(CASE, return_rate=0.0).statements
    assert none["returns"].sum() == 0
    for s in (busy, more, none):
        assert integrity_checks(s, opening_for(2011))["passed"].all()


def test_year_end_outlook_is_actuals_plus_forecast():
    y, a = rolling.year_end(5), actuals(2011)
    assert (y.loc[:5] - a.loc[:5, y.columns]).abs().max().max() == 0
    assert y.loc[6:, "gross_sales"].tolist() == pytest.approx(rolling.sales_forecast(17)["forecast"].iloc[:7].tolist())
    assert (y["gross_profit"] - y["opex"] - y["ebitda"]).abs().max() < 0.01
    assert rolling.year_end(12)["ebitda"].sum() == pytest.approx(a["ebitda"].sum())


def test_year_end_outlook_never_reads_later_months(monkeypatch):
    before = rolling.year_end(5)
    method = rolling.best_method()
    history, actual = rolling.history().copy(), actuals(2011).copy()
    history.iloc[17:] = 9e9
    actual.loc[6:] = 9e9
    monkeypatch.setattr(rolling, "history", lambda: history)
    monkeypatch.setattr(rolling, "actuals", lambda fy: actual)
    monkeypatch.setattr(rolling, "best_method", lambda: method)
    assert (rolling.year_end(5) - before).abs().max().max() < 0.01


@pytest.mark.parametrize("month", [1, 6, 11, 12])
def test_report_is_complete_and_matches_the_model(month):
    r, a = build(month), actuals(2011)
    assert r.results.at["Net revenue", "YTD actual"] == pytest.approx(a.loc[1:month, "net_revenue"].sum())
    assert r.bridge.iloc[:-1].sum() == pytest.approx(r.bridge.iloc[-1])
    assert r.scenarios.at["EBITDA", "Downside"] < r.scenarios.at["EBITDA", "Base"] < r.scenarios.at["EBITDA", "Upside"]
    words = " ".join([*r.summary, *r.explanations, *r.risks, *r.opportunities, *r.actions["evidence"], r.outlook_note, r.scenario_note])
    assert "nan" not in words.lower() and "inf " not in words and "--" not in words
    if month < 12:
        assert "FY2012" not in words          # a mid-year report cannot know next year's plan
    assert (r.actions["value"].dropna() > 0).all()


def test_report_files():
    r = build(12)
    assert to_pdf(r).startswith(b"%PDF")
    wb = openpyxl.load_workbook(BytesIO(to_excel(r)))
    rows = {row[0].value: row for row in wb["Results"].iter_rows(min_row=5)}
    assert rows["EBITDA"][4].value == pytest.approx(actuals(2011)["ebitda"].sum())
    assert not [c.value for ws in wb for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#")]


def test_report_rejects_a_bad_month():
    with pytest.raises(ValueError):
        build(13)


def test_validation_passes_and_can_fail(monkeypatch):
    t = validation.run_all()
    assert not (t["Result"] == "FAIL").any(), t
    monkeypatch.setattr(validation, "ebitda_bridge", lambda months=None: actuals(2011)["ebitda"].iloc[:3])
    bad = {r["Check"]: r["Result"] for r in validation.model_checks()}
    assert bad["EBITDA bridge steps add up"] == "FAIL"


def test_validation_survives_a_missing_database(monkeypatch):
    def down():
        raise ConnectionError
    monkeypatch.setattr(validation, "engine", down)
    assert validation.sql_checks()[0]["Result"] == "NOT RUN"
