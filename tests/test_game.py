"""The game must be fair: nobody sees the future, and the score is the arithmetic it claims to be."""
import pytest

import src.forecasting.game as game
from src.forecasting.rolling import history
from tests.test_app import open_page, text

pytestmark = pytest.mark.usefixtures("classified")


def test_rounds_cover_fy2011_exactly_once():
    assert sum(game.actual(r) for r in range(game.ROUNDS)) == pytest.approx(history().iloc[12:].sum())


def test_rivals_and_clues_never_see_the_future(monkeypatch):
    before = [game.rival_calls(r) for r in range(4)]
    for r in range(4):
        changed = history().copy()
        changed.iloc[game.closed(r):] = 1.0
        monkeypatch.setattr(game, "history", lambda c=changed: c)
        game.rival_calls.cache_clear()
        assert game.rival_calls(r) == before[r]
    game.rival_calls.cache_clear()
    assert game.clues(0) is None and len(game.clues(3)) == 4


def test_calling_last_years_number_ties_with_it():
    t = game.scoreboard([game.last_year(r).sum() for r in range(4)])
    assert t.at["You", "Total miss"] == pytest.approx(t.at["Last year's number", "Total miss"])


def test_perfect_calls_win():
    t = game.scoreboard([game.actual(r) for r in range(4)])
    assert t.index[0] == "You" and t.at["You", "Total miss"] == 0


def test_play_to_the_end_and_again():
    at = open_page("beat_the_forecast")
    for r, pct in enumerate((-4.0, -4.0, 5.0, 5.0)):
        at.slider(key=f"call_{r}").set_value(pct).run()
        next(b for b in at.button if b.label.startswith("Lock in")).click().run()
        assert not at.exception
    assert "You beat all three methods." in text(at)
    next(b for b in at.button if b.label == "Play again").click().run()
    assert not at.exception and "Quarter 1 of 4" in text(at) and at.slider(key="call_0").value == 0
