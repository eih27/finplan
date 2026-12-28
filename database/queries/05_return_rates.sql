-- Business question: Which products are returned unusually often, relative to their sales?
-- Techniques: HAVING to require meaningful volume, subquery for the company average
SELECT stock_code, product_name,
       ROUND(SUM(CASE WHEN record_class = 'SALE' THEN amount_usd ELSE 0 END)) AS gross_sales_usd,
       ROUND(-SUM(CASE WHEN record_class = 'RETURN' THEN amount_usd ELSE 0 END)) AS returns_usd,
       ROUND(-100 * SUM(CASE WHEN record_class = 'RETURN' THEN amount_usd ELSE 0 END)
             / SUM(CASE WHEN record_class = 'SALE' THEN amount_usd END), 1) AS return_rate_pct,
       (SELECT ROUND(-100 * SUM(returns_usd) / SUM(gross_sales), 1) FROM v_monthly_revenue) AS company_rate_pct
FROM v_sales
GROUP BY stock_code, product_name
HAVING gross_sales_usd > 10000
ORDER BY return_rate_pct DESC LIMIT 20;
