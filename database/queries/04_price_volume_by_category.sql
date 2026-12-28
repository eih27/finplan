-- Business question: Did each category grow because we sold more, or because prices moved?
-- Techniques: conditional aggregation, CTE. volume_effect + price_effect = total_change exactly.
-- Note: average price here also moves when the product mix inside a category changes.
WITH y AS (
  SELECT category,
    SUM(CASE WHEN fiscal_year = 2010 THEN quantity END)   AS q0,
    SUM(CASE WHEN fiscal_year = 2011 THEN quantity END)   AS q1,
    SUM(CASE WHEN fiscal_year = 2010 THEN amount_usd END) AS r0,
    SUM(CASE WHEN fiscal_year = 2011 THEN amount_usd END) AS r1
  FROM v_sales WHERE record_class = 'SALE' AND is_complete_month
  GROUP BY category
)
SELECT category, ROUND(r0) AS fy2010_usd, ROUND(r1) AS fy2011_usd, ROUND(r1 - r0) AS total_change_usd,
       ROUND((q1 - q0) * r0 / q0) AS volume_effect_usd,
       ROUND((r1 / q1 - r0 / q0) * q1) AS price_effect_usd,
       ROUND(100 * (r1 / r0 - 1), 1) AS growth_pct
FROM y ORDER BY total_change_usd DESC;
