import pandas as pd
import streamlit as st

from src.app import ui
from src.data.load import COSTS, quarters, year
from src.model.engine import plan_2025, outlook, total

ui.page("Statements", "Income statement, balance sheet and cash flow, as reported and as projected. The three are linked, so profit ends up in cash and equity.")
c = st.container(horizontal=True, gap="large")
case = c.segmented_control("Year", ["2023", "2024", "2025 plan", "2025", "2026", "2027"], default="2025") or "2025"
d, o = quarters(), outlook()
y = int(case[:4])
s = plan_2025()[1] if "plan" in case else o.loc[year(2027)] if y == 2027 else pd.concat([d.loc["2026Q1":"2026Q3"], o.iloc[:1]]) if y == 2026 else d.loc[year(y)]
what = {"2025 plan": "our plan, $ millions", "2026": "reported to Q3, then our outlook, $ millions", "2027": "our outlook, $ millions"}.get(case, "reported, $ millions")
names = [f"Q{q[-1]}{' (f)' if case == '2026' and q == '2026Q4' else ''}" for q in s.index]


def show(rows: dict, bold=(), heads=(), full: bool = True) -> None:
    t = pd.DataFrame({n: s[k].to_numpy() * f if k else [None] * 4 for n, (k, f) in rows.items()}, index=names).T
    if full:
        t["Full year"] = t.sum(axis=1)
        if "Cash at the start" in rows:
            t.loc["Cash at the start", "Full year"], t.loc["Cash at the end", "Full year"] = t.iloc[:, 0]["Cash at the start"], t[names[-1]]["Cash at the end"]
    ui.table(t.astype(object), bold=bold, heads=heads)


tabs = st.tabs(["Income statement", "Balance sheet", "Cash flow"])
with tabs[0]:
    ui.section("Income statement", what)
    show({"Revenue": ("revenue", 1), **{n: (k, -1) for k, n in COSTS.items()}, "Operating income": ("operating_income", 1), "Interest and other": ("other_income", 1), "Tax": ("tax", -1), "Net income": ("net_income", 1)},
         {"Revenue", "Operating income", "Net income"})
    t = total(s)
    st.caption(f"Restaurant margin {t['restaurant_margin']:.1%}, operating margin {t['operating_margin']:.1%}.")
with tabs[1]:
    ui.section("Balance sheet", what, note="At the end of each quarter.")
    s = s.assign(accrued=s["accrued_payroll"] + s["accrued_other"])
    show({"Assets": (None, 1), "Cash": ("cash", 1), "Short-term investments": ("investments", 1), "Receivables": ("receivables", 1), "Inventory": ("inventory", 1), "Restaurants and equipment": ("property", 1),
          "Leases, right to use": ("lease_assets", 1), "Other assets": ("other_assets", 1), "Total assets": ("total_assets", 1), "Liabilities and equity": (None, 1), "Payables": ("payables", 1),
          "Accrued pay and other": ("accrued", 1), "Gift cards and rewards owed": ("unearned", 1), "Lease debt": ("lease_liabilities", 1), "Other liabilities": ("other_liabilities", 1),
          "Total liabilities": ("total_liabilities", 1), "Equity": ("equity", 1)}, {"Total assets", "Total liabilities", "Equity"}, {"Assets", "Liabilities and equity"}, False)
with tabs[2]:
    s = s.assign(start=s["cash_and_restricted"] - s["change_in_cash"], other_ops=s["cash_from_operations"] - s["net_income"] - s["depreciation"] - s["stock_comp"],
                 other_inv=s["cash_from_investing"] + s["capex"], other_fin=s["cash_from_financing"] + s["buybacks"] + s["fx_on_cash"])
    ui.section("Cash flow", what)
    show({"Net income": ("net_income", 1), "Depreciation": ("depreciation", 1), "Stock pay": ("stock_comp", 1), "Working capital and other": ("other_ops", 1), "Cash from operations": ("cash_from_operations", 1),
          "Spending on restaurants": ("capex", -1), "Investments bought and sold": ("other_inv", 1), "Stock bought back": ("buybacks", -1), "Other financing and currency": ("other_fin", 1),
          "Change in cash": ("change_in_cash", 1), "Cash at the start": ("start", 1), "Cash at the end": ("cash_and_restricted", 1)}, {"Cash from operations", "Change in cash", "Cash at the end"})
    st.caption("Cash here includes a small restricted balance, as the cash flow statement does.")
