# FinPlan

**Can you out-forecast "same as last year"?** You get a year of real sales from a UK gift wholesaler and make four quarterly calls. Then the actual
numbers land and you are scored against three forecasting methods that saw only what you saw.

![Beat the forecast](docs/images/game.png)

Behind the game is a full planning model for the same company: budget, three linked financial statements, variance analysis, forecast and scenarios.
It runs on 1,067,371 real transactions from 2009 to 2011.

> **What is real and what is not.** Sales, returns, shipping and booked fees are real. The dataset has no costs, so product costs, payroll, the balance
> sheet and the budget are simulated. Profit figures show the method, not a real company's results. Every chart says which it uses.

## What the numbers say

**The year missed its EBITDA budget by $56K, and that number is misleading.** Lower volume cost $966K. A higher average price gave back $937K.

![The year](docs/images/year.png)

**The higher price was not a price rise.** Products sold in both years lost $232K of sales to lower prices. New products added $3.09M.

**The simplest forecast won.** Over 78 monthly test forecasts, repeating last year missed by 6.7%. Holt-Winters missed by 8.6%. In the game's four
quarterly calls Holt-Winters comes out slightly ahead, which is a fair warning about small samples.

**Standing still costs money.** If sales repeat and costs keep rising, next year's EBITDA falls 24%, to $1.57M. Closing that gap through volume alone
takes $1.25M more net revenue.

**496 products lose money.** Together they lost $180K, on simulated unit costs. The typical one sold at 41% of its list price.

## How to read the charts

They follow the notation finance reports use (IBCS). Solid is actual, hollow is budget, grey is last year and hatched is forecast. Green and red only
mean better or worse for profit. Blue is a number you typed in, the same convention as in a spreadsheet model.

## How it is checked

- Python and SQL each classify all 1,067,371 rows separately, and they agree on every one.
- The Excel model has 5,026 live formulas and matches Python within a cent, in four scenarios.
- Cash is always calculated. It is never adjusted to make the balance sheet balance.
- Game rivals are tested to prove they cannot see the future: change the later months and their calls do not move.

[Latest check results](docs/validation_report.md)

## Where it is weak

- Two years of data allow one year-over-year comparison, so 6.7% could be luck.
- The dataset cannot show how customers react to price. Scenarios assume no reaction unless you set one.
- Product categories come from words in the description, and some are wrong.
- Early December 2011 ran 9.3% above the year before. The flat forecast may be too cautious.

## Run it

Needs Python 3.13. The cleaned data is in the repository, so this is enough for the app:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

To rebuild everything from the original UCI file you also need MySQL 8. See [docs/setup.md](docs/setup.md).

## More

[Monthly report (PDF)](reports/FinPlan_Management_Report_Nov_2011.pdf) · [Excel model](excel/FinPlan_Model.xlsx) · [Method](docs/methodology.md) ·
[Assumptions](docs/assumptions.md) · [Data rules](docs/data_handling.md) · [SQL queries](docs/sql_query_library.md) · [Code layout](docs/architecture.md)

Data: Chen, D. (2012), *Online Retail II*, UCI Machine Learning Repository, [doi.org/10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), CC BY 4.0.
It has been cleaned, classified and converted to USD. Code: [MIT](LICENSE).
