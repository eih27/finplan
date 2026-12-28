"""Reported figures against numbers read separately from Chipotle's releases."""
import pytest

from src.data.load import quarters, shift, sources, year
from src.data.sec import _quarterly
from src.model.engine import total

D = quarters()


@pytest.mark.parametrize("y, revenue, operating, net", [(2023, 9872, 1558, 1229), (2024, 11314, 1916, 1534), (2025, 11926, 1936, 1536)])
def test_annual_totals(y, revenue, operating, net):
    t = total(D.loc[year(y)])
    assert [round(t[k]) for k in ("revenue", "operating_income", "net_income")] == [revenue, operating, net]


def test_latest_quarter_matches_release():
    q = D.loc["2026Q3"]
    assert round(q["revenue"], 1) == 3293.2 and round(q["operating_income"], 1) == 452.0 and round(q["net_income"], 1) == 339.9
    assert round(q["food"] / q["revenue"], 3) == .295 and round(q["labor"] / q["revenue"], 3) == .257 and round(q["other_operating"] / q["revenue"], 3) == .160


def test_restaurant_margin_matches_release():
    assert round(total(D.loc[year(2024)])["restaurant_margin"], 3) == .267
    q2 = lambda q: 1 - D.loc[q, ["food", "labor", "occupancy", "other_operating"]].sum() / D.at[q, "revenue"]
    assert round(q2("2026Q2"), 3) == .252 and round(q2("2025Q2"), 3) == .274


def test_every_source_has_a_link():
    assert len(sources()) >= 17 and all(u.startswith("https://") and "chipotle.com" in u for u in sources().values())


def test_fourth_quarter_is_the_difference():
    s = {("2025-01-01", "2025-03-31"): 10.0, ("2025-01-01", "2025-06-30"): 25.0, ("2025-01-01", "2025-09-30"): 45.0, ("2025-01-01", "2025-12-31"): 70.0}
    assert _quarterly(s, 2025) == [10, 15, 20, 25]


def test_unreported_quarter_stays_empty():
    assert _quarterly({("2026-01-01", "2026-03-31"): 10.0}, 2026) == [10, None, None, None]


def test_shift():
    assert shift("2025Q1", -1) == "2024Q4" and shift("2025Q4", 1) == "2026Q1" and shift("2026Q3", -4) == "2025Q3"
