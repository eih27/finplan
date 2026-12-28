import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.variance_analysis.profitability import concentration, countries, customers, pricing_opportunity, products
from src.variance_analysis.variance import product_growth_split

ui.page("Which products earn their keep", "FY2011 sales by product, customer and country, after the costs each one causes.")
f = ui.filters("category", "country")
g = products(2011, f.country)
if f.category:
    g = g[g["category"] == f.category]
where = ", ".join(x for x in (f.category, f.country) if x) or "All products and countries"
if g.empty or g["net_sales"].sum() <= 0:
    st.info("No sales for this selection. Try another category or country.")
    st.stop()

t = g[["net_sales", "gross_margin", "contribution", "returns", "gross_sales", "units"]].sum()
top20 = concentration(g["net_sales"], (max(1, round(len(g) * .2)),))
ui.section(where, "OBSERVED", "MODELED", note="Sales, units and returns are observed. Margins use a simulated unit cost for each product.")
ui.cards([{"label": "Net sales", "value": ui.short(t["net_sales"]), "notes": [(f"{len(g):,} products", "")]},
          {"label": "Gross margin", "value": f"{t['gross_margin'] / t['net_sales']:.1%}", "notes": [(ui.short(t["gross_margin"]), "")]},
          {"label": "Contribution margin", "value": f"{t['contribution'] / t['net_sales']:.1%}", "notes": [(ui.short(t["contribution"]), "")], "help": "Net sales less cost of goods, fulfillment, marketing and card fees"},
          {"label": "Average selling price", "value": f"${t['gross_sales'] / t['units']:,.2f}", "notes": [(f"{t['units']:,.0f} units", "")]},
          {"label": "Return rate", "value": f"{t['returns'] / t['gross_sales']:.1%}", "notes": [("returns / gross sales", "")]},
          {"label": "Top 20% of products", "value": f"{next(iter(top20.values())):.0%}", "notes": [("share of net sales", "")]}])

tabs = st.tabs(["Products", "Flags", "Customers", "Countries", "Growth"])
COLS = {"name": "Product", "category": "Category", "net_sales": "Net sales", "units": "Units", "asp": "Avg price", "gross_margin_pct": "Gross margin", "contribution": "Contribution",
        "contribution_pct": "Contribution %", "return_rate": "Return rate", "growth": "Growth", "flag": "Flag"}
with tabs[0]:
    d = g[list(COLS)].rename(columns=COLS).rename_axis("Code")
    ui.section("Every product", "MODELED", note="Click a heading to sort. Growth is blank for products not sold in FY2010.")
    pc = lambda: st.column_config.NumberColumn(format="percent")
    st.dataframe(d, width="stretch", height=460, column_config={
        "Net sales": st.column_config.NumberColumn(format="$%,.0f"), "Contribution": st.column_config.NumberColumn(format="$%,.0f"), "Units": st.column_config.NumberColumn(format="%,d"),
        "Avg price": st.column_config.NumberColumn(format="$%.2f"), "Gross margin": pc(), "Contribution %": pc(), "Return rate": pc(), "Growth": pc()})
    st.download_button("Download product table (CSV)", d.to_csv().encode(), "finplan_products_fy2011.csv", "text/csv")
    big = g[g["net_sales"] > 0].nlargest(300, "net_sales")
    ui.section("Sales against contribution margin", "MODELED", note="The 300 largest products. Bottom right is the worst place to be: high sales, low margin.")
    fig = go.Figure(go.Scatter(x=big["net_sales"], y=big["contribution_pct"], mode="markers", text=big["name"], marker=dict(size=8, color=ui.INK, opacity=.45, line=dict(color="#fff", width=1)),
                               hovertemplate="%{text}<br>Net sales $%{x:,.0f}<br>Contribution margin %{y:.1%}<extra></extra>"))
    fig.update_yaxes(tickformat=".0%", title="Contribution margin"); fig.update_xaxes(title="Net sales", type="log", tickvals=[1e3, 2e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2e5])
    ui.chart(fig, 380, "x", key="scatter", legend=False)
with tabs[1]:
    ui.section("Products that need a decision", "MODELED", note="Each product gets the first flag that fits. Large means the top 10% by net sales"
               + (" in this country." if f.country else ".") + " Rules are in docs/methodology.md.")
    rules = {"Loses money": "Contribution below zero", "High revenue, low margin": "Large, margin 10 points under the median", "Underperforming": "Was large last year, down over 25%",
             "Pricing opportunity": "Large, sold below 80% of list price", "Growing and profitable": "Large, up over 25%, margin above the median"}
    s = g[g["flag"] != ""].groupby("flag").agg(Products=("name", "size"), Sales=("net_sales", "sum"), Contribution=("contribution", "sum")).reindex(rules).fillna(0)
    s.insert(0, "Rule", list(rules.values()))
    ui.table(s, {"Products": "int", "Rule": "raw"}, first="Flag", text=("Rule",))
    pick = st.selectbox("Show products flagged", list(rules))
    d = g[g["flag"] == pick]
    d = d.sort_values("contribution", ascending=pick == "Loses money").head(15)[["name", "net_sales", "contribution", "contribution_pct", "price_realization", "growth"]]
    d.columns = ["Product", "Net sales", "Contribution", "Contribution %", "Price vs list", "Growth"]
    if len(d):
        ui.table(d, {"Contribution %": "pct", "Price vs list": "pct", "Growth": "spct", "Product": "raw"}, first="Code", text=("Product",))
    else:
        st.info("No products carry this flag in the current selection.")
    if not f.country and not f.category:
        o = pricing_opportunity()
        st.caption(f"Raising the {len(o)} large products sold below 80% of list price up to 80% would add {ui.usd(o['uplift'].sum())} a year, if no customer left.")
with tabs[2]:
    c = customers(2011, f.country, f.category)
    if len(c):
        k = concentration(c["net_sales"])
        ui.section("Customer concentration", "OBSERVED", note="Identified customers only. About 13% of gross sales in the full dataset have no customer number.")
        ui.cards([{"label": "Customers", "value": f"{len(c):,}"}, {"label": "Largest customer", "value": f"{k['top_1']:.1%}"}, {"label": "Ten largest", "value": f"{k['top_10']:.1%}"},
                  {"label": "Fifty largest", "value": f"{k['top_50']:.1%}"}, {"label": "Concentration index", "value": f"{k['hhi']:,.0f}", "notes": [("HHI: above 2,500 is high", "")]}])
        d = c.sort_values("net_sales", ascending=False).head(15)[["net_sales", "contribution", "contribution_pct", "return_rate"]]
        d.index = [f"Customer {int(i)}" for i in d.index]
        d.columns = ["Net sales", "Contribution", "Contribution %", "Return rate"]
        ui.table(d, {"Contribution %": "pct", "Return rate": "pct"}, first="Fifteen largest")
    else:
        st.info("No identified customers in this selection.")
with tabs[3]:
    c, p = countries(2011, f.category), countries(2010, f.category)
    d = pd.DataFrame({"Net sales": c["net_sales"], "Share": c["net_sales"] / c["net_sales"].sum(), "Growth": c["net_sales"] / p["net_sales"].where(p["net_sales"] > 0) - 1,
                      "Contribution": c["contribution"], "Contribution %": c["contribution_pct"]}).reindex(c.index).sort_values("Net sales", ascending=False).head(20)
    ui.section("Countries", "OBSERVED", "MODELED", note="The 20 largest. Small countries can swing a lot on a few orders. The country filter does not apply here.")
    ui.table(d, {"Share": "pct", "Growth": "spct", "Contribution %": "pct"}, first="Country", colored={"Growth": d["Growth"]})
with tabs[4]:
    ui.section("What moved gross sales, FY2010 to FY2011", "OBSERVED", note="Whole company. Prices on products sold in both years fell; growth came from new products and a richer mix. New means first seen in FY2011 data.")
    s = product_growth_split()
    s.index = [i.replace(", continuing", "") for i in s.index]
    ui.waterfall(s, 400, key="growth")
