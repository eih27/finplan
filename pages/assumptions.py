import pandas as pd
import streamlit as st

from src.app import ui
from src.data.load import COSTS, guidance, sources
from src.model.engine import BUYBACKS, OPENINGS_2027, PLAN_CHECK, VARIABLE, base_drivers, plan_2025

ui.page("Assumptions", "What is reported, what is measured from reported numbers, and what is our own judgment.")
p, b = plan_2025()[0], base_drivers()
t = lambda rows: pd.DataFrame(rows, columns=["", "2025 plan", "2027 outlook", "Where it comes from"]).set_index("")
pc = lambda x: f"{x:.1%}"
ui.section("Drivers")
ui.table(t([
    ("Sales growth, existing restaurants", pc(p.transactions["2025Q1"] + p.check["2025Q1"]), pc(b.transactions["2027Q1"] + b.check["2027Q1"]), "Plan: midpoint of the February 2025 outlook. Outlook: average of the last two reported quarters."),
    ("of which spend per visit", pc(PLAN_CHECK), pc(b.check["2027Q1"]), "Plan: about 2% from pricing, as management described on its February 2025 call. Outlook: last two quarters."),
    ("Restaurants opened", f"{sum(p.opened.values()):.0f}", f"{OPENINGS_2027}", "Plan: midpoint of 315 to 345. Outlook: midpoint of 340 to 360, plus 10 abroad (judgment)."),
    ("New restaurant sales, against an average one", pc(p.productivity["2025Q1"]), pc(b.productivity["2027Q1"]), "Measured over the four quarters before."),
    *[(f"{COSTS[k]}, inflation", pc(p.inflation[k]), pc(b.inflation[k]), "Measured over the four quarters before, assumed to continue.") for k in VARIABLE],
    ("Head office, share of sales", pc(p.g_and_a_share), pc(b.g_and_a_share), "Measured over the four quarters before."),
    ("Tax rate", pc(p.tax_rate), pc(b.tax_rate), "Midpoint of guidance."),
    ("Stock bought back, per quarter", ui.money(p.buybacks), ui.money(BUYBACKS), "Plan: same as 2024. Outlook: judgment, set near free cash flow so cash stays steady.")]), "raw", text=("Where it comes from",))
ui.section("How costs behave", "judgment", note="The share of each cost that moves with the number of meals served. The rest moves with the number of restaurants. Labor was tested; the others are our reading of what each cost is.")
ui.table(pd.DataFrame({"Moves with meals": {COSTS[k]: v for k, v in VARIABLE.items()}, "Moves with restaurants": {COSTS[k]: 1 - v for k, v in VARIABLE.items()}}), "pct")
ui.section("What Chipotle told investors", "reported", note="The company gives words, not numbers, for sales growth. We read low single digits as 1% to 3%, mid as 4% to 6%, and low to mid as centered on 3%.")
g = guidance()
ui.table(pd.DataFrame({"For": g["for_year"].astype(str), "Sales growth, existing restaurants": g["comp_wording"], "We use": g["comp_midpoint"].map(lambda x: f"{x:.0%}"), "Openings": g["openings_low"].astype(str) + " to " + g["openings_high"].astype(str)}).set_axis(g["released"]),
         "raw", first="Released", text=("Sales growth, existing restaurants",))
with st.expander("Every source"):
    st.markdown("- [SEC company facts for Chipotle](https://data.sec.gov/api/xbrl/companyfacts/CIK0001058090.json): every dollar figure\n" + "\n".join(f"- [{k} results release]({u})" for k, u in sources().items()))
