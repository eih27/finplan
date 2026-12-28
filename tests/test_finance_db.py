"""Modeled results stored in MySQL equal the Python model."""
import pytest

from src.budgeting.plan import budget_2011
from src.financial_modeling.history import actuals
from src.forecasting.rolling import accuracy
from src.reporting_queries import run_query
from src.scenario_planning.scenarios import named
from src.variance_analysis.profitability import products
from src.variance_analysis.variance import budget_vs_actual

pytestmark = pytest.mark.usefixtures("classified")


def test_budget_vs_actual_in_sql(db):
    t = run_query("14", db).set_index("account")
    v = budget_vs_actual()
    for account, key in (("Gross merchandise sales", "gross_sales"), ("Cost of goods sold", "cogs"), ("Marketplace fees", "marketplace_fees"),
                         ("Discounts and manual adjustments", "discounts"), ("Payroll: Operations", "payroll_Operations")):
        assert float(t.at[account, "variance_usd"]) == pytest.approx(v.at[key, "variance"], abs=1)
        assert t.at[account, "result"] == v.at[key, "result"]
    signed = [float(r["actual_usd"]) * (1 if a in ("Gross merchandise sales", "Returns", "Discounts and manual adjustments", "Shipping income") else -1)
              for a, r in t.iterrows()]
    assert sum(signed) == pytest.approx(actuals(2011)["ebitda"].sum(), abs=15)     # whole-dollar rounding on each line


def test_departments_in_sql(db):
    t = run_query("15", db)
    full = t[t["period"] == "Full year"]
    assert float(full["budget_usd"].sum()) == pytest.approx(budget_2011().statements["opex"].sum(), abs=5)
    assert float(full["actual_usd"].sum()) == pytest.approx(actuals(2011)["opex"].sum(), abs=5)


def test_product_margin_in_sql(db):
    t, p = run_query("16", db).set_index("stock_code"), products()
    assert t["gross_margin_usd"].astype(float).to_numpy() == pytest.approx(p.loc[t.index, "gross_margin"].to_numpy(), abs=1)


def test_forecast_accuracy_in_sql(db):
    t, a = run_query("17", db).set_index("method"), accuracy()["all"]
    assert t["wape_pct"].astype(float).to_dict() == pytest.approx((100 * a["WAPE"]).round(1).to_dict(), abs=0.051)


def test_scenarios_in_sql(db):
    t = run_query("18", db).set_index("scenario_name")
    for name in t.index:
        s = named(name).statements
        assert float(t.at[name, "ebitda_usd"]) == pytest.approx(s["ebitda"].sum(), abs=1)
        assert float(t.at[name, "ending_cash_usd"]) == pytest.approx(s["cash"].iloc[-1], abs=1)
