"""Look, tables and charts shared by every page. No finance logic lives here. Dollar inputs are in millions."""
from __future__ import annotations

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# The notation finance reports use (IBCS): actual is solid, plan is hollow, last year is grey, forecast is hatched.
# Green and red only ever mean better or worse for profit. Blue is a number the reader typed in, as in a spreadsheet model.
INK, PRIOR, MUTED, RULE, GREEN, RED, INPUT = "#1a1a1a", "#b3b3b0", "#6a6a66", "#e2e2df", "#2e7d4f", "#c23b2e", "#1d5fbf"

CSS = """<style>
.block-container{max-width:1080px;padding-top:4.6rem;padding-bottom:4rem}
h1{font-size:1.9rem!important;font-weight:700!important;letter-spacing:-.015em!important;line-height:1.2!important;padding:0 0 .2rem!important}
.fp-sub{font-size:1.02rem;line-height:1.5;max-width:44rem;margin:0}
.fp-sec{margin:1.6rem 0 0;font-size:1.08rem;font-weight:700}
.fp-sec span{font-weight:400;font-size:.82rem;color:#6a6a66;margin-left:.55rem}
.fp-note{color:#6a6a66;font-size:.87rem;line-height:1.45;max-width:46rem;margin:.1rem 0 0}
.fp-cards{display:flex;flex-wrap:wrap;gap:.9rem 1.9rem;margin:.5rem 0 .3rem}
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
.fp-src{color:#6a6a66;font-size:.8rem;border-top:1px solid #e2e2df;padding-top:.6rem;margin-top:2.5rem;line-height:1.5}
</style>"""
SOURCE = ("Results are Chipotle Mexican Grill's reported figures, from its SEC filings and quarterly releases through September 2026. The 2025 plan and the 2026 to 2027 outlook are our own "
          "estimates. Independent student project, not affiliated with Chipotle. Not investment advice.")


# ---------- text and numbers ----------
def money(x) -> str:
    """Millions to $1.94B or $164M."""
    if x is None or pd.isna(x):
        return "n/a"
    sign, a = "-" if round(x, 1) < 0 else "", abs(x)
    return f"{sign}${a / 1000:,.2f}B" if a >= 999.5 else f"{sign}${a:,.0f}M" if a >= 9.95 or a == 0 else f"{sign}${a:,.1f}M"


def fmt(x, kind: str) -> str:
    if isinstance(x, str):
        return x
    if x is None or pd.isna(x):
        return ""
    return {"m": lambda: f"({abs(x):,.0f})" if round(x) < 0 else f"{abs(x):,.0f}", "m1": lambda: f"{x:,.1f}", "money": lambda: money(x), "pct": lambda: f"{x:.1%}", "spct": lambda: f"{x:+.1%}",
            "pts": lambda: f"{x * 100:+.1f} pts", "p1": lambda: f"{x:.1f}", "int": lambda: f"{x:,.0f}", "raw": lambda: str(x)}[kind]()


def tone(x) -> str:
    return "" if pd.isna(x) or abs(x) < 1e-9 else "fp-good" if x > 0 else "fp-bad"


def md(text: str) -> None:
    st.markdown(text.replace("$", r"\$"))


# ---------- page pieces ----------
def page(title: str, sub: str) -> None:
    st.html(CSS)
    st.title(title.replace("$", r"\$"))
    st.html(f'<div class="fp-sub">{escape(sub)}</div>')


def source() -> None:
    st.html(f'<div class="fp-src">{SOURCE}</div>')


def section(title: str, what: str = "", note: str = "") -> None:
    st.html(f'<div class="fp-sec">{escape(title)}<span>{escape(what)}</span></div>' + (f'<div class="fp-note">{escape(note)}</div>' if note else ""))


def figures(items: list[tuple]) -> None:
    """Each item: label, value, note, and good (+) or bad (-) for the note's color."""
    st.html('<div class="fp-cards">' + "".join(f'<div class="fp-card"><div class="l">{escape(l)}</div><div class="v">{escape(v)}</div><div class="d {tone(g)}">{escape(n)}</div></div>'
                                               for l, v, n, g in items) + "</div>")


def table(df: pd.DataFrame, kinds="m", bold=(), heads=(), first: str = "", colored: dict | None = None, text=(), you=()) -> None:
    """kinds: one format, or one per column, or one per row label. colored: {column: Series of good(+) or bad(-)}."""
    kind = lambda row, col: kinds if isinstance(kinds, str) else kinds.get(col, kinds.get(row, "m"))
    th = "".join(f'<th class="{"tx" if c in text else ""}">{escape(str(c))}</th>' for c in df.columns)
    rows = []
    for n, (k, r) in enumerate(df.iterrows()):
        if k in heads:
            rows.append(f'<tr class="h"><td>{escape(str(k))}</td>{"<td></td>" * len(df.columns)}</tr>')
            continue
        tds = "".join(f'<td class="{"tx" if c in text else tone(colored[c].iloc[n]) if colored and c in colored else ""}">{escape(fmt(v, kind(k, c)))}</td>' for c, v in r.items())
        rows.append(f'<tr class="{"b" if k in bold else ""}{" fp-you" if k in you else ""}"><td>{escape(str(k))}</td>{tds}</tr>')
    st.html(f'<div class="fp-wrap"><table class="fp-t"><thead><tr><th>{escape(first)}</th>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


# ---------- charts ----------
def style(kind: str) -> dict:
    return {"actual": dict(color=INK), "prior": dict(color=PRIOR), "input": dict(color="#fff", line=dict(color=INPUT, width=2)),
            "plan": dict(color="#fff", line=dict(color=INK, width=1.3)),
            "forecast": dict(color="#fff", line=dict(color=INK, width=1), pattern=dict(shape="/", fgcolor=INK, size=5, solidity=.25))}[kind]


def label(q: str) -> str:
    return f"Q{q[-1]}<br>{q[:4]}"


def chart(fig: go.Figure, height: int = 330, axis: str = "money", key: str | None = None, legend: bool = True, right: int = 8) -> None:
    fig.update_layout(height=height, margin=dict(l=0, r=right, t=34 if legend else 14, b=8), paper_bgcolor="#fff", plot_bgcolor="#fff", bargap=0.35,
                      font=dict(family="Libre Franklin, Helvetica Neue, Arial", size=12.5, color=MUTED), showlegend=legend, hoverlabel=dict(bgcolor="#fff", font_color=INK),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0), separators=".,")
    fig.update_xaxes(showgrid=False, linecolor=INK, automargin=True)
    fig.update_yaxes(gridcolor=RULE, zerolinecolor=INK, zerolinewidth=1, automargin=True)
    if axis == "money":
        fig.update_yaxes(tickprefix="$", ticksuffix="M", tickformat=",.0f")
    elif axis == "pct":
        fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key, theme=None)


def bars(x, y, name, kind, money_axis: bool = True, **kw) -> go.Bar:
    hover = "%{x}<br>" + name + (": $%{y:,.0f}M" if money_axis else ": %{y:.1%}") + "<extra></extra>"
    return go.Bar(x=list(x), y=list(y), name=name, marker=style(kind), hovertemplate=hover, **kw)


def versus(x, actual, base, name: str, kind: str, key: str) -> None:
    """Actual over its comparison, with the gap drawn above on the same dollar scale."""
    actual, base = pd.Series(list(actual), dtype=float), pd.Series(list(base), dtype=float)
    gap, span = actual - base, lambda s: max(s.max(), 0) - min(s.min(), 0)
    top, bottom = span(gap) * 1.5, span(pd.concat([actual, base])) * 1.05
    share = max(.22, top / (top + bottom))
    fig = make_subplots(2, 1, shared_xaxes=True, vertical_spacing=.06, row_heights=[share, 1 - share])
    fig.add_bar(x=list(x), y=gap, marker_color=[GREEN if g > 0 else RED for g in gap], width=.35, showlegend=False, text=[f"{v:+,.0f}" for v in gap], textposition="outside", cliponaxis=False,
                textfont_size=12, constraintext="none", textangle=0, hovertemplate="%{x}: $%{y:,.0f}M<extra></extra>", row=1, col=1)
    fig.add_trace(bars(x, base, name, kind, width=.5, offset=-.38), 2, 1)
    fig.add_trace(bars(x, actual, "Actual", "actual", width=.5, offset=-.2), 2, 1)
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(visible=False, row=1, col=1)
    pad = max(gap.abs().max() * .55, 1)
    fig.update_yaxes(showgrid=False, showticklabels=False, range=[min(gap.min(), 0) - pad, max(gap.max(), 0) + pad], row=1, col=1)
    fig.update_yaxes(tickprefix="$", ticksuffix="M", tickformat=",.0f", row=2, col=1)
    chart(fig, 330, "", key=key)


def waterfall(steps: pd.Series, first: str = "plan", height: int = 420, key: str | None = None, floor: float = 0.0) -> None:
    """First and last entries are totals; the rest are steps. `floor` cuts the axis so small steps can be seen; the chart then says so."""
    n, level = len(steps), 0.0
    fig = go.Figure()
    names = [s.replace(" ", "<br>") for s in steps.index]
    for i, (name, v) in enumerate(steps.items()):
        end = i in (0, n - 1)
        low, high = (floor, v) if end else (min(level, level + v), max(level, level + v))
        level = v if end else level + v
        look = style(first if i == 0 else "actual") if end else dict(color=GREEN if v > 0 else RED)
        fig.add_bar(x=[names[i]], y=[high - low], base=[low], width=.62, marker=look, text=[money(v) if end else f"{v:+,.0f}"], textposition="outside", cliponaxis=False, textfont_color=INK,
                    customdata=[v], hovertemplate="%{x}: $%{customdata:,.0f}M<extra></extra>")
        if i < n - 1:
            fig.add_shape(type="line", x0=i + .31, x1=i + .69, y0=level, y1=level, line=dict(color=PRIOR, width=1))
    fig.update_layout(barmode="overlay")
    if floor:
        fig.update_yaxes(range=[floor, None])
    chart(fig, height, legend=False, key=key)


def ladder(steps: pd.Series, key: str | None = None, floor: float = 0.0) -> None:
    """A waterfall on its side, for when there are too many steps for labels to fit underneath."""
    n, level = len(steps), 0.0
    fig = go.Figure()
    for i, (name, v) in enumerate(steps.items()):
        end = i in (0, n - 1)
        low, high = (floor, v) if end else (min(level, level + v), max(level, level + v))
        level = v if end else level + v
        look = style("plan" if i == 0 else "actual") if end else dict(color=GREEN if v > 0 else RED)
        fig.add_bar(y=[name], x=[high - low], base=[low], orientation="h", width=.66, marker=look, customdata=[v], hovertemplate="%{y}: $%{customdata:,.0f}M<extra></extra>")
        fig.add_annotation(x=high, y=name, text=money(v) if end else "0" if abs(v) < .5 else f"{v:+,.0f}", showarrow=False, xanchor="left", xshift=5, font=dict(color=INK, size=12.5))
    top = max(steps.iloc[0], (steps.iloc[0] + steps.iloc[1:-1].cumsum()).max())
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(range=[floor, top], tickprefix="$", ticksuffix="M", tickformat=",.0f")
    chart(fig, 460, "", legend=False, key=key, right=52)
