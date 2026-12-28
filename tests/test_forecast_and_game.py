import pytest

from src.data.load import guidance, quarters, shift
from src.model.forecast import METHODS, accuracy, backtest
from src.model.game import ON, QUARTERS, actual, rival_calls, scoreboard, to_beat

D = quarters()


@pytest.mark.parametrize("name", METHODS)
def test_backtest_forecasts_only_see_the_past(name):
    b = backtest()
    for origin in ("2022Q1", "2025Q1"):
        row = b[(b["method"] == name) & (b["origin"] == origin)]
        cut = D.loc[:origin].copy()
        assert list(METHODS[name](cut, len(row))) == pytest.approx(list(row["forecast"]))
        assert (row["quarter"] > origin).all()


def test_methods_are_scored_on_the_same_quarters():
    assert accuracy()["Forecasts"].nunique() == 1 and accuracy(1)["Forecasts"].iloc[0] == 23


def test_simple_methods_by_hand():
    h = D.loc[:"2024Q4"]
    assert METHODS["Last year"](h, 1) == [h.at["2024Q1", "revenue"]]
    assert METHODS["Last year + latest growth"](h, 1)[0] == pytest.approx(h.at["2024Q1", "revenue"] * h.at["2024Q4", "revenue"] / h.at["2023Q4", "revenue"])


def test_players_and_rivals_see_only_what_was_public():
    for q in QUARTERS:
        year, n = int(q[:4]), int(q[-1])
        assert ON[q] < f"{year + (n == 4)}-{n * 3 % 12 + 1:02d}-01"             # before the quarter ended
        assert ON[q] in set(guidance()["released"])
        assert rival_calls(q)["Same as last quarter"] == D.at[shift(q, -1), "comp"]
        assert to_beat(q) == D.at[shift(q, -4), "comp"]


def test_score():
    t = scoreboard([actual(q) for q in QUARTERS])
    assert t.index[0] == "You" and t.at["You", "Total"] == 0
    assert t.at["Chipotle's guidance", "Total"] == pytest.approx(3.4 + 6.0 + .3 + .5)
    assert t.at["No growth", "Total"] == pytest.approx(.4 + 4.0 + .3 + 2.5)


def test_visits_fell_every_quarter_and_guidance_was_cut_three_times():
    """The two claims the game makes at the end."""
    assert (D.loc[QUARTERS, "transactions"] < 0).all()
    g = guidance().query("for_year == 2025")["comp_midpoint"]
    assert (g.diff().dropna() < 0).sum() == 3
