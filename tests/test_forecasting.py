"""Forecast methods, backtest and overrides."""
import numpy as np
import pytest

from src.financial_modeling.engine import integrity_checks
from src.financial_modeling.history import opening_for
from src.forecasting.models import METHODS, forecast
from src.forecasting.rolling import accuracy, backtest, best_method, forecast_plan, history, sales_forecast

pytestmark = pytest.mark.usefixtures("classified")


def test_seasonal_naive_repeats_last_year():
    assert forecast("Seasonal naive", np.arange(24.0), 12).tolist() == list(range(12, 24))


def test_trend_method_scales_by_recent_growth():
    y = np.concatenate([np.full(12, 100.0), np.full(12, 110.0)])
    assert forecast("Seasonal naive + trend", y, 12) == pytest.approx(np.full(12, 121.0))


def test_holt_winters_continues_a_stable_season():
    season = 100 + 50 * np.sin(np.arange(12))
    assert forecast("Holt-Winters (seeded)", np.tile(season, 2), 12) == pytest.approx(season)


@pytest.mark.parametrize("name", METHODS)
def test_methods_return_usable_numbers_and_refuse_short_history(name):
    f = forecast(name, history(), 12)
    assert len(f) == 12 and np.isfinite(f).all() and (f >= 0).all()
    with pytest.raises(ValueError):
        forecast(name, np.ones(6), 12)


def test_backtest_never_sees_the_future():
    bt = backtest()
    assert (bt["month"] > bt["origin"]).all()
    y = history()
    for name, (_, need) in METHODS.items():         # rebuilding from only the visible months gives the same numbers
        row = bt[(bt["method"] == name) & (bt["history"] == max(need, 15))]
        visible = y[y.index <= row["origin"].iloc[0]]
        assert row["forecast"].to_numpy() == pytest.approx(forecast(name, visible, len(row)))


def test_accuracy_measures_match_their_definitions():
    name = best_method()
    e = backtest().query("method == @name")
    s = accuracy()["all"].loc[name]
    assert s["WAPE"] == pytest.approx((e["forecast"] - e["actual"]).abs().sum() / e["actual"].sum())
    assert s["RMSE"] >= s["MAE"] and s["WAPE"] == accuracy()["all"]["WAPE"].min()


def test_history_leaves_out_partial_december():
    assert len(history()) == 24 and str(history().index[-1].date()) == "2011-11-01"


def test_forecast_rolls_forward():
    assert str(sales_forecast(18).index[0].date()) == "2011-06-01"


def test_override_changes_only_that_month():
    base, new = forecast_plan().statements, forecast_plan({3: 1_000_000}).statements
    assert new.at[3, "gross_sales"] == pytest.approx(1_000_000)
    assert new["gross_sales"].drop(3).to_numpy() == pytest.approx(base["gross_sales"].drop(3).to_numpy())
    assert integrity_checks(new, opening_for(2012))["passed"].all()
