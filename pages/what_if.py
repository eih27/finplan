import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.data.load import year
from src.model.engine import LEVERS, SCENARIOS, checks, outlook, total
from src.model.sensitivity import STEP, one_at_a_time, scenarios, visits_and_check

ui.page("What if", "Move a lever and Chipotle's 2027 recalculates, from sales down to cash. Zero means our base outlook.")
RANGE = {"transactions": (-8.0, 8.0), "check": (-4.0, 8.0), "food": (-5.0, 10.0), "labor": (-3.0, 8.0), "other": (-8.0, 8.0), "openings": (-100, 50), "productivity": (-30.0, 20.0), "g_and_a": (-20, 20)}
HELP = {"transactions": "Growth in visits to existing restaurants, in points", "check": "Mostly menu prices. Customers do not react unless you set the reaction below.", "other": "Rent, marketing, delivery, utilities and repairs",
        "openings": "Percent change in the 360 openings we assume for 2027", "productivity": "Sales of a new restaurant against an average one, in points", "g_and_a": "Percent change in head office cost as a share of sales"}


def load() -> None:
    chosen = SCENARIOS.get(st.session_state["start"] or "Base", {})
    for k in LEVERS:
        st.session_state[f"lv_{k}"] = type(RANGE[k][0])(round(chosen.get(k, 0.0) * 100, 1))
    st.session_state["lv_reaction"] = 0.0


for k in LEVERS:                                   # keep the levers when you visit another page
    st.session_state[f"lv_{k}"] = st.session_state.get(f"lv_{k}", st.session_state.get("saved", {}).get(k, type(RANGE[k][0])(0)))
st.session_state["lv_reaction"] = st.session_state.get("lv_reaction", st.session_state.get("saved", {}).get("reaction", 0.0))
st.segmented_control("Start from", list(SCENARIOS), default="Base", key="start", on_change=load)
cols, lv = st.columns(4, gap="medium"), {}
for i, (k, name) in enumerate(LEVERS.items()):
    unit = "%" if k in ("openings", "g_and_a") else "points"
    lo, hi = RANGE[k]
    lv[k] = cols[i % 4].slider(f"{name}, {unit}", lo, hi, step=5 if k == "openings" else 1 if k == "g_and_a" else 0.5, format="%+d" if k in ("openings", "g_and_a") else "%+.1f", key=f"lv_{k}", help=HELP.get(k))
lv["reaction"] = st.slider("Visits lost for each 1% added to the check", 0.0, 2.0, step=0.1, format="%.1f", key="lv_reaction", help="Nobody outside Chipotle knows this number. Try 0.5.")
st.session_state["saved"] = dict(lv)
levers = {k: v if k == "reaction" else v / 100 for k, v in lv.items() if v}

run = outlook(levers)
y, t = total(run.loc[year(2027)]), scenarios()
base = t["Base"]
keys = {"Revenue": "revenue", "Restaurant margin": "restaurant_margin", "Operating income": "operating_income", "Operating margin": "operating_margin", "Net income": "net_income", "Free cash flow": "free_cash_flow", "Cash at year end": "cash"}
ui.section("Your 2027")
items = []
for n, k in keys.items():
    diff, pct = y[k] - base[k], "margin" in n
    note = "same as base" if abs(diff) < (5e-5 if pct else .5) else (f"{diff * 100:+.1f} pts" if pct else f"{'+' if diff > 0 else ''}{ui.money(diff)}") + " vs base"
    items.append((n, f"{y[k]:.1%}" if pct else ui.money(y[k]), note, 0 if note.startswith("same") else diff))
ui.figures(items)
if run["cash"].min() < 200:
    st.warning(f"Cash falls to {ui.money(run['cash'].min())} at its lowest quarter end. The model keeps buying back $300M of stock a quarter; in practice Chipotle would slow down.".replace("$", r"\$"))

tabs = st.tabs(["Scenarios", "What matters most", "Visits against price"])
with tabs[0]:
    s = pd.DataFrame({**{n: [t.at[k, n] for k in keys.values()] for n in SCENARIOS}, "Yours": [y[k] for k in keys.values()]}, index=list(keys))
    ui.section("2027 under each scenario", "$ millions", note="Upside: visits 2 points better, food inflation 1 point lower, stronger new restaurants. Downside: visits 4 points worse, food and wages dearer, weaker new restaurants.")
    ui.table(s, {"Restaurant margin": "pct", "Operating margin": "pct"}, bold={"Operating income"})
with tabs[1]:
    s = one_at_a_time().iloc[::-1]
    y_ = [f"{LEVERS[k]}, ±{STEP[k] * 100:.0f}{'%' if k in ('openings', 'g_and_a') else ' pt' + ('s' if STEP[k] > .01 else '')}" for k in s.index]
    fig = go.Figure([go.Bar(y=y_, x=s[c], name=n, orientation="h", marker_color=col, text=[f"{v:+,.0f}" for v in s[c]], textposition="outside", cliponaxis=False, hovertemplate="%{y}: $%{x:,.0f}M<extra></extra>")
                     for c, n, col in (("down", "Driver goes down", ui.PRIOR), ("up", "Driver goes up", ui.INK))])
    lim = s.abs().max().max() * 1.25
    fig.update_layout(barmode="overlay"); fig.update_xaxes(range=[-lim, lim], tickprefix="$", ticksuffix="M")
    ui.section("Change in 2027 operating income", "$ millions", note="One driver at a time. Spend per visit looks most powerful because these numbers assume no customer leaves when prices rise.")
    ui.chart(fig, 400, "", key="tornado")
with tabs[2]:
    h = visits_and_check()
    lab = [f"{v * 100:+.0f} pts" if v else "Base" for v in h.columns]
    lim = max(abs(h.to_numpy() - base["operating_income"]).max(), 1)
    fig = go.Figure(go.Heatmap(z=h.to_numpy() - base["operating_income"], x=lab, y=lab, zmin=-lim, zmax=lim, colorscale=[[0, "#dd9086"], [.5, "#f6f6f4"], [1, "#93c2a3"]], showscale=False, xgap=2, ygap=2,
                               text=[[ui.money(v) for v in r] for r in h.to_numpy()], texttemplate="%{text}", textfont_color=ui.INK, hovertemplate="Visits %{y}, spend %{x}: %{text}<extra></extra>"))
    fig.update_xaxes(title="Spend per visit", type="category"); fig.update_yaxes(title="Customer visits", type="category", autorange="reversed")
    ui.section("2027 operating income", note="Read across to see what a price rise is worth, and down to see how many lost visits would cancel it.")
    ui.chart(fig, 380, "", key="heat", legend=False)
