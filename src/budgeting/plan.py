"""One planning function behind the budget, the forecast and every scenario.

plan = last year's observed drivers x volume index x mix x price, then costs from drivers.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pandas as pd

from src.financial_modeling.drivers import CATEGORIES, MONTHS, YearDrivers, assumptions, observed_year
from src.financial_modeling.engine import OBSERVED, YearInputs, run_year
from src.financial_modeling.history import actuals, opening_for


@dataclass(frozen=True)
class Plan:
    statements: pd.DataFrame
    units: pd.DataFrame      # by category
    sales: pd.DataFrame
    cogs: pd.DataFrame       # before returned stock is put back
    inputs: YearInputs


def ratios(fy: int, average_irregular: bool = False) -> dict:
    """Observed ratios the plan carries forward from the base year.

    average_irregular: bad debt and bank charges are booked in lumps, so FY2012 uses a two-year average.
    """
    d, s = observed_year(fy), actuals(fy)
    gross, net = s["gross_sales"].sum(), s["net_revenue"].sum()
    out = {"returns": d.monthly["returns"].sum() / gross, "discounts": d.monthly["discounts"].sum() / gross,
           "shipping_per_order": d.monthly["shipping_income"].sum() / d.monthly["orders"].sum(),
           "cogs_recovered": d.monthly["cogs_recovered"].sum() / d.cogs.sum().sum()}
    out |= {a: d.monthly[a].sum() / net for a in OBSERVED}
    if average_irregular:
        for a in ("bad_debt", "bank_charges"):
            out[a] = (sum(observed_year(y).monthly[a].sum() for y in (2010, 2011))
                      / sum(actuals(y)["net_revenue"].sum() for y in (2010, 2011)))
    return out


def build_plan(base: YearDrivers, case: dict, volume_index: pd.Series, ratio: dict,
               opening: dict, levers: dict | None = None) -> Plan:
    lv = levers or {}
    mix = pd.Series({c: 1 + case["mix_shift"].get(c, 0.0) for c in CATEGORIES})
    share = base.units.sum() / base.units.sum().sum()
    mix = mix / (share * mix).sum()                       # a mix shift must not change total units

    # Levers. Demand, growth and price response change the number of orders; volume changes order size.
    price = 1 + lv.get("price", 0.0)
    demand = ((1 + lv.get("demand", 0.0)) * (1 + lv.get("revenue_growth", 0.0))
              * (1 + lv.get("elasticity", 0.0) * lv.get("price", 0.0)))
    size = demand * (1 + lv.get("volume", 0.0))

    units = base.units.mul(volume_index, axis=0) * mix * size
    asp = (base.sales / base.units.where(base.units != 0)).fillna(0.0) * (1 + case["price_increase"]) * price
    sales = units * asp
    cogs = (base.cogs.mul(volume_index, axis=0) * mix * size
            * (1 + case["unit_cost_increase"]) * (1 + lv.get("cogs", 0.0)))

    gross, orders = sales.sum(axis=1), base.monthly["orders"] * volume_index * demand
    revenue = pd.DataFrame({
        "gross_sales": gross, "returns": gross * ratio["returns"], "discounts": gross * ratio["discounts"],
        "shipping_income": orders * ratio["shipping_per_order"], "orders": orders, "units": units.sum(axis=1),
        "cogs": cogs.sum(axis=1) * (1 - ratio["cogs_recovered"])})
    net = revenue[["gross_sales", "returns", "discounts", "shipping_income"]].sum(axis=1)
    x = YearInputs(revenue, pd.DataFrame({a: net * ratio[a] for a in OBSERVED}), case, lv)
    return Plan(run_year(x, opening), units, sales, cogs, x)


def make_budget(case: dict, seasonality: dict[int, float] | None = None, return_rate: float | None = None) -> Plan:
    """A FY2011 budget from any set of drivers.

    seasonality: {fiscal month: change in volume}, 0.05 = 5% more than that month's normal share.
    return_rate: returns as a share of gross sales; leave out to carry FY2010's observed rate.
    """
    growth = (1 + case["customer_growth"]) * (1 + case["orders_per_customer_growth"])
    volume = pd.Series(growth, index=MONTHS, dtype=float)
    for m, change in (seasonality or {}).items():
        volume[m] *= 1 + change
    ratio = ratios(2010)
    if return_rate is not None:
        # stock put back on the shelf moves with the amount returned
        ratio["cogs_recovered"] *= return_rate / -ratio["returns"]
        ratio["returns"] = -return_rate
    return build_plan(observed_year(2010), case, volume, ratio, opening_for(2011))


@lru_cache
def budget_2011() -> Plan:
    """The approved budget. Built from FY2010 only, as at a real budget meeting."""
    return make_budget(assumptions()["cases"]["budget_2011"])
