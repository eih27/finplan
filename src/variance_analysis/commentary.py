"""Rule-based commentary. Each sentence is triggered by a threshold and filled with calculated numbers."""
from __future__ import annotations

from src.financial_modeling.engine import OPEX
from src.variance_analysis.variance import budget_vs_actual, category_pvm, cost_drivers

MIN_DOLLARS, MIN_PCT = 25_000, 0.05     # a line must pass both to be called material


def usd(x: float) -> str:
    return f"${abs(x):,.0f}"


def _dir(x: float, up="above", down="below") -> str:
    return up if x > 0 else down


def commentary(months=None) -> list[str]:
    v, pvm, cd = budget_vs_actual(months), category_pvm(months), cost_drivers(months)
    out = []
    for k, name in (("net_revenue", "Net revenue"), ("gross_profit", "Gross profit"), ("ebitda", "EBITDA")):
        r = v.loc[k]
        pct = "" if r["variance_pct"] != r["variance_pct"] else f" ({abs(r['variance_pct']):.1%})"
        out.append(f"{name} was {usd(r['actual'])}, {usd(r['variance'])}{pct} {_dir(r['variance'])} budget.")

    s = pvm["sales"].sum()
    by_volume = pvm["sales"][["volume", "mix"]].sum(axis=1)
    worst, best = by_volume.idxmin(), pvm["sales"]["price"].idxmax()
    out.append(f"Unit volume {_dir(s['volume'], 'added', 'removed')} {usd(s['volume'])} of gross sales, average price "
               f"{_dir(s['price'], 'added', 'removed')} {usd(s['price'])} and category mix {_dir(s['mix'], 'added', 'removed')} {usd(s['mix'])}. "
               f"Average price includes shifts between products inside a category.")
    out.append(f"{worst} had the largest volume and mix shortfall ({usd(by_volume[worst])}); {best} had the largest price gain "
               f"({usd(pvm['sales'].at[best, 'price'])}).")

    material = [k for k in OPEX if abs(v.at[k, "impact"]) >= MIN_DOLLARS
                and (v.at[k, "budget"] == 0 or abs(v.at[k, "variance_pct"]) >= MIN_PCT)]
    for k in sorted(material, key=lambda k: -abs(v.at[k, "impact"])):
        r, name = v.loc[k], k.replace("payroll_", "Payroll: ").replace("_", " ").capitalize()
        tag = "observed" if OPEX[k][2] == "OBSERVED" else "simulated"
        if r["budget"] == 0:
            text = f"{name} cost {usd(r['actual'])} against no budget, because none was booked in the year the budget was built from"
        else:
            text = f"{name} came in {usd(r['variance'])} ({abs(r['variance_pct']):.0%}) {_dir(r['variance'])} budget"
        if k in cd.index:
            d = cd.loc[k]
            text += (f": activity {_dir(d['activity'], 'added', 'saved')} {usd(d['activity'])} and "
                     f"rates {_dir(d['rate'], 'added', 'saved')} {usd(d['rate'])}")
        out.append(f"{text} ({r['result'].lower()}, {tag}).")
    return out
