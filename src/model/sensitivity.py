"""How much 2027 operating income moves when one driver, or two, change."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.data.load import year
from src.model.engine import SCENARIOS, outlook, total

STEP = {"transactions": 0.01, "check": 0.01, "food": 0.01, "labor": 0.01, "other": 0.01, "openings": 0.10, "productivity": 0.05, "g_and_a": 0.05}


def year_2027(levers: dict[str, float] | None = None) -> pd.Series:
    return total(outlook(levers).loc[year(2027)])


@lru_cache
def scenarios() -> pd.DataFrame:
    return pd.DataFrame({n: year_2027(lv) for n, lv in SCENARIOS.items()})


@lru_cache
def one_at_a_time() -> pd.DataFrame:
    base = year_2027()["operating_income"]
    t = pd.DataFrame({k: {"down": year_2027({k: -s})["operating_income"] - base, "up": year_2027({k: s})["operating_income"] - base} for k, s in STEP.items()}).T
    return t.loc[t.abs().max(axis=1).sort_values(ascending=False).index]


@lru_cache
def visits_and_check() -> pd.DataFrame:
    """2027 operating income for changes in customer visits (rows) and spend per visit (columns), against the Base."""
    pts = [-0.04, -0.02, 0.0, 0.02, 0.04]
    return pd.DataFrame({c: {t: year_2027({"transactions": t, "check": c})["operating_income"] for t in pts} for c in pts})


@lru_cache
def visits_needed_to_match(target: float) -> float:
    """Extra growth in visits, in points, for 2027 operating income to reach `target` (millions)."""
    lo, hi = -0.2, 0.2
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if year_2027({"transactions": mid})["operating_income"] < target else (lo, mid)
    return (lo + hi) / 2
