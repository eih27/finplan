import copy

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.budgeting.plan import budget_2011, make_budget, ratios
from src.financial_modeling.drivers import CATEGORIES, MONTHS, assumptions
from src.financial_modeling.engine import DEPARTMENTS, FIXED, OPEX, VARIABLE, headcount
from src.reporting.excel_model import title
from src.reporting.kpis import rollup

ui.page("Build the FY2011 budget", "Change a driver and the budget rebuilds. It uses FY2010 data only, so there is no hindsight in it.")
f = ui.filters("department")
case = copy.deepcopy(assumptions()["cases"]["budget_2011"])
version = st.session_state.setdefault("budget_version", 0)          # a new number gives every control a fresh key, which resets it


def reset() -> None:
    st.session_state["budget_version"] += 1


def pct(col, label: str, value: float, step=0.5, **kw) -> float:
    return col.number_input(label, value=round(value * 100, 2), step=step, key=f"b_{label}_{version}", **kw) / 100


ui.section("Drivers", "SIMULATED", note="These start at the approved budget. Your draft clears when you leave this page, so download it first.")
tabs = st.tabs(["Revenue", "People", "Costs", "Seasonality and mix"])
with tabs[0]:
    c = st.columns(4)
    case["customer_growth"] = pct(c[0], "Customer growth, %", case["customer_growth"], min_value=-100.0)
    case["orders_per_customer_growth"] = pct(c[1], "Orders per customer growth, %", case["orders_per_customer_growth"], min_value=-100.0)
    case["price_increase"] = pct(c[2], "Price increase, %", case["price_increase"], min_value=-90.0)
    returns = pct(c[3], "Returns, % of gross sales", -ratios(2010)["returns"], 0.1, min_value=0.0, max_value=100.0)
with tabs[1]:
    people = pd.DataFrame({"People at start": case["headcount"], "Salary (USD)": case["salary"], "New hires": 0, "Hire month (1 = Dec)": 1}).loc[DEPARTMENTS]
    for h in case["hires"]:
        people.loc[h["department"], ["New hires", "Hire month (1 = Dec)"]] = h["people"], h["month"]
    whole = st.column_config.NumberColumn(min_value=0, step=1, required=True)
    people = st.data_editor(people, key=f"b_people_{version}", width="stretch",
                            column_config={"People at start": whole, "New hires": whole, "Salary (USD)": st.column_config.NumberColumn(min_value=0, step=500, format="$%,.0f", required=True),
                                           "Hire month (1 = Dec)": st.column_config.NumberColumn(min_value=1, max_value=12, step=1, required=True)})
    case["headcount"], case["salary"] = people["People at start"].to_dict(), people["Salary (USD)"].to_dict()
    case["hires"] = [{"department": d, "month": int(r["Hire month (1 = Dec)"]), "people": int(r["New hires"])} for d, r in people.iterrows() if r["New hires"]]
    case["benefits_rate"] = pct(st.columns(4)[0], "Benefits, % of salary", case["benefits_rate"], min_value=0.0)
with tabs[2]:
    c = st.columns(4)
    case["unit_cost_increase"] = pct(c[0], "Unit cost increase, %", case["unit_cost_increase"], min_value=-90.0)
    case["marketing_pct"] = pct(c[1], "Marketing, % of net revenue", case["marketing_pct"], 0.1, min_value=0.0)
    case["payment_processing_pct"] = pct(c[2], "Card processing, % of net revenue", case["payment_processing_pct"], 0.1, min_value=0.0)
    case["fulfillment_per_order"] = c[3].number_input("Fulfillment per order, USD", 0.0, value=case["fulfillment_per_order"], step=0.5, key=f"b_fo_{version}")
    c = st.columns(4)
    case["fulfillment_per_unit"] = c[0].number_input("Fulfillment per unit, USD", 0.0, value=case["fulfillment_per_unit"], step=0.005, format="%.3f", key=f"b_fu_{version}")
    for col, k, name in zip(c[1:], ("software_per_month", "rent_per_month", "professional_per_month"), ("Software", "Rent", "Professional fees")):
        case[k] = col.number_input(f"{name} per month, USD", 0, value=int(case[k]), step=500, key=f"b_{k}_{version}")
with tabs[3]:
    left, right = st.columns(2)
    left.caption("Change a month's volume, %. Zero keeps the FY2010 season.")
    season = left.data_editor(pd.DataFrame({"Volume change, %": 0.0}, index=[ui.month_label(m) for m in MONTHS]), key=f"b_season_{version}", width="stretch", height=460)
    right.caption("Tilt sales toward a category, %. Total units stay the same.")
    mix = right.data_editor(pd.DataFrame({"Mix shift, %": [case["mix_shift"].get(c, 0.0) * 100 for c in CATEGORIES]}, index=CATEGORIES), key=f"b_mix_{version}", width="stretch")
    case["mix_shift"] = (mix["Mix shift, %"].fillna(0) / 100).to_dict()
st.button("Reset to the approved budget", on_click=reset)

changes = {m: v / 100 for m, v in zip(MONTHS, season["Volume change, %"].fillna(0)) if v}
base_rate = -ratios(2010)["returns"]
draft = make_budget(case, changes, None if abs(returns - base_rate) < 5.1e-5 else returns).statements       # the box shows two decimals
approved = budget_2011().statements

ui.section("Your draft against the approved budget", "SIMULATED")
items = []
for k, better in (("net_revenue", "good"), ("gross_profit", "good"), ("opex", "bad"), ("ebitda", "good"), ("net_income", "good")):
    d = draft[k].sum() - approved[k].sum()
    items.append({"label": title(k), "value": ui.short(draft[k].sum()), "notes": [("Same as approved" if abs(d) < 0.5 else f"{'+' if d > 0 else ''}{ui.short(d)} vs approved", ui.tone(d if abs(d) >= .5 else 0, better))]})
items.append({"label": "Ending cash", "value": ui.short(draft["cash"].iloc[-1]), "notes": [(f"lowest month-end {ui.short(draft['cash'].min())}", "" if draft["cash"].min() >= 0 else "fp-bad")]})
ui.cards(items)

view = st.segmented_control("Show by", ["Month", "Quarter", "Year"], default="Quarter") or "Quarter"
t = rollup(draft, view)
names = [ui.month_label(m) for m in MONTHS] if view == "Month" else list(t.index)
keys = ["gross_sales", "returns", "discounts", "shipping_income", "net_revenue", "cogs", "gross_profit", *OPEX, "opex", "ebitda", "net_income"]
d = pd.DataFrame({title(k): t[k].to_numpy() for k in keys}, index=names).T
if view != "Year":
    d["Full year"] = d.sum(axis=1)
ui.table(d, bold={title(k) for k in ("net_revenue", "gross_profit", "opex", "ebitda", "net_income")}, first="USD")
st.download_button("Download this draft (CSV)", d.round(2).to_csv().encode(), "finplan_budget_draft.csv", "text/csv")

left, right = st.columns(2)
with left:
    ui.section("Fixed and variable costs", "SIMULATED", note="Fixed costs stay the same when sales move. Variable costs move with them.")
    ui.chart(go.Figure([ui.bars(ui.MONTH_NAMES, draft[FIXED].sum(axis=1), "Fixed", "actual"), ui.bars(ui.MONTH_NAMES, draft[VARIABLE].sum(axis=1), "Variable", "prior")]).update_layout(barmode="stack"), key="fv")
with right:
    ui.section("Budget by department", "SIMULATED")
    rows = {}
    for dep in ([f.department] if f.department else DEPARTMENTS):
        mine = [k for k, v in OPEX.items() if v[0] == dep]
        rows[dep] = [headcount(case)[dep].iloc[-1], draft[[k for k in mine if k in FIXED]].sum().sum(), draft[[k for k in mine if k in VARIABLE]].sum().sum(), draft[mine].sum().sum()]
    t = pd.DataFrame(rows, index=["People, year end", "Fixed", "Variable", "Total"]).T
    if not f.department:
        t.loc["Total"] = t.sum()
    ui.table(t, {"People, year end": "int"}, bold={"Total"} if not f.department else (), first="Department")
