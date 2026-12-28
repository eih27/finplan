# Calculation methodology

| KPI | Definition | Code |
|---|---|---|
| Net revenue | Gross sales + returns + discounts and adjustments + shipping income (contra items are negative) | `engine.py` |
| Gross margin | (Net revenue - COGS) / net revenue | `engine.py` |
| EBITDA | Gross profit - operating expenses | `engine.py` |
| Operating cash flow | Net income + depreciation + change in payables, accruals and tax - change in receivables and inventory | `engine.py` |
| Variance | Actual - budget. Favorable if it raises profit | `variance.py` |
| Contribution | Net sales - COGS - fulfillment - marketing and card fees | `profitability.py` |
| Break-even revenue | (Fixed costs + depreciation) / contribution margin % | `scenarios.py` |
| WAPE, bias | Absolute (or signed) error / actual sales, pooled over all backtests | `rolling.py` |

All dashboard KPIs are defined once in `src/reporting/kpis.py` and shown on the Model Assumptions page.

## Year-end outlook
Closed months use actuals. Open months repeat last year's sales, with the budget's cost drivers. Marketplace fees use the year-to-date rate, because
the budget had none. The calculation never reads later FY2011 months, and a test proves it.

## One engine
Actuals, budget, forecast and scenarios all go through `run_year`. The Excel workbook repeats the same logic in formulas.

## Product flags
The first rule that fits, checked in this order: loses money (negative contribution); high revenue, low margin (top 10% of sales, margin 10 points below the median);
underperforming (large last year, down over 25%); pricing opportunity (top 10%, sold below 80% of list price); growing and profitable.

## How results are checked
Run `python -m src.validation` for the live version of this table. Its last output is in [validation_report.md](validation_report.md).

| Check | Result |
|---|---|
| Balance sheet, cash, retained earnings, fixed assets, working capital | Gap of zero in every month, for actuals, budget and scenarios |
| Excel against Python | Every statement line and month matches within one cent, in four scenarios |
| SQL against Python | Revenue within one cent; variances, margins, accuracy and scenarios match |
| Variance components | Add up to the total for the year, half year and each month |
