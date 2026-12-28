"""One planning engine behind the 2025 plan, the 2027 outlook and every scenario. It works one quarter at a time.

Sales   = same quarter last year x (1 + comparable growth + new-restaurant growth)
Costs   = same quarter last year x activity x (1 + cost inflation)
Balance = last quarter plus this quarter's flows. Cash is calculated, never forced.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache

import pandas as pd

from src.data.load import COSTS, WORKING, guidance, quarters, shift, year

# How much of each cost moves with the number of meals served. The rest moves with the number of restaurants. JUDGMENT, except labor: 0.7
# gave the steadiest labor inflation from 2024 to 2026 out of 0, 0.3, 0.5, 0.7 and 1.
VARIABLE = {"food": 1.0, "labor": 0.7, "occupancy": 0.0, "other_operating": 0.5, "depreciation": 0.0}
ASSETS = ["cash", "investments", "receivables", "inventory", "property", "lease_assets", "other_assets"]
LIABILITIES = ["payables", "accrued_payroll", "accrued_other", "unearned", "lease_liabilities", "other_liabilities"]


@dataclass(frozen=True)
class Drivers:
    """Everything a plan needs. Rates are decimals: 0.02 is 2%."""
    transactions: dict[str, float]              # by quarter, against the same quarter last year
    check: dict[str, float]
    opened: dict[str, float]
    closed: dict[str, float]
    productivity: dict[str, float]              # sales of an added restaurant against an average one
    inflation: dict[str, float]                 # by cost line
    g_and_a_share: float                        # of revenue
    tax_rate: float
    buybacks: float                             # per quarter, millions
    capex_per_opening: float
    pre_opening_per_opening: float


def activity(line: str, volume: float, restaurants: float) -> float:
    v = VARIABLE[line]
    return v * volume + (1 - v) * restaurants


def step(h: pd.DataFrame, q: str, d: Drivers) -> pd.Series:
    """Project quarter q from the history h, which must hold the five quarters before it."""
    b, p, r = h.loc[shift(q, -4)], h.loc[shift(q, -1)], pd.Series(0.0, index=h.columns)
    r["opened"], r["restaurants"] = d.opened[q], p["restaurants"] + d.opened[q] - d.closed[q]
    r["avg_restaurants"] = (p["restaurants"] + r["restaurants"]) / 2
    growth = r["avg_restaurants"] / b["avg_restaurants"]
    r["transactions"], r["check"] = d.transactions[q], d.check[q]
    r["comp"] = r["transactions"] + r["check"]                          # Chipotle reports the two as adding up
    r["revenue"] = b["revenue"] * (1 + r["comp"] + d.productivity[q] * (growth - 1))
    volume = r["revenue"] / b["revenue"] / (1 + r["check"])             # a higher check is price or items, not more meals
    for k in VARIABLE:
        r[k] = b[k] * activity(k, volume, growth) * (1 + d.inflation[k])
    r["g_and_a"] = d.g_and_a_share * r["revenue"]
    r["pre_opening"] = d.pre_opening_per_opening * r["opened"]
    r["impairment"] = b["impairment"]
    r["total_costs"] = r[list(COSTS)].sum()
    r["operating_income"] = r["revenue"] - r["total_costs"]
    r["other_income"] = p["other_income"]                               # mostly interest on cash, held at the latest quarter
    r["pretax_income"] = r["operating_income"] + r["other_income"]
    r["tax"] = d.tax_rate * r["pretax_income"]
    r["net_income"] = r["pretax_income"] - r["tax"]
    # balance sheet and cash
    for k in WORKING:
        r[k] = b[k] / b["revenue"] * r["revenue"]
    owed = ["payables", "accrued_payroll", "accrued_other", "unearned"]
    release = (r[owed] - p[owed]).sum() - (r[["receivables", "inventory"]] - p[["receivables", "inventory"]]).sum()
    r["stock_comp"] = b["stock_comp"]
    r["cash_from_operations"] = r["net_income"] + r["depreciation"] + r["impairment"] + r["stock_comp"] + release
    openings = sum(d.opened.get(k, 0.0) for k in year(int(q[:4]))) or 4 * r["opened"]
    r["capex"] = d.capex_per_opening * openings / 4
    r["cash_from_investing"] = -r["capex"]
    r["buybacks"] = d.buybacks
    r["cash_from_financing"] = -r["buybacks"]
    r["change_in_cash"] = r["cash_from_operations"] + r["cash_from_investing"] + r["cash_from_financing"]
    r["cash"] = p["cash"] + r["change_in_cash"]
    r["cash_and_restricted"] = p["cash_and_restricted"] + r["change_in_cash"]
    r["property"] = p["property"] + r["capex"] - r["depreciation"] - r["impairment"]
    added = p["lease_assets"] * (r["restaurants"] / p["restaurants"] - 1)      # new leases add the same asset and debt
    r["lease_assets"], r["lease_liabilities"] = p["lease_assets"] + added, p["lease_liabilities"] + added
    for k in ("investments", "other_assets", "other_liabilities"):
        r[k] = p[k]
    r["equity"] = p["equity"] + r["net_income"] + r["stock_comp"] - r["buybacks"]
    r["total_assets"], r["total_liabilities"] = r[ASSETS].sum(), r[LIABILITIES].sum()
    return r


def project(after: str, d: Drivers, n: int = 4) -> pd.DataFrame:
    """The next n quarters, using reported figures up to and including `after` and nothing later."""
    h = quarters().loc[:after].copy()
    out = []
    for i in range(1, n + 1):
        q = shift(after, i)
        h.loc[q] = step(h, q, d)
        out.append(q)
    return h.loc[out]


# ---------- what the reported figures imply ----------
def measured(q: str) -> dict:
    """The drivers that reproduce a reported quarter. Cost inflation is what is left after activity."""
    h = quarters()
    a, b = h.loc[q], h.loc[shift(q, -4)]
    growth, volume = a["avg_restaurants"] / b["avg_restaurants"], a["revenue"] / b["revenue"] / (1 + a["check"])
    return {"productivity": (a["revenue"] / b["revenue"] - 1 - a["comp"]) / (growth - 1),
            "closed": h.at[shift(q, -1), "restaurants"] + a["opened"] - a["restaurants"],
            "inflation": {k: a[k] / (b[k] * activity(k, volume, growth)) - 1 for k in VARIABLE}}


def recent(after: str) -> dict:
    """The last four quarters, as the rule for what comes next: costs keep rising at the pace just measured."""
    last4 = [shift(after, -i) for i in range(3, -1, -1)]
    m, h = {q: measured(q) for q in last4}, quarters().loc[last4]
    return {"inflation": {k: sum(m[q]["inflation"][k] for q in last4) / 4 for k in VARIABLE},
            "productivity": sum(m[q]["productivity"] for q in last4) / 4, "closed": sum(m[q]["closed"] for q in last4),
            "g_and_a_share": h["g_and_a"].sum() / h["revenue"].sum(), "season": dict(zip([q[-1] for q in last4], h["opened"] / h["opened"].sum())),
            "capex_per_opening": h["capex"].sum() / h["opened"].sum(),
            "pre_opening_per_opening": h["pre_opening"].sum() / h["opened"].sum(), "buybacks": h["buybacks"].sum() / 4}


PLAN_CHECK = 0.02       # management said it expected about 2% from pricing in 2025


@lru_cache
def plan_2025() -> tuple[Drivers, pd.DataFrame]:
    """OUR estimate of a 2025 plan, from management's February 4, 2025 outlook and 2024 results. Chipotle's own budget is private."""
    g, r, qs = guidance().query("released == '2025-02-04'").iloc[0], recent("2024Q4"), year(2025)
    total = (g["openings_low"] + g["openings_high"]) / 2
    d = Drivers(transactions={q: g["comp_midpoint"] - PLAN_CHECK for q in qs}, check=dict.fromkeys(qs, PLAN_CHECK),
                opened={q: total * r["season"][q[-1]] for q in qs}, closed=dict.fromkeys(qs, r["closed"] / 4), productivity=dict.fromkeys(qs, r["productivity"]),
                inflation=r["inflation"], g_and_a_share=r["g_and_a_share"], tax_rate=(g["tax_low"] + g["tax_high"]) / 2, buybacks=r["buybacks"],
                capex_per_opening=r["capex_per_opening"], pre_opening_per_opening=r["pre_opening_per_opening"])
    return d, project("2024Q4", d)


# ---------- outlook and scenarios ----------
AFTER = "2026Q3"                                 # last reported quarter
HORIZON = ["2026Q4", *year(2027)]
OPENINGS_2027 = 350 + 10                         # guidance: 340 to 360 in the U.S. and Canada, plus company-owned ones abroad (we assume 10)
BUYBACKS = 300.0                                 # per quarter. JUDGMENT: roughly the free cash flow the business makes, so cash stays steady
LEVERS = {"transactions": "Customer visits", "check": "Spend per visit", "food": "Food cost inflation", "labor": "Wage inflation", "other": "Other cost inflation",
          "openings": "New restaurants", "productivity": "New restaurant sales", "g_and_a": "Head office cost"}
SCENARIOS = {"Base": {}, "Upside": {"transactions": 0.02, "food": -0.01, "productivity": 0.05}, "Downside": {"transactions": -0.04, "food": 0.02, "labor": 0.01, "productivity": -0.05}}


@lru_cache
def base_drivers() -> Drivers:
    r, h, last2 = recent(AFTER), quarters(), ["2026Q2", "2026Q3"]
    g = guidance().iloc[-1]
    opened_2026 = (g["openings_low"] + g["openings_high"]) / 2 - 12.5          # company-owned: the range includes 10 to 15 partner restaurants
    q4 = opened_2026 - h.loc[["2026Q1", "2026Q2", "2026Q3"], "opened"].sum()
    season = h.loc[year(2025), "opened"] / h.loc[year(2025), "opened"].sum()
    opened = {"2026Q4": q4, **{q: OPENINGS_2027 * season.iloc[i] for i, q in enumerate(year(2027))},
              **h.loc[["2026Q1", "2026Q2", "2026Q3"], "opened"].to_dict()}
    return Drivers(transactions=dict.fromkeys(HORIZON, h.loc[last2, "transactions"].mean()), check=dict.fromkeys(HORIZON, h.loc[last2, "check"].mean()),
                   opened=opened, closed=dict.fromkeys(HORIZON, r["closed"] / 4), productivity=dict.fromkeys(HORIZON, r["productivity"]), inflation=r["inflation"],
                   g_and_a_share=r["g_and_a_share"], tax_rate=(g["tax_low"] + g["tax_high"]) / 2, buybacks=BUYBACKS, capex_per_opening=r["capex_per_opening"], pre_opening_per_opening=r["pre_opening_per_opening"])


def apply(d: Drivers, levers: dict[str, float]) -> Drivers:
    """Levers change 2027 only. They add percentage points, except openings and head office cost, which are percent changes.
    `reaction` is the share of visits lost for each 1% added to the check."""
    lv, y = {k: levers.get(k, 0.0) for k in [*LEVERS, "reaction"]}, year(2027)
    bump = lambda s, by: {q: v + (by if q in y else 0.0) for q, v in s.items()}
    infl = {"food": lv["food"], "labor": lv["labor"], "occupancy": lv["other"], "other_operating": lv["other"], "depreciation": 0.0}
    return replace(d, transactions=bump(d.transactions, lv["transactions"] - lv["reaction"] * lv["check"]), check=bump(d.check, lv["check"]),
                   productivity=bump(d.productivity, lv["productivity"]), opened={q: v * (1 + lv["openings"] if q in y else 1) for q, v in d.opened.items()},
                   inflation={k: v + infl[k] for k, v in d.inflation.items()}, g_and_a_share=d.g_and_a_share * (1 + lv["g_and_a"]))


def outlook(levers: dict[str, float] | None = None) -> pd.DataFrame:
    """Q4 2026 and all of 2027. Q4 2026 always uses the base drivers."""
    d = base_drivers()
    first = project(AFTER, d, 1)
    if not levers:
        return project(AFTER, d, 5)
    h, changed = pd.concat([quarters(), first]), apply(d, levers)
    for q in year(2027):
        h.loc[q] = step(h, q, changed)
    return h.loc[HORIZON]


# ---------- summaries and checks ----------
FLOWS = ["revenue", *COSTS, "total_costs", "operating_income", "other_income", "pretax_income", "tax", "net_income", "stock_comp", "cash_from_operations", "capex",
         "cash_from_investing", "buybacks", "cash_from_financing", "change_in_cash", "opened"]


def total(d: pd.DataFrame) -> pd.Series:
    """Add up flows and take the closing balances."""
    out = d.iloc[-1].copy()
    out[FLOWS] = d[FLOWS].sum()
    out["restaurant_margin"] = 1 - out[["food", "labor", "occupancy", "other_operating"]].sum() / out["revenue"]
    out["operating_margin"] = out["operating_income"] / out["revenue"]
    out["free_cash_flow"] = out["cash_from_operations"] - out["capex"]
    return out


def checks(d: pd.DataFrame, before: pd.Series) -> dict[str, float]:
    """Largest gap in any quarter, in millions. Every one should be zero."""
    prev = d.shift()
    prev.iloc[0] = before
    return {"Assets = liabilities + equity": (d["total_assets"] - d["total_liabilities"] - d["equity"]).abs().max(),
            "Revenue - costs = operating income": (d["revenue"] - d[list(COSTS)].sum(axis=1) - d["operating_income"]).abs().max(),
            "Pretax income - tax = net income": (d["pretax_income"] - d["tax"] - d["net_income"]).abs().max(),
            "Cash flow explains the cash balance": (d["cash_and_restricted"] - prev["cash_and_restricted"] - d["change_in_cash"]).abs().max()}
