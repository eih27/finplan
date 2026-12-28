"""FinPlan. Start with:  streamlit run app.py"""
import streamlit as st

from src.app.ui import source
from src.data_processing.clean import CLEAN_PARQUET

st.set_page_config(page_title="FinPlan", layout="wide")
if not CLEAN_PARQUET.exists():
    st.error("The data has not been prepared yet. Run `python -m src.data_processing.pipeline` first (see docs/setup.md).")
    st.stop()

PAGES = {
    "": [("beat_the_forecast", "Beat the forecast"), ("executive_overview", "The year"), ("variance_analysis", "Budget vs actual"),
         ("product_profitability", "Products"), ("scenario_planner", "What if")],
    "More": [("financial_statements", "Statements"), ("annual_budget", "Build the budget"), ("rolling_forecast", "Forecast"),
             ("management_reports", "Monthly report"), ("model_assumptions", "Assumptions"), ("data_quality", "Checks")],
}
st.navigation({group: [st.Page(f"pages/{f}.py", title=t, default=f == "beat_the_forecast") for f, t in items] for group, items in PAGES.items()},
              position="top").run()
source()
