"""The bets on the goals the houses price beside the result, the totals and the handicaps (IA-577, the owner's sixth axis: «cualquier otro mercado
real del catálogo que permita una evaluación válida»): the result and both teams to score, the exact number of goals, to win to nil, to win both
halves... Pure: no database, no clock.

ONE DEFINITION FOR THE TWO THINGS THAT NEED IT. What a selection asks of the goals is written here once, as a condition on them: over the
distribution of the score it is how likely the selection is (``fbi.api.services.reader_lines``), and on the goals of a match that is over it is how
it settles (``fbi.picks.count_settlement``). The same code takes whole numbers and arrays of them.

    ON_ONE_COUNT   the goals of the match, or of one of its halves: the two sides' (home, away)
    ON_BOTH_HALVES the goals of each side in each half

The selections are written as the price tables write them (``fbi.odds.book_taxonomy``): "Home/Yes", "Draw/Over", "6+" (six or more), "2-3" (two or
three), "1 by 2" (the home side wins by two), "Score Draw" (level with goals) and "No goal" (nil-nil).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any, Final

import numpy as np

Goals = Any
"""A whole number of goals, or an array of them."""

_COUNT = re.compile(r"^(\d{1,2})(\+?)$")
_BAND = re.compile(r"^(\d{1,2})-(\d{1,2})$")
_MARGIN = re.compile(r"^([12]) by (\d)(\+?)$")


def _result(word: str, home: Goals, away: Goals) -> Any:
    if word == "Home":
        return home > away
    if word == "Draw":
        return home == away
    if word == "Away":
        return home < away
    raise ValueError(f"unknown result {word!r}")


def _yes_or_no(word: str, happens: Any) -> Any:
    if word == "Yes":
        return happens
    if word == "No":
        return np.logical_not(happens)
    raise ValueError(f"unknown answer {word!r}")


def _over_or_under(word: str, count: Goals, line: float) -> Any:
    if word == "Over":
        return count > line
    if word == "Under":
        return count < line
    raise ValueError(f"unknown side of a line {word!r}")


def _side(word: str, home: Any, away: Any) -> Any:
    if word == "Home":
        return home
    if word == "Away":
        return away
    raise ValueError(f"unknown side {word!r}")


def _two_words(selection: str) -> tuple[str, str]:
    first, slash, second = selection.partition("/")
    if not (slash and first and second):
        raise ValueError(f"unknown selection {selection!r}")
    return first, second


def _of(subject: str, home: Goals, away: Goals) -> Goals:
    return {"match": home + away, "home": home, "away": away}[subject]


def _result_and_btts(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    result, both = _two_words(selection)
    return np.logical_and(_result(result, home, away), _yes_or_no(both, np.logical_and(home > 0, away > 0)))


def _result_and_total(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    result, side = _two_words(selection)
    return np.logical_and(_result(result, home, away), _over_or_under(side, home + away, line))


def _total_and_btts(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    side, both = _two_words(selection)
    return np.logical_and(_over_or_under(side, home + away, line), _yes_or_no(both, np.logical_and(home > 0, away > 0)))


def _exact_count(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    found = _COUNT.match(selection)
    if found is None:
        raise ValueError(f"unknown number of goals {selection!r}")
    count, n = _of(subject, home, away), int(found.group(1))
    return count >= n if found.group(2) else count == n


def _count_band(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    found = _BAND.match(selection)
    if found is None:
        return _exact_count(subject, selection, line, home, away)
    count = _of(subject, home, away)
    return np.logical_and(count >= int(found.group(1)), count <= int(found.group(2)))


def _winning_margin(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    if selection == "No goal":
        return np.logical_and(home == 0, away == 0)
    if selection == "Score Draw":
        return np.logical_and(home == away, home > 0)
    found = _MARGIN.match(selection)
    if found is None:
        raise ValueError(f"unknown winning margin {selection!r}")
    by, n = (home - away if found.group(1) == "1" else away - home), int(found.group(2))
    return by >= n if found.group(3) else by == n


def _clean_sheet(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    return _yes_or_no(selection, _of({"home": "away", "away": "home"}[subject], home, away) == 0)


def _win_to_nil(subject: str, selection: str, line: float, home: Goals, away: Goals) -> Any:
    return _side(selection, np.logical_and(home > away, away == 0), np.logical_and(away > home, home == 0))


ON_ONE_COUNT: Final[Mapping[str, Callable[[str, str, float, Goals, Goals], Any]]] = {
    "result_and_btts": _result_and_btts, "result_and_total": _result_and_total, "total_and_btts": _total_and_btts, "exact_count": _exact_count,
    "count_band": _count_band, "winning_margin": _winning_margin, "clean_sheet": _clean_sheet, "win_to_nil": _win_to_nil}
"""kind of bet -> what a selection asks of the goals of the match, or of a half: (whose goals, selection, line, home goals, away goals)."""


def _win_both_halves(subject: str, selection: str, h1: Goals, a1: Goals, h2: Goals, a2: Goals) -> Any:
    return _side(selection, np.logical_and(h1 > a1, h2 > a2), np.logical_and(a1 > h1, a2 > h2))


def _win_either_half(subject: str, selection: str, h1: Goals, a1: Goals, h2: Goals, a2: Goals) -> Any:
    return _side(selection, np.logical_or(h1 > a1, h2 > a2), np.logical_or(a1 > h1, a2 > h2))


def _score_in_both_halves(subject: str, selection: str, h1: Goals, a1: Goals, h2: Goals, a2: Goals) -> Any:
    return _yes_or_no(selection, np.logical_and(_of(subject, h1, a1) > 0, _of(subject, h2, a2) > 0))


def _btts_in_both_halves(subject: str, selection: str, h1: Goals, a1: Goals, h2: Goals, a2: Goals) -> Any:
    return _yes_or_no(selection, np.logical_and(np.logical_and(h1 > 0, a1 > 0), np.logical_and(h2 > 0, a2 > 0)))


ON_BOTH_HALVES: Final[Mapping[str, Callable[[str, str, Goals, Goals, Goals, Goals], Any]]] = {
    "win_both_halves": _win_both_halves, "win_either_half": _win_either_half, "score_in_both_halves": _score_in_both_halves,
    "btts_in_both_halves": _btts_in_both_halves}
"""kind of bet -> what a selection asks of the goals of each half: (whose goals, selection, home and away of the first, home and away of the second).
With the match as its subject, «to score in both halves» asks for a goal of either side in each."""

NOT_EXCLUSIVE: Final = frozenset({"win_to_nil", "win_both_halves", "win_either_half"})
"""The kinds whose two selections do not cover what can happen - neither side may do it, or both - so their prices do not say a probability."""
LINED: Final = frozenset({"result_and_total", "total_and_btts"})


def on_one_count(kind: str, subject: str, selection: str, line: Decimal | float, home: Goals, away: Goals) -> Any:
    """Whether the selection comes in, on the goals of the match or of one half."""
    if kind in LINED and float(line) % 1 != 0.5:
        raise ValueError(f"a {kind} bet is on a half line, not on {line}: a whole one could give the stake back")
    return ON_ONE_COUNT[kind](subject, selection, float(line), home, away)


def on_both_halves(kind: str, subject: str, selection: str, first: tuple[Goals, Goals], second: tuple[Goals, Goals]) -> Any:
    """Whether the selection comes in, on the goals of each half as (home, away)."""
    return ON_BOTH_HALVES[kind](subject, selection, *first, *second)


__all__ = ["LINED", "NOT_EXCLUSIVE", "ON_BOTH_HALVES", "ON_ONE_COUNT", "on_both_halves", "on_one_count"]
