import pandas as pd
import streamlit as st

from src.app import ui
from src.reports.quarterly import AVAILABLE, outlook_note, pdf, results, summary, title, watch
from src.reports.workbook import PATH


@st.cache_data(max_entries=4)
def make_pdf(q: str) -> bytes:
    return pdf(q)


head = st.container()
c = st.container(horizontal=True, vertical_alignment="bottom")
q = c.selectbox("Quarter", AVAILABLE[::-1], format_func=title, width=160)
c.download_button("Download PDF", lambda: make_pdf(q), f"Chipotle_{q}_review.pdf", "application/pdf")
c.download_button("Download Excel model", PATH.read_bytes(), PATH.name)
with head:
    ui.page(f"{title(q)}: results review", "The report a finance team would send its managers after the quarter closes. It uses nothing that happened later.")
ui.section("In short")
ui.md("\n".join(f"- {s}" for s in summary(q)))
t = results(q)
diff = pd.DataFrame({f"vs {c[0].lower() + c[1:]}": t["Actual"] - t[c] for c in t.columns[1:]})
sign = pd.Series(1, index=t.index).where(t.index.isin(["Revenue", "Operating income", "Net income"]), -1)
ui.section("Results", "$ millions")
ui.table(t.join(diff), bold={"Revenue", "Operating income", "Net income"}, colored={c: diff[c] * sign for c in diff})
ui.section("What to follow up")
ui.md("\n".join(f"- {s}" for s in [*watch(q), outlook_note(q)] if s))
