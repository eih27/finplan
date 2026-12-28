import streamlit as st

from src.app import ui
from src.financial_modeling.drivers import MONTHS
from src.reporting.excel_model import OUT
from src.reporting.management_report import build
from src.reporting.report_files import results_table, to_excel, to_pdf

ui.page("Monthly report", "Pick a month to get the pack an executive would have read. It uses only what was known on that date.")
ui.filters()


@st.cache_data(show_spinner="Building the files...")
def files(m: int) -> tuple[bytes, bytes]:
    return to_pdf(build(m)), to_excel(build(m))


c = st.columns([2, 1, 1, 1.3], vertical_alignment="bottom")
m = c[0].selectbox("Month closed", list(MONTHS), 11, format_func=ui.month_label)
r, (pdf, xlsx) = build(m), files(m)
stem = f"FinPlan_Report_{r.period.replace(' ', '_')}"
c[1].download_button("PDF report", pdf, f"{stem}.pdf", "application/pdf", width="stretch", type="primary")
c[2].download_button("Excel report", xlsx, f"{stem}.xlsx", width="stretch")
if OUT.exists():
    c[3].download_button("Full Excel model", OUT.read_bytes(), OUT.name, width="stretch", help="18 sheets with live formulas. Change a blue cell and everything recalculates.")

st.caption(r.basis)
ui.section("Executive summary")
ui.bullets(r.summary)
ui.section("Results against budget", "MODELED")
ui.table(results_table(r), "raw", bold={"Net revenue", "EBITDA", "Net income"}, first="USD")
ui.section("What moved EBITDA, year to date", "MODELED")
ui.waterfall(r.bridge, 400, key="rep_bridge")
ui.section("Variance explanations")
ui.bullets(r.explanations)
left, right = st.columns(2)
with left:
    ui.section("Revised outlook", "FORECAST", note=r.outlook_note)
    ui.table(r.outlook, first="USD")
with right:
    ui.section("Scenarios", "FORECAST", note=r.scenario_note)
    ui.table(r.scenarios, first="USD")
left, right = st.columns(2)
with left:
    ui.section("Risks")
    ui.bullets(r.risks)
with right:
    ui.section("Opportunities")
    ui.bullets(r.opportunities)
ui.section("Recommended actions", note="Value at stake is not a promised saving. It is the size of the problem, or the gain if volume does not react.")
a = r.actions.set_index("action")
a["value"] = [ui.usd(v) if v == v else "Not estimated" for v in a["value"]]
ui.table(a.rename(columns={"evidence": "Evidence", "value": "Value at stake", "basis": "Basis"}), "raw", first="Action", text=("Evidence", "Basis"))
