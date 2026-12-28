# Architecture and modeling method

```mermaid
flowchart LR
  A[UCI workbook] --> B[Raw cache<br/>unchanged]
  B --> C[Python cleaning]
  B --> D[MySQL staging] --> E[SQL cleaning] --> F[(Star schema)]
  C <-. row-by-row check .-> F
  C --> G[Planning engine]
  H[Assumptions file] --> G
  G --> F
  G --> I[Streamlit app<br/>eleven pages]
  G --> J[Excel model<br/>live formulas]
  G --> K[PDF and Excel<br/>management reports]
```

The planning engine reads the Python-cleaned data and writes its results back to MySQL. Tests confirm both hold the same numbers.

## Decisions

| Decision | Why |
|---|---|
| Cleaning is written twice, in Python and in SQL | When two separate calculations agree, that is evidence. A copy of one result proves nothing. |
| Fiscal year is December to November | Gives two complete years. A calendar year would leave 2009 with one month and 2011 without most of December. |
| One constant exchange rate, 1.5778 USD per GBP | Monthly rates would make a price in pounds that never changed look like it moved. The cost: dollar figures are not what a US filer would have reported. |
| Rules live in `config/`, not in code | A finance reader can review them without reading Python. |
| Excluded rows are stored with a reason | Anyone can audit what was left out and what it was worth. |

## How the financial model works

1. Revenue = units x average selling price - returns - discounts + shipping income, starting from observed data.
2. The dataset has no product costs or payroll, so these come from **simulated** drivers in one documented file.
3. Profit flows to retained earnings, working capital and capex flow to cash, and the balance sheet must balance every month.
   Cash is always calculated, never adjusted to force a balance.

## How the app is built

- `app.py` sets up navigation. Each file in `pages/` is one screen. `src/app/ui.py` holds the look, filters and chart style.
- Pages contain no finance formulas. They call the same functions the tests, SQL load and reports use, so numbers cannot drift apart.
- The app reads the cleaned data files, not MySQL, so it still opens when the database is off. The Checks page then marks the SQL checks NOT RUN.
- The spec listed one global filter bar. Each page shows only the filters that change something on it, and choices carry over between pages.

## Labels used everywhere

| Label | Meaning |
|---|---|
| OBSERVED | Summed from real transactions |
| SIMULATED | An assumption we chose |
| MODELED | Calculated from observed and simulated inputs |
| FORECAST | A projection for a period the model had not seen |
