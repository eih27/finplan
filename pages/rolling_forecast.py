import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.financial_modeling.drivers import MONTHS
from src.forecasting.rolling import accuracy, best_method, december_check, forecast_plan, history, sales_forecast
from src.forecasting.models import METHODS
from src.reporting.excel_model import title
from src.reporting.kpis import rollup

ui.page("The next 12 months", "Seven methods, tested on months they had not seen. Repeating last year won.")
ui.filters()
best, scores = best_method(), accuracy()

c1, c2 = st.columns(2)
n = c1.select_slider("Last closed month", list(range(12, 25)), 24, format_func=lambda k: history().index[k - 1].strftime("%b %Y"),
                     help="Move back to replay an earlier forecast. Each month end adds new data and rolls the window forward.")
methods = [m for m, (_, need) in METHODS.items() if n >= need]
method = c2.selectbox("Method", methods, methods.index(best), format_func=lambda m: f"{m} (chosen)" if m == best else m)
y, fc = history(), sales_forecast(n, method)
f = fc["forecast"]
ahead = ui.bars(fc.index, f, "Forecast, with 80% range", "forecast", error_y=dict(type="data", symmetric=False, array=fc["upper"] - f, arrayminus=f - fc["lower"], color=ui.MUTED, thickness=1, width=3))
fig = go.Figure([ui.bars(y.index[:n], y.iloc[:n], "Actual", "actual"), ahead])
if n < 24:
    fig.add_trace(go.Scatter(x=y.index[n:], y=y.iloc[n:], name="What then happened", mode="markers", marker=dict(color=ui.INK, size=9, symbol="line-ew", line=dict(width=3, color=ui.INK)),
                             hovertemplate="%{x}<br>Actual: $%{y:,.0f}<extra></extra>"))
fig.update_layout(barmode="overlay")
fig.update_xaxes(hoverformat="%b %Y"); fig.update_yaxes(rangemode="tozero")
ui.section("Monthly gross sales", "OBSERVED", "FORECAST", note="The range comes from the method's own past misses.")
ui.chart(fig, 370, key="fc")
if n < 24:
    known = y.iloc[n:]
    miss = (fc["forecast"].reindex(known.index) - known).abs().sum() / known.sum()
    st.caption(f"This replayed forecast missed the {len(known)} months that followed by {miss:.1%} (WAPE).")

tabs = st.tabs(["FY2012 forecast and overrides", "Accuracy"])
with tabs[0]:
    ui.section("Override a month", "FORECAST", note=f"Uses {best} from November 2011. Type a gross sales figure where you know something the method does not. Costs, profit and cash then follow.")
    version = st.session_state.setdefault("fc_version", 0)
    names = [ui.month_label(m, 2012) for m in MONTHS]
    original = forecast_plan()
    edit = st.data_editor(pd.DataFrame({"Model forecast": original.statements["gross_sales"].round().to_numpy(), "Your override": [None] * 12}, index=names).astype(float),
                          key=f"fc_edit_{version}", disabled=["Model forecast"], width="stretch", height=460,
                          column_config={c: st.column_config.NumberColumn(format="$%,.0f", min_value=0) for c in ("Model forecast", "Your override")})
    overrides = {m: v for m, v in zip(MONTHS, edit["Your override"]) if pd.notna(v)}
    st.button("Clear overrides", on_click=lambda: st.session_state.update(fc_version=version + 1))
    revised = forecast_plan(overrides)
    keys = ["net_revenue", "cogs", "gross_profit", "opex", "ebitda", "net_income", "cfo"]
    t = pd.DataFrame({"Original": original.statements[keys].sum(), "Revised": revised.statements[keys].sum()})
    t.loc["ending_cash"] = original.statements["cash"].iloc[-1], revised.statements["cash"].iloc[-1]
    t["Change"] = t["Revised"] - t["Original"]
    impact = t["Change"] * [-1 if k in ("cogs", "opex") else 1 for k in t.index]
    ui.section("Original against revised, FY2012", "FORECAST", note=f"{len(overrides)} month{'s' if len(overrides) != 1 else ''} overridden." if overrides else "No overrides yet, so both columns match.")
    t.index = [title(k) for k in t.index]
    ui.table(t, bold={"Net revenue", "Gross profit", "EBITDA", "Net income"}, first="USD", colored={"Change": impact})
    q = rollup(revised.statements, "Quarter")
    d = pd.DataFrame({title(k): q[k].to_numpy() for k in keys}, index=q.index).T
    d["Full year"] = d.sum(axis=1)
    ui.section("Revised forecast by quarter", "FORECAST")
    ui.table(d, bold={"Net revenue", "Gross profit", "EBITDA", "Net income"}, first="USD")
with tabs[1]:
    kinds = {"Forecasts": "int", "WAPE": "pct", "Bias": "spct"}
    look = lambda t: t.rename(columns={"forecasts": "Forecasts", "bias": "Bias"})
    ui.section("All 12 starting points", note="At each month end from Nov 2010, every method forecast the later months using only what was known. "
               "WAPE is total miss as a share of sales. Negative bias means forecasts ran low.")
    ui.table(look(scores["all"]), kinds, bold={best}, first="Method")
    ui.section("Starting points with 18 or more months of history", note="SARIMA needs that much data, so this is the fair comparison for it.")
    ui.table(look(scores["late"]), kinds, first="Method")
    k = december_check()
    ui.section("One check on data no method saw", "OBSERVED")
    ui.bullets([f"Gross sales for December 1-9, 2011 were {ui.usd(k['dec_2011'])}, {k['growth']:+.1%} on the same dates in 2010. The chosen method assumes no growth, so it may be too cautious.",
                "Every test month falls in one year. Treat the accuracy figures as a guide, not a guarantee."])
