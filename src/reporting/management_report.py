"""Monthly management report. The content is built once; the app, PDF and Excel files all render the same object.

    python -m src.reporting.management_report [fiscal month 1-12]

Every sentence is rule-based and filled with calculated numbers. A report for month m uses nothing dated after m,
except the choice of forecasting method and the simulated list prices of products new in FY2011.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from functools import lru_cache

import pandas as pd

from src.budgeting.plan import budget_2011
from src.config import ROOT
from src.financial_modeling.drivers import MONTHS, assumptions
from src.financial_modeling.history import actuals
from src.forecasting.rolling import accuracy, best_method, year_end
from src.reporting.kpis import kpis
from src.scenario_planning.scenarios import comparison, demand_drop_to_zero_ebitda, named, unit_economics
from src.variance_analysis.commentary import commentary, usd
from src.variance_analysis.profitability import concentration, countries, customers, pricing_opportunity, products
from src.variance_analysis.variance import cost_drivers, budget_vs_actual, department_variance, ebitda_bridge

MONTH_LABELS = [d.strftime("%b %Y") for d in pd.date_range("2010-12-01", periods=12, freq="MS")]
BASIS = ("Sales, returns, shipping and booked fees are observed. Product costs, payroll, other expenses, the balance sheet and the budget "
         "are simulated, so profit figures show the method, not a real company's results.")


@dataclass(frozen=True)
class Report:
    month: int
    summary: list[str]
    results: pd.DataFrame          # month and year to date, actual against budget and last year
    bridge: pd.Series
    departments: pd.DataFrame
    explanations: list[str]
    outlook: pd.DataFrame
    outlook_note: str
    scenarios: pd.DataFrame
    scenario_note: str
    risks: list[str]
    opportunities: list[str]
    actions: pd.DataFrame          # action, evidence, value, basis
    basis: str = field(default=BASIS)

    @property
    def period(self) -> str:
        return MONTH_LABELS[self.month - 1]


def _results(m: int) -> pd.DataFrame:
    a, p, b = actuals(2011), actuals(2010), budget_2011().statements
    cols = {"Month actual": kpis(a, [m]), "Month budget": kpis(b, [m]), "YTD actual": kpis(a, range(1, m + 1)),
            "YTD budget": kpis(b, range(1, m + 1)), "YTD last year": kpis(p, range(1, m + 1))}
    return pd.DataFrame(cols)


def _outlook(m: int) -> tuple[pd.DataFrame, str]:
    b = budget_2011().statements
    keys = {"net_revenue": "Net revenue", "gross_profit": "Gross profit", "opex": "Operating expenses", "ebitda": "EBITDA"}
    wape = accuracy()["all"].at[best_method(), "WAPE"]
    if m < 12:
        y = year_end(m)[list(keys)].sum()
        t = pd.DataFrame({"FY2011 budget": b[list(keys)].sum(), "FY2011 outlook": y}).rename(keys)
        ytd = actuals(2011).loc[1:m].sum()
        gap = t.at["EBITDA", "FY2011 outlook"] - t.at["EBITDA", "FY2011 budget"]
        note = (f"With {m} month{'s' if m > 1 else ''} closed, FY2011 EBITDA is heading for {usd(t.at['EBITDA', 'FY2011 outlook'])}, {usd(gap)} "
                f"{'above' if gap > 0 else 'below'} budget. Remaining months repeat last year's sales, with budgeted "
                f"cost drivers and marketplace fees at the year-to-date rate of {ytd['marketplace_fees'] / ytd['net_revenue']:.1%} of revenue.")
    else:
        f = named("Base").statements
        t = pd.DataFrame({"FY2011 actual": actuals(2011)[list(keys)].sum(), "FY2012 outlook": f[list(keys)].sum()}).rename(keys)
        drop = t.at["EBITDA", "FY2012 outlook"] / t.at["EBITDA", "FY2011 actual"] - 1
        note = (f"FY2012 sales are forecast flat while payroll, unit costs and fulfillment rates rise, so EBITDA {'falls' if drop < 0 else 'rises'} {abs(drop):.0%} to "
                f"{usd(t.at['EBITDA', 'FY2012 outlook'])}. The sales method missed by {wape:.1%} on average in backtests, all within FY2011.")
    t["Change"] = t.iloc[:, 1] - t.iloc[:, 0]
    return t, note


def _scenarios(m: int) -> tuple[pd.DataFrame, str]:
    if m == 12:
        t = comparison().loc[["net_revenue", "gross_profit", "ebitda", "net_income", "ending_cash"]]
        t.index = ["Net revenue", "Gross profit", "EBITDA", "Net income", "Ending cash"]
        note = (f"FY2012. In the Base plan demand could fall {abs(demand_drop_to_zero_ebitda()):.0%} before EBITDA reaches zero. "
                f"Downside combines 10% less demand, 2% lower prices, 5% higher unit costs and 2 points more inflation.")
        return t, note
    keys = {"net_revenue": "Net revenue", "gross_profit": "Gross profit", "ebitda": "EBITDA"}
    t = pd.DataFrame({n: year_end(m, lv)[list(keys)].sum() for n, lv in assumptions()["scenarios"].items()}).rename(keys)
    return t, f"FY2011 full year, with each scenario applied only to the {12 - m} month{'s' if m < 11 else ''} still open."


def _risks(m: int, scen: pd.DataFrame) -> list[str]:
    ytd = range(1, m + 1)
    a, v = actuals(2011).loc[1:m], budget_vs_actual(ytd)
    cust = concentration(customers(through=m)["net_sales"])
    uk = countries()["net_sales"] if m == 12 else None
    out = [f"Demand: the Downside case takes EBITDA to {'-' if scen.at['EBITDA', 'Downside'] < 0 else ''}{usd(scen.at['EBITDA', 'Downside'])}, "
           f"{usd(scen.at['EBITDA', 'Base'] - scen.at['EBITDA', 'Downside'])} below Base."]
    if v.at["net_revenue", "variance"] < 0:
        out.append(f"Revenue: year-to-date net revenue is {abs(v.at['net_revenue', 'variance_pct']):.1%} below budget, so a budget built on "
                   f"{assumptions()['cases']['budget_2011']['customer_growth']:.0%} customer growth is not being met.")
    if v.at["marketplace_fees", "actual"] > 0:
        out.append(f"Marketplace fees: {usd(v.at['marketplace_fees', 'actual'])} year to date with no budget (observed).")
    out.append(f"Customer concentration: the ten largest customers are {cust['top_10']:.0%} of identified sales; the largest is {cust['top_1']:.1%} (observed).")
    if uk is not None:
        out.append(f"Market concentration: the UK is {uk['United Kingdom'] / uk.sum():.0%} of net sales (observed).")
    low = a["cash"].idxmin()
    out.append(f"Cash: the lowest month-end balance so far was {usd(a['cash'].min())} in {MONTH_LABELS[low - 1]}. Inventory is built before the "
               f"autumn peak, so cash dips each summer (simulated).")
    return out


def _opportunities(m: int) -> list[str]:
    g = products(2011, None, m)
    grow, disc = g[g["flag"] == "Growing and profitable"], pricing_opportunity(through=m)
    top = g.iloc[0]
    return [f"{len(grow)} large products are growing with above-median margins and brought in {usd(grow['contribution'].sum())} of contribution.",
            f"{top['name'].title()} is the largest contributor at {usd(top['contribution'])}.",
            f"{len(disc)} large products sell below 80% of list price. Moving them to 80% would add {usd(disc['uplift'].sum())} if volume held."]


def _actions(m: int) -> pd.DataFrame:
    ytd = range(1, m + 1)
    g, v, cd = products(2011, None, m), budget_vs_actual(ytd), cost_drivers(ytd)
    rows = []
    lose = g[g["flag"] == "Loses money"]
    if len(lose):
        rows.append(("Reprice, repack or drop products that lose money",
                     f"{len(lose)} products cost {usd(lose['contribution'].sum())} more to buy, ship and sell than they earned year to date. The typical one "
                     f"sold at {lose['price_realization'].median():.0%} of its list price.",
                     -lose["contribution"].sum(), "Observed prices, simulated unit costs"))
    disc = pricing_opportunity(through=m)
    if len(disc):
        rows.append(("Set a discount floor at 80% of list price", f"{len(disc)} of the largest products sell below it. The value assumes no lost volume.",
                     disc["uplift"].sum(), "Observed prices"))
    fees = v.at["marketplace_fees", "actual"]
    if fees > 0:
        rows.append(("Give marketplace fees a budget line and an owner", f"{usd(fees)} was booked against a zero budget. The data does not show which "
                     f"sales came through the marketplace, so ask Sales for its margin before cutting it.", float("nan"), "Observed"))
    rate = cd.at["fulfillment", "rate"]
    if rate > 25_000:
        rows.append(("Renegotiate fulfillment rates", f"Fewer orders hid it, but each order cost more: rates added {usd(rate)} against budget.", rate, "Simulated rates"))
    fall = g[g["flag"] == "Underperforming"]
    if len(fall):
        lost = (fall["prior_net_sales"] - fall["net_sales"]).sum()
        rows.append(("Review stock orders for products in steep decline", f"{len(fall)} once-large products are down over 25%, losing {usd(lost)} of "
                     f"sales against the same months last year.", float("nan"), "Observed"))
    if m == 12:
        base, actual = named("Base").statements, actuals(2011)
        gap = actual["ebitda"].sum() - base["ebitda"].sum()
        up = unit_economics(base)
        rows.append(("Agree how to close the FY2012 profit gap before approving hires",
                     f"EBITDA is forecast {usd(gap)} lower. At a {up['contribution_pct']:.0%} contribution margin, closing it through volume alone needs "
                     f"{usd(gap / up['contribution_pct'])} more net revenue.", gap, "Forecast, simulated costs"))
    return pd.DataFrame(rows, columns=["action", "evidence", "value", "basis"])


@lru_cache
def build(m: int = 12) -> Report:
    if m not in MONTHS:
        raise ValueError("month must be a fiscal month from 1 (December) to 12 (November)")
    ytd = range(1, m + 1)
    r, v, bridge = _results(m), budget_vs_actual(ytd), ebitda_bridge(ytd)
    outlook, outlook_note = _outlook(m)
    scen, scen_note = _scenarios(m)
    steps = bridge.iloc[1:-1]
    worst, best = steps.idxmin(), steps.idxmax()
    nr, eb = r.loc["Net revenue"], r.loc["EBITDA"]
    side = lambda x: "above" if x > 0 else "below"
    summary = [
        f"Net revenue was {usd(nr['YTD actual'])} year to date, {abs(v.at['net_revenue', 'variance_pct']):.1%} {side(v.at['net_revenue', 'variance'])} budget "
        f"and {abs(nr['YTD actual'] / nr['YTD last year'] - 1):.1%} {side(nr['YTD actual'] - nr['YTD last year'])} last year.",
        f"EBITDA was {'-' if eb['YTD actual'] < 0 else ''}{usd(eb['YTD actual'])}, {usd(v.at['ebitda', 'variance'])} {side(v.at['ebitda', 'variance'])} budget, "
        f"a margin of {r.at['EBITDA margin', 'YTD actual']:.1%}.",
        f"The largest drag was {worst.lower()} ({usd(steps[worst])}); the largest help was {best.lower()} ({usd(steps[best])}).",
        outlook_note]
    return Report(m, summary, r, bridge, department_variance(ytd), commentary(ytd), outlook, outlook_note, scen, scen_note,
                  _risks(m, scen), _opportunities(m), _actions(m))


if __name__ == "__main__":
    from src.reporting.report_files import to_excel, to_pdf
    rep = build(int(sys.argv[1]) if len(sys.argv) > 1 else 12)
    stem = ROOT / "reports" / f"FinPlan_Management_Report_{rep.period.replace(' ', '_')}"
    stem.with_suffix(".pdf").write_bytes(to_pdf(rep))
    stem.with_suffix(".xlsx").write_bytes(to_excel(rep))
    print(f"Wrote {stem}.pdf and .xlsx")
