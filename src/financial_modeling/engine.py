"""The calculation engine. Actuals, budget, forecast and every scenario pass through `run_year`.

One year in, twelve months of linked income statement, balance sheet and cash flow out.
Costs are positive numbers; contra-revenue (returns, discounts) is negative.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src.financial_modeling.drivers import MONTHS, assumptions

DEPARTMENTS = assumptions()["departments"]
OBSERVED = ["marketplace_fees", "commission", "samples", "bank_charges", "bad_debt"]

# account: (department, behavior, where the number comes from)
OPEX = {
    **{f"payroll_{d}": (d, "FIXED", "SIMULATED") for d in DEPARTMENTS},
    "marketplace_fees": ("Sales", "VARIABLE", "OBSERVED"),
    "commission": ("Sales", "VARIABLE", "OBSERVED"),
    "marketing_programs": ("Marketing", "VARIABLE", "SIMULATED"),
    "samples": ("Marketing", "VARIABLE", "OBSERVED"),
    "fulfillment": ("Operations", "VARIABLE", "SIMULATED"),
    "software": ("Technology", "FIXED", "SIMULATED"),
    "payment_processing": ("General and Administration", "VARIABLE", "SIMULATED"),
    "bank_charges": ("General and Administration", "VARIABLE", "OBSERVED"),
    "bad_debt": ("General and Administration", "VARIABLE", "OBSERVED"),
    "rent": ("General and Administration", "FIXED", "SIMULATED"),
    "professional_fees": ("General and Administration", "FIXED", "SIMULATED"),
}
FIXED = [a for a, (_, b, _) in OPEX.items() if b == "FIXED"]
VARIABLE = [a for a, (_, b, _) in OPEX.items() if b == "VARIABLE"]


@dataclass(frozen=True)
class YearInputs:
    """Everything `run_year` needs, already at monthly level."""
    revenue: pd.DataFrame              # gross_sales, returns, discounts, shipping_income, orders, units, cogs
    observed_costs: pd.DataFrame       # the five OBSERVED accounts
    case: dict                         # cost drivers from config/assumptions.yaml
    levers: dict = field(default_factory=dict)


def opening_balance() -> dict:
    o = dict(assumptions()["opening_balance"])
    o["retained_earnings"] = (o["cash"] + o["receivables"] + o["inventory"] + o["ppe_net"]
                              - o["payables"] - o["accrued"] - o["tax_payable"] - o["loan"] - o["share_capital"])
    return o


def headcount(case: dict, extra: dict | None = None) -> pd.DataFrame:
    """People employed each month, by department."""
    h = pd.DataFrame({d: float(case["headcount"][d]) for d in DEPARTMENTS}, index=MONTHS)
    for hire in case["hires"] + ([extra] if extra else []):
        h.loc[hire["month"]:, hire["department"]] += hire["people"]
    return h


def _opex(x: YearInputs, net_revenue: pd.Series) -> pd.DataFrame:
    c, lv, r = x.case, x.levers, x.revenue
    inflation, other = 1 + lv.get("inflation", 0.0), 1 + lv.get("opex", 0.0)
    extra = ({"department": lv.get("hire_department", "Operations"), "month": lv.get("hire_month", 1),
              "people": lv["hires"]} if lv.get("hires") else None)
    people = headcount(c, extra)
    out = {}
    for d in DEPARTMENTS:
        out[f"payroll_{d}"] = people[d] * c["salary"][d] / 12 * (1 + c["benefits_rate"]) * inflation
    out["fulfillment"] = (r["orders"] * c["fulfillment_per_order"] + r["units"] * c["fulfillment_per_unit"]) * inflation
    out["marketing_programs"] = net_revenue * c["marketing_pct"] * (1 + lv.get("marketing", 0.0))
    out["payment_processing"] = net_revenue * c["payment_processing_pct"]
    for account, key in (("software", "software_per_month"), ("rent", "rent_per_month"),
                         ("professional_fees", "professional_per_month")):
        out[account] = pd.Series(c[key] * inflation * other, index=MONTHS)
    for account in OBSERVED:
        out[account] = x.observed_costs[account]
    return pd.DataFrame(out)[list(OPEX)].astype(float)


def run_year(x: YearInputs, opening: dict) -> pd.DataFrame:
    a = assumptions()
    wc, fin = a["working_capital"], a["financing"]
    s = x.revenue.astype(float).copy()

    # ---- Income statement ----
    s["net_revenue"] = s["gross_sales"] + s["returns"] + s["discounts"] + s["shipping_income"]
    s["gross_profit"] = s["net_revenue"] - s["cogs"]
    opex = _opex(x, s["net_revenue"])
    s = s.join(opex)
    s["opex"] = opex.sum(axis=1)
    s["ebitda"] = s["gross_profit"] - s["opex"]
    s["capex"] = pd.Series(x.case["capex"], index=MONTHS, dtype=float) * (1 + x.levers.get("capex", 0.0))
    new_assets = s["capex"].cumsum().shift(fill_value=0.0)          # bought in earlier months this year
    s["depreciation"] = opening["existing_monthly_depreciation"] + new_assets / fin["asset_life_months"]
    s["ebit"] = s["ebitda"] - s["depreciation"]
    s["loan"] = opening["loan"] - fin["loan_repayment_per_month"] * pd.Series(MONTHS, index=MONTHS)
    s["interest"] = s["loan"].shift(fill_value=opening["loan"]) * fin["loan_rate"] / 12
    s["ebt"] = s["ebit"] - s["interest"]
    tax_to_date = (s["ebt"].cumsum() * fin["tax_rate"]).clip(lower=0.0)
    s["tax"] = tax_to_date.diff().fillna(tax_to_date.iloc[0])
    s["net_income"] = s["ebt"] - s["tax"]

    # ---- Balance sheet, except cash ----
    s["receivables"] = s["net_revenue"] * wc["days_sales_outstanding"] / 30
    # Stock is held for the next three months. Past November we assume next winter looks like this one.
    ahead = pd.concat([s["cogs"], s["cogs"].iloc[:3]], ignore_index=True)
    s["inventory"] = [ahead.iloc[i + 1:i + 4].sum() * wc["days_inventory"] / 90 for i in range(12)]
    s["purchases"] = s["cogs"] + s["inventory"].diff().fillna(s["inventory"].iloc[0] - opening["inventory"])
    s["payables"] = s["purchases"] * wc["days_payable"] / 30
    s["accrued"] = s["opex"] * wc["days_accrued_opex"] / 30
    payable, balance = [], opening["tax_payable"]
    for m in MONTHS:
        balance = 0.0 if m % 3 == 0 else balance + s.at[m, "tax"]
        payable.append(balance)
    s["tax_payable"] = payable
    s["ppe_net"] = opening["ppe_net"] + (s["capex"] - s["depreciation"]).cumsum()
    s["share_capital"] = float(opening["share_capital"])
    s["dividends"] = 0.0
    s.at[12, "dividends"] = fin["dividend_payout"] * max(0.0, s["net_income"].sum())
    s["retained_earnings"] = opening["retained_earnings"] + (s["net_income"] - s["dividends"]).cumsum()

    # ---- Cash flow. Cash is a result, never a balancing figure ----
    def change(col: str) -> pd.Series:
        return s[col] - s[col].shift(fill_value=opening[col])

    s["wc_change"] = (change("payables") + change("accrued") + change("tax_payable")
                      - change("receivables") - change("inventory"))
    s["cfo"] = s["net_income"] + s["depreciation"] + s["wc_change"]
    s["cfi"] = -s["capex"]
    s["cff"] = -fin["loan_repayment_per_month"] - s["dividends"]
    s["net_cash_flow"] = s["cfo"] + s["cfi"] + s["cff"]
    s["cash"] = opening["cash"] + s["net_cash_flow"].cumsum()
    s["total_assets"] = s[["cash", "receivables", "inventory", "ppe_net"]].sum(axis=1)
    s["total_liabilities"] = s[["payables", "accrued", "tax_payable", "loan"]].sum(axis=1)
    s["total_equity"] = s["share_capital"] + s["retained_earnings"]
    s.index.name = "fm"
    return s


def closing_balance(s: pd.DataFrame, opening: dict) -> dict:
    """The next year's opening balance."""
    keys = ["cash", "receivables", "inventory", "ppe_net", "payables", "accrued", "tax_payable",
            "loan", "share_capital", "retained_earnings"]
    out = {k: float(s[k].iloc[-1]) for k in keys}
    out["existing_monthly_depreciation"] = (opening["existing_monthly_depreciation"]
                                            + s["capex"].sum() / assumptions()["financing"]["asset_life_months"])
    return out


def integrity_checks(s: pd.DataFrame, opening: dict) -> pd.DataFrame:
    """Largest monthly gap for each rule, in dollars. Every gap should be zero."""
    def roll(col: str, start: float) -> pd.Series:
        return s[col].shift(fill_value=start)

    accounts = [("receivables", -1), ("inventory", -1), ("payables", 1), ("accrued", 1), ("tax_payable", 1)]
    movement = sum(sign * (s[a] - roll(a, opening[a])) for a, sign in accounts)
    gaps = {
        "Assets = liabilities + equity": s["total_assets"] - s["total_liabilities"] - s["total_equity"],
        "Cash flow explains the cash balance": s["cash"] - roll("cash", opening["cash"]) - s[["cfo", "cfi", "cff"]].sum(axis=1),
        "Retained earnings = prior + net income - dividends":
            s["retained_earnings"] - roll("retained_earnings", opening["retained_earnings"]) - s["net_income"] + s["dividends"],
        "Fixed assets = prior + capex - depreciation":
            s["ppe_net"] - roll("ppe_net", opening["ppe_net"]) - s["capex"] + s["depreciation"],
        "Working capital movement = cash flow line": movement - s["wc_change"],
        "Departments add up to operating expenses": s[list(OPEX)].sum(axis=1) - s["opex"],
    }
    out = pd.DataFrame({"largest_gap": {k: float(v.abs().max()) for k, v in gaps.items()}})
    out["passed"] = out["largest_gap"] < 0.01
    return out
