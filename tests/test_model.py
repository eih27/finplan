"""Three-statement model and budget."""
import pandas as pd
import pytest

from src.budgeting import plan as planning
from src.budgeting.plan import budget_2011, build_plan, ratios
from src.financial_modeling.drivers import MONTHS, assumptions, costed_lines, observed_year
from src.financial_modeling.engine import OPEX, YearInputs, integrity_checks, opening_balance, run_year
from src.financial_modeling.history import actuals, opening_for

pytestmark = pytest.mark.usefixtures("classified")


def zero_year(**changes):
    revenue = pd.DataFrame(0.0, index=MONTHS, columns=["gross_sales", "returns", "discounts", "shipping_income", "orders", "units", "cogs"])
    observed = pd.DataFrame(0.0, index=MONTHS, columns=["marketplace_fees", "commission", "samples", "bank_charges", "bad_debt"])
    return YearInputs(revenue.assign(**changes), observed, assumptions()["cases"]["actual_2010"])


@pytest.mark.parametrize("fy", [2010, 2011])
def test_actual_statements_pass_every_check(fy):
    assert integrity_checks(actuals(fy), opening_for(fy))["passed"].all()


def test_checks_can_fail():
    s = actuals(2010).copy()
    s.loc[5, "inventory"] += 100
    assert not integrity_checks(s, opening_for(2010))["passed"].all()


def test_year_opens_on_prior_close():
    assert opening_for(2011)["cash"] == actuals(2010)["cash"].iloc[-1]


def test_zero_revenue_year_still_balances_and_pays_no_tax():
    s = run_year(zero_year(), opening_balance())
    assert integrity_checks(s, opening_balance())["passed"].all()
    assert s["ebitda"].sum() < 0 and s["tax"].sum() == 0 and s["dividends"].sum() == 0


def test_negative_gross_margin_is_allowed():
    s = run_year(zero_year(gross_sales=100.0, cogs=150.0), opening_balance())
    assert s["gross_profit"].sum() == pytest.approx(-600) and integrity_checks(s, opening_balance())["passed"].all()


def test_tax_equals_rate_times_yearly_profit():
    s = actuals(2011)
    assert s["tax"].sum() == pytest.approx(s["ebt"].sum() * assumptions()["financing"]["tax_rate"])


def test_model_revenue_is_the_observed_revenue(classified):
    d = classified[classified["month"].between("2010-12-01", "2011-11-01")]
    lines = ["SALE", "RETURN", "SHIPPING", "DISCOUNT", "MANUAL_ADJ"]
    assert actuals(2011)["net_revenue"].sum() == pytest.approx(d.loc[d["record_class"].isin(lines), "amount_usd"].sum(), abs=0.01)


def test_almost_every_line_has_a_cost():
    m = costed_lines()
    assert m.loc[m["unit_cost"] == 0, "amount_usd"].abs().sum() < 1_000


def test_budget_uses_no_fy2011_results(monkeypatch):
    real = planning.observed_year

    def guarded(fy):
        assert fy == 2010, "the budget looked at FY2011"
        return real(fy)
    monkeypatch.setattr(planning, "observed_year", guarded)
    assert budget_2011.__wrapped__().statements["net_revenue"].sum() == pytest.approx(budget_2011().statements["net_revenue"].sum())


def test_budget_follows_its_drivers():
    c, b, base = assumptions()["cases"]["budget_2011"], budget_2011(), observed_year(2010)
    assert b.units.sum().sum() == pytest.approx(base.units.sum().sum() * (1 + c["customer_growth"]))   # mix shift adds no units
    assert integrity_checks(b.statements, opening_for(2011))["passed"].all()
    assert b.statements[list(OPEX)].sum().sum() == pytest.approx(b.statements["opex"].sum())


def test_unchanged_drivers_reproduce_last_year():
    c = {**assumptions()["cases"]["actual_2010"], "price_increase": 0.0, "mix_shift": {}}
    p = build_plan(observed_year(2010), c, pd.Series(1.0, index=MONTHS), ratios(2010), opening_for(2010))
    for k in ("net_revenue", "cogs", "ebitda"):
        assert p.statements[k].sum() == pytest.approx(actuals(2010)[k].sum())
