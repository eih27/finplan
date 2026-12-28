-- Business question: How is net revenue moving month to month and against last year?
-- Techniques: view, CTE, LAG window function, NULLIF to guard against zero revenue
WITH m AS (
  SELECT month_start, fiscal_year, net_revenue,
         LAG(net_revenue, 1)  OVER (ORDER BY month_start) AS prior_month,
         LAG(net_revenue, 12) OVER (ORDER BY month_start) AS prior_year
  FROM v_monthly_revenue WHERE is_complete_month
)
SELECT month_start, fiscal_year, ROUND(net_revenue) AS net_revenue_usd,
       ROUND(100 * (net_revenue / NULLIF(prior_month, 0) - 1), 1) AS mom_pct,
       ROUND(100 * (net_revenue / NULLIF(prior_year, 0) - 1), 1)  AS yoy_pct,
       ROUND(SUM(net_revenue) OVER (PARTITION BY fiscal_year ORDER BY month_start)) AS fiscal_ytd_usd
FROM m ORDER BY month_start;
