from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.model.game import QUARTERS, actual

PAGES = sorted(p.name for p in (Path(__file__).parents[1] / "pages").glob("*.py"))


def load(name: str) -> AppTest:
    a = AppTest.from_file(f"../pages/{name}", default_timeout=60).run()
    assert not a.exception
    return a


def words(a: AppTest) -> str:
    return " ".join([m.value for m in a.markdown] + [t.value for t in a.title] + [getattr(h, "body", None) or getattr(h.proto, "body", "") for h in a.get("html")])


@pytest.mark.parametrize("name", PAGES)
def test_page_opens(name):
    text = words(load(name))
    assert ">nan<" not in text and "None<" not in text


def test_app_starts():
    assert not AppTest.from_file("../app.py", default_timeout=60).run().exception


def test_perfect_game_beats_the_guidance():
    a = load("beat_the_guidance.py")
    for i, q in enumerate(QUARTERS):
        assert "Customer visits fell in every quarter" not in words(a)
        a.slider(key=f"call_{i}").set_value(round(actual(q) * 200) / 2).run()
        a.button[0].click().run()
        assert not a.exception
    assert "You beat Chipotle" in words(a) and "1st of four" in words(a)
    a.button[0].click().run()
    assert "Quarter 1 of 4" in words(a)


def test_game_never_shows_a_quarter_early():
    a = load("beat_the_guidance.py")
    assert "2025-04-23" not in words(a) and "-0.4%" not in words(a)


def test_what_if_levers_and_scenarios():
    a = load("what_if.py")
    assert "same as base" in words(a)
    a.slider(key="lv_transactions").set_value(-8.0).run()
    assert not a.exception and "vs base" in words(a)
    a.get("button_group")[0].set_value("Downside").run()
    assert not a.exception and a.slider(key="lv_transactions").value == -4.0


@pytest.mark.parametrize("name", ["statements.py", "plan_vs_actual.py", "the_year.py"])
def test_every_choice_works(name):
    a = load(name)
    for option in a.get("button_group")[0].options:
        a.get("button_group")[0].set_value(getattr(option, "content", option)).run()
        assert not a.exception
