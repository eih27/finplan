# SQL query library

Run all: `python -m src.reporting_queries`. Run one: `python -m src.reporting_queries 06`. Queries 14-18 need `python -m src.load_finance` first.

| Query | Business question | Techniques |
|---|---|---|
| [01_monthly_revenue_growth](../database/queries/01_monthly_revenue_growth.sql) | How is net revenue moving month to month and against last year? | view, CTE, LAG window function, NULLIF to guard against zero revenue |
| [02_fiscal_year_kpis](../database/queries/02_fiscal_year_kpis.sql) | What are the headline commercial KPIs for each full fiscal year? | GROUP BY, aggregate arithmetic, JOIN to a subquery |
| [03_product_revenue_pareto](../database/queries/03_product_revenue_pareto.sql) | Which products carry the business, and how concentrated is revenue? | CTE, RANK, running total, share of total |
| [04_price_volume_by_category](../database/queries/04_price_volume_by_category.sql) | Did each category grow because we sold more, or because prices moved? | conditional aggregation, CTE. volume_effect + price_effect = total_change exactly. |
| [05_return_rates](../database/queries/05_return_rates.sql) | Which products are returned unusually often, relative to their sales? | HAVING to require meaningful volume, subquery for the company average |
| [06_customer_segments_rfm](../database/queries/06_customer_segments_rfm.sql) | Who are our best customers, and who is slipping away? | NTILE scoring on recency, frequency and spend; CASE segments; DATEDIFF |
| [07_customer_concentration](../database/queries/07_customer_concentration.sql) | How exposed is FY2011 revenue to losing a few big customers? | ROW_NUMBER, scalar subquery, CASE buckets |
| [08_geographic_performance](../database/queries/08_geographic_performance.sql) | Where does revenue come from, and which markets are growing? | conditional aggregation, window share, NULLIF |
| [09_new_vs_returning](../database/queries/09_new_vs_returning.sql) | Is growth coming from new customers or from existing ones? | join to a dimension, CASE. FY2010 is overstated as "new": the data starts there. |
| [10_department_observed_costs](../database/queries/10_department_observed_costs.sql) | Which operating costs can we actually see in the data, and who owns them? | LEFT JOIN so departments with no observed cost still appear, COALESCE |
| [11_seasonality_index](../database/queries/11_seasonality_index.sql) | Which months run above or below an average month? (100 = average) | AVG as a window function, DATE functions |
| [12_lapsed_customers](../database/queries/12_lapsed_customers.sql) | Which valuable FY2010 customers bought nothing in FY2011? | NOT EXISTS correlated subquery |
| [13_raw_to_revenue_bridge](../database/queries/13_raw_to_revenue_bridge.sql) | How do we get from the published file to net revenue? Every row is accounted for. | UNION ALL, CASE, join to the rules table |
| [14_budget_vs_actual](../database/queries/14_budget_vs_actual.sql) | Where did FY2011 land against budget, line by line? | UNION ALL into one shape, conditional aggregation, CASE for favorable or unfavorable |
| [15_department_spending](../database/queries/15_department_spending.sql) | Which departments overspent, by quarter? | two aggregated CTEs joined, calendar dimension, ROLLUP for the yearly total |
| [16_product_margin](../database/queries/16_product_margin.sql) | Which big FY2011 products earn a below-average gross margin? | join to simulated cost, CTE, window average. Unit costs are SIMULATED. |
| [17_forecast_accuracy](../database/queries/17_forecast_accuracy.sql) | Which forecasting method has been most accurate on months it had not seen? | join forecasts to later actuals, WAPE and bias, RANK. SARIMA is left out: it was tested on fewer months. |
| [18_scenario_comparison](../database/queries/18_scenario_comparison.sql) | How do FY2012 results compare across scenarios? | pivot with conditional aggregation, FIRST_VALUE for the change from Base |
