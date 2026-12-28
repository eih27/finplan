"""A short report on one quarter, as a PDF:  python -m src.reports.quarterly 2025Q2

Sentences are picked by rules and filled with calculated numbers. Nothing dated after the quarter is used.
"""
from __future__ import annotations

import io
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.config import ROOT
from src.data.load import COSTS, RESTAURANT_COSTS, guidance, quarters, shift
from src.model.engine import plan_2025
from src.model.variance import bridge

AVAILABLE = [f"{y}Q{q}" for y in (2024, 2025, 2026) for q in range(1, 5) if f"{y}Q{q}" in quarters().index]
INK, GREY, GREEN, RED = "#1a1a1a", "#b3b3b0", "#2e7d4f", "#c23b2e"


def title(q: str) -> str:
    return f"Q{q[-1]} {q[:4]}"


def _m(x: float) -> str:
    return f"${x:,.0f}M"


def _signed(x: float) -> str:
    return "0" if round(x) == 0 else f"{x:+,.0f}"


def _mid(name: str) -> str:
    return name[0].lower() + name[1:]


def margin(q: str) -> float:
    r = quarters().loc[q]
    return 1 - r[RESTAURANT_COSTS].sum() / r["revenue"]


def results(q: str) -> pd.DataFrame:
    """Actual, last year and, for 2025, our plan."""
    d = quarters()
    cols = {"Actual": d.loc[q], "Last year": d.loc[shift(q, -4)]}
    if q.startswith("2025"):
        cols["Our plan"] = plan_2025()[1].loc[q]
    return pd.DataFrame({n: r[["revenue", *COSTS, "operating_income", "net_income"]].astype(float) for n, r in cols.items()}).rename({"revenue": "Revenue", **COSTS, "operating_income": "Operating income", "net_income": "Net income"})


def summary(q: str) -> list[str]:
    d, b = quarters(), shift(q, -4)
    a, y = d.loc[q], d.loc[b]
    grow, op = a["revenue"] / y["revenue"] - 1, a["operating_income"] / y["operating_income"] - 1
    visits = f"Visits {'rose' if a['transactions'] > 0 else 'fell'} {abs(a['transactions']):.1%} and spend per visit {'rose' if a['check'] > 0 else 'fell'} {abs(a['check']):.1%}."
    out = [f"Revenue {'grew' if grow > 0 else 'fell'} {abs(grow):.1%} to {_m(a['revenue'])}. Sales at existing restaurants {'grew' if a['comp'] > 0 else 'fell'} {abs(a['comp']):.1%}. {visits}",
           f"Operating income {'rose' if op > 0 else 'fell'} {abs(op):.1%} to {_m(a['operating_income'])}, or {a['operating_income'] / a['revenue']:.1%} of revenue against {y['operating_income'] / y['revenue']:.1%} a year earlier."]
    share = pd.Series({n: a[k] / a["revenue"] - y[k] / y["revenue"] for k, n in COSTS.items()})
    out.append(f"Restaurants kept {margin(q):.1%} of sales after their own costs, against {margin(b):.1%}. The cost that rose most as a share of revenue was {_mid(share.idxmax())}, by {share.max() * 100:.1f} points.")
    if q.startswith("2025"):
        s = bridge([q])
        gap, steps = s["Actual"] - s["Plan"], s.iloc[1:-1]
        out.append(f"Operating income was {_m(abs(gap))} {'above' if gap > 0 else 'below'} our plan. The largest hit was {_mid(steps.idxmin())} ({_m(abs(steps.min()))}) and the largest help was {_mid(steps.idxmax())} ({_m(steps.max())}).")
    out.append(f"Chipotle opened {a['opened']:.0f} restaurants and ended with {a['restaurants']:,.0f}. It spent {_m(a['capex'])} on them, bought back {_m(a['buybacks'])} of stock and finished with {_m(a['cash'] + a['investments'])} in cash and short-term investments.")
    return out


def watch(q: str) -> list[str]:
    """What to follow up. A line appears only if its numbers call for it."""
    d = quarters()
    a, y, out = d.loc[q], d.loc[shift(q, -4)], []
    if a["transactions"] < 0:
        out.append(f"Visits are falling. Each 1% of visits is worth about {_m(y['revenue'] * 0.01)} of quarterly revenue. Ask which regions and times of day are down.")
    if margin(q) < margin(shift(q, -4)):
        out.append(f"Restaurant margin is down {(margin(shift(q, -4)) - margin(q)) * 100:.1f} points on last year. Ask how much is price, how much is fewer meals and how much is waste or overtime.")
    if a["buybacks"] > a["cash_from_operations"] - a["capex"]:
        out.append(f"Buybacks of {_m(a['buybacks'])} were more than free cash flow of {_m(a['cash_from_operations'] - a['capex'])}, so the difference came out of cash and investments.")
    nxt = float(d.at[shift(q, -3), "comp"])
    out.append(f"Next quarter is measured against {'growth' if nxt >= 0 else 'a fall'} of {abs(nxt):.1%} a year earlier, which makes it {'a hard' if nxt > .05 else 'a moderate' if nxt > .015 else 'an easy'} comparison.")
    return out


def outlook_note(q: str) -> str:
    """The guidance given with this quarter's results."""
    ends = {"1": f"{q[:4]}-04", "2": f"{q[:4]}-07", "3": f"{q[:4]}-10", "4": f"{int(q[:4]) + 1}-02"}[q[-1]]
    g = guidance()[guidance()["released"].str.startswith(ends)]
    if g.empty:
        return ""
    g = g.iloc[0]
    return f"With these results Chipotle told investors to expect {g['for_year']} sales at existing restaurants of: {g['comp_wording']}."


def _chart(q: str) -> io.BytesIO:
    d = quarters()
    qs = [shift(q, -i) for i in range(7, -1, -1)]
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.35))
    for x, key, name in ((ax[0], "revenue", "Revenue, $ millions"), (ax[1], "operating_income", "Operating income, $ millions")):
        x.bar([title(k).replace(" 20", "\n20") for k in qs], d.loc[qs, key], color=[GREY] * 4 + [INK] * 4, width=.65)
        for i, v in enumerate(d.loc[qs, key]):
            x.text(i, v, f"{v:,.0f}", ha="center", va="bottom", fontsize=6.5)
        x.set_title(name, fontsize=8.5, loc="left", fontweight="bold")
        x.spines[["top", "right", "left"]].set_visible(False)
        x.set_yticks([])
        x.tick_params(labelsize=6.5, length=0)
    return _save(fig)


def _bridge(q: str) -> io.BytesIO:
    s, level = bridge([q]), 0.0
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    for i, (_, v) in enumerate(s.items()):
        end = i in (0, len(s) - 1)
        low, high = (0, v) if end else (min(level, level + v), max(level, level + v))
        ax.barh(i, high - low, left=low, height=.65, color=("white" if i == 0 else INK) if end else GREEN if v > 0 else RED, edgecolor=INK if end else "none")
        ax.text(high + 4, i, f"{v:,.0f}" if end else _signed(v), va="center", fontsize=7)
        level = v if end else level + v
    ax.set_yticks(range(len(s)), list(s.index), fontsize=7)
    ax.invert_yaxis()
    ax.set_xlim(0, max(s["Plan"], s["Actual"]) * 1.12)
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    ax.set_xticks([])
    ax.tick_params(length=0)
    return _save(fig)


def _save(fig) -> io.BytesIO:
    out = io.BytesIO()
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)
    out.seek(0)
    return out


def pdf(q: str) -> bytes:
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=13.5, spaceAfter=4)
    head = ParagraphStyle("h", parent=body, fontName="Helvetica-Bold", fontSize=11, spaceBefore=9, spaceAfter=4)
    small = ParagraphStyle("s", parent=body, fontSize=7.5, leading=10, textColor=colors.HexColor("#6a6a66"))
    p = lambda text, style=body: Paragraph(text.replace("&", "&amp;"), style)
    t = results(q)
    rows = [["$ millions", *t.columns, *(f"vs {c[0].lower() + c[1:]}" for c in t.columns[1:])]]
    for n, r in t.iterrows():
        rows.append([n, *(f"{v:,.0f}" for v in r), *(_signed(r["Actual"] - r[c]) for c in t.columns[1:])])
    table = Table(rows, colWidths=[150] + [70] * (len(rows[0]) - 1), rowHeights=14.5)
    bold = [i for i, r in enumerate(rows) if r[0] in ("Revenue", "Operating income", "Net income")]
    table.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 8.5), ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("LINEBELOW", (0, 0), (-1, 0), .7, colors.black),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#6a6a66")), *[("FONT", (0, i), (-1, i), "Helvetica-Bold", 8.5) for i in bold]]))
    story = [p(f"Chipotle, {title(q)}: results review", ParagraphStyle("t", parent=head, fontSize=16, leading=20)), p("In short", head), *[p(f"• {s}") for s in summary(q)],
             Spacer(1, 4), Image(_chart(q), 518, 169), p("Results", head), table]
    if "Our plan" in t:
        story.append(KeepTogether([p("Operating income, plan to actual, $ millions", head), Image(_bridge(q), 518, 209)]))
    story += [p("What to follow up", head), *[p(f"• {s}") for s in watch(q)]]
    if note := outlook_note(q):
        story += [p("Company outlook", head), p(note)]
    story += [Spacer(1, 8), p("Results are Chipotle's reported figures, from SEC filings and quarterly releases. " + ("The plan is our own estimate, built from what the company had told investors by February 4, 2025. " if "Our plan" in t else "")
                              + "Independent student project, not affiliated with Chipotle. Not investment advice.", small)]
    out = io.BytesIO()
    foot = lambda c, d: (c.setFont("Helvetica", 7.5), c.drawRightString(565, 28, f"Page {d.page}"))
    SimpleDocTemplate(out, pagesize=letter, leftMargin=47, rightMargin=47, topMargin=42, bottomMargin=46, title=f"Chipotle {title(q)} results review", author="FinPlan").build(story, onFirstPage=foot, onLaterPages=foot)
    return out.getvalue()


if __name__ == "__main__":
    quarter = sys.argv[1] if len(sys.argv) > 1 else AVAILABLE[-1]
    path = ROOT / "reports" / f"Chipotle_{quarter}_review.pdf"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(pdf(quarter))
    print("Saved", path)
