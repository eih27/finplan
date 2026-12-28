"""Why 2025 operating income differed from the plan. Drivers are swapped from plan to actual one at a time, so the steps add up exactly."""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

import pandas as pd

from src.data.load import COSTS, quarters, year
from src.model.engine import Drivers, measured, plan_2025, project

ORDER = ["Customer visits", "Spend per visit", "New restaurants opened", "New restaurant sales", *COSTS.values()]


@lru_cache
def _steps() -> pd.DataFrame:
    """Operating income effect of each step, by quarter."""
    plan, _ = plan_2025()
    a, qs = quarters(), year(2025)
    m = {q: measured(q) for q in qs}
    actual = lambda c: {q: float(a.at[q, c]) for q in qs}
    stages: list[tuple[str, Drivers]] = [("start", plan)]
    for name, change in (("Customer visits", {"transactions": actual("transactions")}), ("Spend per visit", {"check": actual("check")}),
                         ("New restaurants opened", {"opened": actual("opened"), "closed": {q: m[q]["closed"] for q in qs}}),
                         ("New restaurant sales", {"productivity": {q: m[q]["productivity"] for q in qs}})):
        stages.append((name, replace(stages[-1][1], **change)))
    runs = [project("2024Q4", d) for _, d in stages]
    out = {stages[i][0]: runs[i]["operating_income"] - runs[i - 1]["operating_income"] for i in range(1, len(runs))}
    # sales now equal actual sales, so what is left in each cost line is the cost of doing the same business
    out |= {name: runs[-1][k] - a.loc[qs, k] for k, name in COSTS.items()}
    return pd.DataFrame(out)[ORDER]


def bridge(quarters_in: list[str] | None = None) -> pd.Series:
    qs = quarters_in or year(2025)
    _, plan = plan_2025()
    return pd.concat([pd.Series({"Plan": plan.loc[qs, "operating_income"].sum()}), _steps().loc[qs].sum(),
                      pd.Series({"Actual": quarters().loc[qs, "operating_income"].sum()})])


def revenue_growth(qs: list[str]) -> pd.Series:
    """Sales against the same quarters a year earlier: comparable restaurants, and everything else (mostly new restaurants)."""
    a = quarters()
    b = a.shift(4)
    pick = lambda c: float((b.loc[qs, "revenue"] * a.loc[qs, c]).sum())
    rest = a.loc[qs, "revenue"].sum() - b.loc[qs, "revenue"].sum() - pick("comp")
    return pd.Series({"Last year": b.loc[qs, "revenue"].sum(), "Customer visits": pick("transactions"), "Spend per visit": pick("check"),
                      "New restaurants and other": rest, "This year": a.loc[qs, "revenue"].sum()})
