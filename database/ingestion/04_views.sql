-- Merchandise lines with the attributes most reports need.
CREATE VIEW v_sales AS
SELECT t.raw_id, t.invoice_no, t.date_key, c.month_start, c.fiscal_year, c.fiscal_quarter,
       c.is_complete_month, t.record_class, p.stock_code, p.product_name, p.category,
       t.customer_id, t.country, t.quantity, t.amount_usd
FROM fact_transactions t
JOIN dim_calendar c USING (date_key)
JOIN dim_product p USING (product_key);

-- The one definition of monthly revenue. Every report reads this.
CREATE VIEW v_monthly_revenue AS
SELECT c.month_start, c.fiscal_year, c.fiscal_quarter, c.fiscal_month_no, c.is_complete_month,
  SUM(CASE WHEN t.record_class = 'SALE'       THEN t.amount_usd ELSE 0 END) AS gross_sales,
  SUM(CASE WHEN t.record_class = 'RETURN'     THEN t.amount_usd ELSE 0 END) AS returns_usd,
  SUM(CASE WHEN t.record_class = 'DISCOUNT'   THEN t.amount_usd ELSE 0 END) AS discounts,
  SUM(CASE WHEN t.record_class = 'MANUAL_ADJ' THEN t.amount_usd ELSE 0 END) AS manual_adjustments,
  SUM(CASE WHEN t.record_class = 'SHIPPING'   THEN t.amount_usd ELSE 0 END) AS shipping_income,
  SUM(t.amount_usd) AS net_revenue,
  SUM(CASE WHEN t.record_class = 'SALE' THEN t.quantity ELSE 0 END) AS units_sold,
  COUNT(DISTINCT CASE WHEN t.record_class = 'SALE' THEN t.invoice_no END) AS orders,
  COUNT(DISTINCT CASE WHEN t.record_class = 'SALE' THEN NULLIF(t.customer_id, 0) END) AS active_customers
FROM fact_transactions t
JOIN dim_calendar c USING (date_key)
JOIN dim_record_class k USING (record_class)
WHERE k.in_net_revenue
GROUP BY c.month_start, c.fiscal_year, c.fiscal_quarter, c.fiscal_month_no, c.is_complete_month;
