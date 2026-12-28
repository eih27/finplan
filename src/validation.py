"""Every check in one table:  python -m src.validation"""
from __future__ import annotations

import openpyxl
import pandas as pd

from src.config import ROOT
from src.data.load import quarters, year
from src.model.engine import checks, outlook, plan_2025
from src.model.variance import bridge, revenue_growth

BOOK = ROOT / "excel" / "FinPlan_Chipotle.xlsx"


def _row(area: str, check: str, gap: float, limit: float = 0.001, unit: str = "M") -> dict:
    return {"Area": area, "Check": check, "Largest gap": f"${gap:,.3f}M" if unit == "M" else f"{gap:,.2f} {unit}", "Result": "PASS" if gap <= limit else "FAIL"}


def run_all() -> pd.DataFrame:
    d = quarters()
    out = [_row("Reported", k, v) for k, v in checks(d.loc["2019Q1":], d.loc["2018Q4"]).items()]
    out.append(_row("Reported", "35 quarters with none missing", abs(len(d) - 35) + d[["revenue", "net_income", "restaurants", "comp"]].isna().sum().sum(), 0, "quarters"))
    s = d.loc["2023Q4":]
    out.append(_row("Reported", "Visits + spend = comparable growth", float((s["transactions"] + s["check"] - s["comp"]).abs().max() * 100), 0.11, "points"))
    closed = d["restaurants"].shift() + d["opened"] - d["restaurants"]
    out.append(_row("Reported", "Restaurant counts follow from openings (closures never negative)", float((-closed.iloc[1:]).clip(lower=0).max()), 0, "restaurants"))
    for name, t, before in (("2025 plan", plan_2025()[1], d.loc["2024Q4"]), ("Outlook", outlook(), d.loc["2026Q3"])):
        out += [_row(name, k, v) for k, v in checks(t, before).items()]
    gap = max(abs(b.iloc[:-1].sum() - b.iloc[-1]) for b in [bridge(), *(bridge([q]) for q in year(2025))])
    out.append(_row("Variance", "Plan to actual steps add up, year and each quarter", gap))
    g = revenue_growth(year(2025))
    out.append(_row("Variance", "Sales growth steps add up", abs(g.iloc[:-1].sum() - g.iloc[-1])))
    return pd.DataFrame(out + excel())


def excel() -> list[dict]:
    """The workbook's saved results against Python."""
    if not BOOK.exists():
        return []
    wb, out = openpyxl.load_workbook(BOOK, data_only=True), []
    for sheet, t in (("Plan 2025", plan_2025()[1]), ("Outlook", outlook())):
        ws = wb[sheet]
        rows = {r[0].value: r[0].row for r in ws.iter_rows(min_col=1, max_col=1) if r[0].value}
        cols = {c.value: c.column for c in ws[4] if c.value}
        cells = [(ws.cell(rows[n], cols[q]).value, t.at[q, k]) for n, k in (("Revenue", "revenue"), ("Operating income", "operating_income"), ("Net income", "net_income"), ("Cash", "cash"), ("Total assets", "total_assets"), ("Equity", "equity")) for q in t.index]
        if any(a is None for a, _ in cells):
            return [{"Area": "Excel", "Check": "Excel = Python", "Largest gap": "", "Result": "NOT RUN"}]
        out.append(_row("Excel", f"{sheet}: Excel = Python", max(abs(a - b) for a, b in cells)))
    b = {r[0].value: r[1].value for r in wb["Bridge"].iter_rows(min_col=1, max_col=2) if r[0].value}
    out.append(_row("Excel", "Bridge: Excel = Python", max(abs(b[k] - v) for k, v in bridge().items())))
    return out


if __name__ == "__main__":
    t = run_all()
    print(t.to_string(index=False))
    raise SystemExit(int((t["Result"] != "PASS").any()))
