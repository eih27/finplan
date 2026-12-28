-- Classify every raw row. Written independently of src/data_processing/clean.py so that
-- agreement between the two is real evidence, not a copy checking itself.

CREATE TABLE work_classified (
  raw_id INT PRIMARY KEY, code VARCHAR(20) NOT NULL, record_class VARCHAR(20) NOT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin
WITH
overlap_invoices AS (            -- invoices published in both yearly sheets
  SELECT invoice_no FROM stg_transactions
  GROUP BY invoice_no HAVING COUNT(DISTINCT source_sheet) = 2
),
numbered AS (
  SELECT s.*, UPPER(TRIM(stock_code)) AS code,
         ROW_NUMBER() OVER (
           PARTITION BY source_sheet, invoice_no, stock_code, description, quantity,
                        invoice_ts, unit_price_gbp, customer_id, country
           ORDER BY raw_id) AS copy_no
  FROM stg_transactions s
)
SELECT n.raw_id, n.code,
  CASE
    WHEN o.invoice_no IS NOT NULL AND n.source_sheet = 'Year 2009-2010' THEN 'DUPLICATE_SHEET'
    WHEN n.copy_no > 1              THEN 'DUPLICATE_LINE'
    WHEN n.unit_price_gbp = 0       THEN 'ZERO_PRICE'
    WHEN p.record_class IS NOT NULL THEN p.record_class
    WHEN e.record_class IS NOT NULL THEN e.record_class
    WHEN n.invoice_no LIKE 'C%'     THEN 'RETURN'
    ELSE 'SALE'
  END AS record_class
FROM numbered n
LEFT JOIN overlap_invoices o ON o.invoice_no = n.invoice_no
LEFT JOIN ref_special_code e ON e.match_type = 'EXACT'  AND e.code = n.code
LEFT JOIN ref_special_code p ON p.match_type = 'PREFIX' AND LEFT(n.code, CHAR_LENGTH(p.code)) = p.code;

-- Orders cancelled in full on the same day: pair the nth sale with the nth cancellation.
CREATE TEMPORARY TABLE tmp_reversal AS
WITH lines_ranked AS (
  SELECT s.raw_id, s.customer_id, w.code, s.unit_price_gbp, ABS(s.quantity) AS size,
         DATE(s.invoice_ts) AS day, s.invoice_ts, w.record_class,
         ROW_NUMBER() OVER (
           PARTITION BY s.customer_id, w.code, s.unit_price_gbp, ABS(s.quantity),
                        DATE(s.invoice_ts), w.record_class
           ORDER BY s.invoice_ts, s.raw_id) AS nth
  FROM stg_transactions s JOIN work_classified w USING (raw_id)
  WHERE w.record_class IN ('SALE', 'RETURN') AND s.customer_id IS NOT NULL
)
SELECT a.raw_id AS sale_id, b.raw_id AS cancel_id
FROM (SELECT * FROM lines_ranked WHERE record_class = 'SALE') a
JOIN (SELECT * FROM lines_ranked WHERE record_class = 'RETURN') b
  USING (customer_id, code, unit_price_gbp, size, day, nth)
WHERE b.invoice_ts >= a.invoice_ts;

UPDATE work_classified w JOIN tmp_reversal t ON w.raw_id = t.sale_id   SET w.record_class = 'REVERSED_ORDER';
UPDATE work_classified w JOIN tmp_reversal t ON w.raw_id = t.cancel_id SET w.record_class = 'REVERSED_ORDER';
DROP TEMPORARY TABLE tmp_reversal;

UPDATE work_classified w
JOIN stg_transactions s USING (raw_id)
JOIN ref_linked_correction c ON c.invoice_no = s.invoice_no AND c.code = w.code
SET w.record_class = 'REVERSED_ORDER';
