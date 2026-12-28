-- Business question: Where does revenue come from, and which markets are growing?
-- Techniques: conditional aggregation, window share, NULLIF
SELECT country,
       ROUND(SUM(CASE WHEN fiscal_year = 2010 THEN amount_usd ELSE 0 END)) AS fy2010_usd,
       ROUND(SUM(CASE WHEN fiscal_year = 2011 THEN amount_usd ELSE 0 END)) AS fy2011_usd,
       ROUND(100 * (SUM(CASE WHEN fiscal_year = 2011 THEN amount_usd ELSE 0 END)
             / NULLIF(SUM(CASE WHEN fiscal_year = 2010 THEN amount_usd ELSE 0 END), 0) - 1), 1) AS growth_pct,
       ROUND(100 * SUM(amount_usd) / SUM(SUM(amount_usd)) OVER (), 1) AS share_pct
FROM v_sales WHERE is_complete_month
GROUP BY country ORDER BY fy2011_usd DESC LIMIT 15;
