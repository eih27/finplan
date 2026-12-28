"""Charts for Phases 4 to 6:  python -m src.reporting.figures"""
from __future__ import annotations

import pandas as pd

from src.config import ROOT
from src.data_processing import eda
from src.data_processing.eda import BLUE, GRID, INK, MUTED, ORANGE, _frame
from src.forecasting.rolling import accuracy, best_method, history, sales_forecast
from src.scenario_planning.scenarios import TORNADO, tornado
from src.variance_analysis.variance import ebitda_bridge

GREEN, RED, NAVY = "#1b7f3b", "#c0392b", "#1f2a44"      # green and red only for favorable and unfavorable


def bridge() -> None:
    s = ebitda_bridge() / 1000
    fig, ax = _frame("Volume shortfall was offset by a richer average price", "FY2011 EBITDA, budget to actual, USD thousands "
                     "(sales and booked fees observed, other costs simulated)", (11, 5.4))
    level = 0.0
    for i, (name, v) in enumerate(s.items()):
        ends = i in (0, len(s) - 1)
        bottom = 0 if ends else min(level, level + v)
        ax.bar(i, abs(v), bottom=bottom, width=0.62, color=NAVY if ends else GREEN if v > 0 else RED)
        after = v if ends else level + v
        ax.annotate(f"{v:,.0f}" if ends else f"{v:+,.0f}", (i, bottom + abs(v)), xytext=(0, 4), textcoords="offset points", ha="center")
        if i < len(s) - 1:
            ax.plot([i + 0.31, i + 0.69], [after, after], color=MUTED, lw=0.8)
        level = after
    ax.set_xticks(range(len(s)), [n.replace(" ", "\n", 1) for n in s.index], fontsize=8.5)
    ax.set_yticks([]); ax.set_ylim(0, s.iloc[0] * 1.15)
    eda._save(fig, "ebitda_bridge.png")


def outlook() -> None:
    y, f = history() / 1000, sales_forecast() / 1000
    wape = accuracy()["all"].at[best_method(), "WAPE"]
    fig, ax = _frame("FY2012 is forecast to repeat FY2011, with wide uncertainty",
                     f"Monthly gross sales, USD thousands. Method: {best_method().lower()}, typical backtest miss {wape:.1%}", (10, 4.8))
    ax.fill_between(f.index, f["lower"], f["upper"], color=ORANGE, alpha=0.18, lw=0, label="80% range from past misses")
    ax.plot(y.index, y, color=BLUE, lw=2, label="Actual (observed)")
    ax.plot(f.index, f["forecast"], color=ORANGE, lw=2, label="Forecast")
    ax.set_ylim(0); ax.grid(axis="y", color=GRID, lw=0.8); ax.legend(frameon=False, loc="upper left", ncols=3)
    ax.set_ylim(0, f["upper"].max() * 1.15)
    ax.yaxis.set_major_formatter(lambda v, _: f"${v:,.0f}K")
    eda._save(fig, "sales_forecast.png")


def drivers() -> None:
    t = tornado().iloc[::-1] / 1000
    names = {"price": "Price", "cogs": "Unit cost of goods", "demand": "Customer demand", "inflation": "Cost inflation",
             "opex": "Software, rent, fees", "marketing": "Marketing spend"}
    fig, ax = _frame("Price moves profit more than any other driver", "Change in FY2012 EBITDA, USD thousands (modeled, no customer reaction to price)", (9.5, 4.6))
    for col, color, label in (("lower", ORANGE, "Driver goes down"), ("higher", BLUE, "Driver goes up")):
        ax.barh(range(len(t)), t[col], height=0.6, color=color, label=label)
        for i, v in enumerate(t[col]):
            ax.annotate(f"{v:+,.0f}", (v, i), xytext=(5 if v > 0 else -5, 0), textcoords="offset points", va="center", ha="left" if v > 0 else "right", color=INK)
    ax.set_yticks(range(len(t)), [f"{names[k]} ±{TORNADO[k]:.0%}" for k in t.index])
    ax.axvline(0, color=MUTED, lw=0.8); ax.set_xticks([]); ax.margins(x=0.14); ax.spines["bottom"].set_visible(False)
    ax.legend(frameon=False, loc="lower right")
    eda._save(fig, "ebitda_tornado.png")


if __name__ == "__main__":
    eda.OUT = ROOT / "reports" / "phase4_6"
    bridge(); outlook(); drivers()
