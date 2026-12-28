"""Forecasting methods. Each takes the history it is allowed to see and returns the next h months."""
from __future__ import annotations

import warnings

import numpy as np
from statsmodels.tsa.holtwinters import ExponentialSmoothing, Holt, SimpleExpSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX


def seasonal_naive(y: np.ndarray, h: int) -> np.ndarray:
    """Same month last year."""
    return y[len(y) - 12:][np.arange(h) % 12]


def seasonal_naive_trend(y: np.ndarray, h: int) -> np.ndarray:
    """Same month last year, scaled by growth over the latest six months (fewer if not available)."""
    k = min(6, len(y) - 12)
    growth = y[-k:].sum() / y[-k - 12:-12].sum() if k > 0 else 1.0
    return seasonal_naive(y, h) * growth


def moving_average(y: np.ndarray, h: int) -> np.ndarray:
    return np.full(h, y[-3:].mean())


def exponential_smoothing(y: np.ndarray, h: int) -> np.ndarray:
    return SimpleExpSmoothing(y, initialization_method="estimated").fit().forecast(h)


def holt_trend(y: np.ndarray, h: int) -> np.ndarray:
    return Holt(y, damped_trend=True, initialization_method="estimated").fit().forecast(h)


def holt_winters(y: np.ndarray, h: int) -> np.ndarray:
    """Multiplicative seasonality seeded from the first 12 months.

    The usual fit needs two full seasonal cycles, more than any backtest here has. The seasonal shape is therefore
    taken from year one and the smoothing weights are fixed in advance rather than tuned on a handful of points.
    """
    level = y[:12].mean()
    m = ExponentialSmoothing(y, trend="add", seasonal="mul", seasonal_periods=12, initialization_method="known",
                             initial_level=level, initial_trend=0.0, initial_seasonal=y[:12] / level)
    return m.fit(smoothing_level=0.2, smoothing_trend=0.05, smoothing_seasonal=0.1, optimized=False).forecast(h)


def sarima(y: np.ndarray, h: int) -> np.ndarray:
    """SARIMA(1,0,0)(0,1,0)12: seasonal naive plus a fading memory of recent error."""
    return SARIMAX(y, order=(1, 0, 0), seasonal_order=(0, 1, 0, 12)).fit(disp=False).forecast(h)


# name: (function, fewest months of history it needs). Simplest first: ties go to the simpler one.
METHODS = {
    "Seasonal naive": (seasonal_naive, 12),
    "Seasonal naive + trend": (seasonal_naive_trend, 12),
    "Moving average (3)": (moving_average, 12),
    "Exponential smoothing": (exponential_smoothing, 12),
    "Holt trend": (holt_trend, 12),
    "Holt-Winters (seeded)": (holt_winters, 12),
    "SARIMA(1,0,0)(0,1,0)12": (sarima, 18),
}


def forecast(method: str, y, h: int = 12) -> np.ndarray:
    fn, need = METHODS[method]
    y = np.asarray(y, dtype=float)
    if len(y) < need:
        raise ValueError(f"{method} needs {need} months of history, got {len(y)}")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return np.maximum(np.asarray(fn(y, h), dtype=float), 0.0)
