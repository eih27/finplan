-- Business question: Is growth coming from new customers or from existing ones?
-- Techniques: join to a dimension, CASE. FY2010 is overstated as "new": the data starts there.
SELECT s.fiscal_year,
       CASE WHEN s.customer_id = 0 THEN 'Unidentified'
            WHEN c.first_order >= MAKEDATE(s.fiscal_year - 1, 1) + INTERVAL 11 MONTH THEN 'New this year'
            ELSE 'Returning' END AS customer_type,
       COUNT(DISTINCT NULLIF(s.customer_id, 0)) AS customers, ROUND(SUM(s.amount_usd)) AS net_sales_usd
FROM v_sales s JOIN dim_customer c USING (customer_id)
WHERE s.is_complete_month
GROUP BY s.fiscal_year, customer_type ORDER BY s.fiscal_year, customer_type;
