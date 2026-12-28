-- FinPlan schema (MySQL 8+). All money is USD unless a column name says gbp.
-- Rebuilds everything: safe, because every row can be reloaded from the UCI file.
SET FOREIGN_KEY_CHECKS = 0;
DROP VIEW IF EXISTS v_sales, v_monthly_revenue;
DROP TABLE IF EXISTS stg_transactions, ref_special_code, ref_linked_correction, work_classified,
  fact_transactions, transaction_exclusions, fact_financial_actual, fact_operating_expense,
  fact_budget, fact_forecast, fact_scenario, financial_assumption, product_cost,
  dim_calendar, dim_product, dim_customer, dim_department, dim_scenario, dim_record_class;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------- Staging: raw rows exactly as published ----------
-- The binary collation keeps 'abc', 'ABC' and 'abc ' different, as they are in the file.
CREATE TABLE stg_transactions (
  raw_id         INT PRIMARY KEY,
  source_row_id  VARCHAR(12) NOT NULL,
  source_sheet   VARCHAR(20) NOT NULL,
  invoice_no     VARCHAR(12) NOT NULL,
  stock_code     VARCHAR(20) NOT NULL,
  description    VARCHAR(255),
  quantity       INT NOT NULL,
  invoice_ts     DATETIME NOT NULL,
  unit_price_gbp DECIMAL(12,4) NOT NULL,
  customer_id    INT,
  country        VARCHAR(40) NOT NULL,
  KEY (invoice_no)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;

CREATE TABLE ref_special_code (
  code VARCHAR(20) NOT NULL, match_type ENUM('EXACT','PREFIX') NOT NULL,
  record_class VARCHAR(20) NOT NULL, PRIMARY KEY (code, match_type)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;

CREATE TABLE ref_linked_correction (
  invoice_no VARCHAR(12) NOT NULL, code VARCHAR(20) NOT NULL, reason VARCHAR(255) NOT NULL,
  PRIMARY KEY (invoice_no, code)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;

-- ---------- Dimensions ----------
CREATE TABLE dim_calendar (
  date_key DATE PRIMARY KEY, month_start DATE NOT NULL,
  fiscal_year SMALLINT NOT NULL, fiscal_quarter TINYINT NOT NULL, fiscal_month_no TINYINT NOT NULL,
  is_complete_month BOOLEAN NOT NULL, KEY (month_start), KEY (fiscal_year)
);
CREATE TABLE dim_product (
  product_key INT AUTO_INCREMENT PRIMARY KEY, stock_code VARCHAR(20) NOT NULL UNIQUE,
  product_name VARCHAR(255) NOT NULL,
  category VARCHAR(40) NOT NULL COMMENT 'DERIVED from description keywords'
) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;
CREATE TABLE dim_customer (
  customer_id INT PRIMARY KEY COMMENT '0 = sale with no customer number',
  country VARCHAR(40), first_order DATE, last_order DATE
);
CREATE TABLE dim_department (
  department_id TINYINT PRIMARY KEY, department_name VARCHAR(40) NOT NULL UNIQUE
);
CREATE TABLE dim_scenario (
  scenario_id TINYINT PRIMARY KEY, scenario_name VARCHAR(40) NOT NULL UNIQUE, description VARCHAR(255)
);
CREATE TABLE dim_record_class (
  record_class VARCHAR(20) PRIMARY KEY, pnl_line VARCHAR(40) NOT NULL,
  in_net_revenue BOOLEAN NOT NULL, is_included BOOLEAN NOT NULL,
  department_id TINYINT, reason VARCHAR(255),
  FOREIGN KEY (department_id) REFERENCES dim_department(department_id)
);

-- ---------- Facts ----------
CREATE TABLE fact_transactions (
  raw_id INT PRIMARY KEY, invoice_no VARCHAR(12) NOT NULL, invoice_ts DATETIME NOT NULL,
  date_key DATE NOT NULL, record_class VARCHAR(20) NOT NULL,
  product_key INT COMMENT 'NULL for fees, shipping and adjustments',
  customer_id INT NOT NULL, country VARCHAR(40) NOT NULL,
  quantity INT NOT NULL, unit_price_gbp DECIMAL(12,4) NOT NULL, amount_usd DECIMAL(20,8) NOT NULL,
  FOREIGN KEY (date_key) REFERENCES dim_calendar(date_key),
  FOREIGN KEY (record_class) REFERENCES dim_record_class(record_class),
  FOREIGN KEY (product_key) REFERENCES dim_product(product_key),
  FOREIGN KEY (customer_id) REFERENCES dim_customer(customer_id)
);
CREATE TABLE transaction_exclusions (
  raw_id INT PRIMARY KEY, source_row_id VARCHAR(12) NOT NULL, record_class VARCHAR(20) NOT NULL,
  amount_usd DECIMAL(20,8) NOT NULL,
  FOREIGN KEY (record_class) REFERENCES dim_record_class(record_class)
);

-- data_label says where every number came from.
CREATE TABLE financial_assumption (
  assumption_key VARCHAR(60) PRIMARY KEY, value DECIMAL(18,6) NOT NULL, unit VARCHAR(20) NOT NULL,
  data_label ENUM('OBSERVED','SIMULATED','MODELED','FORECAST') NOT NULL, source VARCHAR(255) NOT NULL
);
CREATE TABLE fact_financial_actual (
  month_start DATE NOT NULL, account VARCHAR(60) NOT NULL, amount_usd DECIMAL(20,8) NOT NULL,
  data_label ENUM('OBSERVED','SIMULATED','MODELED','FORECAST') NOT NULL,
  PRIMARY KEY (month_start, account, data_label)
);
CREATE TABLE fact_operating_expense (
  month_start DATE NOT NULL, department_id TINYINT NOT NULL, account VARCHAR(60) NOT NULL,
  cost_behavior ENUM('FIXED','VARIABLE') NOT NULL, amount_usd DECIMAL(20,8) NOT NULL,
  data_label ENUM('OBSERVED','SIMULATED','MODELED','FORECAST') NOT NULL,
  PRIMARY KEY (month_start, department_id, account, data_label),
  FOREIGN KEY (department_id) REFERENCES dim_department(department_id)
);
-- The tables below are filled by src/load_finance.py.
CREATE TABLE fact_budget (
  month_start DATE NOT NULL, scenario_id TINYINT NOT NULL, department_id TINYINT NOT NULL,
  account VARCHAR(60) NOT NULL, amount_usd DECIMAL(20,8) NOT NULL,
  PRIMARY KEY (month_start, scenario_id, department_id, account),
  FOREIGN KEY (scenario_id) REFERENCES dim_scenario(scenario_id),
  FOREIGN KEY (department_id) REFERENCES dim_department(department_id)
);
CREATE TABLE fact_forecast (
  month_start DATE NOT NULL, origin_month DATE NOT NULL COMMENT 'last actual month the model saw',
  account VARCHAR(60) NOT NULL, method VARCHAR(40) NOT NULL,
  amount_usd DECIMAL(20,8) NOT NULL, lower_usd DECIMAL(20,8), upper_usd DECIMAL(20,8),
  PRIMARY KEY (month_start, origin_month, account, method)
);
CREATE TABLE fact_scenario (
  month_start DATE NOT NULL, scenario_id TINYINT NOT NULL, account VARCHAR(60) NOT NULL,
  amount_usd DECIMAL(20,8) NOT NULL,
  PRIMARY KEY (month_start, scenario_id, account),
  FOREIGN KEY (scenario_id) REFERENCES dim_scenario(scenario_id)
);
-- SIMULATED: the dataset has no product costs.
CREATE TABLE product_cost (
  product_key INT NOT NULL, fiscal_year SMALLINT NOT NULL,
  list_price_usd DECIMAL(20,8) NOT NULL, unit_cost_usd DECIMAL(20,8) NOT NULL,
  PRIMARY KEY (product_key, fiscal_year),
  FOREIGN KEY (product_key) REFERENCES dim_product(product_key)
);
