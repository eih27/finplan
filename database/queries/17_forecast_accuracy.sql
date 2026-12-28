-- Business question: Which forecasting method has been most accurate on months it had not seen?
-- Techniques: join forecasts to later actuals, WAPE and bias, RANK. SARIMA is left out: it was tested on fewer months.
WITH actual AS (SELECT month_start, amount_usd FROM fact_financial_actual WHERE account = 'Gross merchandise sales')
SELECT RANK() OVER (ORDER BY SUM(ABS(f.amount_usd - a.amount_usd)) / SUM(a.amount_usd)) AS accuracy_rank, f.method,
       COUNT(*) AS forecasts, ROUND(AVG(ABS(f.amount_usd - a.amount_usd))) AS mae_usd,
       ROUND(100 * SUM(ABS(f.amount_usd - a.amount_usd)) / SUM(a.amount_usd), 1) AS wape_pct,
       ROUND(100 * SUM(f.amount_usd - a.amount_usd) / SUM(a.amount_usd), 1) AS bias_pct
FROM fact_forecast f JOIN actual a USING (month_start)
WHERE f.month_start <= '2011-11-01' AND f.method NOT LIKE 'SARIMA%'
GROUP BY f.method ORDER BY accuracy_rank;
