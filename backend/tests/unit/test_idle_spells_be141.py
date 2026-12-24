"""PM-05-06 (BE-141): how many matches of his team a man on the list of absences has not played. Pure: what a match tells of him, and the count."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services import idle_spells as idle
from fbi.knowledge import events as ev

ONE, TWO, OTHER = 11, 12, 99
MEN = frozenset({ONE, TWO})
AT = datetime(2034, 5, 1, 18, tzinfo=UTC)


def line(**over: Any) -> dict[str, Any]:
    return {"fixture_id": 1, "kickoff_at": AT, "status_short": "FT", "side": "home", "sheet": False, "played": None, "eleven": True, "started": None,
            "bench": None} | over


def read(*lines: tuple[str, str, str, int | None, int | None]) -> list[ev.Event]:
    """(side, type, detail, player, assist)"""
    return ev.normalize([ev.RawEvent(seq=i, minute=10 + i, extra_minute=None, side=side, event_type=kind, detail=detail, player_id=player, assist_id=assist)
                         for i, (side, kind, detail, player, assist) in enumerate(lines)], extra_time=False)


CHANGE = ("home", "subst", "Substitution 1", OTHER, None)


def test_the_sheet_says_who_played_and_nobody_else_did() -> None:
    told = idle.tell(line(sheet=True, played=[ONE], eleven=False, bench=[TWO]), read(("home", "Goal", "Normal Goal", TWO, None)), MEN)
    assert told.played == {ONE} and not told.silent
    assert idle.tell(line(sheet=True), (), MEN).played == frozenset(), "a sheet that names neither: neither played"


def test_without_a_sheet_the_eleven_the_changes_and_the_goals_say_it() -> None:
    assert idle.tell(line(started=[ONE]), read(CHANGE), MEN).played == {ONE}
    assert idle.tell(line(bench=[TWO]), read(("home", "subst", "Substitution 1", OTHER, TWO)), MEN).played == {TWO}, "he came on"
    assert idle.tell(line(bench=[TWO]), read(("home", "subst", "Substitution 1", TWO, OTHER)), MEN).played == {TWO}, "written the other way round"
    assert idle.tell(line(), read(CHANGE, ("home", "Goal", "Penalty", ONE, None)), MEN).played == {ONE}, "he scored, and the line-up forgot him"
    assert idle.tell(line(), read(CHANGE, ("home", "Card", "Yellow Card", ONE, None)), MEN).played == frozenset(), "a card is shown to the bench too"
    assert idle.tell(line(), read(CHANGE, ("away", "Goal", "Normal Goal", ONE, None)), MEN).played == frozenset(), "the other side's"


@pytest.mark.parametrize(("row", "lines", "silent"), [
    ({"bench": [TWO]}, (CHANGE,), set()),  # the changes are written, and none brings him on
    ({"bench": [TWO]}, (), {TWO}),  # not one change is written: he may have come on
    ({"bench": [TWO]}, (("away", "subst", "Substitution 1", OTHER, 98),), {TWO}),  # the other side's changes say nothing of his
    ({"bench": None}, (), set()),  # he was not even on the bench
    ({"eleven": False}, (CHANGE,), {ONE, TWO}),  # neither sheet nor line-up
    ({"eleven": False}, (("home", "Goal", "Normal Goal", ONE, None),), {TWO}),  # and yet a goal of his says he was there
], ids=["changes", "no_change", "rivals_change", "not_called", "nothing", "a_goal"])
def test_of_whom_a_match_does_not_tell(row: dict[str, Any], lines: tuple[Any, ...], silent: set[int]) -> None:
    assert idle.tell(line(**row), read(*lines), MEN).silent == silent


def matches(*told: tuple[set[int], set[int]]) -> list[idle.Told]:
    """Newest first, one a week: (who played, of whom it does not tell)."""
    return [idle.Told(AT - timedelta(days=7 * i), frozenset(played), frozenset(silent)) for i, (played, silent) in enumerate(told)]


def test_the_count_goes_back_until_a_match_he_played() -> None:
    his = matches((set(), set()), (set(), set()), ({ONE}, set()), (set(), set()), ({ONE}, set()))
    assert idle.count(his, {ONE}) == idle.Idle(AT - timedelta(days=14), 2, 0), "the ones before it do not count"
    assert idle.count(matches(({ONE}, set()), (set(), set())), {ONE}) == idle.Idle(AT, 0, 0), "he played the last one"
    assert idle.count(his, {TWO}) == idle.Idle(None, 5, 0)
    assert idle.count([], {ONE}) == idle.Idle(None, 0, 0)


def test_a_match_that_does_not_tell_is_counted_apart() -> None:
    his = matches((set(), set()), (set(), {ONE, TWO}), (set(), {TWO}), ({ONE}, set()))
    assert idle.count(his, {ONE}) == idle.Idle(AT - timedelta(days=21), 2, 1)
    assert idle.count(his, {TWO}) == idle.Idle(None, 2, 2)


def test_a_man_with_two_numbers_is_one() -> None:
    his = matches((set(), set()), ({TWO}, set()), ({ONE}, set()))
    assert idle.count(his, {ONE}) == idle.Idle(AT - timedelta(days=14), 2, 0)
    assert idle.count(his, {ONE, TWO}) == idle.Idle(AT - timedelta(days=7), 1, 0), "his line-ups under the other number"
