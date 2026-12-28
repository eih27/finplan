-- Business question: What are the headline commercial KPIs for each full fiscal year?
-- Techniques: GROUP BY, aggregate arithmetic, JOIN to a subquery
SELECT r.fiscal_year,
       ROUND(SUM(r.gross_sales)) AS gross_sales_usd,
       ROUND(SUM(r.net_revenue)) AS net_revenue_usd,
       ROUND(-100 * SUM(r.returns_usd) / SUM(r.gross_sales), 2) AS returns_pct_of_sales,
       SUM(r.units_sold) AS units_sold,
       ROUND(SUM(r.gross_sales) / SUM(r.units_sold), 3) AS avg_selling_price_usd,
       SUM(r.orders) AS orders,
       ROUND(SUM(r.gross_sales) / SUM(r.orders), 2) AS avg_order_value_usd,
       MAX(c.customers) AS identified_customers
FROM v_monthly_revenue r
JOIN (SELECT fiscal_year, COUNT(DISTINCT customer_id) AS customers
      FROM v_sales WHERE record_class = 'SALE' AND customer_id <> 0 AND is_complete_month
      GROUP BY fiscal_year) c USING (fiscal_year)
WHERE r.is_complete_month
GROUP BY r.fiscal_year ORDER BY r.fiscal_year;
