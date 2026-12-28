import pandas as pd
import streamlit as st

from src.app import ui
from src.config import rules
from src.financial_modeling.drivers import assumptions
from src.financial_modeling.engine import DEPARTMENTS, OPEX
from src.reporting.excel_model import title
from src.reporting.kpis import DEFINITIONS

ui.page("Assumptions", "The dataset has sales but no costs. These are the numbers I made up to fill the gap, and the formulas that use them.")
ui.filters()
a = assumptions()
ui.section("What the labels mean")
ui.table(pd.DataFrame({"Meaning": ui.LABELS}), "raw", first="Label", text=("Meaning",))
tabs = st.tabs(["Cost drivers", "Balance sheet and financing", "Scenarios", "KPI formulas", "Account sources"])
with tabs[0]:
    ui.section("Drivers by year", "SIMULATED", note="Edit config/assumptions.yaml to change these for the whole project. Use Build the budget or What if to try ideas.")
    rows = {"Unit cost increase": ("unit_cost_increase", "pct"), "Price increase": ("price_increase", "pct"), "Customer growth": ("customer_growth", "pct"), "Benefits, share of salary": ("benefits_rate", "pct"),
            "Marketing, share of net revenue": ("marketing_pct", "pct"), "Card processing, share of net revenue": ("payment_processing_pct", "pct"), "Fulfillment per order": ("fulfillment_per_order", "usd2"),
            "Fulfillment per unit": ("fulfillment_per_unit", "usd3"), "Software per month": ("software_per_month", "usd"), "Rent per month": ("rent_per_month", "usd"), "Professional fees per month": ("professional_per_month", "usd")}
    show = lambda v, k: "" if v is None else f"${v:.3f}" if k == "usd3" else ui.fmt(v, k)
    names = {"actual_2010": "FY2010 actual", "budget_2011": "FY2011 budget", "actual_2011": "FY2011 actual", "forecast_2012": "FY2012 forecast"}
    ui.table(pd.DataFrame({n: {r: show(a["cases"][c].get(k), kind) for r, (k, kind) in rows.items()} for c, n in names.items()}), "raw", first="Driver")
    st.caption("Actual price and customer changes are observed, so those cells are blank for actual years.")
    ui.section("People and salaries", "SIMULATED")
    ui.table(pd.DataFrame({f"{n}: {w}": {d: a["cases"][c][k][d] for d in DEPARTMENTS} for c, n in names.items() for w, k in (("people", "headcount"), ("salary", "salary"))}),
             {f"{n}: people": "int" for n in names.values()}, first="Department")
    ui.section("Unit cost, share of list price", "SIMULATED")
    ui.table(pd.DataFrame({"Share": a["cost_ratio_of_list_price"]}), "pct", first="Category")
with tabs[1]:
    ui.section("Opening balance, November 30, 2009", "SIMULATED")
    ui.table(pd.DataFrame({"USD": {title(k): v for k, v in a["opening_balance"].items()}}), first="Account")
    ui.section("Working capital and financing", "SIMULATED")
    w, n = a["working_capital"], a["financing"]
    ui.table(pd.DataFrame({"Value": {**{title(k): f"{v} days" for k, v in w.items()}, "Tax rate": f"{n['tax_rate']:.0%}", "Loan rate": f"{n['loan_rate']:.0%}", "Loan repayment per month": ui.usd(n["loan_repayment_per_month"]),
                                     "Dividend, share of net income": f"{n['dividend_payout']:.0%}", "Asset life": f"{n['asset_life_months']} months", "Minimum cash (warning only)": ui.usd(n["minimum_cash"])}}), "raw", first="Assumption")
    st.caption(f"Exchange rate: a constant {rules()['currency']['gbp_usd_rate']} USD per GBP, the average of 24 months of Federal Reserve data.")
with tabs[2]:
    ui.section("Predefined scenarios", "SIMULATED", note="Percent change from the FY2012 Base plan.")
    keys = sorted({k for s in a["scenarios"].values() for k in s})
    ui.table(pd.DataFrame({n: {title(k): f"{s.get(k, 0):+.0%}" if s.get(k) else "no change" for k in keys} for n, s in a["scenarios"].items()}), "raw", first="Lever")
with tabs[3]:
    ui.section("How each KPI is calculated")
    ui.table(pd.DataFrame({"Formula": {k: v[0] for k, v in DEFINITIONS.items()}}), "raw", first="KPI", text=("Formula",))
with tabs[4]:
    ui.section("Where each cost line comes from")
    ui.table(pd.DataFrame({title(k): {"Department": d, "Behavior": b.title(), "Source": s} for k, (d, b, s) in OPEX.items()}).T, "raw", first="Account", text=("Department",))
