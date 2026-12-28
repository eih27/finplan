import pandas as pd
import streamlit as st

from src.app import ui
from src.financial_modeling.engine import OPEX
from src.reporting.excel_model import title
from src.variance_analysis.commentary import commentary
from src.variance_analysis.profitability import products
from src.variance_analysis.variance import budget_vs_actual, category_pvm, cost_drivers, department_variance, ebitda_bridge

ui.page("What moved profit away from budget", "Each step below is worth a dollar amount, and together they add up to the whole gap.")
f = ui.filters("period", "department")
v, pvm = budget_vs_actual(f.months), category_pvm(f.months)

note = lambda k: [(f"{ui.short(v.at[k, 'variance'])} vs budget {ui.short(v.at[k, 'budget'])}", ui.tone(v.at[k, "impact"]))]
gm = {c: v.at["gross_profit", c] / v.at["net_revenue", c] for c in ("actual", "budget")}
ui.section(f.period, "MODELED")
ui.cards([{"label": n, "value": ui.short(v.at[k, "actual"]), "notes": note(k)} for n, k in
          (("Net revenue", "net_revenue"), ("Gross profit", "gross_profit"))]
         + [{"label": "Gross margin", "value": f"{gm['actual']:.1%}", "notes": [(f"{(gm['actual'] - gm['budget']) * 100:+.1f} pts vs budget {gm['budget']:.1%}", ui.tone(gm["actual"] - gm["budget"]))]}]
         + [{"label": n, "value": ui.short(v.at[k, "actual"]), "notes": note(k)} for n, k in (("Operating expenses", "opex"), ("EBITDA", "ebitda"), ("Net income", "net_income"))])

ui.section("EBITDA: budget to actual", "MODELED", note="What was sold, at what price, and the marketplace fees are real. The budget, unit cost, payroll and fulfillment are simulated.")
ui.waterfall(ebitda_bridge(f.months), 420, key="bridge")


def compare(t: pd.DataFrame, bold=(), first="USD") -> None:
    ui.table(t[["budget", "actual", "variance", "variance_pct", "result"]].rename(columns={"budget": "Budget", "actual": "Actual", "variance": "Variance", "variance_pct": "Variance %", "result": "Result"}),
             {"Variance %": "spct", "Result": "raw"}, bold=bold, first=first, colored={"Variance": t["impact"], "Result": t["impact"]})


tabs = st.tabs(["In words", "Line by line", "Price, volume, mix", "Cost drivers", "Products"])
with tabs[0]:
    ui.section("What happened", note="Written by rules, not by a language model. A cost line appears only if it moved by at least $25,000 and 5%.")
    ui.bullets(commentary(f.months))
with tabs[1]:
    rows = [k for k in v.index if k not in OPEX or f.department in (None, OPEX[k][0])]
    ui.section("Budget against actual", "MODELED", note=f"Operating lines for {f.department}." if f.department else "")
    compare(v.loc[rows].rename(index=title), {title(k) for k in ("net_revenue", "gross_profit", "opex", "ebitda", "net_income")})
    ui.section("Spending by department", "SIMULATED", "OBSERVED")
    d = department_variance(f.months)
    compare(d.loc[[f.department]] if f.department else d, first="Department")
with tabs[2]:
    ui.section("Gross sales by category", "OBSERVED", note="Volume: more or fewer units. Mix: a shift between categories. Price: a different average price, "
               "which includes shifts between products inside the category. The budget side is simulated.")
    t = pvm["sales"].rename(columns=str.capitalize)
    t.loc["Total"] = t.sum()
    ui.table(t, bold={"Total"}, first="Category", colored={c: t[c] for c in t})
    st.caption(f"Check: the total equals the gross sales variance of {ui.usd(v.at['gross_sales', 'variance'])}.")
with tabs[3]:
    ui.section("Did costs move because we did more, or because each unit cost more?", "SIMULATED", note="Positive means it added cost.")
    c = cost_drivers(f.months)
    if f.department:
        c = c[[OPEX[k][0] == f.department for k in c.index]]
    c = c.rename(index=title, columns={"activity": "Activity", "rate": "Rate", "total": "Total"})
    ui.table(c, first="Cost", colored={k: -c[k] for k in c})
with tabs[4]:
    through = f.months[-1]
    ui.section(f"Products that moved contribution most, year to date through {ui.month_label(through)}", "MODELED",
               note="Against the same months last year. The budget is set by category, so there is no product budget to compare with.")
    g = products(2011, None, through)[["name", "category", "net_sales", "contribution", "contribution_change"]].sort_values("contribution_change")
    g.columns = ["Product", "Category", "Net sales", "Contribution", "Change"]
    for heading, part in (("Largest gains", g.iloc[::-1].head(8)), ("Largest losses", g.head(8))):
        st.markdown(f"**{heading}**")
        ui.table(part, {"Product": "raw", "Category": "raw"}, first="Code", text=("Product", "Category"), colored={"Change": part["Change"]})
