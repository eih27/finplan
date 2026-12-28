-- Business question: Who are our best customers, and who is slipping away?
-- Techniques: NTILE scoring on recency, frequency and spend; CASE segments; DATEDIFF
WITH c AS (
  SELECT customer_id, DATEDIFF('2011-12-01', MAX(date_key)) AS days_since_order,
         COUNT(DISTINCT invoice_no) AS orders, SUM(amount_usd) AS spend
  FROM v_sales
  WHERE record_class = 'SALE' AND customer_id <> 0 AND is_complete_month
  GROUP BY customer_id
),
scored AS (
  SELECT c.*, NTILE(4) OVER (ORDER BY days_since_order DESC, customer_id) AS recency,
         NTILE(4) OVER (ORDER BY orders, customer_id) AS frequency,
         NTILE(4) OVER (ORDER BY spend, customer_id)  AS monetary
  FROM c
),
labelled AS (
  SELECT scored.*, CASE
    WHEN recency = 4 AND frequency = 4 AND monetary = 4 THEN '1 Champions'
    WHEN recency >= 3 AND monetary >= 3 THEN '2 Loyal, high value'
    WHEN recency <= 2 AND monetary >= 3 THEN '3 High value, at risk'
    WHEN recency >= 3 THEN '4 Active, low value'
    ELSE '5 Lapsed, low value' END AS segment
  FROM scored
)
SELECT segment, COUNT(*) AS customers, ROUND(SUM(spend)) AS spend_usd,
       ROUND(100 * SUM(spend) / SUM(SUM(spend)) OVER (), 1) AS share_pct,
       ROUND(AVG(orders), 1) AS avg_orders, ROUND(AVG(days_since_order)) AS avg_days_since_order
FROM labelled GROUP BY segment ORDER BY segment;
