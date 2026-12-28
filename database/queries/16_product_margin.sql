-- Business question: Which big FY2011 products earn a below-average gross margin?
-- Techniques: join to simulated cost, CTE, window average. Unit costs are SIMULATED.
WITH p AS (
  SELECT s.stock_code, s.product_name, s.category, SUM(s.amount_usd) AS net_sales,
         SUM(s.quantity * c.unit_cost_usd * CASE WHEN s.record_class = 'RETURN' THEN r.value ELSE 1 END) AS cogs
  FROM v_sales s JOIN dim_product d ON d.stock_code = s.stock_code
  JOIN product_cost c ON c.product_key = d.product_key AND c.fiscal_year = s.fiscal_year
  CROSS JOIN (SELECT value FROM financial_assumption WHERE assumption_key = 'returned_goods_resalable') r
  WHERE s.fiscal_year = 2011 GROUP BY s.stock_code, s.product_name, s.category
),
m AS (SELECT p.*, 100 * (net_sales - cogs) / NULLIF(net_sales, 0) AS margin_pct,
             100 * (SUM(net_sales) OVER () - SUM(cogs) OVER ()) / SUM(net_sales) OVER () AS company_pct FROM p)
SELECT stock_code, product_name, category, ROUND(net_sales) AS net_sales_usd, ROUND(net_sales - cogs) AS gross_margin_usd,
       ROUND(margin_pct, 1) AS margin_pct, ROUND(company_pct, 1) AS company_pct
FROM m WHERE net_sales > 15000 AND margin_pct < company_pct ORDER BY margin_pct LIMIT 20;
