import pandas as pd
import streamlit as st

from src.app import ui
from src.budgeting.plan import budget_2011
from src.financial_modeling.drivers import assumptions
from src.financial_modeling.engine import DEPARTMENTS, OPEX, headcount, integrity_checks
from src.financial_modeling.history import actuals, opening_for
from src.reporting.excel_model import title
from src.reporting.kpis import rollup

ui.page("Statements", "Income statement, balance sheet and cash flow. They are linked, so a change in one shows up in the others.")
c1, c2 = st.columns([2, 1])
case = c1.segmented_control("Year", ["FY2010 actual", "FY2011 budget", "FY2011 actual", "FY2012 forecast"], default="FY2011 actual") or "FY2011 actual"
view = c2.segmented_control("Show by", ["Month", "Quarter", "Year"], default="Quarter") or "Quarter"
f = ui.filters(*(["scenario"] if case == "FY2012 forecast" else []))
fy = int(case[2:6])
if case == "FY2012 forecast":
    plan, key = ui.scenario_plan(f.scenario), "forecast_2012"
    s, extra, label = plan.statements, plan.inputs.levers, "FORECAST"
else:
    s, extra, label = (budget_2011().statements, {}, "SIMULATED") if "budget" in case else (actuals(fy), {}, "MODELED")
    key = f"{'budget' if 'budget' in case else 'actual'}_{fy}"
opening = opening_for(fy)
t = rollup(s, view)
t["opening_cash"] = t["cash"].shift(fill_value=opening["cash"])
names = [ui.month_label(m, fy) for m in s.index] if view == "Month" else list(t.index)


def show(rows: list, bold: set, heads: set = frozenset(), sign: dict | None = None) -> None:
    out = {title(k) if k not in heads else k: (t[k] * (sign or {}).get(k, 1)).to_numpy() if k not in heads else [None] * len(t) for k in rows}
    d = pd.DataFrame(out, index=names).T
    if view != "Year" and not bold & {"total_assets"}:
        d["Full year"] = d.sum(axis=1)
        if "opening_cash" in rows:
            d.loc[title("opening_cash"), "Full year"], d.loc[title("cash"), "Full year"] = opening["cash"], s["cash"].iloc[-1]
    ui.table(d, bold={title(k) for k in bold}, heads=heads, first="USD")


tabs = st.tabs(["Income statement", "Balance sheet", "Cash flow", "Schedules", "Checks"])
with tabs[0]:
    ui.section(f"Income statement, {case}", label)
    show(["gross_sales", "returns", "discounts", "shipping_income", "net_revenue", "cogs", "gross_profit", *OPEX, "opex", "ebitda", "depreciation", "ebit",
          "interest", "ebt", "tax", "net_income"], {"net_revenue", "gross_profit", "opex", "ebitda", "ebit", "net_income"})
with tabs[1]:
    ui.section(f"Balance sheet, {case}", label, note="Balances at the end of each period.")
    show(["Assets", "cash", "receivables", "inventory", "ppe_net", "total_assets", "Liabilities", "payables", "accrued", "tax_payable", "loan", "total_liabilities",
          "Equity", "share_capital", "retained_earnings", "total_equity"], {"total_assets", "total_liabilities", "total_equity"}, {"Assets", "Liabilities", "Equity"})
with tabs[2]:
    ui.section(f"Cash flow statement, {case}", label, note="Cash is always calculated. It is never adjusted to make the balance sheet balance.")
    show(["net_income", "depreciation", "wc_change", "cfo", "cfi", "cff", "net_cash_flow", "opening_cash", "cash"], {"cfo", "cfi", "cff", "cash"})
with tabs[3]:
    ui.section("Working capital", label, note="Receivables + inventory - payables - accruals - tax owed.")
    t["net_working_capital"] = t["receivables"] + t["inventory"] - t["payables"] - t["accrued"] - t["tax_payable"]
    d = pd.DataFrame({title(k): t[k].to_numpy() for k in ("receivables", "inventory", "payables", "accrued", "tax_payable", "net_working_capital")}, index=names).T
    ui.table(d, bold={title("net_working_capital")}, first="End of period, USD")
    ui.section("Fixed assets and depreciation", label)
    t["opening_ppe"] = t["ppe_net"].shift(fill_value=opening["ppe_net"])
    ui.table(pd.DataFrame({"Opening": t["opening_ppe"].to_numpy(), "Purchases": t["capex"].to_numpy(), "Depreciation": -t["depreciation"].to_numpy(),
                           "Closing": t["ppe_net"].to_numpy()}, index=names).T, bold={"Closing"}, first="USD")
    ui.section("Retained earnings", label)
    t["opening_re"] = t["retained_earnings"].shift(fill_value=opening["retained_earnings"])
    ui.table(pd.DataFrame({"Opening": t["opening_re"].to_numpy(), "Net income": t["net_income"].to_numpy(), "Dividends": -t["dividends"].to_numpy(),
                           "Closing": t["retained_earnings"].to_numpy()}, index=names).T, bold={"Closing"}, first="USD")
    ui.section("Headcount and payroll", "SIMULATED", note="People employed at year end, and the year's payroll with benefits.")
    hire = {"department": extra.get("hire_department", "Operations"), "month": extra.get("hire_month", 1), "people": extra["hires"]} if extra.get("hires") else None
    people = headcount(assumptions()["cases"][key], hire)
    ui.table(pd.DataFrame({"Start of year": people.iloc[0], "End of year": people.iloc[-1], "Payroll": [s[f"payroll_{d}"].sum() for d in DEPARTMENTS]}),
             {"Start of year": "int", "End of year": "int"}, first="Department")
with tabs[4]:
    ui.section("Integrity checks", note="The largest gap in any month. Each should be zero.")
    c = integrity_checks(s, opening)
    ui.table(pd.DataFrame({"Largest gap": c["largest_gap"].map(lambda x: f"${x:,.2f}"), "Result": c["passed"].map({True: "PASS", False: "FAIL"})}),
             "raw", first="Rule", colored={"Result": c["passed"].map({True: 1, False: -1})})
    st.caption("Statements are recalculated on this page each time, so these checks are live.")
