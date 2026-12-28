-- Business question: How do FY2012 results compare across scenarios?
-- Techniques: pivot with conditional aggregation, FIRST_VALUE for the change from Base
WITH t AS (
  SELECT s.scenario_id, s.scenario_name,
    SUM(CASE WHEN f.account = 'Net revenue' THEN f.amount_usd END) AS revenue,
    SUM(CASE WHEN f.account = 'EBITDA' THEN f.amount_usd END) AS ebitda,
    SUM(CASE WHEN f.account = 'Net income' THEN f.amount_usd END) AS net_income,
    SUM(CASE WHEN f.account = 'Cash' AND f.month_start = '2012-11-01' THEN f.amount_usd END) AS ending_cash
  FROM fact_scenario f JOIN dim_scenario s USING (scenario_id) GROUP BY s.scenario_id, s.scenario_name
)
SELECT scenario_name, ROUND(revenue) AS net_revenue_usd, ROUND(ebitda) AS ebitda_usd, ROUND(100 * ebitda / revenue, 1) AS ebitda_margin_pct,
       ROUND(net_income) AS net_income_usd, ROUND(ending_cash) AS ending_cash_usd,
       ROUND(ebitda - FIRST_VALUE(ebitda) OVER (ORDER BY scenario_id)) AS ebitda_vs_base_usd
FROM t ORDER BY scenario_id;
