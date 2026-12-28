-- Build dimensions and facts from the classified rows.
SET SESSION cte_max_recursion_depth = 2000;

INSERT INTO dim_calendar
WITH RECURSIVE days AS (
  SELECT DATE('2009-12-01') AS d
  UNION ALL SELECT d + INTERVAL 1 DAY FROM days WHERE d < '2011-12-31'
)
SELECT d, DATE_FORMAT(d, '%Y-%m-01'),
       YEAR(d + INTERVAL 1 MONTH),                    -- Dec 2009 belongs to FY2010
       FLOOR((MONTH(d) % 12) / 3) + 1,
       MONTH(d) % 12 + 1,
       d <= '2011-11-30'
FROM days;

INSERT INTO dim_customer
SELECT customer_id, country, first_order, last_order FROM (
  SELECT COALESCE(s.customer_id, 0) AS customer_id,
         CASE WHEN s.customer_id IS NULL THEN 'Unidentified' ELSE s.country END AS country,
         -- Order dates look at sales only: a late return is not an order.
         DATE(MIN(CASE WHEN c.record_class = 'SALE' THEN s.invoice_ts END) OVER w) AS first_order,
         DATE(MAX(CASE WHEN c.record_class = 'SALE' THEN s.invoice_ts END) OVER w) AS last_order,
         ROW_NUMBER() OVER (PARTITION BY COALESCE(s.customer_id, 0)
                            ORDER BY s.invoice_ts DESC, s.raw_id DESC) AS rn
  FROM stg_transactions s
  JOIN work_classified c USING (raw_id)
  JOIN dim_record_class k ON k.record_class = c.record_class COLLATE utf8mb4_0900_ai_ci AND k.is_included
  WINDOW w AS (PARTITION BY COALESCE(s.customer_id, 0))
) latest WHERE rn = 1;

INSERT INTO fact_transactions
SELECT s.raw_id, s.invoice_no, s.invoice_ts, DATE(s.invoice_ts), c.record_class,
       CASE WHEN c.record_class IN ('SALE', 'RETURN') THEN p.product_key END,
       COALESCE(s.customer_id, 0), s.country, s.quantity, s.unit_price_gbp,
       s.quantity * s.unit_price_gbp * fx.value
FROM stg_transactions s
JOIN work_classified c USING (raw_id)
JOIN dim_record_class k ON k.record_class = c.record_class COLLATE utf8mb4_0900_ai_ci AND k.is_included
LEFT JOIN dim_product p ON p.stock_code = c.code
CROSS JOIN (SELECT value FROM financial_assumption WHERE assumption_key = 'gbp_usd_rate') fx;

INSERT INTO transaction_exclusions
SELECT s.raw_id, s.source_row_id, c.record_class, s.quantity * s.unit_price_gbp * fx.value
FROM stg_transactions s
JOIN work_classified c USING (raw_id)
JOIN dim_record_class k ON k.record_class = c.record_class COLLATE utf8mb4_0900_ai_ci AND NOT k.is_included
CROSS JOIN (SELECT value FROM financial_assumption WHERE assumption_key = 'gbp_usd_rate') fx;

DROP TABLE work_classified;

-- Observed revenue lines by month
INSERT INTO fact_financial_actual
SELECT c.month_start, k.pnl_line, SUM(t.amount_usd), 'OBSERVED'
FROM fact_transactions t JOIN dim_calendar c USING (date_key) JOIN dim_record_class k USING (record_class)
WHERE k.in_net_revenue GROUP BY c.month_start, k.pnl_line;

-- Observed operating costs. Stored as positive costs, so the sign flips here.
INSERT INTO fact_operating_expense
SELECT c.month_start, k.department_id, k.pnl_line, 'VARIABLE', -SUM(t.amount_usd), 'OBSERVED'
FROM fact_transactions t JOIN dim_calendar c USING (date_key) JOIN dim_record_class k USING (record_class)
WHERE NOT k.in_net_revenue GROUP BY c.month_start, k.department_id, k.pnl_line;
