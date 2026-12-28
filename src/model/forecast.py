"""Revenue forecasts, tested on quarters each method had not seen."""
from __future__ import annotations

import warnings
from functools import lru_cache

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.data.load import quarters, shift

FIRST_ORIGIN = "2020Q4"          # methods need two years of sales, and the driver method four measured quarters
AHEAD = 4


def last_year(h: pd.DataFrame, n: int) -> list[float]:
    """Same quarter last year."""
    return list(h["revenue"].iloc[-4:].iloc[:n])


def last_year_growth(h: pd.DataFrame, n: int) -> list[float]:
    """Same quarter last year, grown at the latest quarter's growth rate."""
    g = h["revenue"].iloc[-1] / h["revenue"].iloc[-5]
    return [v * g for v in last_year(h, n)]


def drivers(h: pd.DataFrame, n: int) -> list[float]:
    """Comparable growth stays where it is; restaurants open as they did last year; added ones sell what recent ones did."""
    y, a = h["revenue"], h["avg_restaurants"]
    growth = a / a.shift(4) - 1
    productivity = ((y / y.shift(4) - 1 - h["comp"]) / growth).iloc[-4:].mean()
    added, count, out = h["restaurants"].diff(), h["restaurants"].iloc[-1], []
    for i in range(n):
        end = count + added.iloc[-4 + i]
        out.append(y.iloc[-4 + i] * (1 + h["comp"].iloc[-1] + productivity * ((count + end) / 2 / a.iloc[-4 + i] - 1)))
        count = end
    return out


def holt_winters(h: pd.DataFrame, n: int) -> list[float]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ExponentialSmoothing(h["revenue"].to_numpy(), trend="add", seasonal="mul", seasonal_periods=4, initialization_method="estimated").fit()
    return list(fit.forecast(n))


METHODS = {"Last year": last_year, "Last year + latest growth": last_year_growth, "Restaurant drivers": drivers, "Holt-Winters": holt_winters}


@lru_cache
def backtest() -> pd.DataFrame:
    h, rows = quarters(), []
    last = h.index[-1]
    for origin in h.loc[FIRST_ORIGIN:].index[:-1]:
        seen = h.loc[:origin]
        n = min(AHEAD, len(h) - len(seen))
        for name, method in METHODS.items():
            rows += [{"method": name, "origin": origin, "quarter": shift(origin, i + 1), "ahead": i + 1, "forecast": v, "actual": h.at[shift(origin, i + 1), "revenue"]}
                     for i, v in enumerate(method(seen, n))]
    assert max(r["quarter"] for r in rows) == last
    return pd.DataFrame(rows)


def accuracy(ahead: int | None = None) -> pd.DataFrame:
    """WAPE is total miss as a share of sales. Negative bias means forecasts ran low."""
    b = backtest()
    b = b[b["ahead"] == ahead] if ahead else b
    g = b.assign(miss=(b["forecast"] - b["actual"]).abs(), error=b["forecast"] - b["actual"]).groupby("method")
    out = pd.DataFrame({"Forecasts": g.size(), "WAPE": g["miss"].sum() / g["actual"].sum(), "Bias": g["error"].sum() / g["actual"].sum()})
    return out.sort_values("WAPE")


def past_misses(method: str = "Restaurant drivers") -> pd.Series:
    """Typical miss by how far ahead the forecast looked."""
    b = backtest().query("method == @method")
    return b.groupby("ahead")[["forecast", "actual"]].apply(lambda t: float(np.abs(t["forecast"] / t["actual"] - 1).mean()))
