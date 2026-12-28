"""Every page runs without errors, and what it shows equals the model."""
import re

import pytest
from streamlit.testing.v1 import AppTest

from src.budgeting.plan import budget_2011
from src.config import ROOT
from src.financial_modeling.history import actuals
from src.forecasting.rolling import forecast_plan
from src.scenario_planning.scenarios import run

pytestmark = pytest.mark.usefixtures("classified")
PAGES = sorted((ROOT / "pages").glob("*.py"))


def open_page(name: str, **state) -> AppTest:
    at = AppTest.from_file(str(ROOT / "pages" / f"{name}.py"), default_timeout=60)
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


def text(at: AppTest) -> str:
    return re.sub(r"<[^>]+>", "|", " ".join(h.proto.body for h in at.get("html")))


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.stem)
def test_page_opens(path):
    assert text(open_page(path.stem))


@pytest.mark.parametrize("view,month", [("Year to date", 1), ("Month", 7), ("Quarter", 6)])
@pytest.mark.parametrize("name", ["executive_overview", "variance_analysis"])
def test_period_filter(name, view, month):
    open_page(name, _period_view=view, _period_m=month, _period_q=3)


def test_statements_show_the_model(classified):
    body = text(open_page("financial_statements"))
    for k in ("net_revenue", "ebitda", "net_income"):
        assert f"${actuals(2011)[k].sum():,.0f}" in body


def test_untouched_budget_is_the_approved_budget():
    body = text(open_page("annual_budget"))
    assert body.count("Same as approved") == 5 and f"${budget_2011().statements['ebitda'].sum():,.0f}" in body


def test_budget_driver_changes_the_result():
    at = open_page("annual_budget")
    next(n for n in at.number_input if n.label.startswith("Customer growth")).set_value(0.0).run()
    assert not at.exception and "Same as approved" not in text(at).split("Ending cash")[0].split("Gross profit")[1][:60]


def test_scenario_levers_match_the_engine():
    at = open_page("scenario_planner")
    at.slider(key="lv_demand").set_value(-10).run()
    at.slider(key="lv_cogs").set_value(5).run()
    assert not at.exception
    s = run({"demand": -0.10, "cogs": 0.05}).statements
    assert f"${s['ebitda'].sum():,.0f}" in text(at) and f"${s['cash'].iloc[-1]:,.0f}" in text(at)


def test_custom_scenario_reaches_the_statements():
    at = open_page("financial_statements", custom_levers={"price": 0.05}, _scenario="Custom")
    at.segmented_control[0].set_value("FY2012 forecast").run()
    assert not at.exception and f"${run({'price': 0.05}).statements['net_income'].sum():,.0f}" in text(at)


@pytest.mark.parametrize("category,country", [("Lighting & Candles", "All"), ("All", "Germany"), ("Seasonal & Christmas", "Saudi Arabia")])
def test_product_filters_including_tiny_selections(category, country):
    open_page("product_profitability", _category=category, _country=country)


def test_forecast_page_shows_the_plan():
    assert f"${forecast_plan().statements['ebitda'].sum():,.0f}" in text(open_page("rolling_forecast"))


def test_whole_app_starts():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
