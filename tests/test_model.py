from dataclasses import replace

import pandas as pd
import pytest

from src.data.load import quarters, shift, year
from src.model import engine
from src.model.engine import HORIZON, SCENARIOS, base_drivers, checks, measured, outlook, plan_2025, project, total
from src.model.sensitivity import one_at_a_time, visits_needed_to_match, year_2027
from src.model.variance import bridge, revenue_growth

D = quarters()


@pytest.mark.parametrize("q", [f"{y}Q{n}" for y in (2024, 2025) for n in range(1, 5)] + ["2026Q1", "2026Q2", "2026Q3"])
def test_measured_drivers_rebuild_the_reported_quarter(q):
    m, a = measured(q), D.loc[q]
    one = lambda v: {q: v}
    d = replace(base_drivers(), transactions=one(a["comp"] - a["check"]), check=one(a["check"]), opened=one(a["opened"]), closed=one(m["closed"]), productivity=one(m["productivity"]),
                inflation=m["inflation"], g_and_a_share=a["g_and_a"] / a["revenue"])
    r = engine.step(D.loc[:shift(q, -1)], q, d)
    for k in ("revenue", "food", "labor", "occupancy", "other_operating", "depreciation", "g_and_a", "restaurants"):
        assert r[k] == pytest.approx(a[k])


def test_plan_uses_nothing_after_february_2025(monkeypatch):
    _, before = plan_2025()
    changed = D.copy()
    changed.loc["2025Q1":, ["revenue", "food", "opened", "restaurants"]] *= 3
    monkeypatch.setattr(engine, "quarters", lambda: changed)
    plan_2025.cache_clear()
    try:
        pd.testing.assert_frame_equal(plan_2025()[1], before)
    finally:
        monkeypatch.undo()
        plan_2025.cache_clear()


@pytest.mark.parametrize("levers", [*SCENARIOS.values(), {"transactions": -.08, "food": .10, "openings": -1.0, "g_and_a": .2}, {"check": .08, "reaction": 1.0}])
def test_statements_tie_in_every_scenario(levers):
    assert max(checks(outlook(levers), D.loc["2026Q3"]).values()) < 1e-6


def test_guidance_reaches_the_plan():
    d, p = plan_2025()
    assert p["opened"].sum() == pytest.approx(330) and d.tax_rate == pytest.approx(.26)
    assert all(d.transactions[q] + d.check[q] == pytest.approx(.03) for q in year(2025))
    assert total(outlook().loc[year(2027)])["opened"] == pytest.approx(360)


@pytest.mark.parametrize("qs", [year(2025), *[[q] for q in year(2025)]])
def test_bridges_add_up(qs):
    b, g = bridge(qs), revenue_growth(qs)
    assert b.iloc[:-1].sum() == pytest.approx(b.iloc[-1]) and g.iloc[:-1].sum() == pytest.approx(g.iloc[-1])


def test_quarter_bridges_sum_to_the_year():
    pd.testing.assert_series_equal(sum(bridge([q]) for q in year(2025)), bridge())


def test_levers_move_profit_the_right_way():
    base = year_2027()["operating_income"]
    for lever, way in {"transactions": 1, "check": 1, "productivity": 1, "food": -1, "labor": -1, "other": -1, "g_and_a": -1}.items():
        assert (year_2027({lever: .01})["operating_income"] - base) * way > 0
    assert year_2027({"check": .02, "reaction": 1.0})["operating_income"] < year_2027({"check": .02})["operating_income"]


def test_levers_leave_2026_alone():
    assert outlook({"transactions": .05}).loc[HORIZON[0], "revenue"] == outlook().loc[HORIZON[0], "revenue"]


def test_goal_seek_hits_its_target():
    assert year_2027({"transactions": visits_needed_to_match(1900.0)})["operating_income"] == pytest.approx(1900, abs=.01)


def test_price_beats_visits_when_nobody_reacts():
    t = one_at_a_time()
    assert t.at["check", "up"] > t.at["transactions", "up"] > 0


def test_project_length():
    assert list(project("2026Q3", base_drivers(), 2).index) == ["2026Q4", "2027Q1"]
