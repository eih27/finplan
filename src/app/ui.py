"""Look, filters and chart style shared by every page. No finance logic lives here."""
from __future__ import annotations

from html import escape
from types import SimpleNamespace

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from src.financial_modeling.drivers import CATEGORIES, MONTHS, assumptions, lines
from src.financial_modeling.engine import DEPARTMENTS
from src.reporting.kpis import QUARTERS

# The notation finance reports use (IBCS): actual is solid, budget is hollow, last year is grey, forecast is hatched.
# Green and red only ever mean better or worse for profit. Blue is a number the reader typed in, as in a spreadsheet model.
INK, PRIOR, MUTED, RULE, GREEN, RED, INPUT = "#1a1a1a", "#b3b3b0", "#6a6a66", "#e2e2df", "#2e7d4f", "#c23b2e", "#1d5fbf"
MONTH_NAMES = ["Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov"]
LABELS = {"OBSERVED": "Summed from real transactions", "SIMULATED": "An assumption we chose",
          "MODELED": "Calculated from observed sales and simulated costs", "FORECAST": "A projection for a period the model had not seen"}
PLAIN = {"OBSERVED": "real sales data", "SIMULATED": "simulated", "MODELED": "real sales, simulated costs", "FORECAST": "forecast"}

CSS = """<style>
.block-container{max-width:1080px;padding-top:4.6rem;padding-bottom:4rem}
h1{font-size:1.9rem!important;font-weight:700!important;letter-spacing:-.015em!important;line-height:1.2!important;padding:0 0 .2rem!important}
.fp-sub{font-size:1.02rem;line-height:1.5;max-width:44rem;margin:0}
.fp-sec{margin:1.6rem 0 0;font-size:1.08rem;font-weight:700}
.fp-sec span{font-weight:400;font-size:.82rem;color:#6a6a66;margin-left:.55rem}
.fp-note{color:#6a6a66;font-size:.87rem;line-height:1.45;max-width:46rem;margin:.1rem 0 0}
.fp-cards{display:flex;flex-wrap:wrap;gap:.9rem 1.7rem;margin:.5rem 0 .3rem}
.fp-card .l{font-size:.82rem;color:#6a6a66}.fp-card .v{font-size:1.25rem;font-weight:600;line-height:1.4;font-variant-numeric:tabular-nums}
.fp-card .d{font-size:.8rem;color:#6a6a66;line-height:1.4;max-width:13rem}
.fp-good{color:#2e7d4f!important}.fp-bad{color:#c23b2e!important}.fp-you td{color:#1d5fbf!important;font-weight:600}
.fp-wrap{overflow-x:auto;margin:.4rem 0 .8rem}
.fp-t{border-collapse:collapse;width:100%;font-size:.86rem;font-variant-numeric:tabular-nums}
.fp-t th{color:#6a6a66;font-weight:400;text-align:right;padding:.3rem .7rem;white-space:nowrap;border-bottom:1px solid #1a1a1a}
.fp-t td{text-align:right;padding:.28rem .7rem;white-space:nowrap}
.fp-t th:first-child,.fp-t td:first-child{text-align:left;position:sticky;left:0;background:#fff;padding-left:0}
.fp-t .tx{text-align:left;white-space:normal;min-width:9rem}
.fp-t tr.b td{font-weight:600;border-top:1px solid #b3b3b0}
.fp-t tr.h td{color:#6a6a66;padding-top:.7rem}
.fp-list{padding-left:1.1rem;margin:.4rem 0 .8rem;font-size:.95rem;line-height:1.55;max-width:46rem}.fp-list li{margin-bottom:.3rem}
.fp-src{color:#6a6a66;font-size:.8rem;border-top:1px solid #e2e2df;padding-top:.6rem;margin-top:2.5rem}
</style>"""
SOURCE = ("Sales, returns and fees are real transactions from a UK online gift wholesaler, December 2009 to November 2011 (UCI Online Retail II), "
          "converted to USD. Costs, payroll, balance sheet and budget are simulated.")


# ---------- text and numbers ----------
def usd(x, digits: int = 0) -> str:
    if x is None or pd.isna(x):
        return "n/a"
    return f"(${abs(x):,.{digits}f})" if round(x, digits) < 0 else f"${abs(x):,.{digits}f}"


def short(x) -> str:
    """$2.06M for cards and chart labels."""
    if pd.isna(x):
        return "n/a"
    a, sign = abs(x), "-" if x < 0 else ""
    return f"{sign}${a / 1e6:,.2f}M" if a >= 999_500 else f"{sign}${a / 1e3:,.0f}K" if a >= 1000 else f"{sign}${a:,.0f}"


def fmt(x, kind: str) -> str:
    if isinstance(x, str):
        return x
    if x is None or pd.isna(x):
        return "n/a"
    return {"usd": lambda: usd(x), "usd2": lambda: usd(x, 2), "short": lambda: short(x), "pct": lambda: f"{x:.1%}", "spct": lambda: f"{x:+.1%}",
            "x": lambda: f"{x:.1f}x", "int": lambda: f"{x:,.0f}", "raw": lambda: str(x)}[kind]()


def tone(x: float, higher_is: str = "good") -> str:
    if pd.isna(x) or abs(x) < 1e-9 or higher_is == "none":
        return ""
    return "fp-good" if (x > 0) == (higher_is == "good") else "fp-bad"


# ---------- page pieces ----------
def page(title: str, sub: str) -> None:
    st.html(CSS)
    st.title(title)
    st.html(f'<div class="fp-sub">{escape(sub)}</div>')


def source() -> None:
    st.html(f'<div class="fp-src">{SOURCE}</div>')


def section(title: str, *labels: str, note: str = "") -> None:
    plain = PLAIN["MODELED"] if {"OBSERVED", "MODELED"} <= set(labels) else ", ".join(PLAIN[t] for t in labels)
    st.html(f'<div class="fp-sec">{escape(title)}<span>{plain}</span></div>' + (f'<div class="fp-note">{escape(note)}</div>' if note else ""))


def cards(items: list[dict]) -> None:
    """Each item: label, value, help, and notes = [(text, css class)]."""
    html = "".join(f'<div class="fp-card" title="{escape(i.get("help", ""))}"><div class="l">{escape(i["label"])}</div><div class="v">{escape(i["value"])}</div>'
                   + "".join(f'<div class="d {c}">{escape(t)}</div>' for t, c in i.get("notes", [])) + "</div>" for i in items)
    st.html(f'<div class="fp-cards">{html}</div>')


def table(df: pd.DataFrame, kinds="usd", bold=(), heads=(), first: str = "", colored: dict | None = None, text=(), you=()) -> None:
    """kinds: one format, or one per column, or one per row label. colored: {column: Series of good(+) or bad(-)}."""
    def kind(row, col):
        return kinds if isinstance(kinds, str) else kinds.get(col, kinds.get(row, "usd"))
    th = "".join(f'<th class="{"tx" if c in text else ""}">{escape(str(c))}</th>' for c in df.columns)
    rows = []
    for n, (k, r) in enumerate(df.iterrows()):
        if k in heads:
            rows.append(f'<tr class="h"><td>{escape(str(k))}</td>{"<td></td>" * len(df.columns)}</tr>')
            continue
        tds = ""
        for c, v in r.items():
            cls = "tx" if c in text else tone(colored[c].iloc[n]) if colored and c in colored else ""
            tds += f'<td class="{cls}">{escape(fmt(v, kind(k, c)))}</td>'
        rows.append(f'<tr class="{"b" if k in bold else ""}{" fp-you" if k in you else ""}"><td>{escape(str(k))}</td>{tds}</tr>')
    st.html(f'<div class="fp-wrap"><table class="fp-t"><thead><tr><th>{escape(first)}</th>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def bullets(items: list[str]) -> None:
    st.html('<ul class="fp-list">' + "".join(f"<li>{escape(x)}</li>" for x in items) + "</ul>")


# ---------- charts ----------
def style(kind: str) -> dict:
    """Bar style for actual, budget, prior, forecast or input."""
    return {"actual": dict(color=INK), "prior": dict(color=PRIOR), "input": dict(color="#fff", line=dict(color=INPUT, width=2)),
            "budget": dict(color="#fff", line=dict(color=INK, width=1.3)),
            "forecast": dict(color="#fff", line=dict(color=INK, width=1), pattern=dict(shape="/", fgcolor=INK, size=5, solidity=.25))}[kind]


def chart(fig: go.Figure, height: int = 330, money: str = "y", key: str | None = None, legend: bool = True, gap_row: bool = False) -> None:
    fig.update_layout(height=height, margin=dict(l=0, r=8, t=34 if legend else 14, b=8), paper_bgcolor="#fff", plot_bgcolor="#fff", bargap=0.35,
                      font=dict(family="Libre Franklin, Helvetica Neue, Arial", size=12.5, color=MUTED), showlegend=legend, hoverlabel=dict(bgcolor="#fff", font_color=INK),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0), separators=".,")
    fig.update_xaxes(showgrid=False, linecolor=INK, automargin=True)
    fig.update_yaxes(gridcolor=RULE, zerolinecolor=INK, zerolinewidth=1, automargin=True)
    if gap_row:
        fig.update_yaxes(showgrid=False, showticklabels=False, row=1, col=1)
        fig.update_yaxes(tickprefix="$", tickformat="~s", row=2, col=1)
    if money:
        fig.update_layout({f"{money}axis": dict(tickprefix="$", tickformat="~s")})
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key, theme=None)


def line(x, y, name, color, **kw) -> go.Scatter:
    return go.Scatter(x=list(x), y=list(y), name=name, mode="lines", line=dict(color=color, width=2, **kw),
                      hovertemplate="%{x}<br>" + name + ": $%{y:,.0f}<extra></extra>")


def bars(x, y, name, kind, **kw) -> go.Bar:
    return go.Bar(x=list(x), y=list(y), name=name, marker=style(kind), hovertemplate="%{x}<br>" + name + ": $%{y:,.0f}<extra></extra>", **kw)


def versus(x, actual, base, name: str, kind: str, higher_is: str = "good", key: str | None = None) -> None:
    """Actual over its comparison, with the gap drawn above on the same dollar scale."""
    actual, base = pd.Series(list(actual)), pd.Series(list(base))
    gap = actual - base
    span = lambda s: max(s.max(), 0) - min(s.min(), 0)
    top, bottom = span(gap) * 1.5, span(pd.concat([actual, base])) * 1.05
    share = max(.2, top / (top + bottom))
    fig = make_subplots(2, 1, shared_xaxes=True, vertical_spacing=.05, row_heights=[share, 1 - share])
    good = (gap > 0) == (higher_is == "good")
    fig.add_bar(x=list(x), y=gap, marker_color=[GREEN if g else RED for g in good], width=.35, showlegend=False, text=[f"{v / 1000:+,.0f}" for v in gap],
                textposition="outside", cliponaxis=False, textfont_size=11, constraintext="none", textangle=0, hovertemplate="%{x}: $%{y:,.0f}<extra></extra>", row=1, col=1)
    fig.add_trace(bars(x, base, name, kind, width=.5, offset=-.38), 2, 1)
    fig.add_trace(bars(x, actual, "Actual", "actual", width=.5, offset=-.2), 2, 1)
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(visible=False, row=1, col=1)
    chart(fig, 330, "", key=key, gap_row=True)


def waterfall(steps: pd.Series, height: int = 400, key: str | None = None) -> None:
    """First and last entries are totals; the rest are steps."""
    n, level, base, rows = len(steps), 0.0, [], []
    for i, v in enumerate(steps):
        end = i in (0, n - 1)
        base.append(min(0, v) if end else min(level, level + v))
        level = v if end else level + v
        rows.append(level)
    def look(name, i, v):
        if i in (0, n - 1):
            return style("budget" if "udget" in name else "prior" if "2010" in name else "actual")
        return dict(color=GREEN if v > 0 else RED)
    x = [s.replace(" ", "<br>") for s in steps.index]
    fig = go.Figure()
    for i, (name, v) in enumerate(steps.items()):
        fig.add_bar(x=[x[i]], y=[abs(v)], base=[base[i]], width=.62, marker=look(name, i, v), text=[short(v) if i in (0, n - 1) else ("+" if v > 0 else "") + short(v)],
                    textposition="outside", cliponaxis=False, textfont_color=INK, customdata=[v], hovertemplate="%{x}: $%{customdata:,.0f}<extra></extra>")
        if i < n - 1:
            fig.add_shape(type="line", x0=i + .31, x1=i + .69, y0=rows[i], y1=rows[i], line=dict(color=PRIOR, width=1))
    fig.update_layout(barmode="overlay")
    chart(fig, height, legend=False, key=key)


# ---------- filters: kept when you change page ----------
def _control(make, key: str, default, *args, **kw):
    if key not in st.session_state:
        st.session_state[key] = st.session_state.get(f"_{key}", default)
    value = make(*args, key=key, **kw)
    st.session_state[f"_{key}"] = value
    return value


def filters(*names: str) -> SimpleNamespace:
    """Show only the global filters this page uses. Choices carry over between pages."""
    out = SimpleNamespace()
    if not names:
        return out
    side = st.container(horizontal=True, gap="medium")
    pick = lambda *a, **kw: side.selectbox(*a, width=210, **kw)
    if "period" in names:
        view = _control(pick, "period_view", "Full year", "Period, FY2011", ["Full year", "Year to date", "Quarter", "Month"])
        if view == "Full year":
            out.months, out.period = list(MONTHS), "FY2011 full year"
        elif view == "Quarter":
            q = _control(pick, "period_q", 1, "Quarter", [1, 2, 3, 4], format_func=lambda q: f"Q{q} ({MONTH_NAMES[QUARTERS[q][0] - 1]} to {MONTH_NAMES[QUARTERS[q][-1] - 1]})")
            out.months, out.period = list(QUARTERS[q]), f"FY2011 Q{q}"
        else:
            m = _control(pick, "period_m", 6, "Through" if view == "Year to date" else "Month", list(MONTHS), format_func=month_label)
            out.months = list(range(1, m + 1)) if view == "Year to date" else [m]
            out.period = f"{'year to date through ' if view == 'Year to date' else ''}{month_label(m)}"
    if "scenario" in names:
        options = [*assumptions()["scenarios"], *(["Custom"] if st.session_state.get("custom_levers") else [])]
        if st.session_state.get("scenario") not in (None, *options):
            del st.session_state["scenario"]
        out.scenario = _control(pick, "scenario", "Base", "FY2012 scenario", options, help="Custom appears after you move a lever on What if.")
    if "category" in names:
        c = _control(pick, "category", "All", "Product category", ["All", *CATEGORIES])
        out.category = None if c == "All" else c
    if "country" in names:
        c = _control(pick, "country", "All", "Country", ["All", *_countries()])
        out.country = None if c == "All" else c
    if "department" in names:
        d = _control(pick, "department", "All", "Department", ["All", *DEPARTMENTS])
        out.department = None if d == "All" else d
    return out


@st.cache_data
def _countries() -> list[str]:
    t = lines().query("fy == 2011 and record_class == 'SALE'").groupby("country")["amount_usd"].sum()
    return list(t.sort_values(ascending=False).index)


def month_label(m: int, fy: int = 2011) -> str:
    return f"{MONTH_NAMES[m - 1]} {fy - 1 if m == 1 else fy}"


def scenario_plan(name: str):
    from src.scenario_planning.scenarios import named, run
    return run(st.session_state["custom_levers"]) if name == "Custom" else named(name)
