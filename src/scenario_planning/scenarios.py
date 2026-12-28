"""What-if analysis on the FY2012 plan. Every case reruns the full three-statement model."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.budgeting.plan import Plan
from src.financial_modeling.drivers import assumptions
from src.financial_modeling.engine import FIXED, VARIABLE
from src.forecasting.rolling import forecast_plan

LEVERS = {"revenue_growth", "demand", "volume", "price", "elasticity", "cogs", "inflation", "marketing",
          "hires", "hire_month", "hire_department", "opex", "capex"}
SUMMARY = ["net_revenue", "gross_profit", "opex", "ebitda", "ebit", "net_income", "cfo"]
# Equal 10% shocks, so the bars compare fairly. Inflation is in percentage points and uses 3.
TORNADO = {"price": 0.10, "demand": 0.10, "cogs": 0.10, "opex": 0.10, "marketing": 0.10, "inflation": 0.03}


def run(levers: dict | None = None, overrides: dict | None = None) -> Plan:
    unknown = set(levers or {}) - LEVERS
    if unknown:
        raise ValueError(f"Unknown levers: {sorted(unknown)}")
    return forecast_plan(overrides, levers)


@lru_cache
def named(name: str) -> Plan:
    return run(assumptions()["scenarios"][name])


def unit_economics(s: pd.DataFrame) -> dict:
    """Contribution margin, break-even and operating leverage for the year."""
    t = s.sum()
    net = t["net_revenue"]
    contribution = net - t["cogs"] - t[VARIABLE].sum()
    fixed = t[FIXED].sum() + t["depreciation"]
    ratio = contribution / net if net else float("nan")
    breakeven = fixed / ratio if ratio > 0 else float("nan")     # no break-even if each sale loses money
    ebit = contribution - fixed
    return {"contribution_margin": contribution, "contribution_pct": ratio, "fixed_costs": fixed,
            "breakeven_revenue": breakeven, "margin_of_safety": 1 - breakeven / net,
            "operating_leverage": contribution / ebit if ebit > 0 else float("nan")}


def summary(p: Plan) -> pd.Series:
    s = p.statements
    out = s[SUMMARY].sum()
    out["ebitda_margin"] = out["ebitda"] / out["net_revenue"]
    out["ending_cash"], out["lowest_cash"] = s["cash"].iloc[-1], s["cash"].min()
    return pd.concat([out, pd.Series(unit_economics(s))])


def comparison(custom: dict | None = None) -> pd.DataFrame:
    cases = {n: named(n) for n in assumptions()["scenarios"]}
    if custom is not None:
        cases["Custom"] = run(custom)
    return pd.DataFrame({n: summary(p) for n, p in cases.items()})


def tornado(metric: str = "ebitda") -> pd.DataFrame:
    base = named("Base").statements[metric].sum()
    rows = {k: [run({k: -d}).statements[metric].sum() - base, run({k: d}).statements[metric].sum() - base]
            for k, d in TORNADO.items()}
    out = pd.DataFrame(rows, index=["lower", "higher"]).T
    out["swing"] = (out["higher"] - out["lower"]).abs()
    return out.sort_values("swing", ascending=False)


def one_way(lever: str, values) -> pd.DataFrame:
    return pd.DataFrame({v: summary(run({lever: v})) for v in values}).T


def two_way(row: str, rows, col: str, cols, metric: str = "ebitda") -> pd.DataFrame:
    return pd.DataFrame({c: {r: run({row: r, col: c}).statements[metric].sum() for r in rows} for c in cols})


def demand_drop_to_zero_ebitda() -> float:
    """How far demand can fall before FY2012 EBITDA reaches zero (EBITDA is a straight line in demand)."""
    base, down = named("Base").statements["ebitda"].sum(), run({"demand": -0.10}).statements["ebitda"].sum()
    return -0.10 * base / (base - down)
