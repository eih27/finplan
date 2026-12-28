"""Rolling 12-month forecast: backtest, choose a method, forecast, then rebuild the full plan."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.budgeting.plan import Plan, build_plan, ratios
from src.data_processing.clean import load_classified
from src.financial_modeling.drivers import MONTHS, assumptions, observed_year
from src.financial_modeling.engine import OPEX
from src.financial_modeling.history import actuals, opening_for
from src.forecasting.models import METHODS, forecast

FIRST_ORIGIN = 12        # months of history before the first test forecast


@lru_cache
def history() -> pd.Series:
    """24 complete months of observed gross sales. The nine days of December 2011 are left out."""
    y = pd.concat([observed_year(fy).sales.sum(axis=1) for fy in (2010, 2011)], ignore_index=True)
    y.index = pd.date_range("2009-12-01", periods=24, freq="MS")
    return y


@lru_cache
def backtest() -> pd.DataFrame:
    """At each month end, forecast every later month we know, using only the data up to that month end."""
    y, rows = history(), []
    for n in range(FIRST_ORIGIN, len(y)):
        for name, (_, need) in METHODS.items():
            if n >= need:
                f = forecast(name, y.iloc[:n], len(y) - n)
                rows += [{"method": name, "history": n, "origin": y.index[n - 1], "month": y.index[n + i],
                          "horizon": i + 1, "actual": y.iloc[n + i], "forecast": f[i]} for i in range(len(f))]
    out = pd.DataFrame(rows)
    out["error"] = out["forecast"] - out["actual"]
    return out


def score(bt: pd.DataFrame) -> pd.DataFrame:
    g = bt.groupby("method")
    out = pd.DataFrame({
        "forecasts": g.size(), "MAE": g["error"].apply(lambda e: e.abs().mean()),
        "RMSE": g["error"].apply(lambda e: (e ** 2).mean() ** 0.5),
        "WAPE": g["error"].apply(lambda e: e.abs().sum()) / g["actual"].sum(),
        "bias": g["error"].sum() / g["actual"].sum()})       # positive = forecasts too high
    return out.reindex([m for m in METHODS if m in out.index]).sort_values("WAPE", kind="stable")


def accuracy() -> dict[str, pd.DataFrame]:
    """`all`: every origin, for methods that can run at all of them (used to choose).
    `late`: only origins with 18+ months of history, so SARIMA can be compared like for like."""
    bt = backtest()
    everywhere = [m for m, (_, need) in METHODS.items() if need <= FIRST_ORIGIN]
    return {"all": score(bt[bt["method"].isin(everywhere)]), "late": score(bt[bt["history"] >= 18]),
            "next_month": score(bt[bt["method"].isin(everywhere) & (bt["horizon"] == 1)])}


def best_method() -> str:
    return accuracy()["all"].index[0]


def error_range(method: str, coverage: float = 0.80) -> tuple[float, float]:
    """Low and high multipliers from the method's own backtest misses. Rough: all tests fall in one year."""
    bt = backtest().query("method == @method")
    ratio, tail = bt["actual"] / bt["forecast"], (1 - coverage) / 2
    return float(ratio.quantile(tail)), float(ratio.quantile(1 - tail))


def sales_forecast(months_of_history: int = 24, method: str | None = None) -> pd.DataFrame:
    """The next 12 months from any month end. Pass a smaller number to replay an earlier forecast."""
    method = method or best_method()
    y = history().iloc[:months_of_history]
    lo, hi = error_range(method)
    out = pd.DataFrame({"forecast": forecast(method, y, 12)},
                       index=pd.date_range(y.index[-1] + pd.DateOffset(months=1), periods=12, freq="MS"))
    out["lower"], out["upper"] = out["forecast"] * lo, out["forecast"] * hi
    return out


def forecast_plan(overrides: dict[int, float] | None = None, levers: dict | None = None) -> Plan:
    """FY2012 in full. overrides = {fiscal month: gross sales} replaces the model's number for that month."""
    case, base = assumptions()["cases"]["forecast_2012"], observed_year(2011)
    sales = pd.Series(sales_forecast()["forecast"].to_numpy(), index=MONTHS)
    for m, value in (overrides or {}).items():
        sales[m] = float(value)
    volume = sales / base.sales.sum(axis=1) / (1 + case["price_increase"])
    return build_plan(base, case, volume, ratios(2011, average_irregular=True), opening_for(2012), levers)


def year_end(closed: int, levers: dict | None = None) -> pd.DataFrame:
    """FY2011 as it would have been forecast after `closed` months: actual months, then a reforecast of the rest.

    Later FY2011 results are never read. Sales come from the forecasting method, costs from the budget's drivers,
    and marketplace fees from the year-to-date rate because the budget had none. Stops at EBITDA.
    """
    keep = ["gross_sales", "net_revenue", "cogs", "gross_profit", *OPEX, "opex", "ebitda"]
    actual = actuals(2011).loc[1:closed, keep]
    if closed == 12:
        return actual
    base, case, ratio, opening = observed_year(2010), assumptions()["cases"]["budget_2011"], ratios(2010), opening_for(2011)
    if closed:
        ratio["marketplace_fees"] = actual["marketplace_fees"].sum() / actual["net_revenue"].sum()
    target = pd.Series(forecast(best_method(), history().iloc[:12 + closed], 12 - closed), index=range(closed + 1, 13))
    one = pd.Series(1.0, index=MONTHS)
    volume = (target / build_plan(base, case, one, ratio, opening).sales.sum(axis=1)).reindex(MONTHS).fillna(1.0)
    rest = build_plan(base, case, volume, ratio, opening, levers).statements
    return pd.concat([actual, rest.loc[closed + 1:, keep]])


@lru_cache
def december_check() -> dict:
    """Data no method has seen: gross sales December 1-9, 2011 against the same dates a year earlier."""
    df = load_classified(["record_class", "invoice_ts", "amount_usd"]).query("record_class == 'SALE'")
    nine = lambda y: float(df.loc[df["invoice_ts"].between(f"{y}-12-01", f"{y}-12-10"), "amount_usd"].sum())
    return {"dec_2010": nine(2010), "dec_2011": nine(2011), "growth": nine(2011) / nine(2010) - 1}
