"""Scenario levers, break-even and sensitivity."""
import pytest

from src.financial_modeling.engine import integrity_checks
from src.financial_modeling.history import opening_for
from src.scenario_planning.scenarios import (TORNADO, comparison, demand_drop_to_zero_ebitda, named, run, summary,
                                             tornado, two_way, unit_economics)

pytestmark = pytest.mark.usefixtures("classified")


def ebitda(levers=None):
    return run(levers).statements["ebitda"].sum()


@pytest.mark.parametrize("levers", [{}, {"demand": -0.10, "price": -0.02, "cogs": 0.05}, {"demand": -1.0}, {"price": -0.6},
                                    {"hires": 5, "hire_month": 6, "inflation": 0.1, "opex": 0.2, "capex": 3.0}])
def test_statements_balance_under_any_lever(levers):
    assert integrity_checks(run(levers).statements, opening_for(2012))["passed"].all()


def test_ten_percent_price_rise_by_hand():
    a, b = run().statements.sum(), run({"price": 0.10}).statements.sum()
    assert b["gross_sales"] == pytest.approx(1.1 * a["gross_sales"]) and b["cogs"] == pytest.approx(a["cogs"])


def test_elasticity_loses_orders_when_price_rises():
    s = run({"price": 0.10, "elasticity": -1.0}).statements
    assert s["orders"].sum() == pytest.approx(0.9 * run().statements["orders"].sum())


def test_hires_cost_only_from_their_start_month():
    d = run({"hires": 2, "hire_month": 7}).statements["opex"] - run().statements["opex"]
    assert d.loc[:6].abs().max() < 0.01 and (d.loc[7:] > 0).all()


def test_unknown_lever_is_rejected():
    with pytest.raises(ValueError):
        run({"pricing": 0.1})


def test_scenarios_rank_sensibly():
    c = comparison().loc["ebitda"]
    assert c["Upside"] > c["Base"] > c["Downside"]


def test_breakeven_revenue_gives_zero_operating_profit():
    u, s = unit_economics(named("Base").statements), named("Base").statements.sum()
    drop = u["breakeven_revenue"] / s["net_revenue"] - 1
    assert run({"demand": drop}).statements["ebit"].sum() == pytest.approx(0, abs=1)


def test_no_breakeven_when_each_sale_loses_money():
    u = unit_economics(run({"price": -0.6}).statements)
    assert u["breakeven_revenue"] != u["breakeven_revenue"]


def test_operating_leverage_predicts_the_profit_change():
    base, up = run().statements["ebit"].sum(), run({"demand": 0.01}).statements["ebit"].sum()
    assert (up / base - 1) / 0.01 == pytest.approx(unit_economics(run().statements)["operating_leverage"])


def test_demand_drop_to_zero():
    assert ebitda({"demand": demand_drop_to_zero_ebitda()}) == pytest.approx(0, abs=1)


def test_tornado_and_grid_match_direct_runs():
    t = tornado()
    assert set(t.index) == set(TORNADO) and t["swing"].is_monotonic_decreasing
    g = two_way("price", [-0.05, 0.0], "demand", [0.0, 0.1])
    assert g.loc[-0.05, 0.1] == pytest.approx(ebitda({"price": -0.05, "demand": 0.1}))


def test_summary_cash_matches_statement():
    p = named("Downside")
    assert summary(p)["ending_cash"] == p.statements["cash"].iloc[-1]
