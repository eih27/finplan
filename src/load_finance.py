"""Write modeled actuals, budget, forecasts and scenarios to MySQL:  python -m src.load_finance

Safe to run again: it replaces everything except the observed data loaded in Phase 1.
"""
from __future__ import annotations

import pandas as pd
from sqlalchemy import Connection

from src.budgeting.plan import budget_2011
from src.config import engine
from src.financial_modeling.drivers import YEARS, assumptions, product_costs
from src.financial_modeling.engine import OPEX
from src.financial_modeling.history import actuals
from src.forecasting.rolling import backtest, best_method, sales_forecast
from src.reporting.excel_model import title
from src.scenario_planning.scenarios import named

REVENUE = ["gross_sales", "returns", "discounts", "shipping_income"]
SCENARIO_LINES = ["net_revenue", "cogs", "gross_profit", "opex", "ebitda", "depreciation", "interest", "tax", "net_income", "cfo", "cash"]


def _long(s: pd.DataFrame, cols: list[str], fy: int) -> pd.DataFrame:
    t = s[cols].copy()
    t.index = pd.date_range(f"{fy - 1}-12-01", periods=12, freq="MS").rename("month_start")
    return t.melt(ignore_index=False, var_name="key", value_name="amount_usd").reset_index().assign(
        account=lambda d: d["key"].map(title))


def _flatten(prefix: str, node) -> list[tuple[str, float]]:
    if isinstance(node, dict):
        return [x for k, v in node.items() for x in _flatten(f"{prefix}.{k}", v)]
    if isinstance(node, list):
        return [x for i, v in enumerate(node, 1) for x in _flatten(f"{prefix}.{i}", v)]
    return [(prefix, float(node))] if isinstance(node, (int, float)) else []


def load(conn: Connection) -> dict[str, int]:
    def put(table: str, df: pd.DataFrame) -> int:
        df.to_sql(table, conn, if_exists="append", index=False, chunksize=2000, method="multi")
        return len(df)

    dept = pd.read_sql("SELECT department_name, department_id FROM dim_department", conn).set_index("department_name")["department_id"]
    scen = pd.read_sql("SELECT scenario_name, scenario_id FROM dim_scenario", conn).set_index("scenario_name")["scenario_id"]
    prod = pd.read_sql("SELECT stock_code, product_key FROM dim_product", conn).set_index("stock_code")["product_key"]
    for sql in ("DELETE FROM fact_financial_actual WHERE data_label <> 'OBSERVED'",
                "DELETE FROM fact_operating_expense WHERE data_label <> 'OBSERVED'", "DELETE FROM fact_budget",
                "DELETE FROM fact_forecast", "DELETE FROM fact_scenario", "DELETE FROM product_cost",
                "DELETE FROM financial_assumption WHERE assumption_key <> 'gbp_usd_rate'"):
        conn.exec_driver_sql(sql)
    n = {}

    costs = pd.concat([_long(actuals(y), [k for k, v in OPEX.items() if v[2] == "SIMULATED"], y) for y in YEARS])
    n["fact_operating_expense"] = put("fact_operating_expense", costs.assign(
        department_id=costs["key"].map(lambda k: dept[OPEX[k][0]]), cost_behavior=costs["key"].map(lambda k: OPEX[k][1]),
        data_label="SIMULATED").drop(columns="key"))
    n["fact_financial_actual"] = put("fact_financial_actual", pd.concat(
        [_long(actuals(y), ["cogs", "depreciation", "interest", "tax"], y) for y in YEARS]).assign(data_label="MODELED").drop(columns="key"))

    b = _long(budget_2011().statements, [*REVENUE, "cogs", *OPEX], 2011)
    owner = lambda k: OPEX[k][0] if k in OPEX else "Operations" if k == "cogs" else "Sales"
    n["fact_budget"] = put("fact_budget", b.assign(scenario_id=int(scen["Base"]), department_id=b["key"].map(lambda k: dept[owner(k)])).drop(columns="key"))

    bt = backtest().rename(columns={"month": "month_start", "origin": "origin_month", "forecast": "amount_usd"})
    now = sales_forecast().rename_axis("month_start").reset_index().rename(columns={"forecast": "amount_usd", "lower": "lower_usd", "upper": "upper_usd"})
    now = now.assign(method=best_method(), origin_month=pd.Timestamp("2011-11-01"))
    n["fact_forecast"] = sum(put("fact_forecast", d[[c for c in ("month_start", "origin_month", "method", "amount_usd", "lower_usd", "upper_usd") if c in d]]
                                 .assign(account=title("gross_sales"))) for d in (bt, now))
    n["fact_scenario"] = put("fact_scenario", pd.concat(
        [_long(named(s).statements, SCENARIO_LINES, 2012).assign(scenario_id=int(scen[s])) for s in assumptions()["scenarios"]]).drop(columns="key"))

    c = product_costs().reset_index()
    n["product_cost"] = put("product_cost", pd.concat([pd.DataFrame({
        "product_key": c["code"].map(prod), "fiscal_year": y, "list_price_usd": c["list_price"], "unit_cost_usd": c[y]}) for y in YEARS]))
    rows = _flatten("", assumptions())
    n["financial_assumption"] = put("financial_assumption", pd.DataFrame(rows, columns=["assumption_key", "value"]).assign(
        assumption_key=lambda d: d["assumption_key"].str.lstrip("."), unit="see name", data_label="SIMULATED", source="config/assumptions.yaml"))
    return n


if __name__ == "__main__":
    with engine().begin() as connection:
        for table, count in load(connection).items():
            print(f"  {table:<26}{count:>7,} rows")
