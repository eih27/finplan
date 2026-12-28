"""Beat the guidance: call Chipotle's comparable sales for each quarter of 2025 with only what was public that day."""
from __future__ import annotations

import pandas as pd

from src.data.load import guidance, quarters, shift, year

QUARTERS = year(2025)
ON = dict(zip(QUARTERS, ["2025-02-04", "2025-04-23", "2025-07-23", "2025-10-29"]))         # day the last results came out
RIVALS = ("Chipotle's guidance", "Same as last quarter", "No growth")


def outlook(q: str) -> pd.Series:
    return guidance().set_index("released").loc[ON[q]]


def rival_calls(q: str) -> dict[str, float]:
    """Guidance is for the full year. We read its midpoint as the call for the next quarter."""
    return dict(zip(RIVALS, (float(outlook(q)["comp_midpoint"]), float(quarters().at[shift(q, -1), "comp"]), 0.0)))


def actual(q: str) -> float:
    return float(quarters().at[q, "comp"])


def to_beat(q: str) -> float:
    """Growth in the same quarter a year earlier. A strong one is hard to grow on top of."""
    return float(quarters().at[shift(q, -4), "comp"])


def scoreboard(calls: list[float]) -> pd.DataFrame:
    """Points missed, added up. Smallest first."""
    done = QUARTERS[:len(calls)]
    rows = {"You": [abs(c - actual(q)) for c, q in zip(calls, done)], **{r: [abs(rival_calls(q)[r] - actual(q)) for q in done] for r in RIVALS}}
    t = pd.DataFrame(rows, index=[f"Q{q[-1]}" for q in done]).T * 100
    t["Total"] = t.sum(axis=1)
    return t.sort_values("Total", kind="stable")
