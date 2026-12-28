import streamlit as st

from src.app import ui
from src.validation import run_all


@st.cache_data
def results():
    return run_all()


t = results()
good = (t["Result"] == "PASS").sum()
ui.page(f"{good} of {len(t)} checks pass", "They run when this page opens. They catch broken formulas, and reported figures that do not tie to each other.")
ui.table(t.set_index("Check")[["Area", "Largest gap", "Result"]], "raw", colored={"Result": t["Result"].map({"PASS": 1, "FAIL": -1}).fillna(0)})
