-- Business question: Which products carry the business, and how concentrated is revenue?
-- Techniques: CTE, RANK, running total, share of total
WITH p AS (
  SELECT stock_code, product_name, category, SUM(amount_usd) AS net_sales,
         SUM(CASE WHEN record_class = 'SALE' THEN quantity ELSE 0 END) AS units
  FROM v_sales WHERE fiscal_year = 2011
  GROUP BY stock_code, product_name, category
)
SELECT RANK() OVER (ORDER BY net_sales DESC) AS revenue_rank, stock_code, product_name, category,
       ROUND(net_sales) AS net_sales_usd, units,
       ROUND(100 * net_sales / SUM(net_sales) OVER (), 2) AS share_pct,
       ROUND(100 * SUM(net_sales) OVER (ORDER BY net_sales DESC, stock_code) / SUM(net_sales) OVER (), 1) AS cumulative_pct
FROM p ORDER BY net_sales DESC, stock_code LIMIT 25;
