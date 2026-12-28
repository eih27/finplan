-- Bulk-load the untouched raw rows. {csv_path} is filled in by build_database.py.
LOAD DATA LOCAL INFILE '{csv_path}' INTO TABLE stg_transactions
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
LINES TERMINATED BY '\n' IGNORE 1 LINES
(raw_id, source_row_id, source_sheet, invoice_no, stock_code, description,
 quantity, invoice_ts, unit_price_gbp, customer_id, country);
