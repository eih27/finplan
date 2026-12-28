-- Business question: How exposed is FY2011 revenue to losing a few big customers?
-- Techniques: ROW_NUMBER, scalar subquery, CASE buckets
WITH ranked AS (
  SELECT customer_id, SUM(amount_usd) AS net_sales,
         ROW_NUMBER() OVER (ORDER BY SUM(amount_usd) DESC, customer_id) AS position
  FROM v_sales WHERE customer_id <> 0 AND fiscal_year = 2011
  GROUP BY customer_id
)
SELECT CASE WHEN position = 1 THEN 'a. Largest customer' WHEN position <= 10 THEN 'b. Customers 2-10'
            WHEN position <= 50 THEN 'c. Customers 11-50' ELSE 'd. All others' END AS customer_group,
       COUNT(*) AS customers, ROUND(SUM(net_sales)) AS net_sales_usd,
       ROUND(100 * SUM(net_sales) / (SELECT SUM(net_sales) FROM ranked), 1) AS share_of_identified_pct
FROM ranked GROUP BY customer_group ORDER BY customer_group;
