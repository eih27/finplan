-- Business question: Which valuable FY2010 customers bought nothing in FY2011?
-- Techniques: NOT EXISTS correlated subquery
SELECT s.customer_id, c.country, ROUND(SUM(s.amount_usd)) AS fy2010_net_sales_usd, c.last_order
FROM v_sales s JOIN dim_customer c USING (customer_id)
WHERE s.fiscal_year = 2010 AND s.customer_id <> 0
  AND NOT EXISTS (SELECT 1 FROM fact_transactions t
                  WHERE t.customer_id = s.customer_id AND t.record_class = 'SALE'
                    AND t.date_key BETWEEN '2010-12-01' AND '2011-11-30')
GROUP BY s.customer_id, c.country, c.last_order
ORDER BY fy2010_net_sales_usd DESC LIMIT 20;
