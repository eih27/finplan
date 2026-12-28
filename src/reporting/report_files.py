"""Turn a Report into PDF or Excel bytes."""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd
from matplotlib.figure import Figure
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Image, KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.reporting.kpis import DEFINITIONS
from src.reporting.management_report import Report

INK, SLATE, LINE, GREEN, RED = "#1a1a1a", "#6a6a66", "#e2e2df", "#2e7d4f", "#c23b2e"


def money(x: float) -> str:
    return "" if pd.isna(x) else f"(${-x:,.0f})" if round(x) < 0 else f"${x:,.0f}"


def cell(x: float, fmt: str) -> str:
    return money(x) if fmt == "usd" else "" if pd.isna(x) else f"{x:.1%}"


def results_table(r: Report) -> pd.DataFrame:
    """The headline table as text, with variances. Margins vary in percentage points."""
    rows = {}
    for k, v in r.results.iterrows():
        _, better, fmt = DEFINITIONS[k]
        diff = [v["Month actual"] - v["Month budget"], v["YTD actual"] - v["YTD budget"]]
        d = [money(x) if fmt == "usd" else f"{x * 100:+.1f} pts" for x in diff]
        rows[k] = [cell(v["Month actual"], fmt), cell(v["Month budget"], fmt), d[0], cell(v["YTD actual"], fmt), cell(v["YTD budget"], fmt), d[1], cell(v["YTD last year"], fmt)]
    return pd.DataFrame(rows, index=["Month", "Budget", "Variance", "YTD", "YTD budget", "YTD variance", "YTD last year"]).T


def bridge_png(bridge: pd.Series) -> bytes:
    fig = Figure(figsize=(7.2, 2.9), layout="constrained")
    ax, level, v = fig.subplots(), 0.0, bridge / 1000
    for i, x in enumerate(v):
        end = i in (0, len(v) - 1)
        low = min(0, x) if end else min(level, level + x)
        ax.bar(i, abs(x), bottom=low, width=0.62, color="white" if i == 0 else INK if end else GREEN if x > 0 else RED, edgecolor=INK if end else "none", linewidth=0.8)
        ax.annotate(f"{x:,.0f}" if end else f"{x:+,.0f}", (i, low + abs(x)), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7)
        level = x if end else level + x
    ax.set_xticks(range(len(v)), [n.replace(" ", "\n") if n != "Returns and discounts" else "Returns,\ndiscounts" for n in v.index], fontsize=6.5, color=SLATE)
    ax.axhline(0, color=LINE, lw=0.8); ax.set_yticks([]); ax.tick_params(length=0); ax.margins(y=0.12)
    ax.spines[:].set_visible(False)
    out = BytesIO(); fig.savefig(out, dpi=200, format="png")
    return out.getvalue()


def to_pdf(r: Report) -> bytes:
    def style(name, size, lead, **kw):
        return ParagraphStyle(name, fontName=kw.pop("font", "Helvetica"), fontSize=size, leading=lead, textColor=kw.pop("color", INK), **kw)
    body, small = style("b", 9, 12.5), style("s", 7.5, 10, color=SLATE)
    title, h2 = style("t", 19, 23, font="Helvetica-Bold", color=INK), style("h", 12, 15, font="Helvetica-Bold", color=INK, spaceBefore=10, spaceAfter=5)
    c, num = style("c", 8, 10), style("n", 8, 10, alignment=TA_RIGHT)
    head, headn = style("d", 8, 10, color=SLATE), style("e", 8, 10, color=SLATE, alignment=TA_RIGHT)
    p = lambda text, st=body: Paragraph(escape(str(text)), st)

    def table(header, rows, widths, text_cols=(0,)):
        data = [[p(h, head if i in text_cols else headn) for i, h in enumerate(header)]]
        data += [[p(x, c if i in text_cols else num) for i, x in enumerate(row)] for row in rows]
        return Table(data, [w * inch for w in widths], repeatRows=1, hAlign="LEFT", style=TableStyle([
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK), ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]))

    def bullets(items):
        return ListFlowable([ListItem(p(x), leftIndent=12) for x in items], bulletType="bullet", bulletFontSize=6, bulletOffsetY=-2, leftIndent=12)

    t, d, o, s = results_table(r), r.departments, r.outlook, r.scenarios
    story = [
        p("Management report", title), p(f"{r.period}, fiscal month {r.month} of 12. USD. Fiscal year runs December to November.", small), Spacer(1, 4),
        p(r.basis, small),
        p("Executive summary", h2), bullets(r.summary),
        p("Results against budget", h2), table(["", *t.columns], [[k, *v] for k, v in t.iterrows()], [1.35, .85, .85, .8, .9, .9, .85, .9]),
        KeepTogether([p("What moved EBITDA from budget, year to date (USD thousands)", h2), Image(BytesIO(bridge_png(r.bridge)), 7.2 * inch, 2.9 * inch)]),
        p("Variance explanations", h2), bullets(r.explanations),
        KeepTogether([p("Department spending, year to date", h2), table(["Department", "Budget", "Actual", "Variance", "Variance %", "Result"],
                      [[k, money(v["budget"]), money(v["actual"]), money(v["variance"]), "" if pd.isna(v["variance_pct"]) else f"{v['variance_pct']:+.1%}", v["result"]] for k, v in d.iterrows()],
                      [2.3, 1, 1, 1, .95, 1.1])]),
        KeepTogether([p("Revised outlook", h2), p(r.outlook_note), Spacer(1, 4), table(["", *o.columns], [[k, *map(money, v)] for k, v in o.iterrows()], [2.3, 1.3, 1.3, 1.2])]),
        KeepTogether([p("Scenarios", h2), p(r.scenario_note), Spacer(1, 4), table(["", *s.columns], [[k, *map(money, v)] for k, v in s.iterrows()], [2.3, 1.3, 1.3, 1.3])]),
        KeepTogether([p("Risks", h2), bullets(r.risks)]), KeepTogether([p("Opportunities", h2), bullets(r.opportunities)]),
        KeepTogether([p("Recommended actions", h2), table(["Action", "Evidence", "Value at stake", "Basis"],
                      [[a.action, a.evidence, money(a.value) or "Not estimated", a.basis] for a in r.actions.itertuples()], [1.9, 3.3, .95, 1.2], (0, 1, 3)),
                      Spacer(1, 4), p("Value at stake is not a promised saving. It is the size of the problem or the gain if volume does not react.", small)]),
    ]

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 7.5); canvas.setFillColor(colors.HexColor(SLATE))
        canvas.drawString(.6 * inch, .4 * inch, "FinPlan. Historical dataset with simulated costs, not a real company's accounts.")
        canvas.drawRightString(letter[0] - .6 * inch, .4 * inch, f"Page {doc.page}")
    out = BytesIO()
    SimpleDocTemplate(out, pagesize=letter, leftMargin=.6 * inch, rightMargin=.6 * inch, topMargin=.6 * inch, bottomMargin=.7 * inch,
                      title=f"FinPlan management report, {r.period}", author="FinPlan").build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()


def to_excel(r: Report) -> bytes:
    """A report, not a model: values only. The formula-driven workbook is excel/FinPlan_Model.xlsx."""
    wb = Workbook(); wb.remove(wb.active)

    def sheet(name: str, heading: str, df: pd.DataFrame, fmt, widths, note: str = ""):
        ws = wb.create_sheet(name); ws.sheet_view.showGridLines = False
        ws["A1"], ws["A2"] = heading, note
        ws["A1"].font, ws["A2"].font = Font(name="Arial", size=14, bold=True, color=INK[1:]), Font(name="Arial", size=9, color=SLATE[1:])
        for j, h in enumerate(["", *df.columns], 1):
            x = ws.cell(4, j, h); x.font = Font(name="Arial", size=10, bold=True, color=INK[1:]); x.border = Border(bottom=Side(style="thin"))
            x.alignment = Alignment(horizontal="right" if j > 1 and pd.api.types.is_numeric_dtype(df.iloc[:, j - 2]) else "left")
        for i, (k, row) in enumerate(df.iterrows(), 5):
            for j, v in enumerate([k, *row], 1):
                x = ws.cell(i, j, None if not isinstance(v, str) and pd.isna(v) else v.item() if hasattr(v, "item") else v)
                x.font = Font(name="Arial", size=10); x.alignment = Alignment(wrap_text=isinstance(v, str), vertical="top")
                if j > 1 and not isinstance(v, str):
                    x.number_format = fmt(k, df.columns[j - 2])
        for i, w in enumerate(widths):
            ws.column_dimensions["ABCDEFGHIJ"[i]].width = w
        ws.freeze_panes = "B5"
        ws.page_setup.orientation, ws.page_setup.fitToHeight, ws.sheet_properties.pageSetUpPr.fitToPage = "landscape", 0, True

    usd = '$#,##0;($#,##0);"-"'
    text = lambda items: pd.DataFrame({"Finding": items}, index=range(1, len(items) + 1))
    res = r.results.copy()
    res.insert(2, "Month variance", res["Month actual"] - res["Month budget"]); res.insert(5, "YTD variance", res["YTD actual"] - res["YTD budget"])
    dep = r.departments.rename(columns={"variance_pct": "variance %"}).drop(columns="impact").rename(columns=str.capitalize)
    sheet("Summary", f"Management report, {r.period}", text(r.summary), None, [6, 120], r.basis)
    sheet("Results", "Results against budget (USD)", res, lambda k, c: "0.0%" if DEFINITIONS[k][2] == "pct" else usd, [24] + [16] * 7)
    sheet("EBITDA bridge", "Budget EBITDA to actual EBITDA, year to date (USD)", r.bridge.to_frame("Amount"), lambda k, c: usd, [28, 16], "Each step is its effect on profit. The steps add up to actual EBITDA.")
    sheet("Departments", "Department spending, year to date (USD)", dep, lambda k, c: "0.0%" if "%" in c else usd, [30] + [16] * 5)
    sheet("Explanations", "Variance explanations", text(r.explanations), None, [6, 120])
    sheet("Outlook", "Revised outlook (USD)", r.outlook, lambda k, c: usd, [24] + [18] * 3, r.outlook_note)
    sheet("Scenarios", "Scenario results (USD)", r.scenarios, lambda k, c: usd, [24] + [18] * 3, r.scenario_note)
    sheet("Risks", "Risks", text(r.risks), None, [6, 120]); sheet("Opportunities", "Opportunities", text(r.opportunities), None, [6, 120])
    acts = r.actions.set_index(pd.Index(range(1, len(r.actions) + 1))).rename(columns={"action": "Action", "evidence": "Evidence", "value": "Value at stake (USD)", "basis": "Basis"})
    sheet("Actions", "Recommended actions", acts, lambda k, c: usd, [6, 45, 80, 20, 26], "Value at stake is not a promised saving. Blank means it was not estimated.")
    out = BytesIO(); wb.save(out)
    return out.getvalue()
