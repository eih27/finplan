import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.data.load import quarters, shift, sources
from src.model.game import ON, QUARTERS, actual, outlook, rival_calls, scoreboard, to_beat

MONTHS = {"1": "January to March", "2": "April to June", "3": "July to September", "4": "October to December"}
calls = st.session_state.setdefault("calls", [])
r, d = len(calls), quarters()
over = r == len(QUARTERS)
p = lambda x: f"{x:+.1%}"

ui.page("Can you beat Chipotle's own forecast?",
        "It is February 2025. Chipotle has just told investors what to expect for the year. Your job is to call sales growth at its existing restaurants, one quarter at a time. "
        "You see what was public that day. Then the real number lands.")

if r:
    q = QUARTERS[r - 1]
    mine, guide = abs(calls[-1] - actual(q)), abs(rival_calls(q)["Chipotle's guidance"] - actual(q))
    verdict = "A tie." if abs(mine - guide) < 1e-9 else "You were closer." if mine < guide else "Chipotle was closer."
    ui.section(f"{MONTHS[q[-1]]} came in at {p(actual(q))}")
    st.markdown(f"You said {p(calls[-1])} and missed by {mine * 100:.1f} points. Chipotle's guidance missed by {guide * 100:.1f}. {verdict}")

if not over:
    q = QUARTERS[r]
    last, prev = d.loc[shift(q, -1)], shift(q, -1)
    ui.section(f"Quarter {r + 1} of 4: {MONTHS[q[-1]]} 2025", note=f"You are standing on {pd.Timestamp(ON[q]):%B %-d, %Y}.")
    left, right = st.columns([5, 6], gap="large")
    with left:
        call = st.slider("Your call: sales growth at existing restaurants", -8.0, 12.0, 0.0, 0.5, format="%+.1f%%", key=f"call_{r}") / 100
        if st.button(f"Lock in {p(call)}", type="primary"):
            calls.append(call)
            st.rerun()
    with right:
        st.markdown(f"Chipotle's outlook for the full year: **{outlook(q)['comp_wording']}**.")
        facts = pd.DataFrame({"": {f"Last quarter's growth (Q{prev[-1]})": p(last["comp"]), "Customer visits": p(last["transactions"]),
                                   "Spend per visit": p(last["check"]), "Growth a year ago, now the bar to clear": p(to_beat(q))}})
        ui.table(facts, "raw", first="What was public")
        st.caption(f"[Read the release from that day]({sources()[ON[q]]})")

start = "2023Q1"
shown = d.loc[start:"2025Q4" if over else shift(QUARTERS[r], -1), "comp"]
fig = go.Figure(ui.bars([ui.label(q) for q in shown.index], shown, "Actual growth", "actual", False))
for i, c in enumerate(calls):
    x = list(d.loc[start:].index).index(QUARTERS[i])
    fig.add_shape(type="line", x0=x - .42, x1=x + .42, y0=c, y1=c, line=dict(color=ui.INPUT, width=3))
if not over:
    fig.add_trace(ui.bars([ui.label(QUARTERS[r])], [call], "Your call", "input", False))
if r:
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", name="Your past calls", line=dict(color=ui.INPUT, width=3)))
fig.update_xaxes(categoryorder="array", categoryarray=[ui.label(q) for q in d.loc[start:"2025Q4"].index], range=[-.6, 11.6])
fig.update_yaxes(range=[-.085, .125])
fig.update_layout(barmode="overlay")
ui.section("Sales growth at existing restaurants", "against the same quarter a year earlier")
ui.chart(fig, 300, "pct", key="game")

if r:
    t = scoreboard(calls)
    ui.section("Final score" if over else "Score so far", note="Percentage points missed, added up. Lowest wins.")
    ui.table(t, "p1", you=("You",))
if over:
    place = list(t.index).index("You") + 1
    ui.section("You beat Chipotle's own guidance." if t.at["You", "Total"] < t.at["Chipotle's guidance", "Total"] else "Chipotle's guidance beat you.", f"{['1st', '2nd', '3rd', '4th'][place - 1]} of four")
    st.markdown("Customer visits fell in every quarter of 2025. Chipotle started the year expecting growth and cut its outlook three times. The biggest miss was the second quarter, which had to grow on top of "
                "an 11.1% jump the year before. That number was public all along. Analysts call it a tough comparison, and it is the first thing to check before trusting a growth forecast.")
    st.caption("Guidance covers the full year, so using its midpoint as a call for one quarter is our reading of it, not Chipotle's claim.")
    c = st.container(horizontal=True)
    if c.button("Play again"):
        st.session_state["calls"] = []
        for i in range(4):
            st.session_state.pop(f"call_{i}", None)
        st.rerun()
    if c.button("See what it did to profit"):
        st.switch_page("pages/the_year.py")
