-- Business question: Which departments overspent, by quarter?
-- Techniques: two aggregated CTEs joined, calendar dimension, ROLLUP for the yearly total
WITH actual AS (SELECT department_id, month_start, SUM(amount_usd) AS usd FROM fact_operating_expense GROUP BY department_id, month_start),
budget AS (
  SELECT department_id, month_start, SUM(amount_usd) AS usd FROM fact_budget
  WHERE account IN (SELECT DISTINCT account FROM fact_operating_expense) GROUP BY department_id, month_start
)
SELECT d.department_name, COALESCE(CONCAT('Q', c.fiscal_quarter), 'Full year') AS period, ROUND(SUM(b.usd)) AS budget_usd,
       ROUND(SUM(a.usd)) AS actual_usd, ROUND(SUM(a.usd) - SUM(b.usd)) AS overspend_usd
FROM budget b JOIN actual a USING (department_id, month_start)
JOIN dim_department d USING (department_id) JOIN dim_calendar c ON c.date_key = b.month_start
GROUP BY d.department_name, c.fiscal_quarter WITH ROLLUP
HAVING d.department_name IS NOT NULL;
