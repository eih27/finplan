import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.data.load import quarters, year
from src.model.engine import AFTER, HORIZON, base_drivers, outlook, total
from src.model.forecast import accuracy, holt_winters, past_misses
from src.model.sensitivity import visits_needed_to_match

d, o, drv = quarters(), outlook(), base_drivers()
y26, y27, y25 = total(pd.concat([d.loc["2026Q1":AFTER], o.iloc[:1]])), total(o.loc[year(2027)]), total(d.loc[year(2025)])
extra = visits_needed_to_match(y25["operating_income"])
ui.page(f"On recent trends, 2027 sales pass ${y27['revenue'] // 1000:.0f}B but profit stays below 2025",
        f"Costs per meal are rising faster than what customers spend per visit. If that carries on, operating margin slips from {y25['operating_margin']:.1%} in 2025 to {y27['operating_margin']:.1%} in 2027.")

miss = past_misses()
fig = go.Figure(ui.bars([ui.label(q) for q in d.loc["2023Q1":].index], d.loc["2023Q1":, "revenue"], "Actual", "actual"))
spread = [o.loc[q, "revenue"] * miss.iloc[min(i, 3)] for i, q in enumerate(HORIZON)]
fig.add_trace(ui.bars([ui.label(q) for q in HORIZON], o["revenue"], "Our outlook, with the typical past miss", "forecast", error_y=dict(type="data", array=spread, color=ui.MUTED, thickness=1, width=3)))
hw = holt_winters(d, 5)
fig.add_trace(go.Scatter(x=[ui.label(q) for q in HORIZON], y=hw, name="Holt-Winters", mode="markers", marker=dict(symbol="diamond", size=9, color=ui.MUTED), hovertemplate="%{x}<br>Holt-Winters: $%{y:,.0f}M<extra></extra>"))
ui.section("Revenue by quarter", "$ millions")
ui.chart(fig, 360, key="rev")

keys = {"Revenue": "revenue", "Restaurant margin": "restaurant_margin", "Operating income": "operating_income", "Operating margin": "operating_margin", "Net income": "net_income", "Free cash flow": "free_cash_flow", "Restaurants at year end": "restaurants"}
t = pd.DataFrame({n: {"2025": y25[k], "2026 (Q4 is forecast)": y26[k], "2027 outlook": y27[k]} for n, k in keys.items()}, dtype=float).T
ui.section("The outlook", "$ millions")
ui.table(t, {"Restaurant margin": "pct", "Operating margin": "pct"}, bold={"Operating income"})
ui.md(f"**What would fix it.** Visits would need to grow about {(drv.transactions['2027Q1'] + extra) * 100:.1f}% in 2027, instead of the {drv.transactions['2027Q1'] * 100:.1f}% we assume, for profit to match 2025's {ui.money(y25['operating_income'])}.")

ui.section("Should you trust it?", note="Each method forecast one to four quarters ahead from every quarter end since late 2020, seeing only the past. Average miss is measured against actual sales.")
s = accuracy().join(accuracy(1)[["WAPE"]].rename(columns={"WAPE": "Miss, next quarter"})).rename(columns={"WAPE": "Average miss"})[["Forecasts", "Average miss", "Miss, next quarter", "Bias"]]
ui.table(s, {"Forecasts": "int", "Average miss": "pct", "Miss, next quarter": "pct", "Bias": "spct"}, first="Method", bold={"Restaurant drivers"})
gap = y27["revenue"] / sum(hw[1:]) - 1
ui.md(f"Holt-Winters, a pure trend method, has been more accurate. It cannot tell you what happens if visits fall or beef gets dearer, so the outlook uses restaurant drivers and keeps Holt-Winters as a check. "
      f"For 2027 the two are {abs(gap):.1%} apart, with ours {'higher' if gap > 0 else 'lower'}. The tests cover only {accuracy(1)['Forecasts'].iloc[0]} quarters, several of them during the pandemic recovery.")
