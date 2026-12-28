import pandas as pd
import streamlit as st

from src.app import ui
from src.data.load import COSTS, quarters, year
from src.model.engine import measured, plan_2025
from src.model.variance import bridge

drivers, plan = plan_2025()
head = st.container()
pick = st.segmented_control("Period", ["Full year", "Q1", "Q2", "Q3", "Q4"], default="Full year") or "Full year"
qs = year(2025) if pick == "Full year" else [f"2025{pick}"]
d, b = quarters(), bridge(qs)
gap, steps = b["Actual"] - b["Plan"], b.iloc[1:-1]
with head:
    when = "in 2025" if pick == "Full year" else f"in {pick} 2025"
    ui.page(f"Operating profit was {ui.money(abs(gap))} {'above' if gap > 0 else 'below'} plan {when}",
            f"The largest hit was {steps.idxmin().lower().replace('(g&a)', '(G&A)')}, at {ui.money(abs(steps.min()))}. The largest help was {steps.idxmax().lower().replace('(g&a)', '(G&A)')}, at {ui.money(steps.max())}.")
ui.section("From plan to actual", "operating income, $ millions", note="Sales steps show the profit lost or gained after the costs that move with them. Cost steps show what is left: paying more or less for the same amount of business.")
low = min(b["Plan"], b["Actual"], (b["Plan"] + steps.cumsum()).min())
floor = 0.0 if pick != "Full year" else 1600.0
ui.ladder(b, key="bridge", floor=floor)
if floor:
    st.caption("The axis starts at $1.6B so the steps are readable.".replace("$", r"\$"))

ui.section("Drivers", note="What the plan assumed and what happened.")
a = d.loc[qs]
base = d.shift(4).loc[qs, "revenue"]
w = lambda s: float((s * base).sum() / base.sum())
at = lambda x: pd.Series({q: x[q] for q in qs})
m = {q: measured(q) for q in qs}
rows = {"Customer visits": (w(at(drivers.transactions)), w(a["transactions"])), "Spend per visit": (w(at(drivers.check)), w(a["check"])),
        "New restaurant sales, against an average one": (w(at(drivers.productivity)), w(at({q: m[q]["productivity"] for q in qs}))),
        **{f"{COSTS[k]}, cost inflation": (drivers.inflation[k], w(at({q: m[q]["inflation"][k] for q in qs}))) for k in ("food", "labor", "occupancy", "other_operating")},
        "Head office, share of sales": (drivers.g_and_a_share, a["g_and_a"].sum() / a["revenue"].sum())}
t = pd.DataFrame(rows, index=["Our plan", "Actual"]).T
t.loc["Restaurants opened"] = [plan.loc[qs, "opened"].sum(), a["opened"].sum()]
ui.table(t, {**dict.fromkeys(rows, "pct"), "Restaurants opened": "int"}, first="Driver")
st.caption("Cost inflation here is measured, not reported: the rise in each cost beyond what more meals and more restaurants explain. Yearly rates weight each quarter by its sales, so they can differ by a tenth from the figures Chipotle publishes.")

ui.section("Line by line", "$ millions")
t = pd.DataFrame({"Plan": plan.loc[qs, ["revenue", *COSTS, "operating_income"]].sum(), "Actual": a[["revenue", *COSTS, "operating_income"]].sum()})
t["Difference"] = t["Actual"] - t["Plan"]
good = t["Difference"] * [1, *[-1] * len(COSTS), 1]
t["%"] = t["Difference"] / t["Plan"]
t.index = good.index = ["Revenue", *COSTS.values(), "Operating income"]
ui.table(t, {"%": "spct"}, bold={"Revenue", "Operating income"}, colored={"Difference": good, "%": good})
st.caption("Costs below plan mostly reflect lower sales. The chart above separates that from real savings.")
