"""One table with everything Chipotle reported, by quarter. Dollars are in millions."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.config import DATA

COSTS = {"food": "Food and packaging", "labor": "Labor", "occupancy": "Occupancy", "other_operating": "Other restaurant costs", "g_and_a": "Head office (G&A)",
         "depreciation": "Depreciation", "pre_opening": "Pre-opening", "impairment": "Impairment and closures"}
RESTAURANT_COSTS = ["food", "labor", "occupancy", "other_operating"]
WORKING = ["receivables", "inventory", "payables", "accrued_payroll", "accrued_other", "unearned"]


@lru_cache
def quarters() -> pd.DataFrame:
    money = pd.read_csv(DATA / "financials.csv", index_col="quarter") / 1e6
    ops = pd.read_csv(DATA / "restaurants.csv", index_col="quarter").drop(columns="source")
    d = money.join(ops, how="left", validate="1:1").astype(float)
    d["avg_restaurants"] = (d["restaurants"] + d["restaurants"].shift()) / 2
    d["lease_liabilities"] = d["lease_current"] + d["lease_long_term"]
    d["other_assets"] = d["total_assets"] - d[["cash", "investments", "receivables", "inventory", "property", "lease_assets"]].sum(axis=1)
    d["other_liabilities"] = d["total_liabilities"] - d[["payables", "accrued_payroll", "accrued_other", "unearned", "lease_liabilities"]].sum(axis=1)
    return d


@lru_cache
def guidance() -> pd.DataFrame:
    return pd.read_csv(DATA / "guidance.csv")


@lru_cache
def sources() -> dict[str, str]:
    return pd.read_csv(DATA / "sources.csv", index_col="released")["url"].to_dict()


def year(y: int) -> list[str]:
    return [f"{y}Q{q}" for q in range(1, 5)]


def shift(q: str, n: int) -> str:
    k = int(q[:4]) * 4 + int(q[-1]) - 1 + n
    return f"{k // 4}Q{k % 4 + 1}"
