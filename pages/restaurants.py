import pandas as pd
import plotly.graph_objects as go

from src.app import ui
from src.data.load import RESTAURANT_COSTS, COSTS, quarters
from src.model.engine import measured

d = quarters()
r = d.loc["2019Q1":].copy()
r["margin"] = 1 - r[RESTAURANT_COSTS].sum(axis=1) / r["revenue"]
last, before = r.loc["2026Q3"], r.loc["2025Q3"]
ui.page("Inside the restaurants", f"In the third quarter of 2026, restaurants kept {last['margin'] * 100:.1f} cents of each sales dollar after their own costs. A year earlier it was {before['margin'] * 100:.1f}.")
x = [ui.label(q) for q in r.index]
ui.section("Restaurant margin", "reported, share of revenue", note="Revenue less food, labor, occupancy and other restaurant costs.")
fig = go.Figure(go.Scatter(x=x, y=r["margin"], mode="lines+markers", line=dict(color=ui.INK, width=2), marker=dict(size=5), hovertemplate="%{x}: %{y:.1%}<extra></extra>"))
fig.update_yaxes(range=[.08, .32])
fig.update_xaxes(tickvals=[k for k, q in zip(x, r.index) if q.endswith("Q1")], ticktext=[q[:4] for q in r.index if q.endswith("Q1")])
ui.chart(fig, 300, "pct", key="margin", legend=False)
ui.section("Where each sales dollar went", "third quarter, share of revenue")
t = pd.DataFrame({q[:4]: {COSTS[k]: d.at[q, k] / d.at[q, "revenue"] for k in RESTAURANT_COSTS} | {"Restaurant margin": r.at[q, "margin"]} for q in ("2023Q3", "2024Q3", "2025Q3", "2026Q3")})
t["Change on 2025"] = t["2026"] - t["2025"]
good = t["Change on 2025"] * [-1, -1, -1, -1, 1]
ui.table(t, {**dict.fromkeys(("2023", "2024", "2025", "2026"), "pct"), "Change on 2025": "pts"}, bold={"Restaurant margin"}, colored={"Change on 2025": good})
ui.section("Visits and spend", "existing restaurants, against a year earlier", note="Reported since the end of 2023.")
s = d.loc["2023Q4":]
fig = go.Figure([ui.bars([ui.label(q) for q in s.index], s["transactions"], "Customer visits", "actual", False), ui.bars([ui.label(q) for q in s.index], s["check"], "Spend per visit", "prior", False)])
ui.chart(fig, 300, "pct", key="visits")
ui.section("What a new restaurant sells", "measured", note="Sales of an added restaurant against an average one. Steady for two years, which is why the outlook leans on it.")
s = d.loc["2023Q1":].index
g, y = d["avg_restaurants"] / d["avg_restaurants"].shift(4) - 1, d["revenue"] / d["revenue"].shift(4) - 1
vals = (y - d["comp"]) / g
fig = go.Figure(ui.bars([ui.label(q) for q in s], vals.loc[s], "New restaurant sales", "actual", False))
fig.update_yaxes(range=[0, 1.05])
ui.chart(fig, 280, "pct", key="new", legend=False)
