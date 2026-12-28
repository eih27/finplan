"""The planning model as an Excel workbook with live formulas:  python -m src.reports.workbook

Blue cells are inputs, black cells are formulas, green cells come from another sheet. LibreOffice calculates the saved values.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

from src.config import ROOT
from src.data.load import COSTS, quarters, shift, year
from src.model.engine import AFTER, HORIZON, LEVERS, SCENARIOS, VARIABLE, Drivers, base_drivers, measured, plan_2025

PATH = ROOT / "excel" / "FinPlan_Chipotle.xlsx"
BLUE, BLACK, GREEN = "0000FF", "000000", "008000"
NUM, PCT, INT = '#,##0.0;(#,##0.0);"-"', '0.0%;-0.0%;0.0%', '#,##0;(#,##0);"-"'
THIN = Side(style="thin", color="999999")
DRIVERS = {"transactions": "Customer visits, growth", "check": "Spend per visit, growth", "opened": "Restaurants opened", "closed": "Restaurants closed or moved",
           "productivity": "New restaurant sales, share of an average one", **{f"i_{k}": f"{COSTS[k]}, inflation" for k in VARIABLE}, "g_and_a_share": "Head office, share of revenue",
           "tax_rate": "Tax rate", "buybacks_in": "Stock bought back", "capex_per_opening": "Spending on restaurants, per opening", "pre_per": "Pre-opening cost, per opening"}
LINES = {"restaurants": "Restaurants at quarter end", "avg_restaurants": "Average restaurants", "revenue": "Revenue", **COSTS, "total_costs": "Total costs", "operating_income": "Operating income",
         "other_income": "Interest and other", "pretax_income": "Pretax income", "tax": "Tax", "net_income": "Net income",
         "cash": "Cash", "investments": "Short-term investments", "receivables": "Receivables", "inventory": "Inventory", "property": "Restaurants and equipment", "lease_assets": "Leases, right to use",
         "other_assets": "Other assets", "total_assets": "Total assets", "payables": "Payables", "accrued_payroll": "Accrued pay", "accrued_other": "Other accrued costs", "unearned": "Gift cards and rewards owed",
         "lease_liabilities": "Lease debt", "other_liabilities": "Other liabilities", "total_liabilities": "Total liabilities", "equity": "Equity",
         "stock_comp": "Stock pay", "cash_from_operations": "Cash from operations", "capex": "Spending on restaurants", "buybacks": "Stock bought back ", "change_in_cash": "Change in cash"}
HEADS = {"restaurants": "Restaurants", "revenue": "Income statement", "cash": "Balance sheet", "stock_comp": "Cash flow"}


def cell(ws, ref: str, v, color=BLACK, fmt=NUM, bold=False):
    c = ws[ref]
    c.value, c.number_format, c.font = v, fmt, Font(name="Arial", size=10, color=color, bold=bold)
    return c


def sheet(wb, name: str, title: str, note: str, widths=(44,), freeze="B5"):
    ws = wb.create_sheet(name)
    ws["A1"], ws["A1"].font = title, Font(name="Arial", size=14, bold=True)
    ws["A2"], ws["A2"].font = note, Font(name="Arial", size=10, color="666666")
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[L(i)].width = w
    ws.sheet_view.showGridLines, ws.freeze_panes = False, freeze
    return ws


def header(ws, row: int, names, start: int = 2) -> None:
    for i, n in enumerate(names):
        c = cell(ws, f"{L(start + i)}{row}", n, fmt="@", bold=True)
        c.alignment, c.border = Alignment(horizontal="right"), Border(bottom=THIN)


def values(d: Drivers, q: str) -> dict[str, float]:
    return {"transactions": d.transactions[q], "check": d.check[q], "opened": d.opened[q], "closed": d.closed[q], "productivity": d.productivity[q], **{f"i_{k}": d.inflation[k] for k in VARIABLE},
            "g_and_a_share": d.g_and_a_share, "tax_rate": d.tax_rate, "buybacks_in": d.buybacks, "capex_per_opening": d.capex_per_opening, "pre_per": d.pre_opening_per_opening}


def dfmt(k: str) -> str:
    return NUM if k in ("opened", "closed", "buybacks_in", "capex_per_opening", "pre_per") else PCT


def reported(wb) -> tuple[dict, dict]:
    d = quarters().loc["2023Q1":]
    ws = sheet(wb, "Reported", "What Chipotle reported", "$ millions. SEC filings and quarterly releases. Q4 is the full year less nine months.")
    header(ws, 4, d.index)
    keys = ["opened", "comp", "transactions", "check", *LINES]
    rows = {k: 5 + i for i, k in enumerate(keys)}
    names = {**LINES, "opened": "Restaurants opened", "comp": "Comparable sales growth", "transactions": "Customer visits, growth", "check": "Spend per visit, growth"}
    cols = {q: L(2 + i) for i, q in enumerate(d.index)}
    for k, r in rows.items():
        cell(ws, f"A{r}", names[k])
        for q, c in cols.items():
            v = d.at[q, k]
            if v == v:
                cell(ws, f"{c}{r}", round(float(v), 6), BLUE, PCT if k in ("comp", "transactions", "check") else INT if k in ("opened", "restaurants") else NUM)
    return rows, cols


def income(ws, col: str, b: str, p: str, r: dict, dr: dict) -> None:
    """Restaurants down to operating income. b is the column a year back, p the column one quarter back."""
    f = lambda k, v, bold=False: cell(ws, f"{col}{r[k]}", v, bold=bold)
    f("restaurants", f"={p}{r['restaurants']}+{col}{dr['opened']}-{col}{dr['closed']}")
    f("avg_restaurants", f"=({p}{r['restaurants']}+{col}{r['restaurants']})/2")
    grow = f"{col}{r['avg_restaurants']}/{b}{r['avg_restaurants']}"
    f("revenue", f"={b}{r['revenue']}*(1+{col}{dr['transactions']}+{col}{dr['check']}+{col}{dr['productivity']}*({grow}-1))", True)
    meals = f"{col}{r['revenue']}/{b}{r['revenue']}/(1+{col}{dr['check']})"
    for i, k in enumerate(VARIABLE):
        s = f"'How costs behave'!$B${5 + i}"
        f(k, f"={b}{r[k]}*({s}*{meals}+(1-{s})*{grow})*(1+{col}{dr[f'i_{k}']})")
    f("g_and_a", f"={col}{dr['g_and_a_share']}*{col}{r['revenue']}")
    f("pre_opening", f"={col}{dr['pre_per']}*{col}{dr['opened']}")
    f("impairment", f"={b}{r['impairment']}")
    first, last = r[next(iter(COSTS))], r[list(COSTS)[-1]]
    f("total_costs", f"=SUM({col}{first}:{col}{last})")
    f("operating_income", f"={col}{r['revenue']}-{col}{r['total_costs']}", True)


def projection(wb, name: str, title: str, note: str, d: Drivers, after: str, ahead: list[str], src: tuple[dict, dict], levers: bool) -> tuple[dict, dict, dict]:
    ws = sheet(wb, name, title, note)
    past = [shift(after, -i) for i in range(4, -1, -1)]
    cols = {q: L(2 + i) for i, q in enumerate([*past, *ahead])}
    header(ws, 4, cols)
    ws["A3"], ws["A3"].font = f"Reported through {after}. Projected after that.", Font(name="Arial", size=10, italic=True)
    row, base = 5, {}
    if levers:
        cell(ws, f"A{row}", "Base drivers", bold=True)
        for k, n in DRIVERS.items():
            row += 1
            base[k] = row
            cell(ws, f"A{row}", f"{n} (base)")
        row += 2
    cell(ws, f"A{row}", "Drivers used" if levers else "Drivers", bold=True)
    dr = {}
    for k, n in DRIVERS.items():
        row += 1
        dr[k] = row
        cell(ws, f"A{row}", n)
    row += 1
    r = {}
    for k, n in LINES.items():
        if k in HEADS:
            row += 2
            cell(ws, f"A{row}", HEADS[k], bold=True)
        row += 1
        r[k] = row
        cell(ws, f"A{row}", n, bold=k in ("revenue", "operating_income", "net_income", "total_assets", "equity"))
    row += 2
    check = row
    cell(ws, f"A{check}", "Check: assets less liabilities and equity (should be zero)")
    rr, rc = src
    for q in past:
        cell(ws, f"{cols[q]}{dr['opened']}", f"=Reported!{rc[q]}{rr['opened']}", GREEN, INT)
        for k in LINES:
            cell(ws, f"{cols[q]}{r[k]}", f"=Reported!{rc[q]}{rr[k]}", GREEN)
    lever = {"transactions": "transactions", "check": "check", "productivity": "productivity", "opened": "openings", "g_and_a_share": "g_and_a", "i_food": "food", "i_labor": "labor", "i_occupancy": "other", "i_other_operating": "other"}
    lrow = {k: 7 + i for i, k in enumerate(LEVERS)}
    for q in ahead:
        c, b, p = cols[q], cols[shift(q, -4)], cols[shift(q, -1)]
        for k, v in values(d, q).items():
            if not levers:
                cell(ws, f"{c}{dr[k]}", float(v), BLUE, dfmt(k))
                continue
            cell(ws, f"{c}{base[k]}", float(v), BLUE, dfmt(k))
            use = f"={c}{base[k]}"
            if k in lever and q.startswith("2027"):
                s = f"Scenarios!$F${lrow[lever[k]]}"
                use = f"={c}{base[k]}*(1+{s})" if k in ("opened", "g_and_a_share") else f"={c}{base[k]}+{s}"
            cell(ws, f"{c}{dr[k]}", use, fmt=dfmt(k))
        income(ws, c, b, p, r, dr)
        f = lambda k, v, bold=False: cell(ws, f"{c}{r[k]}", v, bold=bold)
        now, was = (lambda k: f"{c}{r[k]}"), (lambda k: f"{p}{r[k]}")
        f("other_income", f"={was('other_income')}")
        f("pretax_income", f"={now('operating_income')}+{now('other_income')}")
        f("tax", f"={c}{dr['tax_rate']}*{now('pretax_income')}")
        f("net_income", f"={now('pretax_income')}-{now('tax')}", True)
        for k in ("receivables", "inventory", "payables", "accrued_payroll", "accrued_other", "unearned"):
            f(k, f"={b}{r[k]}/{b}{r['revenue']}*{now('revenue')}")
        for k in ("investments", "other_assets", "other_liabilities"):
            f(k, f"={was(k)}")
        f("stock_comp", f"={b}{r['stock_comp']}")
        owed = "+".join(f"{now(k)}-{was(k)}" for k in ("payables", "accrued_payroll", "accrued_other", "unearned"))
        held = "".join(f"-({now(k)}-{was(k)})" for k in ("receivables", "inventory"))
        f("cash_from_operations", f"={now('net_income')}+{now('depreciation')}+{now('impairment')}+{now('stock_comp')}+{owed}{held}")
        same = [cols[x] for x in cols if x[:4] == q[:4]]
        f("capex", f"={c}{dr['capex_per_opening']}*SUM({same[0]}{dr['opened']}:{same[-1]}{dr['opened']})/4")
        f("buybacks", f"={c}{dr['buybacks_in']}")
        f("change_in_cash", f"={now('cash_from_operations')}-{now('capex')}-{now('buybacks')}")
        f("cash", f"={was('cash')}+{now('change_in_cash')}")
        f("property", f"={was('property')}+{now('capex')}-{now('depreciation')}-{now('impairment')}")
        added = f"{was('lease_assets')}*({now('restaurants')}/{was('restaurants')}-1)"
        f("lease_assets", f"={was('lease_assets')}+{added}")
        f("lease_liabilities", f"={was('lease_liabilities')}+{added}")
        f("equity", f"={was('equity')}+{now('net_income')}+{now('stock_comp')}-{now('buybacks')}", True)
        f("total_assets", f"=SUM({now('cash')}:{now('other_assets')})", True)
        f("total_liabilities", f"=SUM({now('payables')}:{now('other_liabilities')})")
    for q, c in cols.items():
        cell(ws, f"{c}{check}", f"=ROUND({c}{r['total_assets']}-{c}{r['total_liabilities']}-{c}{r['equity']},3)")
    return r, cols, dr


def bridge(wb, src, plan) -> None:
    """Five versions of 2025, each swapping one more driver from plan to actual."""
    (rr, rc), (pr, pc, pd_) = src, plan
    qs = year(2025)
    ws = sheet(wb, "Bridge steps", "The working behind the bridge", "Each block changes one more driver from plan to actual. Blue cells are measured from reported figures.")
    header(ws, 4, [shift("2024Q4", i) for i in range(-4, 1)])
    keep = ["restaurants", "avg_restaurants", "revenue", *COSTS, "total_costs", "operating_income"]
    dr = {k: 6 + i for i, k in enumerate(DRIVERS)}
    r = {k: 7 + len(DRIVERS) + i for i, k in enumerate(keep)}
    for k, x in {**dr, **r}.items():
        cell(ws, f"A{x}", {**DRIVERS, **LINES}[k])
    past = {shift("2024Q4", i): L(6 + i) for i in range(-4, 1)}
    for q, c in past.items():
        for k in keep:
            cell(ws, f"{c}{r[k]}", f"=Reported!{rc[q]}{rr[k]}", GREEN)
    swaps, stages, at = [set(), {"transactions"}, {"check"}, {"opened", "closed"}, {"productivity"}], [], set()
    for i, new in enumerate(swaps):
        at |= new
        start = 8 + i * 5
        cell(ws, f"{L(start)}3", ["Plan", "+ customer visits", "+ spend per visit", "+ restaurants opened", "+ new restaurant sales"][i], bold=True)
        header(ws, 4, qs, start)
        cols = {q: L(start + j) for j, q in enumerate(qs)}
        for q, c in cols.items():
            m = measured(q)
            for k in DRIVERS:
                if k in at and k in ("transactions", "check", "opened"):
                    cell(ws, f"{c}{dr[k]}", f"=Reported!{rc[q]}{rr[k]}", GREEN, dfmt(k))
                elif k in at:
                    cell(ws, f"{c}{dr[k]}", float(m[k]), BLUE, dfmt(k))
                else:
                    cell(ws, f"{c}{dr[k]}", f"='Plan 2025'!{pc[q]}{pd_[k]}", GREEN, dfmt(k))
            income(ws, c, past[shift(q, -4)], cols[shift(q, -1)] if q != qs[0] else past["2024Q4"], r, dr)
        stages.append((cols[qs[0]], cols[qs[-1]]))
    ws2 = sheet(wb, "Bridge", "Why 2025 operating income missed the plan", "$ millions. The plan is our estimate from public guidance. Chipotle's own budget is private.")
    header(ws2, 4, ["Operating income"])
    ws2.column_dimensions["B"].width = 18
    total = lambda i, k: f"SUM('Bridge steps'!{stages[i][0]}{r[k]}:{stages[i][1]}{r[k]})"
    act = lambda k: f"SUM(Reported!{rc[qs[0]]}{rr[k]}:{rc[qs[-1]]}{rr[k]})"
    rows = [("Plan", f"={total(0, 'operating_income')}")]
    rows += [(n, f"={total(i, 'operating_income')}-{total(i - 1, 'operating_income')}") for i, n in enumerate(["Customer visits", "Spend per visit", "New restaurants opened", "New restaurant sales"], 1)]
    rows += [(n, f"={total(4, k)}-{act(k)}") for k, n in COSTS.items()]
    rows.append(("Actual", f"={act('operating_income')}"))
    for i, (n, f) in enumerate(rows):
        cell(ws2, f"A{5 + i}", n, bold=n in ("Plan", "Actual"))
        cell(ws2, f"B{5 + i}", f, GREEN, bold=n in ("Plan", "Actual"))
    end = 4 + len(rows)
    cell(ws2, f"A{end + 2}", "Check: steps add up (should be zero)")
    cell(ws2, f"B{end + 2}", f"=ROUND(SUM(B5:B{end - 1})-B{end},3)")


def build(path: Path = PATH) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Read me"
    ws.column_dimensions["A"].width, ws.sheet_view.showGridLines = 110, False
    lines = ["FinPlan: Chipotle planning model", "A 2025 plan built from public guidance, the reasons actual results differed, and an outlook to the end of 2027. All amounts in millions of US dollars.", "",
             "How to use it", "1. Open Scenarios. Pick Base, Upside, Downside or Yours in the yellow cell.", "2. To test your own case, pick Yours and edit the blue cells in that column. Example: 2.0% beside Customer visits adds two points of growth in 2027.",
             "3. Outlook recalculates from restaurants to cash. The check row at the bottom should stay at zero.", "", "Sheets", "Reported: Chipotle's figures from SEC filings and quarterly releases", "How costs behave: how much of each cost moves with meals served",
             "Plan 2025: our estimate of a plan as of February 4, 2025", "Bridge: why operating income missed that plan. Bridge steps shows the working", "Scenarios and Outlook: Q4 2026 and 2027", "",
             "Colors", "Blue is an input. Black is a formula. Green comes from another sheet. Yellow is the cell to change.", "",
             "Independent student project, not affiliated with Chipotle. Not investment advice. Source: SEC company facts for CIK 0001058090, and Chipotle's quarterly results releases."]
    for i, t in enumerate(lines, 1):
        cell(ws, f"A{i}", t, fmt="@", bold=i == 1 or t in ("How to use it", "Sheets", "Colors")).alignment = Alignment(wrap_text=True, vertical="top")
    src = reported(wb)
    ws = sheet(wb, "How costs behave", "How costs behave", "Share of each cost that moves with meals served. The rest moves with the number of restaurants. Our judgment; labor was tested.")
    header(ws, 4, ["Moves with meals"])
    ws.column_dimensions["B"].width = 18
    for i, (k, v) in enumerate(VARIABLE.items()):
        cell(ws, f"A{5 + i}", COSTS[k])
        cell(ws, f"B{5 + i}", v, BLUE, PCT)
    plan = projection(wb, "Plan 2025", "2025 plan", "$ millions. Our estimate, using only what was public on February 4, 2025.", plan_2025()[0], "2024Q4", year(2025), src, False)
    bridge(wb, src, plan)
    ws = sheet(wb, "Scenarios", "Scenarios for 2027", "Changes from the base outlook. Points of growth or inflation, except openings and head office cost, which are percent changes.", (44, 14, 14, 14, 14, 16), "B7")
    cell(ws, "A4", "Scenario in use", bold=True)
    c = cell(ws, "B4", "Base", BLUE, "@", True)
    c.fill = PatternFill("solid", fgColor="FFFF00")
    dv = DataValidation(type="list", formula1='"Base,Upside,Downside,Yours"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add("B4")
    header(ws, 6, [*SCENARIOS, "Yours", "In use"])
    for i, (k, n) in enumerate(LEVERS.items()):
        x = 7 + i
        cell(ws, f"A{x}", n)
        for j, s in enumerate([*SCENARIOS.values(), {}]):
            cell(ws, f"{L(2 + j)}{x}", s.get(k, 0.0), BLUE, PCT)
        cell(ws, f"F{x}", f"=INDEX(B{x}:E{x},MATCH($B$4,$B$6:$E$6,0))", fmt=PCT)
    r, cols, _ = projection(wb, "Outlook", "Outlook, Q4 2026 to 2027", "$ millions. Our estimate, for the scenario picked on the Scenarios sheet.", base_drivers(), AFTER, HORIZON, src, True)
    cell(ws, "A17", "2027 result, $ millions", bold=True)
    a, z = cols["2027Q1"], cols["2027Q4"]
    for i, (n, f, fm) in enumerate([("Revenue", f"=SUM(Outlook!{a}{r['revenue']}:{z}{r['revenue']})", NUM), ("Operating income", f"=SUM(Outlook!{a}{r['operating_income']}:{z}{r['operating_income']})", NUM),
                                    ("Operating margin", "=B19/B18", PCT), ("Cash at year end", f"=Outlook!{z}{r['cash']}", NUM)]):
        cell(ws, f"A{18 + i}", n)
        cell(ws, f"B{18 + i}", f, BLACK if i == 2 else GREEN, fm)
    for ws in wb.worksheets[1:]:
        for i in range(2, ws.max_column + 1):
            ws.column_dimensions[L(i)].width = max(ws.column_dimensions[L(i)].width or 0, 11)
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
        ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
    path.parent.mkdir(exist_ok=True)
    wb.save(path)
    return path


def calculated(path: Path, out: Path) -> Path:
    """Open and save in LibreOffice so every formula has a value."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([shutil.which("soffice") or "soffice", f"-env:UserInstallation=file://{tmp}/p", "--headless", "--convert-to", "xlsx", "--outdir", tmp, str(path)], check=True, capture_output=True, timeout=120)
        shutil.copy(Path(tmp) / path.name, out)
    return out


if __name__ == "__main__":
    print("Saved", calculated(build(), PATH))
