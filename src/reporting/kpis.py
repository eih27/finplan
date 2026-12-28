"""One definition of every KPI, used by the app, the reports and the docs."""
from __future__ import annotations

import pandas as pd

from src.financial_modeling.drivers import MONTHS, assumptions

QUARTERS = {1: range(1, 4), 2: range(4, 7), 3: range(7, 10), 4: range(10, 13)}
BALANCES = ["cash", "receivables", "inventory", "ppe_net", "total_assets", "payables", "accrued", "tax_payable", "loan",
            "total_liabilities", "share_capital", "retained_earnings", "total_equity"]

# name: (how it is calculated, what a higher number means, format)
DEFINITIONS = {
    "Net revenue": ("Gross sales - returns - discounts and adjustments + shipping income", "good", "usd"),
    "Revenue growth": ("Net revenue / net revenue in the same months a year earlier - 1", "good", "pct"),
    "Gross profit": ("Net revenue - cost of goods sold", "good", "usd"),
    "Gross margin": ("Gross profit / net revenue", "good", "pct"),
    "Operating expenses": ("Payroll, marketing, fulfillment, technology, fees and G&A. Excludes depreciation", "bad", "usd"),
    "EBITDA": ("Gross profit - operating expenses", "good", "usd"),
    "EBITDA margin": ("EBITDA / net revenue", "good", "pct"),
    "Operating profit": ("EBITDA - depreciation (EBIT)", "good", "usd"),
    "Net income": ("Operating profit - interest - taxes", "good", "usd"),
    "Operating cash flow": ("Net income + depreciation + change in working capital", "good", "usd"),
    "Budget attainment": ("Actual net revenue / budgeted net revenue", "good", "pct"),
}


def kpis(s: pd.DataFrame, months=None) -> pd.Series:
    """The KPIs that need only one set of statements."""
    t = s.loc[list(MONTHS if months is None else months)].sum()
    net = t["net_revenue"]
    share = lambda x: x / net if net else float("nan")
    return pd.Series({
        "Net revenue": net, "Gross profit": t["gross_profit"], "Gross margin": share(t["gross_profit"]),
        "Operating expenses": t["opex"], "EBITDA": t["ebitda"], "EBITDA margin": share(t["ebitda"]),
        "Operating profit": t["ebit"], "Net income": t["net_income"], "Operating cash flow": t["cfo"]})


def rollup(s: pd.DataFrame, view: str) -> pd.DataFrame:
    """Statements by Month, Quarter or Year. Flows are added up; balances take the last month."""
    if view == "Month":
        return s
    groups = {f"Q{q}": list(m) for q, m in QUARTERS.items()} if view == "Quarter" else {"Full year": list(MONTHS)}
    return pd.DataFrame({name: pd.concat([s.loc[m].drop(columns=BALANCES).sum(), s.loc[m[-1], BALANCES]])
                         for name, m in groups.items()}).T


def health(s: pd.DataFrame, months=None) -> pd.DataFrame:
    """Balance-sheet health at the end of the period. `ok` compares with the stated rule of thumb."""
    m = list(MONTHS if months is None else months)
    p, end = s.loc[m], s.loc[m[-1]]
    current = end[["cash", "receivables", "inventory"]].sum() / end[["payables", "accrued", "tax_payable"]].sum()
    cover = p["ebit"].sum() / p["interest"].sum()
    floor = assumptions()["financing"]["minimum_cash"]
    cash_conversion = p["cfo"].sum() / p["ebitda"].sum() if p["ebitda"].sum() > 0 else float("nan")
    rows = {
        "Lowest month-end cash": (p["cash"].min(), "usd", p["cash"].min() >= floor, f"Above the ${floor:,.0f} minimum"),
        "Current ratio": (current, "x", current >= 1.5, "Current assets / current liabilities, 1.5x or more"),
        "Interest cover": (cover, "x", cover >= 3, "Operating profit / interest, 3x or more"),
        "Debt to EBITDA": (end["loan"] / (p["ebitda"].sum() * 12 / len(m)), "x",
                           0 <= end["loan"] / (p["ebitda"].sum() * 12 / len(m)) <= 3, "Loan / annualized EBITDA, 3x or less"),
        "Cash conversion": (cash_conversion, "pct", cash_conversion >= 0.6, "Operating cash flow / EBITDA, 60% or more"),
    }
    return pd.DataFrame(rows, index=["value", "format", "ok", "rule"]).T
