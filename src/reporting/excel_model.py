"""Write the Excel financial model with live formulas.

Month columns are the same on every sheet: D-O = first year, P = its total, Q-AB = second year, AC = total.
On planning sheets the first block is the FY2011 budget and the second is the FY2012 forecast.
On Historical Financials the blocks are FY2010 and FY2011, so a plan month always reads its base-year
month from the same column.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

from src.config import ROOT
from src.financial_modeling.drivers import CATEGORIES, assumptions, observed_year
from src.financial_modeling.engine import DEPARTMENTS, OBSERVED, OPEX
from src.financial_modeling.history import actuals, opening_for

OUT = ROOT / "excel" / "FinPlan_Model.xlsx"
NAMES = {
    "cover": "Cover and Instructions", "A": "Assumptions and Drivers", "H": "Historical Financials",
    "R": "Revenue Build", "P": "Headcount and Payroll", "C": "COGS and Operating Expenses", "B": "Annual Budget",
    "I": "Income Statement", "S": "Balance Sheet", "F": "Cash Flow Statement", "W": "Working Capital",
    "X": "CapEx and Depreciation", "V": "Budget vs. Actual", "O": "Rolling Forecast", "N": "Scenario Analysis",
    "T": "Sensitivity Analysis", "K": "KPI Dashboard", "Z": "Model Integrity Checks"}
MONTH_NAMES = ["Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov"]
FMT = {"USD": '$#,##0;($#,##0);"-"', "USD/unit": '$#,##0.00;($#,##0.00);"-"', "USD/unit3": '$#,##0.000;($#,##0.000);"-"', "shock": "0%", "units": '#,##0;(#,##0);"-"',
       "%": '0.0%;(0.0%);"-"', "x": '0.000;(0.000);"-"', "people": '0;(0);"-"', "days": '0;(0);"-"', "": "General"}
LEFT = {"Unit", "Source", "Note", "Behavior", "Result", "Status"}      # headings above text columns
BLUE, BLACK, GREEN = "0000FF", "000000", "008000"
NAVY, PALE, INPUT = "1F2A44", "EEF1F6", "FFFFCC"
TITLES = {"net_revenue": "Net revenue", "gross_sales": "Gross merchandise sales", "cogs": "Cost of goods sold",
          "gross_profit": "Gross profit", "opex": "Operating expenses", "ebitda": "EBITDA", "ebit": "EBIT (operating profit)",
          "depreciation": "Depreciation", "interest": "Interest expense", "ebt": "Profit before tax", "tax": "Taxes",
          "net_income": "Net income", "returns": "Returns", "discounts": "Discounts and manual adjustments",
          "shipping_income": "Shipping income", "ppe_net": "Property, plant and equipment, net",
          "receivables": "Accounts receivable", "payables": "Accounts payable", "accrued": "Accrued expenses",
          "loan": "Term loan", "cfo": "Cash flow from operating activities", "cfi": "Cash flow from investing activities",
          "cff": "Cash flow from financing activities", "capex": "Capital expenditure"}


def title(key: str) -> str:
    if key.startswith("payroll_"):
        return "Payroll: " + key[8:]
    return TITLES.get(key, key.replace("_", " ").capitalize())


class Model:
    def __init__(self, forecast: dict | None = None):
        self.fc = forecast
        self.blocks = [0, 1] if forecast else [0]
        self.wb = Workbook()
        self.wb.remove(self.wb.active)
        skip = set() if forecast else {"O", "N", "T"}
        self.ws = {k: self.wb.create_sheet(n) for k, n in NAMES.items() if k not in skip}
        self.row: dict[tuple[str, str], int] = {}
        self.next = {k: 6 for k in self.ws}

    # ---------- cell helpers ----------
    @staticmethod
    def col(block: int, m: int) -> str:
        """Column letter of fiscal month m (1-12) in a block; 13 = the year's total."""
        return L(3 + block * 13 + m)

    def ref(self, sheet: str, key: str, col: str, here: str = "", fixed: bool = False) -> str:
        r = self.row[sheet, key]
        cell = f"${col}${r}" if fixed else f"{col}{r}"
        return cell if sheet == here else f"'{NAMES[sheet]}'!{cell}"

    def a(self, key: str, block: int) -> str:
        return self.ref("A", key, "DE"[block], fixed=True)

    def put(self, sheet: str, cell: str, value, unit: str = "", bold: bool = False, kind: str | None = None):
        c = self.ws[sheet][cell]
        c.value = value
        if kind is None:
            if isinstance(value, str) and value.startswith("="):
                kind = "link" if "!" in value else "calc"
            else:
                kind = "text" if isinstance(value, str) else "input"
        c.font = Font(name="Arial", size=10, bold=bold,
                      color={"link": GREEN, "input": BLUE}.get(kind, BLACK))
        if unit:
            c.number_format = FMT[unit]
        return c

    def head(self, sheet: str, heading: str, sub: str, labels: tuple[str, str] | None = None, widths=(44, 11, 14)):
        ws = self.ws[sheet]
        ws.sheet_view.showGridLines = False
        ws["A1"], ws["A2"] = heading, sub
        ws["A1"].font = Font(name="Arial", size=14, bold=True, color=NAVY)
        ws["A2"].font = Font(name="Arial", size=10, color="666666")
        for i, w in enumerate(widths):
            ws.column_dimensions[L(i + 1)].width = w
        if labels:
            for b in range(len(labels)):
                for m in range(1, 14):
                    c = self.col(b, m)
                    ws.column_dimensions[c].width = 13
                    self.bar(sheet, f"{c}4", labels[b] if m in (1, 13) else None)
                    self.bar(sheet, f"{c}5", "Full year" if m == 13 else MONTH_NAMES[m - 1])
            for c, t in zip("ABC", ("USD unless stated", "Unit", "Source")):
                self.bar(sheet, f"{c}4", None); self.bar(sheet, f"{c}5", t)
            ws.freeze_panes = "D6"

    def bar(self, sheet: str, cell: str, text):
        c = self.ws[sheet][cell]
        c.value = text
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(horizontal="left" if text in LEFT or (cell[0] == "A" and cell[1].isdigit()) else "right")

    def section(self, sheet: str, text: str, last: int | None = None):
        r = self.next[sheet] + (1 if self.next[sheet] > 6 else 0)
        width = last or (3 + 13 * len(self.blocks) if sheet not in "H" else 29)
        for i in range(1, width + 1):
            self.ws[sheet].cell(r, i).fill = PatternFill("solid", fgColor=PALE)
        self.ws[sheet].cell(r, 1, text).font = Font(name="Arial", size=10, bold=True, color=NAVY)
        self.next[sheet] = r + 1

    def line(self, sheet: str, key: str, label: str, unit: str, fn, total: str | None = "sum",
             source: str = "MODELED", bold: bool = False, blocks: list[int] | None = None, kind: str | None = None):
        """One row across all months. fn(block, month, column) returns the value or formula."""
        r = self.next[sheet]
        self.row[sheet, key] = r
        self.next[sheet] += 1
        self.put(sheet, f"A{r}", label, bold=bold, kind="text")
        self.put(sheet, f"B{r}", unit, kind="text"); self.put(sheet, f"C{r}", source, kind="text")
        for b in self.blocks if blocks is None else blocks:
            first, last = self.col(b, 1), self.col(b, 12)
            for m in range(1, 13):
                c = self.col(b, m)
                self.put(sheet, f"{c}{r}", fn(b, m, c), unit, bold, kind)
            t = self.col(b, 13)
            if total == "sum":
                self.put(sheet, f"{t}{r}", f"=SUM({first}{r}:{last}{r})", unit, bold)
            elif total == "last":
                self.put(sheet, f"{t}{r}", f"={last}{r}", unit, bold)
            elif total:
                self.put(sheet, f"{t}{r}", total.replace("@", t), unit, bold)
        if bold:
            for i in range(1, 4 + 13 * len(self.blocks if blocks is None else blocks)):
                self.ws[sheet].cell(r, i).border = Border(top=Side(style="thin", color="999999"))

    def copy(self, sheet: str, key: str, source: str, label: str | None = None, sign: str = "", bold=False,
             total="sum", unit="USD", as_key: str | None = None):
        self.line(sheet, as_key or key, label or title(key), unit,
                  lambda b, m, c: f"={sign}{self.ref(source, key, c)}", total, bold=bold)

    def add(self, sheet: str, key: str, terms: list[tuple[str, str]], label=None, bold=True, total="sum"):
        """A subtotal built from signed rows on the same sheet."""
        self.line(sheet, key, label or title(key), "USD",
                  lambda b, m, c: "=" + "".join(f"{s}{c}{self.row[sheet, k]}" for s, k in terms).lstrip("+"),
                  total, bold=bold)

    # ---------- sheets ----------
    def historical(self):
        s = "H"
        self.head(s, "Historical Financials", "OBSERVED sales and fees from the UCI data; other costs SIMULATED. "
                  "Values are the actuals the model starts from.", ("FY2010 actual", "FY2011 actual"))
        years, both = {0: 2010, 1: 2011}, [0, 1]
        obs = {b: observed_year(y) for b, y in years.items()}
        act = {b: actuals(y) for b, y in years.items()}
        for name, frame, unit, src in (("units", "units", "units", "OBSERVED"), ("sales", "sales", "USD", "OBSERVED"),
                                       ("cogs", "cogs", "USD", "SIMULATED")):
            self.section(s, {"units": "Units sold by category", "sales": "Gross sales by category",
                             "cogs": "Cost of goods sold by category, before returned stock"}[name])
            for cat in CATEGORIES:
                self.line(s, f"{name}_{cat}", cat, unit, lambda b, m, c, f=frame, k=cat: float(getattr(obs[b], f).at[m, k]),
                          source=src, blocks=both)
            lo, hi = self.row[s, f"{name}_{CATEGORIES[0]}"], self.row[s, f"{name}_{CATEGORIES[-1]}"]
            self.line(s, f"{name}_total", "Total", unit, lambda b, m, c: f"=SUM({c}{lo}:{c}{hi})", bold=True, blocks=both)
        self.section(s, "Other observed drivers")
        for key, unit in (("orders", "units"), ("customers", "units"), ("returns", "USD"), ("discounts", "USD"),
                          ("shipping_income", "USD"), ("cogs_recovered", "USD")):
            label = {"customers": "Active customers", "cogs_recovered": "Returned stock put back at cost"}.get(key, title(key))
            self.line(s, key, label, unit, lambda b, m, c, k=key: float(obs[b].monthly.at[m, k]), blocks=both,
                      source="SIMULATED" if key == "cogs_recovered" else "OBSERVED", total=None if key == "customers" else "sum")
        self.section(s, "Income statement")
        f = lambda text: (lambda b, m, c: "=" + text.replace("@", c))
        R = lambda k: f"@{self.row[s, k]}"
        self.line(s, "net_revenue", "Net revenue", "USD",
                  f(f"{R('sales_total')}+{R('returns')}+{R('discounts')}+{R('shipping_income')}"), bold=True, blocks=both)
        self.line(s, "cogs", "Cost of goods sold", "USD", f(f"{R('cogs_total')}-{R('cogs_recovered')}"), blocks=both)
        self.line(s, "gross_profit", "Gross profit", "USD", f(f"{R('net_revenue')}-{R('cogs')}"), bold=True, blocks=both)
        for acc, (_, _, src) in OPEX.items():
            self.line(s, acc, title(acc), "USD", lambda b, m, c, k=acc: float(act[b].at[m, k]), source=src, blocks=both)
        lo, hi = self.row[s, list(OPEX)[0]], self.row[s, list(OPEX)[-1]]
        self.line(s, "opex", "Operating expenses", "USD", lambda b, m, c: f"=SUM({c}{lo}:{c}{hi})", bold=True, blocks=both)
        self.line(s, "ebitda", "EBITDA", "USD", f(f"{R('gross_profit')}-{R('opex')}"), bold=True, blocks=both)
        for k in ("depreciation", "interest", "tax"):
            self.line(s, k, title(k), "USD", lambda b, m, c, k=k: float(act[b].at[m, k]), source="SIMULATED", blocks=both)
        self.line(s, "net_income", "Net income", "USD",
                  f(f"{R('ebitda')}-{R('depreciation')}-{R('interest')}-{R('tax')}"), bold=True, blocks=both)
        self.section(s, "Balance sheet at month end")
        for k in ("cash", "receivables", "inventory", "ppe_net", "payables", "accrued", "tax_payable", "loan",
                  "share_capital", "retained_earnings"):
            self.line(s, k, title(k), "USD", lambda b, m, c, k=k: float(act[b].at[m, k]), "last", "SIMULATED", blocks=both)

    def assume(self, key: str, label: str, unit: str, values, source="SIMULATED", note=""):
        r = self.next["A"]
        self.row["A", key] = r
        self.next["A"] += 1
        for c, v in zip("ABC", (label, unit.rstrip("3"), source)):
            self.put("A", f"{c}{r}", v, kind="text")
        for b in self.blocks:
            c = self.put("A", f"{'DE'[b]}{r}", values[b], unit)
            if not isinstance(values[b], str):
                c.fill = PatternFill("solid", fgColor=INPUT)
        self.put("A", f"F{r}", note, kind="text").alignment = Alignment(indent=1)

    def assumptions_sheet(self):
        s, a = "A", assumptions()
        self.head(s, "Assumptions and Drivers", "Change the blue cells. Every other sheet recalculates.", widths=(46, 11, 13, 17, 17, 70))
        for c, t in zip("ABCDEF", ("Driver", "Unit", "Source", "FY2011 budget", "FY2012 forecast" if self.fc else "", "Note")):
            self.bar(s, f"{c}5", t)
        self.ws[s].freeze_panes = "D6"
        cases = [a["cases"]["budget_2011"], a["cases"]["forecast_2012"]]
        both = lambda k, d=0.0: [c.get(k, d) for c in cases]
        tot = lambda key, b: self.ref("H", key, self.col(b, 13))
        sec = lambda t: self.section(s, t, 6)

        sec("Revenue")
        self.assume("customer_growth", "Customer growth", "%", [cases[0]["customer_growth"], "not used"], note="FY2012 volume comes from Rolling Forecast instead")
        self.assume("opc_growth", "Orders per customer growth", "%", [cases[0]["orders_per_customer_growth"], "not used"])
        self.assume("price_increase", "Average selling price increase", "%", both("price_increase"))
        for cat in CATEGORIES:
            self.assume(f"mix_{cat}", f"Mix shift: {cat}", "%", [c["mix_shift"].get(cat, 0.0) for c in cases],
                        note="Relative push; total units stay the same" if cat == CATEGORIES[0] else "")
        lo, hi = self.row[s, f"mix_{CATEGORIES[0]}"], self.row[s, f"mix_{CATEGORIES[-1]}"]
        norm = []
        for b in (0, 1):
            t, u0, u1 = self.col(b, 13), self.row["H", f"units_{CATEGORIES[0]}"], self.row["H", f"units_{CATEGORIES[-1]}"]
            rng = f"'{NAMES['H']}'!{t}{u0}:{t}{u1}"
            norm.append(f"=SUMPRODUCT({rng},1+{'DE'[b]}{lo}:{'DE'[b]}{hi})/SUM({rng})")
        self.assume("mix_norm", "Mix scaling factor", "x", norm, "MODELED", "Keeps total units unchanged by mix")
        div = lambda n, d: [f"={tot(n, b)}/{tot(d, b)}" for b in (0, 1)]
        self.assume("returns", "Returns, share of gross sales", "%", div("returns", "sales_total"), "OBSERVED", "Base-year rate")
        self.assume("discounts", "Discounts and adjustments, share of gross sales", "%", div("discounts", "sales_total"), "OBSERVED", "Base-year rate")
        self.assume("shipping_per_order", "Shipping income per order", "USD/unit", div("shipping_income", "orders"), "OBSERVED", "Base-year rate")

        sec("Cost of goods sold")
        self.assume("unit_cost_increase", "Unit cost increase", "%", both("unit_cost_increase"))
        self.assume("cogs_recovered", "Returned stock put back, share of COGS", "%", div("cogs_recovered", "cogs_total"), "MODELED", "Base-year ratio")

        sec("Payroll")
        for d in DEPARTMENTS:
            self.assume(f"people_{d}", f"Opening headcount: {d}", "people", [c["headcount"][d] for c in cases],
                        note="Monthly hires are on Headcount and Payroll" if d == DEPARTMENTS[0] else "")
        for d in DEPARTMENTS:
            self.assume(f"salary_{d}", f"Average salary: {d}", "USD", [c["salary"][d] for c in cases])
        self.assume("benefits_rate", "Benefits, share of salary", "%", both("benefits_rate"))

        sec("Operating expenses")
        for key, label, unit in (("fulfillment_per_order", "Fulfillment cost per order", "USD/unit"),
                                 ("fulfillment_per_unit", "Fulfillment cost per unit", "USD/unit3"),
                                 ("marketing_pct", "Marketing programs, share of net revenue", "%"),
                                 ("payment_processing_pct", "Payment processing, share of net revenue", "%"),
                                 ("software_per_month", "Software per month", "USD"), ("rent_per_month", "Rent and utilities per month", "USD"),
                                 ("professional_per_month", "Professional fees per month", "USD")):
            self.assume(key, label, unit, both(key))
        for k in OBSERVED:
            v = div(k, "net_revenue")
            note = "Base-year rate"
            if k in ("bad_debt", "bank_charges"):
                h = lambda n: f"({self.ref('H', n, 'P')}+{self.ref('H', n, 'AC')})"
                v[1] = f"={h(k)}/{h('net_revenue')}"
                note = "FY2012 uses a two-year average because entries are irregular"
            if k == "marketplace_fees":
                note = "None were booked in FY2010, so the FY2011 budget had zero"
            self.assume(k, f"{title(k)}, share of net revenue", "%", v, "OBSERVED", note)

        sec("Working capital, tax and financing")
        wc, fin = a["working_capital"], a["financing"]
        for key, label, unit, v, note in (
                ("dso", "Days sales outstanding", "days", wc["days_sales_outstanding"], "Receivables = month's net revenue x days / 30"),
                ("dio", "Days inventory", "days", wc["days_inventory"], "Of the next three months' COGS"),
                ("dpo", "Days payable", "days", wc["days_payable"], "Of the month's purchases"),
                ("dacc", "Days of accrued operating expenses", "days", wc["days_accrued_opex"], ""),
                ("tax_rate", "Tax rate", "%", fin["tax_rate"], "On year-to-date profit, never below zero; paid quarterly"),
                ("loan_rate", "Loan interest rate", "%", fin["loan_rate"], ""),
                ("loan_repayment", "Loan repayment per month", "USD", fin["loan_repayment_per_month"], ""),
                ("payout", "Dividend, share of net income", "%", fin["dividend_payout"], "Paid in November"),
                ("life", "Asset life in months", "days", fin["asset_life_months"], "Straight line from the month after purchase")):
            self.assume(key, label, unit, [v, f"=D{self.next['A']}"], note=note)

        sec("Opening balance sheet (prior year close)")
        for k in ("cash", "receivables", "inventory", "ppe_net", "payables", "accrued", "tax_payable", "loan",
                  "share_capital", "retained_earnings"):
            self.assume(f"open_{k}", title(k), "USD", [f"={self.ref('H', k, self.col(b, 12))}" for b in (0, 1)], "MODELED")
        self.assume("existing_dep", "Monthly depreciation on assets already owned", "USD",
                    [opening_for(y)["existing_monthly_depreciation"] for y in (2011, 2012)])

        sec("Scenario levers in use (the budget never uses them)")
        for key, label, unit in LEVERS:
            v = 0 if key != "hire_month" else 1
            self.assume(f"lever_{key}", label, unit, [v, f"={self.lever_cell(key)}" if self.fc else v], "SIMULATED",
                        "Chosen on Scenario Analysis" if key == "demand" else "")
        for b in self.blocks:
            self.ws[s]["DE"[b] + str(self.row[s, "lever_demand"])].fill = PatternFill()
        lv = lambda k, c: f"{c}{self.row[s, 'lever_' + k]}"
        self.assume("orders_factor", "Orders factor", "x",
                    [f"=(1+{lv('demand', c)})*(1+{lv('revenue_growth', c)})*(1+{lv('elasticity', c)}*{lv('price', c)})" for c in "DE"], "MODELED")
        self.assume("units_factor", "Units factor", "x",
                    [f"={c}{self.next['A'] - 1}*(1+{lv('volume', c)})" for c in "DE"], "MODELED")

    def lever_cell(self, key: str) -> str:
        from src.reporting.excel_scenarios import lever_formula
        return lever_formula(key)

    def revenue(self):
        s = "R"
        self.head(s, "Revenue Build", "Units x price by category, starting from last year's observed month", self.plan_labels())
        self.section(s, "Volume index against the same month last year")

        def volume(b, m, c):
            if b == 0:
                return f"=(1+{self.a('customer_growth', 0)})*(1+{self.a('opc_growth', 0)})"
            return f"={self.ref('O', 'used', c)}/{self.ref('H', 'sales_total', c)}/(1+{self.a('price_increase', 1)})"
        self.line(s, "volume", "Volume index", "x", volume, None)
        idx = lambda c: f"{c}${self.row[s, 'volume']}"
        mix = lambda cat, b: f"(1+{self.a(f'mix_{cat}', b)})/{self.a('mix_norm', b)}"
        self.section(s, "Units before scenario levers")
        for cat in CATEGORIES:
            self.line(s, f"units_{cat}", cat, "units", lambda b, m, c, k=cat: f"={self.ref('H', f'units_{k}', c)}*{idx(c)}*{mix(k, b)}")
        self.section(s, "Average selling price")
        for cat in CATEGORIES:
            self.line(s, f"asp_{cat}", cat, "USD/unit", lambda b, m, c, k=cat:
                      f"=IF({self.ref('H', f'units_{k}', c)}=0,0,{self.ref('H', f'sales_{k}', c)}/{self.ref('H', f'units_{k}', c)})*(1+{self.a('price_increase', b)})", None)
        self.section(s, "Gross sales before scenario levers")
        for cat in CATEGORIES:
            self.line(s, f"sales_{cat}", cat, "USD", lambda b, m, c, k=cat: f"={c}{self.row[s, f'units_{k}']}*{c}{self.row[s, f'asp_{k}']}")
        span = lambda p: (self.row[s, f"{p}_{CATEGORIES[0]}"], self.row[s, f"{p}_{CATEGORIES[-1]}"])
        self.section(s, "Before scenario levers")
        for key, p, label, unit in (("units0", "units", "Units", "units"), ("gross0", "sales", "Gross sales", "USD")):
            lo, hi = span(p)
            self.line(s, key, label, unit, lambda b, m, c, lo=lo, hi=hi: f"=SUM({c}{lo}:{c}{hi})")
        self.line(s, "orders0", "Orders", "units", lambda b, m, c: f"={self.ref('H', 'orders', c)}*{idx(c)}")
        self.section(s, "Net revenue")
        r = lambda k, c: f"{c}{self.row[s, k]}"
        self.line(s, "units", "Units sold", "units", lambda b, m, c: f"={r('units0', c)}*{self.a('units_factor', b)}")
        self.line(s, "orders", "Orders", "units", lambda b, m, c: f"={r('orders0', c)}*{self.a('orders_factor', b)}")
        self.line(s, "gross_sales", title("gross_sales"), "USD", lambda b, m, c: f"={r('gross0', c)}*{self.a('units_factor', b)}*(1+{self.a('lever_price', b)})")
        for k in ("returns", "discounts"):
            self.line(s, k, title(k), "USD", lambda b, m, c, k=k: f"={r('gross_sales', c)}*{self.a(k, b)}")
        self.line(s, "shipping_income", title("shipping_income"), "USD", lambda b, m, c: f"={r('orders', c)}*{self.a('shipping_per_order', b)}")
        self.add(s, "net_revenue", [("+", "gross_sales"), ("+", "returns"), ("+", "discounts"), ("+", "shipping_income")])

    def plan_labels(self):
        return ("FY2011 budget", "FY2012 forecast")[:len(self.blocks)]

    def payroll(self):
        s, a = "P", assumptions()
        self.head(s, "Headcount and Payroll", "Headcount x salary / 12 x (1 + benefits). Blue cells are hires joining that month.", self.plan_labels())
        cases = [a["cases"]["budget_2011"], a["cases"]["forecast_2012"]]
        self.section(s, "New hires")
        for d in DEPARTMENTS:
            self.line(s, f"hires_{d}", d, "people", lambda b, m, c, d=d: sum(
                h["people"] for h in cases[b]["hires"] if h["department"] == d and h["month"] == m), source="SIMULATED", kind="input")
        self.section(s, "Headcount")
        for d in DEPARTMENTS:
            def people(b, m, c, d=d):
                base = f"{self.a(f'people_{d}', b)}+SUM(${self.col(b, 1)}{self.row[s, f'hires_{d}']}:{c}{self.row[s, f'hires_{d}']})"
                if d == "Operations":
                    base += f"+IF({m}>={self.a('lever_hire_month', b)},{self.a('lever_hires', b)},0)"
                return "=" + base
            self.line(s, f"people_{d}", d, "people", people, "last")
        lo, hi = self.row[s, f"people_{DEPARTMENTS[0]}"], self.row[s, f"people_{DEPARTMENTS[-1]}"]
        self.line(s, "people", "Total headcount", "people", lambda b, m, c: f"=SUM({c}{lo}:{c}{hi})", "last", bold=True)
        self.section(s, "Payroll including benefits")
        for d in DEPARTMENTS:
            self.line(s, f"payroll_{d}", d, "USD", lambda b, m, c, d=d:
                      f"={c}{self.row[s, f'people_{d}']}*{self.a(f'salary_{d}', b)}/12*(1+{self.a('benefits_rate', b)})*(1+{self.a('lever_inflation', b)})")
        lo2, hi2 = self.row[s, f"payroll_{DEPARTMENTS[0]}"], self.row[s, f"payroll_{DEPARTMENTS[-1]}"]
        self.line(s, "payroll", "Total payroll", "USD", lambda b, m, c: f"=SUM({c}{lo2}:{c}{hi2})", bold=True)

    def costs(self):
        s = "C"
        self.head(s, "COGS and Operating Expenses", "Variable costs move with sales or orders; fixed costs do not", self.plan_labels())
        self.section(s, "Cost of goods sold before scenario levers")
        for cat in CATEGORIES:
            self.line(s, f"cogs_{cat}", cat, "USD", lambda b, m, c, k=cat:
                      f"={self.ref('H', f'cogs_{k}', c)}*{self.ref('R', 'volume', c)}*(1+{self.a(f'mix_{k}', b)})/{self.a('mix_norm', b)}*(1+{self.a('unit_cost_increase', b)})")
        lo, hi = self.row[s, f"cogs_{CATEGORIES[0]}"], self.row[s, f"cogs_{CATEGORIES[-1]}"]
        self.line(s, "cogs0", "Total before levers and returned stock", "USD", lambda b, m, c: f"=SUM({c}{lo}:{c}{hi})")
        self.line(s, "cogs", "Cost of goods sold", "USD", lambda b, m, c:
                  f"={c}{self.row[s, 'cogs0']}*{self.a('units_factor', b)}*(1+{self.a('lever_cogs', b)})*(1-{self.a('cogs_recovered', b)})", bold=True)
        infl = lambda b: f"(1+{self.a('lever_inflation', b)})"
        net = lambda c: self.ref("R", "net_revenue", c)
        fn = {
            "fulfillment": lambda b, m, c: f"=({self.ref('R', 'orders', c)}*{self.a('fulfillment_per_order', b)}+{self.ref('R', 'units', c)}*{self.a('fulfillment_per_unit', b)})*{infl(b)}",
            "marketing_programs": lambda b, m, c: f"={net(c)}*{self.a('marketing_pct', b)}*(1+{self.a('lever_marketing', b)})",
            "payment_processing": lambda b, m, c: f"={net(c)}*{self.a('payment_processing_pct', b)}"}
        for acc, key in (("software", "software_per_month"), ("rent", "rent_per_month"), ("professional_fees", "professional_per_month")):
            fn[acc] = lambda b, m, c, k=key: f"={self.a(k, b)}*{infl(b)}*(1+{self.a('lever_opex', b)})"
        for acc in OBSERVED:
            fn[acc] = lambda b, m, c, k=acc: f"={net(c)}*{self.a(k, b)}"
        for d in DEPARTMENTS:
            fn[f"payroll_{d}"] = lambda b, m, c, d=d: f"={self.ref('P', f'payroll_{d}', c)}"
        for behavior in ("VARIABLE", "FIXED"):
            self.section(s, f"{behavior.capitalize()} operating expenses")
            accs = [k for k, v in OPEX.items() if v[1] == behavior]
            for acc in accs:
                self.line(s, acc, title(acc), "USD", fn[acc])
            self.add(s, behavior.lower(), [("+", k) for k in accs], f"Total {behavior.lower()}")
        self.add(s, "opex", [("+", "variable"), ("+", "fixed")])
        self.section(s, "By department")
        for d in DEPARTMENTS:
            accs = [k for k, v in OPEX.items() if v[0] == d]
            self.add(s, f"dept_{d}", [("+", k) for k in accs], d, bold=False)

    def capex(self):
        s, a = "X", assumptions()
        self.head(s, "CapEx and Depreciation", "Straight-line depreciation, starting the month after purchase", self.plan_labels())
        cases = [a["cases"]["budget_2011"], a["cases"]["forecast_2012"]]
        self.section(s, "Fixed asset schedule")
        self.line(s, "plan", "Planned capital expenditure", "USD", lambda b, m, c: cases[b]["capex"][m - 1], source="SIMULATED", kind="input")
        self.line(s, "capex", "Capital expenditure after levers", "USD", lambda b, m, c: f"={c}{self.row[s, 'plan']}*(1+{self.a('lever_capex', b)})")
        self.line(s, "depreciation", "Depreciation", "USD", lambda b, m, c: f"={self.a('existing_dep', b)}" + (
            "" if m == 1 else f"+SUM(${self.col(b, 1)}{self.row[s, 'capex']}:{self.col(b, m - 1)}{self.row[s, 'capex']})/{self.a('life', b)}"))
        r = self.next[s]
        self.line(s, "ppe_net", title("ppe_net"), "USD", lambda b, m, c:
                  f"={self.a('open_ppe_net', b) if m == 1 else self.col(b, m - 1) + str(r)}+{c}{self.row[s, 'capex']}-{c}{self.row[s, 'depreciation']}", "last", bold=True)

    def working_capital(self):
        s = "W"
        self.head(s, "Working Capital", "Balances from days assumptions, plus the loan schedule", self.plan_labels())
        self.section(s, "Balances")
        prev = lambda b, m, key, opening: self.a(opening, b) if m == 1 else f"{self.col(b, m - 1)}{self.row[s, key]}"
        self.line(s, "receivables", title("receivables"), "USD", lambda b, m, c: f"={self.ref('R', 'net_revenue', c)}*{self.a('dso', b)}/30", "last")

        def ahead(b, m, c):
            return "=" + "+".join(self.ref("C", "cogs", self.col(b, (m + k - 1) % 12 + 1)) for k in (1, 2, 3))
        self.line(s, "ahead", "Next three months' COGS (Dec-Feb repeats)", "USD", ahead, None)
        self.line(s, "inventory", "Inventory", "USD", lambda b, m, c: f"={c}{self.row[s, 'ahead']}*{self.a('dio', b)}/90", "last")
        self.line(s, "purchases", "Purchases", "USD", lambda b, m, c:
                  f"={self.ref('C', 'cogs', c)}+{c}{self.row[s, 'inventory']}-{prev(b, m, 'inventory', 'open_inventory')}")
        self.line(s, "payables", title("payables"), "USD", lambda b, m, c: f"={c}{self.row[s, 'purchases']}*{self.a('dpo', b)}/30", "last")
        self.line(s, "accrued", title("accrued"), "USD", lambda b, m, c: f"={self.ref('C', 'opex', c)}*{self.a('dacc', b)}/30", "last")
        r = self.next[s]
        self.row[s, "tax_payable"] = r
        self.line(s, "tax_payable", "Tax payable (settled each quarter)", "USD", lambda b, m, c:
                  0 if m % 3 == 0 else f"={prev(b, m, 'tax_payable', 'open_tax_payable')}+{self.ref('I', 'tax', c)}", "last", kind="calc")
        self.line(s, "wc_change", "Cash from working capital changes", "USD", lambda b, m, c: "=" + "".join(
            f"{'+' if up else '-'}({c}{self.row[s, k]}-{prev(b, m, k, 'open_' + k)})"
            for k, up in (("payables", 1), ("accrued", 1), ("tax_payable", 1), ("receivables", 0), ("inventory", 0))).lstrip("+"), bold=True)
        self.section(s, "Loan schedule")
        r = self.next[s]
        self.row[s, "loan"] = r
        self.line(s, "loan", "Closing loan balance", "USD", lambda b, m, c: f"={prev(b, m, 'loan', 'open_loan')}-{self.a('loan_repayment', b)}", "last")
        self.line(s, "interest", "Interest expense", "USD", lambda b, m, c: f"={prev(b, m, 'loan', 'open_loan')}*{self.a('loan_rate', b)}/12")

    def income(self):
        s = "I"
        self.head(s, "Income Statement", "Monthly. Costs are shown as positive numbers", self.plan_labels())
        self.section(s, "Income statement")
        for k in ("gross_sales", "returns", "discounts", "shipping_income"):
            self.copy(s, k, "R")
        self.add(s, "net_revenue", [("+", k) for k in ("gross_sales", "returns", "discounts", "shipping_income")])
        self.copy(s, "cogs", "C")
        self.add(s, "gross_profit", [("+", "net_revenue"), ("-", "cogs")])
        for d in DEPARTMENTS:
            self.copy(s, f"dept_{d}", "C", d)
        self.add(s, "opex", [("+", f"dept_{d}") for d in DEPARTMENTS])
        self.add(s, "ebitda", [("+", "gross_profit"), ("-", "opex")])
        self.copy(s, "depreciation", "X")
        self.add(s, "ebit", [("+", "ebitda"), ("-", "depreciation")])
        self.copy(s, "interest", "W")
        self.add(s, "ebt", [("+", "ebit"), ("-", "interest")])
        r = self.next[s]

        def tax(b, m, c):
            first, e = self.col(b, 1), self.row[s, "ebt"]
            earlier = f"-SUM(${first}{r}:{self.col(b, m - 1)}{r})" if m > 1 else ""
            return f"=MAX(0,SUM(${first}{e}:{c}{e})*{self.a('tax_rate', b)}){earlier}"
        self.line(s, "tax", "Taxes", "USD", tax)
        self.add(s, "net_income", [("+", "ebt"), ("-", "tax")])
        self.section(s, "Margins")
        for k, label in (("gross_profit", "Gross margin"), ("ebitda", "EBITDA margin"), ("net_income", "Net margin")):
            f = f"=IF(@{self.row[s, 'net_revenue']}=0,0,@{self.row[s, k]}/@{self.row[s, 'net_revenue']})"
            self.line(s, f"{k}_margin", label, "%", lambda b, m, c, f=f: f.replace("@", c), f)

    def statements(self):
        s = "F"
        self.head(s, "Cash Flow Statement", "Indirect method: starts from net income", self.plan_labels())
        self.section(s, "Cash flow")
        self.copy(s, "net_income", "I"); self.copy(s, "depreciation", "X", "Add back depreciation")
        self.copy(s, "wc_change", "W", "Change in working capital")
        self.add(s, "cfo", [("+", "net_income"), ("+", "depreciation"), ("+", "wc_change")])
        self.copy(s, "capex", "X", sign="-", as_key="cfi", label=title("cfi"), bold=True)
        self.line(s, "repayment", "Loan repayment", "USD", lambda b, m, c: f"=-{self.a('loan_repayment', b)}")
        self.line(s, "dividends", "Dividends", "USD", lambda b, m, c: 0 if m < 12 else
                  f"=-{self.a('payout', b)}*MAX(0,SUM({self.ref('I', 'net_income', self.col(b, 1))}:{c}{self.row['I', 'net_income']}))", kind="calc")
        self.add(s, "cff", [("+", "repayment"), ("+", "dividends")])
        self.add(s, "net_cash_flow", [("+", "cfo"), ("+", "cfi"), ("+", "cff")])
        r = self.next[s]
        self.line(s, "opening_cash", "Beginning cash", "USD", lambda b, m, c: f"={self.a('open_cash', b)}" if m == 1 else f"={self.col(b, m - 1)}{r + 1}", None)
        self.line(s, "cash", "Ending cash", "USD", lambda b, m, c: f"={c}{r}+{c}{self.row[s, 'net_cash_flow']}", "last", bold=True)
        s = "S"
        self.head(s, "Balance Sheet", "At month end", self.plan_labels())
        self.section(s, "Assets")
        self.copy(s, "cash", "F", total="last")
        for k, src in (("receivables", "W"), ("inventory", "W"), ("ppe_net", "X")):
            self.copy(s, k, src, total="last")
        self.add(s, "total_assets", [("+", k) for k in ("cash", "receivables", "inventory", "ppe_net")], total="last")
        self.section(s, "Liabilities")
        for k in ("payables", "accrued", "tax_payable", "loan"):
            self.copy(s, k, "W", total="last")
        self.add(s, "total_liabilities", [("+", k) for k in ("payables", "accrued", "tax_payable", "loan")], total="last")
        self.section(s, "Equity")
        self.line(s, "share_capital", "Share capital", "USD", lambda b, m, c: f"={self.a('open_share_capital', b)}", "last")
        r = self.next[s]
        self.line(s, "retained_earnings", "Retained earnings", "USD", lambda b, m, c:
                  f"={self.a('open_retained_earnings', b) if m == 1 else self.col(b, m - 1) + str(r)}+{self.ref('I', 'net_income', c)}+{self.ref('F', 'dividends', c)}", "last")
        self.add(s, "total_equity", [("+", "share_capital"), ("+", "retained_earnings")], total="last")
        self.add(s, "difference", [("+", "total_assets"), ("-", "total_liabilities"), ("-", "total_equity")], "Balance check (must be zero)", total="last")

    def budget(self):
        s = "B"
        self.head(s, "Annual Budget", "FY2011 budget by quarter, built from FY2010 data only (MODELED)", widths=(44, 11, 14, 15, 15, 15, 15, 16))
        for c, t in zip("ABCDEFGH", ("USD", "Unit", "Behavior", "Q1 Dec-Feb", "Q2 Mar-May", "Q3 Jun-Aug", "Q4 Sep-Nov", "Full year")):
            self.bar(s, f"{c}5", t)
        self.ws[s].freeze_panes = "D6"

        def q(sheet, key, label=None, bold=False, behavior=""):
            r = self.next[s]
            self.row[s, key] = r
            self.next[s] += 1
            for c, v in zip("ABC", (label or title(key), "USD", behavior)):
                self.put(s, f"{c}{r}", v, bold=bold, kind="text")
            src = self.row[sheet, key]
            for i in range(4):
                self.put(s, f"{'DEFG'[i]}{r}", f"=SUM('{NAMES[sheet]}'!{self.col(0, 3 * i + 1)}{src}:{self.col(0, 3 * i + 3)}{src})", "USD", bold)
            self.put(s, f"H{r}", f"=SUM(D{r}:G{r})", "USD", bold)
        self.section(s, "Income statement", 8)
        for k in ("gross_sales", "returns", "discounts", "shipping_income", "net_revenue", "cogs", "gross_profit", "opex",
                  "ebitda", "depreciation", "ebit", "interest", "tax", "net_income"):
            q("I", k, bold=k in ("net_revenue", "gross_profit", "ebitda", "net_income"))
        self.section(s, "Operating expenses by department", 8)
        for d in DEPARTMENTS:
            q("C", f"dept_{d}", d, True)
            for k, v in OPEX.items():
                if v[0] == d:
                    q("C", k, "   " + title(k), behavior=v[1].capitalize())
        self.section(s, "Fixed and variable", 8)
        q("C", "fixed", "Total fixed"); q("C", "variable", "Total variable")

    def bva(self):
        s = "V"
        self.head(s, "Budget vs. Actual", "FY2011. Choose how many months to include in the yellow cell", widths=(44, 16, 16, 16, 12, 16, 16, 16, 16, 16))
        self.put(s, "A3", "Months to include (1 = December only, 12 = full year)", kind="text")
        self.put(s, "B3", 12).fill = PatternFill("solid", fgColor="FFFF00")
        dv = DataValidation(type="whole", operator="between", formula1="1", formula2="12")
        self.ws[s].add_data_validation(dv); dv.add("B3")
        for c, t in zip("ABCDEF", ("USD", "Budget", "Actual", "Variance", "Variance %", "Result")):
            self.bar(s, f"{c}5", t)
        upto = lambda sheet, key, b: (lambda r, a, z: f"SUM('{NAMES[sheet]}'!{a}{r}:INDEX('{NAMES[sheet]}'!{a}{r}:{z}{r},$B$3))")(self.row[sheet, key], self.col(b, 1), self.col(b, 12))

        def compare(key, label, budget, actual, cost, bold=False):
            r = self.next[s]
            self.row[s, key] = r
            self.next[s] += 1
            self.put(s, f"A{r}", label, bold=bold, kind="text")
            self.put(s, f"B{r}", "=" + budget, "USD", bold); self.put(s, f"C{r}", "=" + actual, "USD", bold)
            self.put(s, f"D{r}", f"=C{r}-B{r}", "USD", bold)
            self.put(s, f"E{r}", f'=IF(B{r}=0,"n/a",D{r}/ABS(B{r}))', "%", bold)
            good = "<" if cost else ">"
            self.put(s, f"F{r}", f'=IF(ABS(D{r})<0.5,"On budget",IF(D{r}{good}0,"Favorable","Unfavorable"))', bold=bold)
        self.section(s, "Income statement", 6)
        for k, hk, cost in (("gross_sales", "sales_total", 0), ("returns", "returns", 0), ("discounts", "discounts", 0),
                            ("shipping_income", "shipping_income", 0), ("net_revenue", "net_revenue", 0), ("cogs", "cogs", 1),
                            ("gross_profit", "gross_profit", 0), ("opex", "opex", 1), ("ebitda", "ebitda", 0),
                            ("depreciation", "depreciation", 1), ("net_income", "net_income", 0)):
            compare(k, title(k), upto("I", k, 0), upto("H", hk, 1), cost, k in ("net_revenue", "gross_profit", "ebitda", "net_income"))
        self.section(s, "Operating expenses", 6)
        for k in OPEX:
            compare(k, title(k), upto("C", k, 0), upto("H", k, 1), 1)
        last = self.next[s]
        good, bad = PatternFill("solid", bgColor="E3F4E6"), PatternFill("solid", bgColor="FBE6E4")
        self.ws[s].conditional_formatting.add(f"F6:F{last}", CellIsRule(operator="equal", formula=['"Favorable"'], fill=good, font=Font(color="1B7F3B")))
        self.ws[s].conditional_formatting.add(f"F6:F{last}", CellIsRule(operator="equal", formula=['"Unfavorable"'], fill=bad, font=Font(color="B3261E")))

        self.section(s, "Gross sales: price, volume and mix by category", 10)
        h = self.next[s]
        for c, t in zip("ABCDEFGHI", ("Category", "Budget units", "Actual units", "Budget price", "Actual price", "Volume", "Mix", "Price", "Total")):
            self.bar(s, f"{c}{h}", t)
        lo, hi, t = h + 1, h + len(CATEGORIES), h + len(CATEGORIES) + 1
        for i, cat in enumerate(CATEGORIES):
            r = lo + i
            self.put(s, f"A{r}", cat, kind="text")
            self.put(s, f"B{r}", "=" + upto("R", f"units_{cat}", 0), "units"); self.put(s, f"C{r}", "=" + upto("H", f"units_{cat}", 1), "units")
            self.put(s, f"D{r}", f"=IF(B{r}=0,0,{upto('R', f'sales_{cat}', 0)}/B{r})", "USD/unit")
            self.put(s, f"E{r}", f"=IF(C{r}=0,0,{upto('H', f'sales_{cat}', 1)}/C{r})", "USD/unit")
            self.put(s, f"F{r}", f"=(C${t}-B${t})*B{r}/B${t}*D{r}", "USD")
            self.put(s, f"G{r}", f"=(C{r}-C${t}*B{r}/B${t})*D{r}", "USD")
            self.put(s, f"H{r}", f"=C{r}*(E{r}-D{r})", "USD"); self.put(s, f"I{r}", f"=SUM(F{r}:H{r})", "USD")
        self.put(s, f"A{t}", "Total", bold=True, kind="text")
        for c in "BCFGHI":
            self.put(s, f"{c}{t}", f"=SUM({c}{lo}:{c}{hi})", "units" if c in "BC" else "USD", True)
        self.row[s, "pvm_total"] = t
        self.next[s] = t + 1

    def dashboard(self):
        s = "K"
        self.head(s, "KPI Dashboard", "FY2010 and FY2011 actual, FY2011 budget" + (", FY2012 forecast under the selected scenario" if self.fc else ""),
                  widths=(34, 17, 17, 17, 17, 17))
        cols = [("FY2010 actual", "H", "P"), ("FY2011 budget", "I", "P"), ("FY2011 actual", "H", "AC")]
        if self.fc:
            cols.append(("FY2012 forecast", "I", "AC"))
        self.bar(s, "A5", "USD")
        for i, (t, _, _) in enumerate(cols):
            self.bar(s, f"{'BCDE'[i]}5", t)
        for k in ("net_revenue", "gross_profit", "opex", "ebitda", "net_income"):
            r = self.next[s]
            self.row[s, k] = r
            self.next[s] += 1
            self.put(s, f"A{r}", title(k), kind="text")
            for i, (_, sh, c) in enumerate(cols):
                self.put(s, f"{'BCDE'[i]}{r}", f"={self.ref(sh, k, c)}", "USD")
        for label, k in (("Gross margin", "gross_profit"), ("EBITDA margin", "ebitda"), ("Net margin", "net_income")):
            r = self.next[s]
            self.next[s] += 1
            self.put(s, f"A{r}", label, kind="text")
            for i in range(len(cols)):
                self.put(s, f"{'BCDE'[i]}{r}", f"={'BCDE'[i]}{self.row[s, k]}/{'BCDE'[i]}{self.row[s, 'net_revenue']}", "%")
        r = self.next[s]
        self.next[s] += 1
        self.put(s, f"A{r}", "Ending cash", kind="text")
        for i, (_, sh, c) in enumerate(cols):
            self.put(s, f"{'BCDE'[i]}{r}", f"={self.ref('H' if sh == 'H' else 'F', 'cash', c)}", "USD")
        # chart data
        h = r + 3
        for c, t in zip("ABC", ("Month", "FY2011 budget", "FY2011 actual")):
            self.bar(s, f"{c}{h}", t)
        self.bar(s, f"D{h}", "Budget EBITDA"); self.bar(s, f"E{h}", "Actual EBITDA")
        for m in range(1, 13):
            q = h + m
            self.put(s, f"A{q}", MONTH_NAMES[m - 1], kind="text")
            self.put(s, f"B{q}", f"={self.ref('I', 'net_revenue', self.col(0, m))}", "USD")
            self.put(s, f"C{q}", f"={self.ref('H', 'net_revenue', self.col(1, m))}", "USD")
            self.put(s, f"D{q}", f"={self.ref('I', 'ebitda', self.col(0, m))}", "USD")
            self.put(s, f"E{q}", f"={self.ref('H', 'ebitda', self.col(1, m))}", "USD")
        for cls, cs, name, anchor in ((LineChart, (2, 3), "Net revenue, budget and actual (USD)", "H5"), (BarChart, (4, 5), "EBITDA, budget and actual (USD)", "H24")):
            ch = cls()
            ch.title, ch.height, ch.width, ch.roundedCorners = name, 8.5, 18, False
            ch.add_data(Reference(self.ws[s], min_col=cs[0], max_col=cs[1], min_row=h, max_row=h + 12), titles_from_data=True)
            ch.set_categories(Reference(self.ws[s], min_col=1, min_row=h + 1, max_row=h + 12))
            for ser, color in zip(ch.series, ("9AA5B8", NAVY)):
                ser.graphicalProperties.line.solidFill = color
                ser.graphicalProperties.solidFill = color
                if cls is LineChart:
                    ser.smooth = False
                else:
                    ser.invertIfNegative = False
            ch.title.overlay = ch.legend.overlay = False
            ch.legend.position = "b"
            ch.x_axis.delete = ch.y_axis.delete = False
            ch.y_axis.number_format = "$#,##0"
            self.ws[s].add_chart(ch, anchor)

    def checks(self, extra: list[tuple[str, str]] = ()):
        s = "Z"
        self.head(s, "Model Integrity Checks", "Each gap should be zero. Anything over $1 fails", widths=(66, 18, 12))
        for c, t in zip("ABC", ("Check", "Largest gap", "Status")):
            self.bar(s, f"{c}5", t)

        def widest(sheet, terms_a, terms_b, b):
            rng = lambda sh, k: f"'{NAMES[sh]}'!{self.col(b, 1)}{self.row[sh, k]}:{self.col(b, 12)}{self.row[sh, k]}"
            plus = "+".join(rng(*x) for x in terms_a)
            minus = "".join("-" + rng(*x) for x in terms_b)
            return f"=SUMPRODUCT(ABS({plus}{minus}))"
        items = []
        for b in self.blocks:
            y = ("FY2011 budget", "FY2012 forecast")[b]
            last, first = self.col(b, 12), self.col(b, 1)
            total = lambda sh, k: f"SUM('{NAMES[sh]}'!{first}{self.row[sh, k]}:{last}{self.row[sh, k]})"
            items += [
                (f"{y}: assets = liabilities + equity", widest("S", [("S", "total_assets")], [("S", "total_liabilities"), ("S", "total_equity")], b)),
                (f"{y}: cash on balance sheet = cash flow statement", f"=ABS({self.ref('S', 'cash', last)}-{self.a('open_cash', b)}-{total('F', 'net_cash_flow')})"),
                (f"{y}: retained earnings = opening + net income - dividends", f"=ABS({self.ref('S', 'retained_earnings', last)}-{self.a('open_retained_earnings', b)}-{total('I', 'net_income')}-{total('F', 'dividends')})"),
                (f"{y}: fixed assets = opening + capex - depreciation", f"=ABS({self.ref('X', 'ppe_net', last)}-{self.a('open_ppe_net', b)}-{total('X', 'capex')}+{total('X', 'depreciation')})"),
                (f"{y}: working capital balances explain the cash flow line", f"=ABS({total('W', 'wc_change')}-(" + "".join(
                    f"{sg}({self.ref('W', k, last)}-{self.a('open_' + k, b)})" for k, sg in (("payables", "+"), ("accrued", "+"), ("tax_payable", "+"), ("receivables", "-"), ("inventory", "-"))).lstrip("+") + "))"),
                (f"{y}: departments = operating expenses", widest("C", [("C", f"dept_{d}") for d in DEPARTMENTS], [("C", "opex")], b)),
            ]
        t = self.row["V", "pvm_total"]
        items.append(("Price + volume + mix = gross sales variance", f"=ABS('{NAMES['V']}'!I{t}-'{NAMES['V']}'!D{self.row['V', 'gross_sales']})"))
        items.append(("Historical balance sheet balances (both years)", "=" + "+".join(
            "SUMPRODUCT(ABS(" + "".join(f"{sg}'{NAMES['H']}'!{self.col(b, 1)}{self.row['H', k]}:{self.col(b, 12)}{self.row['H', k]}" for k, sg in (
                ("cash", ""), ("receivables", "+"), ("inventory", "+"), ("ppe_net", "+"), ("payables", "-"), ("accrued", "-"), ("tax_payable", "-"),
                ("loan", "-"), ("share_capital", "-"), ("retained_earnings", "-"))) + "))" for b in (0, 1))))
        items += list(extra)
        for label, f in items:
            r = self.next[s]
            self.next[s] += 1
            self.put(s, f"A{r}", label, kind="text"); self.put(s, f"B{r}", f).number_format = "#,##0.00"
            self.put(s, f"C{r}", f'=IF(B{r}<1,"PASS","FAIL")')
        r = self.next[s] + 1
        self.row[s, "overall"] = r
        self.put(s, f"A{r}", "Overall", bold=True, kind="text")
        self.put(s, f"C{r}", f'=IF(COUNTIF(C6:C{r - 2},"PASS")={len(items)},"PASS","FAIL")', bold=True)
        self.ws[s].conditional_formatting.add(f"C6:C{r}", CellIsRule(operator="equal", formula=['"PASS"'], font=Font(color="1B7F3B", bold=True)))
        self.ws[s].conditional_formatting.add(f"C6:C{r}", CellIsRule(operator="equal", formula=['"FAIL"'], font=Font(color="B3261E", bold=True)))

    def cover(self):
        s = "cover"
        self.head(s, "FinPlan Financial Model", "A driver-based budget, forecast and three-statement model. All figures in USD", widths=(30, 100))
        rows = [("Model status", f"={self.ref('Z', 'overall', 'C')}"), ("", ""),
                ("What is real", "Sales, returns, shipping, orders and booked fees come from the UCI Online Retail II dataset (Dec 2009 - Nov 2011)."),
                ("What is simulated", "Product costs, payroll, other expenses, balance sheet, financing and the budget. The dataset has none of these."),
                ("Exchange rate", "Pounds converted at a constant 1.5778 USD, the average Federal Reserve monthly rate over the period."),
                ("Fiscal year", "December to November. FY2011 = December 2010 to November 2011."), ("", ""),
                ("How to use it", "1. Change blue cells on Assumptions and Drivers, Headcount and Payroll, or CapEx and Depreciation."),
                ("", "2. Read the results on Annual Budget, the three statements and KPI Dashboard."),
                ("", "3. Confirm that Model status above still says PASS.")]
        if self.fc:
            rows += [("", "4. Pick a scenario on Scenario Analysis. Override a forecast month on Rolling Forecast."),]
        rows += [("Example input", "Assumptions and Drivers, Customer growth: 5.0% (type 5%, not 5)."), ("", ""),
                 ("Blue text", "An input you can change"), ("Black text", "A formula on the same sheet"), ("Green text", "A formula that reads another sheet"),
                 ("Recalculation", "Excel recalculates when the file opens. If numbers look stale, press Ctrl+Alt+F9 (Windows) or Cmd+Option+F9 (Mac)."),
                 ("", "Historical values are pasted from Python. To refresh them, rebuild the file with python -m src.reporting.excel_model.")]
        for i, (a, b) in enumerate(rows):
            self.put(s, f"A{4 + i}", a, bold=True, kind={"Blue text": "input", "Green text": "link"}.get(a, "text"))
            self.put(s, f"B{4 + i}", b).alignment = Alignment(wrap_text=True, vertical="top")

    def build(self, path: Path = OUT) -> Path:
        self.historical()
        if self.fc:
            from src.reporting import excel_scenarios as extra
            extra.forecast_sheet(self)
        self.assumptions_sheet(); self.revenue(); self.payroll(); self.costs(); self.capex()
        # these sheets refer to each other, so fix the row numbers that are needed early
        self.row["I", "tax"] = 0
        probe = self.next["W"], self.next["I"]
        self.working_capital(); self.income()
        self.next["W"], self.next["I"] = probe
        for sh in ("W", "I"):
            self.ws[sh].delete_rows(1, 200)
        self.working_capital(); self.income()
        self.statements(); self.budget(); self.bva()
        checks = extra.scenario_sheets(self) if self.fc else []
        self.dashboard(); self.checks(checks); self.cover()
        for ws in self.wb.worksheets:
            ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
            ws.sheet_properties.pageSetUpPr.fitToPage = True
        self.wb.calculation.fullCalcOnLoad = True
        path.parent.mkdir(exist_ok=True)
        self.wb.save(path)
        return path


LEVERS = [("revenue_growth", "Revenue growth overlay", "%"), ("demand", "Customer demand", "%"), ("volume", "Units per order", "%"),
          ("price", "Product pricing", "%"), ("elasticity", "Order response to a 1% price change", "x"), ("cogs", "Unit cost of goods", "%"),
          ("inflation", "Extra inflation (payroll, fulfillment, fixed costs)", "%"), ("marketing", "Marketing spend", "%"),
          ("hires", "Extra Operations hires", "people"), ("hire_month", "Month they start (1 = December)", "days"),
          ("opex", "Fixed operating expenses", "%"), ("capex", "Capital expenditure", "%")]


def build(path: Path = OUT) -> Model:
    from src.forecasting.rolling import accuracy, best_method, sales_forecast
    model = Model({"sales": sales_forecast(), "method": best_method(), "accuracy": accuracy()["all"]})
    model.build(path)
    return model


if __name__ == "__main__":
    build()
    print(f"Wrote {OUT}")
