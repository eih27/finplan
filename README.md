# FinPlan: why did Chipotle miss?

Chipotle's sales grew 5.4% in 2025. It was still a disappointing year. This project works out why, using only public filings, and then asks what 2027 looks like if nothing changes.

It starts with a game: stand in February 2025, see what investors saw, and call each quarter's sales growth. Your score is set against Chipotle's own guidance.

**[Play it and see the full app](https://eih27-finplan.streamlit.app)** (it may need a minute to wake up)

![The game](docs/images/game.jpg)

## What it found

- **The growth came from new restaurants.** Existing restaurants took $192M off sales: fewer visits cost $321M and higher spend per visit gave back $129M. New restaurants and other changes added $804M.
- **Operating income of $1.94B was $161M below plan.** The plan is my own estimate, built from what Chipotle had told investors by February 4, 2025. Fewer visits cost $173M against that plan. Low food inflation gave back $101M.
- **On recent trends, 2027 sales pass $14B but profit stays below 2025.** Costs per meal are rising faster than spend per visit. Visits would need to grow about 4.6% to get back to 2025's profit.

![Plan against actual](docs/images/plan.jpg)

## What is real and what is not

| | |
|---|---|
| **Reported** | Revenue, costs, balance sheet, cash flow, restaurant counts, sales growth, visits and spend per visit. 35 quarters, from SEC filings and Chipotle's releases. |
| **Measured** | Cost inflation and new-restaurant sales, worked out from the reported figures. |
| **My estimate** | The 2025 plan, the 2026 to 2027 outlook, and how much each cost moves with meals served. Chipotle's internal budget is private. |

## What is inside

| Page | Question |
|---|---|
| Beat the guidance | Can you call 2025 better than Chipotle did? |
| 2025 | Where did the sales growth come from? |
| Plan vs actual | What took profit off plan? The steps add up exactly, by quarter and for the year. |
| 2027 outlook | Where is this heading, and how wrong have such forecasts been? |
| What if | What happens to sales, profit and cash if visits, prices, wages or openings change? |
| Statements | Linked income statement, balance sheet and cash flow |
| Restaurants | Where does each sales dollar go? |
| Quarterly report | A short PDF for managers, for any quarter since 2024 |
| Assumptions, Checks | Every input with its source, and 20 checks that run when the page opens |

The same model is in [Excel with live formulas](excel/FinPlan_Chipotle.xlsx), including a scenario switch.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

The data is included. To refresh the dollar figures, run `.venv/bin/python -m src.data.sec`. Restaurant counts and guidance are typed from each release into `data/chipotle/`. To rebuild the workbook, run `.venv/bin/python -m src.reports.workbook` (needs LibreOffice). Tests: `.venv/bin/python -m pytest`.

## Limits

- Quarterly public data cannot show which regions, menu items or hours lost visits.
- Guidance comes in words, such as "low to mid-single digit". I turn it into a number, and the plan moves with that reading.
- The forecast test covers 23 quarters, several of them in the pandemic recovery. A plain trend method (Holt-Winters) missed by 3.3% on average and the driver method by 4.4%. The outlook uses drivers because they can answer what-if questions, and keeps the trend method as a check.
- Price rises assume no customer leaves unless you set a reaction. Nobody outside Chipotle knows the true number.

[How the model works](docs/method.md)

An earlier version used a UK gift shop's transactions, with SQL and product analysis. It is kept under the tag [`v1-uk-shop`](https://github.com/eih27/finplan/tree/v1-uk-shop).

Independent student project, not affiliated with Chipotle Mexican Grill. Not investment advice.
