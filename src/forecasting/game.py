"""Beat the forecast: call each quarter of FY2011 with only what was known on the day.

Every call, by the player or by a method, sees sales up to the last closed month and nothing later.
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.financial_modeling.drivers import MONTHS, observed_year
from src.forecasting.models import forecast
from src.forecasting.rolling import history

ROUNDS = 4
RIVALS = {"Last year's number": "Seasonal naive", "Last year + recent trend": "Seasonal naive + trend", "Holt-Winters": "Holt-Winters (seeded)"}


def closed(r: int) -> int:
    """Months of history on the table in round r (0 to 3)."""
    return 12 + 3 * r


def last_year(r: int) -> pd.Series:
    """The same three months a year earlier."""
    n = closed(r)
    return history().iloc[n - 12:n - 9]


def actual(r: int) -> float:
    n = closed(r)
    return float(history().iloc[n:n + 3].sum())


@lru_cache
def rival_calls(r: int) -> dict[str, float]:
    seen = history().iloc[:closed(r)]
    return {name: float(forecast(m, seen, 3).sum()) for name, m in RIVALS.items()}


def clues(r: int) -> pd.Series | None:
    """The quarter just closed against the year before. Round 0 has no earlier year to compare with."""
    if r == 0:
        return None
    months = list(MONTHS)[3 * r - 3:3 * r]

    def totals(fy: int) -> pd.Series:
        d = observed_year(fy)
        t = d.monthly.loc[months, ["orders", "customers"]].sum()
        sales = d.sales.loc[months].sum().sum()
        return pd.Series({"Gross sales": sales, "Orders": t["orders"], "Buyers per month": t["customers"] / 3, "Sales per order": sales / t["orders"]})
    return totals(2011) / totals(2010) - 1


def scoreboard(calls: list[float]) -> pd.DataFrame:
    """Total dollars missed over the rounds played, smallest first."""
    done = range(len(calls))
    rows = {"You": [abs(calls[r] - actual(r)) for r in done], **{k: [abs(rival_calls(r)[k] - actual(r)) for r in done] for k in RIVALS}}
    t = pd.DataFrame(rows, index=[f"Q{r + 1}" for r in done]).T
    t["Total miss"] = t.sum(axis=1)
    t["Share of sales"] = t["Total miss"] / sum(actual(r) for r in done)
    return t.sort_values("Total miss", kind="stable")
