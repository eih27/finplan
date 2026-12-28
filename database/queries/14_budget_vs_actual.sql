-- Business question: Where did FY2011 land against budget, line by line?
-- Techniques: UNION ALL into one shape, conditional aggregation, CASE for favorable or unfavorable
WITH a AS (
  SELECT CASE WHEN account IN ('Discounts', 'Manual adjustments') THEN 'Discounts and manual adjustments' ELSE account END AS account,
         month_start, amount_usd, CASE WHEN data_label = 'OBSERVED' THEN 1 ELSE -1 END AS profit_sign FROM fact_financial_actual
  UNION ALL SELECT account, month_start, amount_usd, -1 FROM fact_operating_expense
),
actual AS (
  SELECT account, MAX(profit_sign) AS profit_sign, SUM(amount_usd) AS actual_usd
  FROM a WHERE month_start BETWEEN '2010-12-01' AND '2011-11-01' GROUP BY account
),
budget AS (SELECT account, SUM(amount_usd) AS budget_usd FROM fact_budget WHERE scenario_id = 1 GROUP BY account)
SELECT b.account, ROUND(b.budget_usd) AS budget_usd, ROUND(COALESCE(a.actual_usd, 0)) AS actual_usd,
       ROUND(COALESCE(a.actual_usd, 0) - b.budget_usd) AS variance_usd,
       ROUND(100 * (COALESCE(a.actual_usd, 0) - b.budget_usd) / NULLIF(ABS(b.budget_usd), 0), 1) AS variance_pct,
       CASE WHEN ABS(COALESCE(a.actual_usd, 0) - b.budget_usd) < 0.5 THEN 'On budget'
            WHEN (COALESCE(a.actual_usd, 0) - b.budget_usd) * a.profit_sign > 0 THEN 'Favorable' ELSE 'Unfavorable' END AS result
FROM budget b LEFT JOIN actual a USING (account)
ORDER BY ABS(COALESCE(a.actual_usd, 0) - b.budget_usd) DESC;
