"""Forecast, scenario and sensitivity sheets of the Excel model.

Scenario Analysis works out all four scenarios side by side from annual totals. The scenario in use also runs
through the full monthly model, and the integrity checks compare the two routes.
"""
from __future__ import annotations

from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from src.financial_modeling.drivers import assumptions
from src.financial_modeling.engine import DEPARTMENTS, OBSERVED
from src.reporting.excel_model import LEVERS, MONTH_NAMES, NAMES, NAVY

SC = f"'{NAMES['N']}'"
LEVER_ROW = {key: 7 + i for i, (key, _, _) in enumerate(LEVERS)}
CASES = ["Base", "Upside", "Downside", "Custom"]


def lever_formula(key: str) -> str:
    r = LEVER_ROW[key]
    return f"INDEX({SC}!$D${r}:$G${r},{SC}!$C$3)"


def forecast_sheet(x) -> None:
    s, f = "O", x.fc["sales"]
    x.head(s, "Rolling Forecast", "FY2012 gross sales before scenario levers. Type in the yellow row to override a month",
           ("FY2011 actual", "FY2012 forecast"))
    x.section(s, "Gross merchandise sales")
    x.line(s, "last_year", "Same month last year", "USD", lambda b, m, c: f"={x.ref('H', 'sales_total', x.col(1, m))}", blocks=[0], source="OBSERVED")
    for key, label in (("forecast", f"Forecast: {x.fc['method']}"), ("lower", "Low end of 80% range"), ("upper", "High end of 80% range")):
        x.line(s, key, label, "USD", lambda b, m, c, k=key: float(f[k].iloc[m - 1]), blocks=[1], source="FORECAST",
               total="sum" if key == "forecast" else None)
    x.line(s, "override", "Your override (leave blank to keep the forecast)", "USD", lambda b, m, c: None, blocks=[1], source="INPUT", total=None)
    for m in range(1, 13):
        x.ws[s][f"{x.col(1, m)}{x.row[s, 'override']}"].fill = PatternFill("solid", fgColor="FFFF00")
    r = lambda k, c: f"{c}{x.row[s, k]}"
    x.line(s, "used", "Forecast used in the model", "USD", lambda b, m, c: f'=IF({r("override", c)}="",{r("forecast", c)},{r("override", c)})', blocks=[1], bold=True)
    x.line(s, "revision", "Change from original forecast", "USD", lambda b, m, c: f"={r('used', c)}-{r('forecast', c)}", blocks=[1])


def _outlook(x) -> None:
    s = "O"
    x.section(s, "Outlook under the selected scenario")
    for key, sheet in (("net_revenue", "I"), ("gross_profit", "I"), ("opex", "I"), ("ebitda", "I"), ("net_income", "I"), ("cfo", "F")):
        x.line(s, f"out_{key}", {"net_revenue": "Net revenue", "gross_profit": "Gross profit", "opex": "Operating expenses", "ebitda": "EBITDA",
                                "net_income": "Net income", "cfo": "Operating cash flow"}[key], "USD",
               lambda b, m, c, k=key, sh=sheet: f"={x.ref(sh, k, c)}", blocks=[1], source="FORECAST")
    x.line(s, "out_cash", "Ending cash", "USD", lambda b, m, c: f"={x.ref('F', 'cash', c)}", "last", "FORECAST", blocks=[1])
    x.section(s, "Forecast accuracy in backtests (calculated in Python, pasted as values)")
    h = x.next[s]
    for c, t in zip("ABCDEFG", ("Method", "", "", "Forecasts", "MAE (USD)", "WAPE", "Bias")):
        x.bar(s, f"{c}{h}", t)
    for i, (name, v) in enumerate(x.fc["accuracy"].iterrows()):
        q = h + 1 + i
        x.put(s, f"A{q}", name, kind="text")
        for c, k, u in (("D", "forecasts", "units"), ("E", "MAE", "USD"), ("F", "WAPE", "%"), ("G", "bias", "%")):
            x.put(s, f"{c}{q}", float(v[k]), u)
    x.next[s] = h + len(x.fc["accuracy"]) + 2


def _scenario_analysis(x) -> list[tuple[str, str]]:
    s, wb = "N", x.ws["N"]
    x.head(s, "Scenario Analysis", "FY2012. Pick the scenario that runs through the whole model, or edit the Custom column", widths=(46, 13, 13, 17, 17, 17, 17))
    x.put(s, "A3", "Scenario in use", bold=True, kind="text")
    x.put(s, "B3", "Base", kind="input").fill = PatternFill("solid", fgColor="FFFF00")
    dv = DataValidation(type="list", formula1='"' + ",".join(CASES) + '"', allow_blank=False)
    wb.add_data_validation(dv); dv.add("B3")
    x.put(s, "C3", "=MATCH(B3,D5:G5,0)")
    for c, t in zip("ABCDEFG", ("USD unless stated", "Unit", "", *CASES)):
        x.bar(s, f"{c}5", t)
    wb.freeze_panes = "D6"
    x.section(s, "Levers (SIMULATED): change from the FY2012 base plan", 7)
    assert x.next[s] == LEVER_ROW[LEVERS[0][0]]
    sc = assumptions()["scenarios"]
    for key, label, unit in LEVERS:
        q = LEVER_ROW[key]
        x.put(s, f"A{q}", label, kind="text"); x.put(s, f"B{q}", unit if unit != "days" else "month", kind="text")
        for c, name in zip("DEFG", CASES):
            x.put(s, f"{c}{q}", sc.get(name, {}).get(key, 1 if key == "hire_month" else 0), unit)
    x.next[s] = q + 1

    # ---- annual building blocks before levers (one column) ----
    x.section(s, "Building blocks before levers", 7)
    k: dict[str, str] = {}
    lo, hi = x.col(1, 1), x.col(1, 12)
    A = lambda key: x.a(key, 1)

    def block(key, label, formula, unit="USD"):
        q = x.next[s]
        x.next[s] += 1
        x.put(s, f"A{q}", label, kind="text"); x.put(s, f"D{q}", "=" + formula, unit)
        k[key] = f"$D${q}"
    full = lambda sh, key: x.ref(sh, key, x.col(1, 13))
    cell = lambda sh, key, m: x.ref(sh, key, x.col(1, m))
    for key, label, sh, src, unit in (("G", "Gross sales", "R", "gross0", "USD"), ("U", "Units", "R", "units0", "units"),
                                      ("O", "Orders", "R", "orders0", "units"), ("C", "Cost of goods before returned stock", "C", "cogs0", "USD")):
        block(key, f"{label}, full year", full(sh, src), unit)
        block(key + "n", f"{label}, November", cell(sh, src, 12), unit)
    block("Cw", "Cost of goods, Dec to Feb", "+".join(cell("C", "cogs0", m) for m in (1, 2, 3)))
    block("Cf", "Cost of goods, February", cell("C", "cogs0", 3))
    hires = lambda d, w: f"SUMPRODUCT('{NAMES['P']}'!{lo}{x.row['P', f'hires_{d}']}:{hi}{x.row['P', f'hires_{d}']},{w})" if w else f"SUM('{NAMES['P']}'!{lo}{x.row['P', f'hires_{d}']}:{hi}{x.row['P', f'hires_{d}']})"
    left = "{" + ",".join(str(13 - m) for m in range(1, 13)) + "}"
    after = "{" + ",".join(str(12 - m) for m in range(1, 13)) + "}"
    ben = f"*(1+{A('benefits_rate')})/12"
    block("P", "Payroll, full year", "(" + "+".join(f"(12*{A(f'people_{d}')}+{hires(d, left)})*{A(f'salary_{d}')}" for d in DEPARTMENTS) + ")" + ben)
    block("Pn", "Payroll, November", "(" + "+".join(f"({A(f'people_{d}')}+{hires(d, '')})*{A(f'salary_{d}')}" for d in DEPARTMENTS) + ")" + ben)
    block("F", "Software, rent and professional fees per month", f"{A('software_per_month')}+{A('rent_per_month')}+{A('professional_per_month')}")
    plan = f"'{NAMES['X']}'!{lo}{x.row['X', 'plan']}:{hi}{x.row['X', 'plan']}"
    block("X", "Planned capital expenditure", f"SUM({plan})")
    block("Xd", "Depreciation on this year's purchases", f"SUMPRODUCT({plan},{after})/{A('life')}")
    block("obs", "Payment, bank and other fees, share of net revenue", "+".join(A(a) for a in ("payment_processing_pct", *OBSERVED)), "%")

    # ---- results by scenario ----
    x.section(s, "Results (MODELED)", 7)
    rows: dict[str, int] = {}

    def result(key, label, fn, unit="USD", bold=False):
        q = x.next[s]
        rows[key] = q
        x.next[s] += 1
        x.put(s, f"A{q}", label, bold=bold, kind="text"); x.put(s, f"B{q}", unit, kind="text")
        for c in "DEFG":
            x.put(s, f"{c}{q}", "=" + fn(c), unit, bold)
    lv = lambda key, c: f"{c}${LEVER_ROW[key]}"
    r = lambda key, c: f"{c}{rows[key]}"
    result("D", "Orders factor", lambda c: f"(1+{lv('demand', c)})*(1+{lv('revenue_growth', c)})*(1+{lv('elasticity', c)}*{lv('price', c)})", "x")
    result("S", "Units factor", lambda c: f"{r('D', c)}*(1+{lv('volume', c)})", "x")
    net = lambda c, g, o: f"{k[g]}*{r('S', c)}*(1+{lv('price', c)})*(1+{A('returns')}+{A('discounts')})+{k[o]}*{r('D', c)}*{A('shipping_per_order')}"
    result("net_revenue", "Net revenue", lambda c: net(c, "G", "O"), bold=True)
    result("K", "Cost factor", lambda c: f"{r('S', c)}*(1+{lv('cogs', c)})*(1-{A('cogs_recovered')})", "x")
    result("cogs", "Cost of goods sold", lambda c: f"{k['C']}*{r('K', c)}")
    result("gross_profit", "Gross profit", lambda c: f"{r('net_revenue', c)}-{r('cogs', c)}", bold=True)
    ful = lambda c, o, u: f"({k[o]}*{r('D', c)}*{A('fulfillment_per_order')}+{k[u]}*{r('S', c)}*{A('fulfillment_per_unit')})*(1+{lv('inflation', c)})"
    mkt = lambda c: f"({A('marketing_pct')}*(1+{lv('marketing', c)})+{k['obs']})"
    result("variable", "Variable operating expenses", lambda c: f"{ful(c, 'O', 'U')}+{r('net_revenue', c)}*{mkt(c)}")
    ops = f"{A('salary_Operations')}*(1+{A('benefits_rate')})/12"
    result("fixed", "Fixed operating expenses", lambda c:
           f"(({k['P']}+{lv('hires', c)}*(13-{lv('hire_month', c)})*{ops})+12*{k['F']}*(1+{lv('opex', c)}))*(1+{lv('inflation', c)})")
    result("ebitda", "EBITDA", lambda c: f"{r('gross_profit', c)}-{r('variable', c)}-{r('fixed', c)}", bold=True)
    result("margin", "EBITDA margin", lambda c: f"IF({r('net_revenue', c)}=0,0,{r('ebitda', c)}/{r('net_revenue', c)})", "%")
    result("dep", "Depreciation", lambda c: f"12*{A('existing_dep')}+{k['Xd']}*(1+{lv('capex', c)})")
    result("ebit", "Operating profit (EBIT)", lambda c: f"{r('ebitda', c)}-{r('dep', c)}")
    result("tax", "Interest and taxes", lambda c: f"{full('W', 'interest')}+MAX(0,({r('ebit', c)}-{full('W', 'interest')})*{A('tax_rate')})")
    result("net_income", "Net income", lambda c: f"{r('ebit', c)}-{r('tax', c)}", bold=True)
    result("nov_rev", "November net revenue", lambda c: net(c, "Gn", "On"))
    result("nov_opex", "November operating expenses", lambda c:
           f"{ful(c, 'On', 'Un')}+{r('nov_rev', c)}*{mkt(c)}+(({k['Pn']}+{lv('hires', c)}*{ops})+{k['F']}*(1+{lv('opex', c)}))*(1+{lv('inflation', c)})")
    result("inv", "Ending inventory", lambda c: f"{k['Cw']}*{r('K', c)}*{A('dio')}/90")
    result("ap", "Ending payables", lambda c: f"({k['Cn']}+({k['Cf']}-{k['Cn']})*{A('dio')}/90)*{r('K', c)}*{A('dpo')}/30")
    result("wc", "Cash from working capital", lambda c:
           f"({r('ap', c)}-{A('open_payables')})+({r('nov_opex', c)}*{A('dacc')}/30-{A('open_accrued')})-{A('open_tax_payable')}"
           f"-({r('nov_rev', c)}*{A('dso')}/30-{A('open_receivables')})-({r('inv', c)}-{A('open_inventory')})")
    result("cfo", "Operating cash flow", lambda c: f"{r('net_income', c)}+{r('dep', c)}+{r('wc', c)}")
    result("cash", "Ending cash", lambda c: f"{A('open_cash')}+{r('cfo', c)}-{k['X']}*(1+{lv('capex', c)})-12*{A('loan_repayment')}-{A('payout')}*MAX(0,{r('net_income', c)})", bold=True)
    x.section(s, "Break-even and operating leverage", 7)
    result("cm", "Contribution margin", lambda c: f"{r('gross_profit', c)}-{r('variable', c)}")
    result("cmp", "Contribution margin, share of revenue", lambda c: f"IF({r('net_revenue', c)}=0,0,{r('cm', c)}/{r('net_revenue', c)})", "%")
    result("be", "Break-even net revenue", lambda c: f'IF({r("cmp", c)}<=0,"none",({r("fixed", c)}+{r("dep", c)})/{r("cmp", c)})')
    result("mos", "Margin of safety", lambda c: f'IF(ISNUMBER({r("be", c)}),1-{r("be", c)}/{r("net_revenue", c)},"none")', "%")
    result("dol", "Operating leverage (EBIT change per 1% of sales)", lambda c: f'IF({r("ebit", c)}<=0,"n/a",{r("cm", c)}/{r("ebit", c)})', "x")
    for key, q in rows.items():
        x.row[s, key] = q
    x.scenario_blocks = k

    pick = lambda key: f"INDEX({SC}!D{rows[key]}:G{rows[key]},{SC}!$C$3)"
    return [("Scenario sheet agrees with the monthly model: EBITDA", f"=ABS({pick('ebitda')}-{full('I', 'ebitda')})"),
            ("Scenario sheet agrees with the monthly model: net income", f"=ABS({pick('net_income')}-{full('I', 'net_income')})"),
            ("Scenario sheet agrees with the monthly model: ending cash", f"=ABS({pick('cash')}-{cell('F', 'cash', 12)})")]


def _sensitivity(x) -> list[tuple[str, str]]:
    s, wb = "T", x.ws["T"]
    x.head(s, "Sensitivity Analysis", "FY2012 EBITDA, starting from the Base case. Blue cells are the shocks", widths=(38, 14, 14, 16, 16, 16, 16, 16))
    k, A = {n: f"{SC}!{ref}" for n, ref in x.scenario_blocks.items()}, lambda key: x.a(key, 1)

    def ebitda(d="0", p="0", c="0", i="0", mk="0", fx="0") -> str:
        rev = f"({k['G']}*(1+{d})*(1+{p})*(1+{A('returns')}+{A('discounts')})+{k['O']}*(1+{d})*{A('shipping_per_order')})"
        return (f"{rev}*(1-{A('marketing_pct')}*(1+{mk})-{k['obs']})-{k['C']}*(1+{d})*(1+{c})*(1-{A('cogs_recovered')})"
                f"-({k['O']}*{A('fulfillment_per_order')}+{k['U']}*{A('fulfillment_per_unit')})*(1+{d})*(1+{i})"
                f"-({k['P']}+12*{k['F']}*(1+{fx}))*(1+{i})")
    x.put(s, "A3", "Base EBITDA", bold=True, kind="text"); x.put(s, "B3", "=" + ebitda(), "USD", True)

    x.section(s, "One driver at a time", 8)
    h = x.next[s]
    for c, t in zip("ABCDEF", ("Driver", "Shock", "", "If lower", "If higher", "Swing")):
        x.bar(s, f"{c}{h}", t)
    rows = [("Price", "p", .10), ("Unit cost of goods", "c", .10), ("Customer demand", "d", .10),
            ("Inflation on payroll and other costs", "i", .03), ("Marketing spend", "mk", .10), ("Software, rent and professional fees", "fx", .10)]
    for n, (label, arg, shock) in enumerate(rows):
        q = h + 1 + n
        x.put(s, f"A{q}", label, kind="text"); x.put(s, f"B{q}", shock, "%")
        x.put(s, f"D{q}", f"={ebitda(**{arg: f'(-$B{q})'})}-$B$3", "USD"); x.put(s, f"E{q}", f"={ebitda(**{arg: f'$B{q}'})}-$B$3", "USD")
        x.put(s, f"F{q}", f"=ABS(E{q}-D{q})", "USD")
    ch = BarChart()
    ch.type, ch.overlap, ch.gapWidth, ch.roundedCorners = "bar", 100, 60, False
    ch.title, ch.height, ch.width = "Change in FY2012 EBITDA (USD)", 8.5, 17
    ch.add_data(Reference(wb, min_col=4, max_col=5, min_row=h, max_row=h + len(rows)), titles_from_data=True)
    ch.set_categories(Reference(wb, min_col=1, min_row=h + 1, max_row=h + len(rows)))
    for ser, color in zip(ch.series, ("9AA5B8", NAVY)):
        ser.graphicalProperties.solidFill = color
        ser.invertIfNegative = False
    ch.title.overlay = ch.legend.overlay = False
    ch.legend.position, ch.x_axis.scaling.orientation = "b", "maxMin"
    ch.x_axis.delete = ch.y_axis.delete = False
    ch.x_axis.tickLblPos, ch.y_axis.number_format = "low", "$#,##0"
    wb.add_chart(ch, "J5")
    x.next[s] = h + len(rows) + 1

    grids = [("EBITDA by price (down) and customer demand (across)", "p", "d", (-.10, -.05, 0, .05, .10), (-.20, -.10, -.05, 0, .05, .10, .20)),
             ("EBITDA by price (down) and unit cost (across)", "p", "c", (-.10, -.05, 0, .05, .10), (-.10, -.05, 0, .05, .10))]
    for name, a, b, down, across in grids:
        x.section(s, name, 8)
        h = x.next[s]
        cols = "BCDEFGH"[:len(across)]
        for c, v in zip(cols, across):
            x.put(s, f"{c}{h}", v, "shock", True)
        for i, v in enumerate(down):
            q = h + 1 + i
            x.put(s, f"A{q}", v, "shock", True)
            for c in cols:
                x.put(s, f"{c}{q}", "=" + ebitda(**{a: f"$A{q}", b: f"{c}${h}"}), "USD")
        x.row[s, f"grid_{a}{b}"] = h
        wb.conditional_formatting.add(f"B{h + 1}:{cols[-1]}{h + len(down)}", ColorScaleRule(
            start_type="min", start_color="F2B8B5", mid_type="num", mid_value=0, mid_color="F5F5F5", end_type="max", end_color="A9C7F0"))
        x.next[s] = h + len(down) + 1
    return [("Sensitivity base EBITDA = Scenario Analysis Base", f"=ABS('{NAMES['T']}'!B3-{SC}!D{x.row['N', 'ebitda']})")]


def scenario_sheets(x) -> list[tuple[str, str]]:
    checks = _scenario_analysis(x)
    checks += _sensitivity(x)
    _outlook(x)
    return checks
