# How the model works

All amounts are in millions of US dollars. The code is in `src/model/engine.py`.

## Data

Dollar figures come from the SEC's company facts for Chipotle. Filings give nine months and the full year, so Q4 is the difference. Cash flows are reported year to date, so each quarter is the change since the last. Restaurant counts, sales growth, visits and spend per visit come from the quarterly releases, listed in `data/chipotle/sources.csv`.

"Impairment and closures" is total costs less the seven named lines. "Interest and other" is net income plus tax, less operating income.

## Sales

> sales = same quarter last year × (1 + visits growth + spend growth + new-restaurant sales × growth in restaurants)

"New-restaurant sales" is how much an added restaurant sells against an average one, measured from what comparable growth does not explain. It has stayed between 80% and 91% since 2023.

## Costs

> cost = same quarter last year × activity × (1 + inflation)

Activity mixes growth in meals served and growth in restaurants. Food moves fully with meals, labor 70%, other restaurant costs 50%, occupancy and depreciation not at all. Labor was chosen by testing which share gave the steadiest result; the rest are judgment. Inflation is what remains after activity. It is measured, not published, so it also picks up waste, efficiency and mix.

Head office cost is a share of sales. Pre-opening cost and spending on restaurants follow openings.

## Statements

Net income, depreciation, stock pay and working capital make cash from operations. Spending on restaurants and buybacks come out of it. What is left moves the cash balance. Nothing is forced to balance, and the check that assets equal liabilities plus equity comes out at zero every quarter.

Simplified: interest income is held at the latest quarter, dividends are zero, and new leases add the same amount to assets and to debt.

## The 2025 plan

Built from three things known on February 4, 2025: guidance, 2024 results, and management's comment that pricing would add about 2%. Guidance of "low to mid-single digit" growth is read as 3%, openings as 330 and tax as 26%. Costs keep rising at the rate measured in 2024. A test changes every later number and confirms the plan does not move.

## Plan to actual

Drivers are switched from plan to actual one at a time: visits, spend, openings, new-restaurant sales. Each step is the change in operating income. Once sales match, each cost line's remaining gap is its own step. The steps add up exactly. The order matters a little; this one follows how sales are built.

## Forecast test

From every quarter end since late 2020, each method forecasts up to four quarters ahead using only the past. The score is total miss divided by total sales.
