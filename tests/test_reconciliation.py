"""Raw file = Python = SQL, on the full dataset."""
import pandas as pd
import pytest

from src.data_processing.extract import RAW_PARQUET
from src.reporting_queries import FOLDER, run_query

CENT = 0.01


def test_every_raw_row_is_kept_exactly_once(classified):
    raw = pd.read_parquet(RAW_PARQUET, columns=["source_row_id", "quantity", "unit_price"])
    assert len(raw) == len(classified) == classified["source_row_id"].nunique()
    assert classified["amount_gbp"].sum() == pytest.approx((raw["quantity"] * raw["unit_price"]).sum(), abs=CENT)


def test_sql_classifies_every_row_like_python(db, classified):
    sql = pd.read_sql("SELECT raw_id, record_class AS sql_class FROM fact_transactions "
                      "UNION ALL SELECT raw_id, record_class FROM transaction_exclusions", db)
    both = classified[["raw_id", "record_class"]].merge(sql, on="raw_id", how="outer")
    assert len(both) == len(classified)
    assert (both["record_class"] == both["sql_class"]).all()


def test_monthly_net_revenue_matches(db, classified):
    lines = ["SALE", "RETURN", "SHIPPING", "DISCOUNT", "MANUAL_ADJ"]
    py = classified[classified["record_class"].isin(lines)].groupby("month")["amount_usd"].sum()
    sql = pd.read_sql("SELECT month_start, net_revenue FROM v_monthly_revenue", db, parse_dates=["month_start"])
    sql = sql.set_index("month_start")["net_revenue"].astype(float)
    assert len(py) == len(sql) == 25
    assert (py - sql).abs().max() < CENT


def test_monthly_statement_lines_add_up_to_net_revenue(db):
    gap = pd.read_sql("""SELECT MAX(ABS(a.total - r.net_revenue)) AS gap
        FROM (SELECT month_start, SUM(amount_usd) AS total FROM fact_financial_actual
              WHERE data_label = 'OBSERVED' GROUP BY month_start) a
        JOIN v_monthly_revenue r USING (month_start)""", db)["gap"].item()
    assert float(gap) < CENT


def test_observed_costs_match_transactions(db):
    a = pd.read_sql("SELECT SUM(amount_usd) AS x FROM fact_operating_expense WHERE data_label = 'OBSERVED'", db)["x"].item()
    b = pd.read_sql("SELECT -SUM(t.amount_usd) AS x FROM fact_transactions t "
                    "JOIN dim_record_class k USING (record_class) WHERE NOT k.in_net_revenue", db)["x"].item()
    assert float(a) == pytest.approx(float(b), abs=CENT)


def test_calendar_has_two_full_fiscal_years(db):
    n = pd.read_sql("SELECT fiscal_year, COUNT(DISTINCT month_start) AS m FROM dim_calendar "
                    "WHERE is_complete_month GROUP BY fiscal_year", db)
    assert n.set_index("fiscal_year")["m"].to_dict() == {2010: 12, 2011: 12}


def test_every_merchandise_line_has_a_product(db):
    n = pd.read_sql("SELECT COUNT(*) AS n FROM fact_transactions "
                    "WHERE record_class IN ('SALE','RETURN') AND product_key IS NULL", db)["n"].item()
    assert n == 0


@pytest.mark.parametrize("name", sorted(p.stem for p in FOLDER.glob("*.sql")))
def test_library_query_runs(db, name):
    assert not run_query(name, db).empty


def test_price_and_volume_effects_reconcile(db):
    t = run_query("04", db).drop(columns="category").astype(float)
    # each column is rounded to whole dollars, so allow $1.50
    assert (t["volume_effect_usd"] + t["price_effect_usd"] - t["total_change_usd"]).abs().max() <= 1.5


def test_lapsed_customers_really_lapsed(db):
    assert (pd.to_datetime(run_query("12", db)["last_order"]) < "2010-12-01").all()
