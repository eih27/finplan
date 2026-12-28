"""FinPlan. Start with:  streamlit run app.py"""
import streamlit as st

from src.app.ui import source

st.set_page_config(page_title="FinPlan: can you beat Chipotle's forecast?", layout="wide")
PAGES = {
    "": [("beat_the_guidance", "Beat the guidance"), ("the_year", "2025"), ("plan_vs_actual", "Plan vs actual"), ("next_year", "2027 outlook"), ("what_if", "What if")],
    "More": [("statements", "Statements"), ("restaurants", "Restaurants"), ("report", "Quarterly report"), ("assumptions", "Assumptions"), ("checks", "Checks")],
}
st.navigation({group: [st.Page(f"pages/{f}.py", title=t, default=f == "beat_the_guidance") for f, t in items] for group, items in PAGES.items()}, position="top").run()
source()
