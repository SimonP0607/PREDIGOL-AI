"""Who scored and who was sent off, read from the events of a match (UX-594): only when the list adds up to the score that is being told."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.messaging.match_events import Goal, SentOff, goals_of, minute_words, sent_off


def event(seq: int, minute: int, side: str | None, name: str | None, detail: str = "Normal Goal", kind: str = "Goal", extra: int | None = None, comments: str | None = None) -> dict[str, Any]:
    return {"seq": seq, "minute": minute, "extra_minute": extra, "team_side": side, "player_name": name, "event_type": kind, "detail": detail, "comments": comments}


@pytest.mark.parametrize(("minute", "extra", "said"), [(78, None, "78'"), (90, 3, "90+3'"), (45, 0, "45'"), (None, None, None)])
def test_the_minute(minute: int | None, extra: int | None, said: str | None) -> None:
    assert minute_words(minute, extra) == said


def test_the_goals_in_the_order_they_came_with_their_way() -> None:
    events = [event(4, 78, "home", "C. Moreno", "Penalty"), event(1, 34, "home", " C. Moreno "), event(2, 40, "home", "L. Peña", "Missed Penalty"),
              event(3, 45, "away", "A. Castro", extra=2), event(5, 60, "home", "X", "Yellow Card", "Card")]
    assert goals_of(events, (2, 1)) == [Goal("home", 34, None, "C. Moreno"), Goal("away", 45, 2, "A. Castro"), Goal("home", 78, None, "C. Moreno", "penalty")]
    assert goals_of(events, (3, 1)) is None, "the list is a goal behind the score"
    assert goals_of(events, (1, 1)) is None, "and here it still has one that was taken back"
    assert goals_of([], (0, 0)) == []


def test_an_own_goal_counts_for_whom_the_score_says() -> None:
    """The provider files it under either team: which one is seen against the score."""
    own = [event(1, 12, "home", "D. Rojas", "Own Goal")]
    assert goals_of(own, (0, 1)) == [Goal("away", 12, None, "D. Rojas", "own")]
    assert goals_of(own, (1, 0)) == [Goal("home", 12, None, "D. Rojas", "own")]
    both = [event(1, 12, "home", "D. Rojas", "Own Goal"), event(2, 50, "away", "L. Peña", "Own Goal")]
    assert goals_of(both, (1, 1)) is None, "either way adds up: nobody knows whose each one is"


def test_a_shoot_out_is_not_told_as_goals() -> None:
    events = [event(1, 34, "home", "C. Moreno"), event(2, 120, "home", "A. Castro", "Penalty", comments="Penalty Shootout"), event(3, 50, None, "Nobody")]
    assert goals_of(events, (1, 0)) == [Goal("home", 34, None, "C. Moreno")]


def test_who_was_sent_off() -> None:
    events = [event(1, 30, "home", "A", "Yellow Card", "Card"), event(3, 64, "away", None, "Second Yellow card", "Card"), event(2, 50, "home", "L. Herrera", "Red Card", "Card", extra=1)]
    assert sent_off(events) == [SentOff("home", 50, 1, "L. Herrera"), SentOff("away", 64, None, None)]
    assert [c.at for c in sent_off(events)] == ["50+1'", "64'"]
