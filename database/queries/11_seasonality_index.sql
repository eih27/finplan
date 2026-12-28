-- Business question: Which months run above or below an average month? (100 = average)
-- Techniques: AVG as a window function, DATE functions
WITH m AS (
  SELECT month_start, fiscal_month_no, fiscal_year,
         100 * net_revenue / AVG(net_revenue) OVER (PARTITION BY fiscal_year) AS idx
  FROM v_monthly_revenue WHERE is_complete_month
)
SELECT DATE_FORMAT(MIN(month_start), '%b') AS month_name,
       ROUND(MAX(CASE WHEN fiscal_year = 2010 THEN idx END)) AS fy2010_index,
       ROUND(MAX(CASE WHEN fiscal_year = 2011 THEN idx END)) AS fy2011_index,
       ROUND(AVG(idx)) AS average_index
FROM m GROUP BY fiscal_month_no ORDER BY fiscal_month_no;
