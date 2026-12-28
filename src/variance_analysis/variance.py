"""Budget vs. actual: line variances and decompositions that add up exactly.

Sign rule: `variance` = actual - budget. `impact` = effect on profit, so positive is always favorable.
"""
from __future__ import annotations

import pandas as pd

from src.budgeting.plan import Plan, budget_2011
from src.financial_modeling.drivers import MONTHS, assumptions, costed_lines, observed_year
from src.financial_modeling.engine import DEPARTMENTS, OPEX, headcount
from src.financial_modeling.history import actuals

LINES = ["gross_sales", "returns", "discounts", "shipping_income", "net_revenue", "cogs", "gross_profit",
         *OPEX, "opex", "ebitda", "depreciation", "interest", "tax", "net_income"]
COSTS = {"cogs", "opex", "depreciation", "interest", "tax", *OPEX}


def _months(months) -> list[int]:
    return list(MONTHS if months is None else months)


def compare(budget: pd.Series, actual: pd.Series, costs: set[str]) -> pd.DataFrame:
    out = pd.DataFrame({"budget": budget, "actual": actual})
    out["variance"] = out["actual"] - out["budget"]
    # a zero budget has no meaningful percentage
    out["variance_pct"] = out["variance"] / out["budget"].abs().where(out["budget"] != 0)
    out["impact"] = [-v if k in costs else v for k, v in out["variance"].items()]
    out["result"] = ["On budget" if abs(v) < 0.5 else "Favorable" if v > 0 else "Unfavorable" for v in out["impact"]]
    return out


def budget_vs_actual(months=None, plan: Plan | None = None) -> pd.DataFrame:
    """Pass months=[3] for one month, range(1, 7) for year to date, or nothing for the full year."""
    m, plan = _months(months), plan or budget_2011()
    return compare(plan.statements.loc[m, LINES].sum(), actuals(2011).loc[m, LINES].sum(), COSTS)


def department_variance(months=None) -> pd.DataFrame:
    t = budget_vs_actual(months).loc[list(OPEX), ["budget", "actual"]]
    g = t.groupby(lambda k: OPEX[k][0]).sum().reindex(DEPARTMENTS)
    return compare(g["budget"], g["actual"], set(DEPARTMENTS))


def price_volume_mix(q0: pd.Series, r0: pd.Series, q1: pd.Series, r1: pd.Series) -> pd.DataFrame:
    """Split r1 - r0 into volume, mix and price. Works for revenue, cost or profit.

    volume: total units changed, at last period's mix and rates
    mix:    the split between items changed, at last period's rates
    price:  the rate per unit changed, on this period's units
    An item with no base units has no base rate, so its whole amount falls under price.
    """
    rate0, rate1 = (r0 / q0.where(q0 != 0)).fillna(0.0), (r1 / q1.where(q1 != 0)).fillna(0.0)
    share0 = q0 / q0.sum()
    out = pd.DataFrame({"volume": (q1.sum() - q0.sum()) * share0 * rate0,
                        "mix": (q1 - q1.sum() * share0) * rate0,
                        "price": q1 * (rate1 - rate0)})
    out["total"] = out.sum(axis=1)
    return out


def category_pvm(months=None) -> dict[str, pd.DataFrame]:
    m, b, a = _months(months), budget_2011(), observed_year(2011)
    q0, q1 = b.units.loc[m].sum(), a.units.loc[m].sum()
    return {"sales": price_volume_mix(q0, b.sales.loc[m].sum(), q1, a.sales.loc[m].sum()),
            "cogs": price_volume_mix(q0, b.cogs.loc[m].sum(), q1, a.cogs.loc[m].sum())}


def cost_drivers(months=None) -> pd.DataFrame:
    """Why simulated operating costs moved: activity (we did more or less) against rate (each unit cost more or less)."""
    m, b, a = _months(months), budget_2011().statements, actuals(2011)
    cb, ca = (assumptions()["cases"][k] for k in ("budget_2011", "actual_2011"))
    b, a = b.loc[m], a.loc[m]
    rows = {}
    act = ((a["orders"] - b["orders"]).sum() * cb["fulfillment_per_order"]
           + (a["units"] - b["units"]).sum() * cb["fulfillment_per_unit"])
    rows["fulfillment"] = (act, a["fulfillment"].sum() - b["fulfillment"].sum() - act)
    for acc, key in (("marketing_programs", "marketing_pct"), ("payment_processing", "payment_processing_pct")):
        act = (a["net_revenue"] - b["net_revenue"]).sum() * cb[key]
        rows[acc] = (act, a[acc].sum() - b[acc].sum() - act)
    hb, ha = headcount(cb).loc[m], headcount(ca).loc[m]
    for d in DEPARTMENTS:
        act = (ha[d] - hb[d]).sum() * cb["salary"][d] / 12 * (1 + cb["benefits_rate"])
        rows[f"payroll_{d}"] = (act, a[f"payroll_{d}"].sum() - b[f"payroll_{d}"].sum() - act)
    out = pd.DataFrame(rows, index=["activity", "rate"]).T
    out["total"] = out.sum(axis=1)
    return out


def ebitda_bridge(months=None) -> pd.Series:
    """Budget EBITDA to actual EBITDA. Every step is a profit effect; the steps add up exactly."""
    v, pvm, cd = budget_vs_actual(months), category_pvm(months), cost_drivers(months)
    s, c = pvm["sales"].sum(), pvm["cogs"].sum()
    gross_cogs_change = c["total"]
    payroll = [f"payroll_{d}" for d in DEPARTMENTS]
    steps = {
        "Budget EBITDA": v.at["ebitda", "budget"],
        "Volume": s["volume"] - c["volume"],
        "Category mix": s["mix"] - c["mix"],
        "Average price": s["price"],
        "Unit cost": -c["price"],
        "Returns and discounts": (v.at["returns", "impact"] + v.at["discounts", "impact"]
                                  + v.at["cogs", "impact"] + gross_cogs_change),
        "Shipping income": v.at["shipping_income", "impact"],
        "Fulfillment": -cd.at["fulfillment", "total"],
        "Payroll": v.loc[payroll, "impact"].sum(),
        "Marketplace fees": v.at["marketplace_fees", "impact"],
        "Bad debt": v.at["bad_debt", "impact"],
    }
    used = {"fulfillment", "marketplace_fees", "bad_debt", *payroll}
    steps["Other operating costs"] = v.loc[[a for a in OPEX if a not in used], "impact"].sum()
    steps["Actual EBITDA"] = v.at["ebitda", "actual"]
    return pd.Series(steps)


def product_growth_split() -> pd.Series:
    """FY2010 to FY2011 gross sales at product level: separates true price moves from product mix."""
    t = (costed_lines().query("record_class == 'SALE'").pivot_table(
        index="code", columns="fy", values=["quantity", "amount_usd"], aggfunc="sum").fillna(0.0))
    q0, q1, r0, r1 = t["quantity"][2010], t["quantity"][2011], t["amount_usd"][2010], t["amount_usd"][2011]
    new, gone = q0 == 0, q1 == 0
    keep = ~new & ~gone
    pvm = price_volume_mix(q0[keep], r0[keep], q1[keep], r1[keep]).sum()
    return pd.Series({"FY2010 gross sales": r0.sum(), "Discontinued products": -r0[gone].sum(), "New products": r1[new].sum(),
                      "Volume, continuing": pvm["volume"], "Mix, continuing": pvm["mix"], "Price, continuing": pvm["price"],
                      "FY2011 gross sales": r1.sum()})
