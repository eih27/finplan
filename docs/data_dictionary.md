# Data dictionary

```mermaid
erDiagram
  dim_calendar ||--o{ fact_transactions : date_key
  dim_product |o--o{ fact_transactions : product_key
  dim_customer ||--o{ fact_transactions : customer_id
  dim_record_class ||--o{ fact_transactions : record_class
  dim_record_class ||--o{ transaction_exclusions : record_class
  dim_department |o--o{ dim_record_class : department_id
  dim_department ||--o{ fact_operating_expense : department_id
  dim_department ||--o{ fact_budget : department_id
  dim_scenario ||--o{ fact_budget : scenario_id
  dim_scenario ||--o{ fact_scenario : scenario_id
  dim_product ||--o{ product_cost : product_key
```

| Table | One row is | Key columns |
|---|---|---|
| `stg_transactions` | One raw spreadsheet row, unchanged | `source_row_id` = sheet letter + Excel row, e.g. `B1024` |
| `fact_transactions` | One row that counts in the financials | `record_class`, `quantity`, `unit_price_gbp`, `amount_usd` |
| `transaction_exclusions` | One row left out | `record_class` gives the reason |
| `dim_record_class` | One rule outcome | `pnl_line`, `in_net_revenue`, `is_included` |
| `dim_calendar` | One day | `fiscal_year`, `fiscal_quarter`, `is_complete_month` |
| `dim_product` | One product code | `category` is derived |
| `dim_customer` | One customer; 0 = unidentified | `first_order`, `last_order` count sales only |
| `dim_department`, `dim_scenario` | One department or scenario | |
| `financial_assumption` | One assumption | `value`, `unit`, `data_label`, `source` |
| `fact_financial_actual` | Month and account | Revenue lines are OBSERVED; COGS, depreciation, interest and tax are MODELED |
| `fact_operating_expense` | Month, department, account | Costs are positive numbers. `data_label` separates OBSERVED from SIMULATED |
| `fact_budget` | Month, department, account | FY2011 budget |
| `fact_forecast` | Forecast month, origin month, method | Every backtest forecast, plus FY2012 with a low and high range |
| `fact_scenario` | Month, scenario, account | FY2012 under Base, Upside and Downside |
| `product_cost` | Product and year | SIMULATED unit cost and list price |

| View | Use it for |
|---|---|
| `v_monthly_revenue` | The one definition of monthly revenue |
| `v_sales` | Merchandise lines with product, category and calendar |

**Net revenue** = sales + returns + discounts + manual adjustments + shipping income (returns and discounts are negative).
