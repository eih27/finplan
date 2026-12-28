import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.financial_modeling.drivers import assumptions
from src.financial_modeling.engine import DEPARTMENTS
from src.reporting.excel_model import title
from src.scenario_planning.scenarios import TORNADO, comparison, demand_drop_to_zero_ebitda, named, one_way, run, tornado, two_way, unit_economics

ui.page("What if", "Move a lever and FY2012 recalculates, from revenue down to cash in the bank.")
ui.filters()
NAMES = {"demand": "Customer demand", "revenue_growth": "Revenue growth", "volume": "Units per order", "price": "Product pricing", "cogs": "Unit cost of goods", "inflation": "Extra inflation",
         "marketing": "Marketing spend", "opex": "Software, rent, fees", "capex": "Capital expenditure"}
HELP = {"demand": "Changes the number of orders", "revenue_growth": "An overall growth overlay, applied through the number of orders", "volume": "Changes how much each order contains",
        "price": "Customers do not react unless you set the reaction lever", "inflation": "Added to payroll, fulfillment and fixed costs",
        "opex": "Fixed costs other than payroll"}
SPAN = {"inflation": (-5, 15), "capex": (-100, 100), "marketing": (-100, 100)}


def load() -> None:
    lv = assumptions()["scenarios"][st.session_state["start_from"]]
    for k in NAMES:
        st.session_state[f"lv_{k}"] = round(lv.get(k, 0.0) * 100)
    st.session_state.update(lv_elasticity=0.0, lv_hires=0, lv_hire_month=1, lv_hire_department="Operations")


# controls keep their values when you visit another page
for k, v in {**{f"lv_{k}": 0 for k in NAMES}, "lv_elasticity": 0.0, "lv_hires": 0, "lv_hire_month": 1, "lv_hire_department": "Operations", "start_from": "Base"}.items():
    st.session_state[k] = st.session_state.get(k, st.session_state.get("saved_levers", {}).get(k, v))
st.segmented_control("Start from", list(assumptions()["scenarios"]), key="start_from", on_change=lambda: st.session_state["start_from"] and load(), help="Loads that scenario's levers. Then change any of them.")
ui.section("Levers", "SIMULATED", note="Percent change from the FY2012 Base plan.")
cols = st.columns(3)
lv = {}
for i, (k, name) in enumerate(NAMES.items()):
    lo, hi = SPAN.get(k, (-30, 30))
    lv[k] = cols[i % 3].slider(f"{name}, {'points' if k == 'inflation' else '%'}", lo, hi, key=f"lv_{k}", help=HELP.get(k)) / 100
c = st.columns(4)
lv["elasticity"] = c[0].number_input("Customer reaction to price", -5.0, 0.0, step=0.1, key="lv_elasticity", help="-1.0 means a 1% price rise loses 1% of orders. This dataset cannot tell us the true value.")
lv["hires"] = c[1].number_input("Extra hires", -5, 50, key="lv_hires", help="Negative numbers cut planned roles")
lv["hire_department"] = c[2].selectbox("Department", DEPARTMENTS, key="lv_hire_department")
lv["hire_month"] = c[3].selectbox("Start month", list(range(1, 13)), key="lv_hire_month", format_func=lambda m: ui.month_label(m, 2012))
st.session_state["saved_levers"] = {k: v for k, v in st.session_state.items() if k.startswith("lv_") or k == "start_from"}
active = {k: v for k, v in lv.items() if v and (not k.startswith("hire_") or lv["hires"]) and (k != "elasticity" or lv["price"])}
st.session_state["custom_levers"] = active

table = comparison(active)
plan, base = table["Custom"], table["Base"]
ui.section("Your scenario", "FORECAST")
items = []
for k in ("net_revenue", "gross_profit", "ebitda", "ebit", "net_income", "cfo", "ending_cash"):
    d = plan[k] - base[k]
    items.append({"label": {"ebit": "Operating profit", "cfo": "Operating cash flow"}.get(k, title(k)), "value": ui.short(plan[k]), "notes": [("Same as Base" if abs(d) < .5 else f"{'+' if d > 0 else ''}{ui.short(d)} vs Base", ui.tone(d if abs(d) >= .5 else 0))]})
ui.cards(items)
if plan["lowest_cash"] < assumptions()["financing"]["minimum_cash"]:
    st.warning(f"Cash falls to {ui.usd(plan['lowest_cash'])} at its lowest month end, under the $500,000 minimum. The model has no credit line.")

tabs = st.tabs(["Compare scenarios", "Break-even and leverage", "Sensitivity", "Two drivers at once"])
with tabs[0]:
    keys = ["net_revenue", "gross_profit", "opex", "ebitda", "ebitda_margin", "ebit", "net_income", "cfo", "ending_cash", "lowest_cash"]
    t = table.loc[keys]
    t.index = [title(k) if k != "ebitda_margin" else "EBITDA margin" for k in keys]
    ui.section("FY2012 under each scenario", "FORECAST")
    ui.table(t, {"EBITDA margin": "pct"}, bold={"Net revenue", "EBITDA", "Net income", "Ending cash"}, first="USD")
    s = {n: named(n).statements for n in assumptions()["scenarios"]} | {"Custom": run(active).statements}
    ui.section("Month-end cash", "FORECAST")
    ui.chart(go.Figure([ui.line([ui.month_label(m, 2012) for m in range(1, 13)], d["cash"], n, col, **({"dash": "dot"} if n == "Custom" else {}))
                        for (n, d), col in zip(s.items(), (ui.INK, ui.GREEN, ui.RED, ui.INPUT))]), key="cash")
with tabs[1]:
    keys = {"contribution_margin": "Contribution margin", "contribution_pct": "Contribution margin %", "fixed_costs": "Fixed costs with depreciation", "breakeven_revenue": "Break-even revenue",
            "margin_of_safety": "Margin of safety", "operating_leverage": "Operating leverage"}
    ui.section("Break-even analysis", "FORECAST", note="Break-even revenue = fixed costs / contribution margin %. Margin of safety is how far revenue can fall before operating profit is zero.")
    ui.table(table.loc[list(keys)].rename(index=keys), {"Contribution margin %": "pct", "Margin of safety": "pct", "Operating leverage": "x"}, first="FY2012")
    u = unit_economics(run(active).statements)
    if u["contribution_pct"] > 0:
        top = max(plan["net_revenue"], u["breakeven_revenue"]) * 1.25
        x = [0, top]
        fig = go.Figure([go.Scatter(x=x, y=x, name="Net revenue", mode="lines", line=dict(color=ui.INK, width=2)),
                         go.Scatter(x=x, y=[u["fixed_costs"], u["fixed_costs"] + top * (1 - u["contribution_pct"])], name="Total cost", mode="lines", line=dict(color=ui.PRIOR, width=2))])
        for v, name, side in ((u["breakeven_revenue"], "Break-even", "left"), (plan["net_revenue"], "Your scenario", "right")):
            fig.add_vline(v, line=dict(color=ui.MUTED, dash="dot"), annotation_text=f"{name} {ui.short(v)}", annotation_position=f"top {side}")
        fig.update_xaxes(tickprefix="$", tickformat="~s", title="Net revenue")
        ui.chart(fig, 340, key="be")
    st.caption(f"In the Base plan, demand can fall {abs(demand_drop_to_zero_ebitda()):.1%} before EBITDA reaches zero.")
with tabs[2]:
    ui.section("Which driver matters most", "FORECAST", note="Each driver moves alone from the Base plan, by 10% (inflation by 3 points). Customers are assumed not to react to price.")
    t = tornado().iloc[::-1]
    y = [f"{NAMES[k]} ±{TORNADO[k]:.0%}" for k in t.index]
    fig = go.Figure([go.Bar(y=y, x=t[c], name=n, orientation="h", marker_color=col, text=[ui.short(v) for v in t[c]], textposition="outside", cliponaxis=False, hovertemplate="%{y}: $%{x:,.0f}<extra></extra>")
                     for c, n, col in (("lower", "Driver goes down", ui.PRIOR), ("higher", "Driver goes up", ui.INK))])
    fig.update_layout(barmode="overlay"); fig.update_xaxes(title="Change in FY2012 EBITDA", range=[-1.2 * t["swing"].max() / 2, 1.2 * t["swing"].max() / 2])
    ui.chart(fig, 380, "x", key="tornado")
    k = st.selectbox("Test one driver", list(NAMES), format_func=NAMES.get)
    steps = [-0.2, -0.15, -0.1, -0.05, 0.0, 0.05, 0.1, 0.15, 0.2]
    t = one_way(k, steps)
    t.index = [f"{v:+.0%}" if v else "Base" for v in steps]
    ui.table(t[["net_revenue", "gross_profit", "ebitda", "net_income", "ending_cash"]].rename(columns=title), bold={"Base"}, first=NAMES[k])
with tabs[3]:
    c = st.columns(2)
    row = c[0].selectbox("Down the side", list(NAMES), list(NAMES).index("price"), format_func=NAMES.get)
    col = c[1].selectbox("Across the top", [k for k in NAMES if k != row], format_func=NAMES.get)
    v = [-0.2, -0.1, -0.05, 0.0, 0.05, 0.1, 0.2]
    t = two_way(row, v, col, v)
    ui.section("FY2012 EBITDA", "FORECAST", note="Green is a profit, red is a loss. Zero change is the Base plan.")
    lab = [f"{x:+.0%}" if x else "0%" for x in v]
    lim = t.abs().to_numpy().max()
    fig = go.Figure(go.Heatmap(z=t.to_numpy(), x=lab, y=lab, zmin=-lim, zmax=lim, colorscale=[[0, "#dd9086"], [.5, "#f6f6f4"], [1, "#93c2a3"]], showscale=False, xgap=2, ygap=2,
                               text=[[ui.short(x) for x in r] for r in t.to_numpy()], texttemplate="%{text}", textfont_color=ui.INK, hovertemplate="%{y}, %{x}: $%{z:,.0f}<extra></extra>"))
    fig.update_xaxes(title=NAMES[col], type="category"); fig.update_yaxes(title=NAMES[row], type="category", autorange="reversed")
    ui.chart(fig, 400, "", key="heat", legend=False)
