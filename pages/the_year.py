import pandas as pd
import streamlit as st

from src.app import ui
from src.data.load import quarters, year
from src.model.engine import plan_2025, total
from src.model.variance import bridge, revenue_growth

d, (_, plan) = quarters(), plan_2025()
a25, a24, p = total(d.loc[year(2025)]), total(d.loc[year(2024)]), total(plan)
b, g = bridge(), revenue_growth(year(2025))
short = p["operating_income"] - a25["operating_income"]

ui.page(f"Sales grew {a25['revenue'] / a24['revenue'] - 1:.1%}. So why was 2025 a bad year?",
        f"Because the growth came from opening restaurants, not from customers coming back. Visits to existing restaurants fell 2.9%, and operating profit landed {ui.money(short)} short of the plan "
        "that Chipotle's own outlook implied.")

ui.section("Where the sales growth came from", "reported")
ui.waterfall(g, "prior", 360, key="growth", floor=10500)
st.caption("The axis starts at $10.5B so the steps are readable. Green added sales, red took them away.".replace("$", r"\$"))

rows, bad = {"Revenue": "revenue", "Restaurant margin": "restaurant_margin", "Operating income": "operating_income", "Operating margin": "operating_margin", "Net income": "net_income",
             "Free cash flow": "free_cash_flow", "Restaurants at year end": "restaurants"}, {}
t = pd.DataFrame({n: {"2024": a24[k], "Our plan": p[k], "2025": a25[k], "vs plan": a25[k] - p[k], "vs 2024": a25[k] - a24[k]} for n, k in rows.items()}, dtype=float).T
text = t.copy().astype(object)
for n in t.index:
    pct = "margin" in n
    for c in t.columns:
        text.at[n, c] = ui.fmt(t.at[n, c], ("pts" if c.startswith("vs") else "pct") if pct else "m")
ui.section("The year in seven lines", "$ millions", note="Results are reported. The plan is ours, built only from what Chipotle had said by February 4, 2025.")
ui.table(text, "raw", bold={"Operating income"}, first="", colored={c: t[c] for c in ("vs plan", "vs 2024")})

c = st.container(horizontal=True, gap="large")
against = c.segmented_control("Compare with", ["Our plan", "2024"], default="Our plan") or "Our plan"
other, kind = (plan, "plan") if against == "Our plan" else (d.loc[year(2024)], "prior")
x = ["Q1", "Q2", "Q3", "Q4"]
for col, key, title in zip(st.columns(2, gap="large"), ("revenue", "operating_income"), ("Revenue", "Operating income")):
    with col:
        ui.section(title, "$ millions")
        ui.versus(x, d.loc[year(2025), key], other[key], against, kind, key=f"y_{key}")
st.caption("Solid is actual, hollow is plan, grey is last year. The small bars on top are the gap.")
