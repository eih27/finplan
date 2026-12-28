import pandas as pd
import streamlit as st

from src.app import ui
from src.budgeting.plan import budget_2011
from src.financial_modeling.history import actuals
from src.forecasting.rolling import year_end
from src.reporting.kpis import DEFINITIONS, QUARTERS, health, kpis
from src.scenario_planning.scenarios import named
from src.variance_analysis.variance import ebitda_bridge

head = st.container()
f = ui.filters("period")
a, p, b = actuals(2011), actuals(2010), budget_2011().statements
now, last, plan = kpis(a, f.months), kpis(p, f.months), kpis(b, f.months)
gap, steps = now["EBITDA"] - plan["EBITDA"], ebitda_bridge(f.months).iloc[1:-1]
worst, best = steps.idxmin(), steps.idxmax()
when = "" if len(f.months) == 12 else f", {f.period.replace('FY2011 ', '')}"
with head:
    ui.page(f"EBITDA {'beat' if gap > 0 else 'missed'} budget by {ui.short(abs(gap))}{when}",
            f"That one number hides bigger moves. {worst} cost {ui.short(abs(steps[worst]))} and {best[0].lower() + best[1:]} gave back {ui.short(steps[best])}.")

rows = {}
for name in ("Net revenue", "Gross profit", "Gross margin", "Operating expenses", "EBITDA", "EBITDA margin", "Operating profit", "Net income", "Operating cash flow"):
    pct = DEFINITIONS[name][2] == "pct"
    gaps = [now[name] - s[name] for s in (plan, last)]
    rows[name] = [ui.fmt(s[name], "pct" if pct else "usd") for s in (last, plan, now)] + [f"{d * 100:+.1f} pts" if pct else ui.usd(d) for d in gaps] + gaps
t = pd.DataFrame(rows, index=["FY2010", "Budget", "Actual", "vs budget", "vs FY2010", "_b", "_p"]).T
sign = pd.Series({k: -1 if DEFINITIONS[k][1] == "bad" else 1 for k in t.index})
ui.table(t.iloc[:, :5], "raw", bold={"EBITDA"}, first="USD", colored={"vs budget": t["_b"].astype(float) * sign, "vs FY2010": t["_p"].astype(float) * sign})

closed = f.months[-1]
if closed < 12:
    end, target = year_end(closed)["ebitda"].sum(), b["ebitda"].sum()
    st.markdown(f"**Where the year was heading.** From what was known at the end of {ui.month_label(closed)}, full-year EBITDA looked like {ui.short(end)} against a budget of {ui.short(target)}. "
                f"It finished at {ui.short(a['ebitda'].sum())}.".replace("$", r"\$"))
else:
    ahead = named("Base").statements["ebitda"].sum()
    st.markdown(f"**Next year looks worse.** If sales only repeat and costs keep rising, FY2012 EBITDA falls to {ui.short(ahead)}, "
                f"{abs(ahead / now['EBITDA'] - 1):.0%} less than this year.".replace("$", r"\$"))

st.html('<div style="height:.6rem"></div>')
c = st.container(horizontal=True, gap="large")
against = c.segmented_control("Compare with", ["Budget", "Last year"], default="Budget") or "Budget"
view = c.segmented_control("Show by", ["Monthly", "Quarterly"], default="Monthly") or "Monthly"
other, kind = (b, "budget") if against == "Budget" else (p, "prior")
if view == "Monthly":
    x, pick = ui.MONTH_NAMES, lambda s, k: s[k]
else:
    x, pick = [f"Q{q}" for q in QUARTERS], lambda s, k: [s.loc[list(m), k].sum() for m in QUARTERS.values()]
for col, key, title, tag in zip(st.columns(2, gap="large"), ("net_revenue", "ebitda"), ("Net revenue", "EBITDA"), ("OBSERVED", "MODELED")):
    with col:
        ui.section(title, tag)
        ui.versus(x, pick(a, key), pick(other, key), against, kind, key=f"trend_{key}")
st.caption("Solid bars are actual, hollow bars are budget, grey bars are last year. The small bars on top are the gap in thousands of dollars, green where it helped.")

ui.section("Balance sheet", "SIMULATED", note="Measured against common rules of thumb.")
h = health(a, f.months)
ui.table(pd.DataFrame({"Value": [ui.fmt(r["value"], r["format"]) for _, r in h.iterrows()], "Rule of thumb": h["rule"], "": ["ok" if ok else "watch" for ok in h["ok"]]}, index=h.index),
         "raw", text=("Rule of thumb",), colored={"": pd.Series([1 if ok else -1 for ok in h["ok"]], index=h.index)})
