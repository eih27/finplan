"""Modeled actuals: observed revenue and observed fees, simulated everything else."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.financial_modeling.drivers import assumptions, observed_year
from src.financial_modeling.engine import OBSERVED, YearInputs, closing_balance, opening_balance, run_year


def actual_inputs(fy: int) -> YearInputs:
    d = observed_year(fy)
    revenue = d.monthly[["returns", "discounts", "shipping_income", "orders"]].assign(
        gross_sales=d.sales.sum(axis=1), units=d.units.sum(axis=1),
        cogs=d.cogs.sum(axis=1) - d.monthly["cogs_recovered"])
    return YearInputs(revenue, d.monthly[OBSERVED], assumptions()["cases"][f"actual_{fy}"])


@lru_cache
def opening_for(fy: int) -> dict:
    """Balance sheet the year starts with. FY2012 opens on the FY2011 close."""
    if fy == 2010:
        return opening_balance()
    return closing_balance(actuals(fy - 1), opening_for(fy - 1))


@lru_cache
def actuals(fy: int) -> pd.DataFrame:
    return run_year(actual_inputs(fy), opening_for(fy))
