import plotly.graph_objects as go
import streamlit as st

from src.app import ui
from src.forecasting.game import ROUNDS, actual, closed, clues, last_year, rival_calls, scoreboard
from src.forecasting.rolling import accuracy, history

QUARTER = ["December to February", "March to May", "June to August", "September to November"]
calls = st.session_state.setdefault("calls", [])
r = len(calls)
over = r == ROUNDS
y = history()

ui.page("Can you beat last year's number?",
        "It is the end of November 2010 and you plan for a gift wholesaler in the UK. Four times this year the CFO asks what next quarter's sales will be. "
        "Make the call, then see what really happened. The sales are real. So are the three methods playing against you, and they see only what you see.")

if r:
    q = r - 1
    real, mine, naive = actual(q), calls[q], last_year(q).sum()
    miss, theirs = abs(mine - real), abs(naive - real)
    verdict = "You were closer." if miss < theirs - 500 else "Last year's number was closer." if theirs < miss - 500 else "A tie."
    ui.section(f"{QUARTER[q]} came in at {ui.short(real)}")
    st.markdown(f"You said {ui.short(mine)} and missed by {ui.short(miss)}. Last year's number missed by {ui.short(theirs)}. {verdict}".replace("$", r"\$"))

if not over:
    base = last_year(r)
    ui.section(f"Quarter {r + 1} of {ROUNDS}: {QUARTER[r]}")
    left, right = st.columns([3, 2], gap="large")
    with left:
        change = st.slider(f"Your call, against {ui.short(base.sum())} in the same months last year".replace("$", r"\$"), -20.0, 20.0, 0.0, 0.5, format="%+.1f%%", key=f"call_{r}")
        call = float(base.sum() * (1 + change / 100))
        if st.button(f"Lock in {ui.short(call)}".replace("$", r"\$"), type="primary"):
            calls.append(call)
            st.rerun()
    with right:
        known = clues(r)
        if known is None:
            st.markdown("**What you know.** One full year of sales, and nothing to compare it with. December to February was the quiet stretch after the Christmas rush.")
        else:
            st.markdown("**What you know.** The quarter you just closed, against the year before:")
            ui.table(known.to_frame("Change"), "spct", colored={"Change": known})

fig = go.Figure()
n = 24 if over else closed(r)
fig.add_trace(ui.bars(y.index[:n], y.iloc[:n], "Actual sales", "actual"))
for q in range(r if over else r + 1):
    base = last_year(q)
    mine = base / base.sum() * (calls[q] if q < r else call)            # spread over the months the way last year was
    months = y.index[closed(q):closed(q) + 3]
    # a step at each month, drawn over the real bars once they land
    if q < r:
        for m, v in zip(months, mine):
            fig.add_shape(type="line", x0=m - (y.index[1] - y.index[0]) * .42, x1=m + (y.index[1] - y.index[0]) * .42, y0=v, y1=v, line=dict(color=ui.INPUT, width=3))
    else:
        fig.add_trace(ui.bars(months, mine, "Your call", "input"))
if r:
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", name="Your past calls", line=dict(color=ui.INPUT, width=3)))
fig.update_xaxes(range=["2009-11-12", "2011-11-20"], dtick="M3", tickformat="%b<br>%Y", hoverformat="%b %Y")
fig.update_layout(barmode="overlay")
ui.section("Monthly sales")
ui.chart(fig, 330, key="game")

if r:
    t = scoreboard(calls)
    ui.section("Final score" if over else "Score so far", note="Dollars missed, added up. Lowest wins.")
    ui.table(t, {"Share of sales": "pct"}, you=("You",))
if over:
    place = list(t.index).index("You") + 1
    lead = {1: "You beat all three methods.", 4: "All three methods beat you."}.get(place, f"You came {['', '', 'second', 'third'][place]} of four.")
    ui.section(lead)
    st.markdown("Sales ran about 4% *below* last year for two quarters, then about 6% *above* it for two more. The one clue was May, up 18% "
                "while its quarter as a whole was down. Anyone who read only the quarterly total carried the slump into the summer.")
    w = accuracy()["all"]["WAPE"]
    st.markdown(f"Holt-Winters edges out last year's number over these four calls. Four calls is a small sample. Tested on all 78 monthly forecasts it loses, missing by {w['Holt-Winters (seeded)']:.1%} "
                f"against {w['Seasonal naive']:.1%}, so the FY2012 plan is built on last year's number.")
    c = st.container(horizontal=True)
    if c.button("Play again"):
        st.session_state["calls"] = []
        for q in range(ROUNDS):
            st.session_state.pop(f"call_{q}", None)
        st.rerun()
    if c.button("See what that year did to profit"):
        st.switch_page("pages/executive_overview.py")
