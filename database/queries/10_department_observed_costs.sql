-- Business question: Which operating costs can we actually see in the data, and who owns them?
-- Techniques: LEFT JOIN so departments with no observed cost still appear, COALESCE
SELECT d.department_name, COALESCE(e.account, '(none observed: simulated in Phase 2)') AS account,
       ROUND(COALESCE(SUM(CASE WHEN c.fiscal_year = 2010 THEN e.amount_usd END), 0)) AS fy2010_usd,
       ROUND(COALESCE(SUM(CASE WHEN c.fiscal_year = 2011 THEN e.amount_usd END), 0)) AS fy2011_usd
FROM dim_department d
LEFT JOIN fact_operating_expense e ON e.department_id = d.department_id AND e.data_label = 'OBSERVED'
LEFT JOIN dim_calendar c ON c.date_key = e.month_start
GROUP BY d.department_id, d.department_name, e.account ORDER BY d.department_id, e.account;
