import pandas as pd
import streamlit as st

from src.app import ui
from src.data_processing.clean import EXCLUDED, load_classified
from src.validation import LAST_RUN, run_all

ui.page("Checks", "What happened to every raw row, and whether Python, SQL and Excel give the same answer.")
ui.filters()


@st.cache_data(show_spinner="Running the checks...", ttl=600)
def checks() -> pd.DataFrame:
    return run_all()


@st.cache_data
def classes() -> tuple[pd.DataFrame, dict]:
    df = load_classified(["record_class", "is_included", "raw_id", "amount_usd", "customer_id", "description"])
    t = df.groupby(["record_class", "is_included"]).agg(rows=("raw_id", "size"), usd=("amount_usd", "sum")).reset_index()
    return t, {"no_customer": float(df.loc[(df["record_class"] == "SALE") & df["customer_id"].isna(), "amount_usd"].sum() / df.loc[df["record_class"] == "SALE", "amount_usd"].sum()),
               "no_description": int(df["description"].isna().sum())}


t, gaps = classes()
kept = t["is_included"]
c = checks()
passed = (c["Result"] == "PASS").sum()
ui.section("Summary", "OBSERVED")
ui.cards([{"label": "Raw rows", "value": f"{t['rows'].sum():,}", "notes": [("December 2009 to December 9, 2011", "")]},
          {"label": "Rows used", "value": f"{t.loc[kept, 'rows'].sum():,}", "notes": [(f"{t.loc[kept, 'rows'].sum() / t['rows'].sum():.1%} of raw rows", "")]},
          {"label": "Rows excluded", "value": f"{t.loc[~kept, 'rows'].sum():,}", "notes": [("every one has a stored reason", "")]},
          {"label": "Sales with no customer", "value": f"{gaps['no_customer']:.1%}", "notes": [("kept in revenue, left out of customer analysis", "")]},
          {"label": "Checks passed", "value": f"{passed} of {len(c)}", "notes": [("All pass", "fp-good") if passed == len(c) else ("Some failed", "fp-bad") if (c["Result"] == "FAIL").any() else ("the rest could not run here", "")]}])
ui.section("Cross-system checks", note="Run when this page opens and kept for ten minutes. SQL checks need the project database; Excel checks read the values saved in the workbook.")
ui.table(c.set_index("Check")[["Area", "Largest gap", "Result", "Note"]], "raw", first="Check", text=("Note",), colored={"Result": c["Result"].map({"PASS": 1, "FAIL": -1, "NOT RUN": 0})})
skipped = c.loc[c["Result"] == "NOT RUN", "Area"].unique()
if len(skipped) and LAST_RUN.exists():
    full = pd.read_csv(LAST_RUN)
    st.markdown(f"Some checks need a database or files that are not on this machine. The last full run, on {full['Date'].iloc[0]}, passed {(full['Result'] == 'PASS').sum()} of {len(full)}:")
    ui.table(full[full["Area"].isin(skipped)].set_index("Check")[["Area", "Largest gap", "Result"]], "raw", first="Check from the last full run")
if st.button("Run the checks again"):
    checks.clear(); st.rerun()
left, right = st.columns(2)
nice = lambda s: s.replace("_", " ").capitalize()
with left:
    ui.section("Rows used", "OBSERVED")
    d = t[kept].set_index("record_class").sort_values("rows", ascending=False)[["rows", "usd"]].rename(index=nice, columns={"rows": "Rows", "usd": "USD"})
    ui.table(d, {"Rows": "int"}, first="Kind of row")
with right:
    ui.section("Rows excluded", "OBSERVED")
    d = t[~kept].set_index("record_class").sort_values("rows", ascending=False)
    d["Reason"] = d.index.map(EXCLUDED)
    ui.table(d[["rows", "usd", "Reason"]].rename(index=nice, columns={"rows": "Rows", "usd": "USD"}), {"Rows": "int", "Reason": "raw"}, first="Kind of row", text=("Reason",))
st.caption(f"{gaps['no_description']:,} rows had no description; the product takes its name from other rows. The reasoning behind each rule is in docs/data_handling.md.")
