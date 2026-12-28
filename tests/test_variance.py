"""Variance decompositions, commentary and product profitability."""
import pandas as pd
import pytest

from src.financial_modeling.history import actuals
from src.variance_analysis.commentary import commentary
from src.variance_analysis.profitability import countries, customers, products
from src.variance_analysis.variance import (budget_vs_actual, category_pvm, cost_drivers, department_variance,
                                            ebitda_bridge, price_volume_mix, product_growth_split)

pytestmark = pytest.mark.usefixtures("classified")
PERIODS = [None, range(1, 7), *[[m] for m in range(1, 13)]]


def test_price_volume_mix_by_hand():
    # Base: 10 A at $1, 10 B at $3. Now: 12 A at $1, 18 B at $4.
    t = price_volume_mix(pd.Series([10, 10]), pd.Series([10.0, 30.0]), pd.Series([12, 18]), pd.Series([12.0, 72.0])).sum()
    assert t["volume"] == pytest.approx(20)     # 10 more units at the $2 average
    assert t["mix"] == pytest.approx(6)         # 3 units moved from $1 items to $3 items
    assert t["price"] == pytest.approx(18)      # 18 B at $1 more
    assert t["total"] == pytest.approx(84 - 40)


def test_price_volume_mix_with_new_and_dropped_items():
    t = price_volume_mix(pd.Series([10, 0]), pd.Series([20.0, 0.0]), pd.Series([0, 5]), pd.Series([0.0, 50.0])).sum()
    assert t["total"] == pytest.approx(30)


@pytest.mark.parametrize("months", PERIODS)
def test_everything_reconciles(months):
    v = budget_vs_actual(months)
    bridge = ebitda_bridge(months)
    assert bridge.iloc[:-1].sum() == pytest.approx(bridge.iloc[-1], abs=0.01)
    pvm = category_pvm(months)
    assert pvm["sales"]["total"].sum() == pytest.approx(v.at["gross_sales", "variance"], abs=0.01)
    assert department_variance(months)["variance"].sum() == pytest.approx(v.at["opex", "variance"], abs=0.01)
    cd = cost_drivers(months)
    assert cd["total"].to_numpy() == pytest.approx(v.loc[cd.index, "variance"].to_numpy(), abs=0.01)


def test_overspending_is_unfavorable_and_zero_budget_has_no_percent():
    r = budget_vs_actual().loc["marketplace_fees"]
    assert r["result"] == "Unfavorable" and pd.isna(r["variance_pct"])


def test_product_growth_split_adds_up():
    s = product_growth_split()
    assert s.iloc[:-1].sum() == pytest.approx(s.iloc[-1], abs=0.01)


@pytest.mark.parametrize("months", PERIODS)
def test_commentary_has_no_broken_numbers(months):
    text = " ".join(commentary(months))
    assert "nan" not in text and "inf" not in text and "EBITDA was $" in text


def test_product_totals_match_the_income_statement():
    p, a = products(), actuals(2011).sum()
    assert p["gross_sales"].sum() == pytest.approx(a["gross_sales"]) and p["returns"].sum() == pytest.approx(-a["returns"])
    assert p["cogs"].sum() == pytest.approx(a["cogs"]) and p["fulfillment"].sum() == pytest.approx(a["fulfillment"])


def test_customer_and_country_views():
    assert countries()["contribution"].sum() == pytest.approx(products()["contribution"].sum())
    assert customers()["net_sales"].sum() < products()["net_sales"].sum()     # unidentified buyers are left out
