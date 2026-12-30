"""BE-153: which matches in play are read between two passes of the minute (``fbi.ingestion.live_score``), without a database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from apps.worker import scheduler

from fbi.ingestion.live_match import LiveMatchState
from fbi.ingestion.live_score import (
    ASKS_MAX,
    BEHIND_MAX,
    FEWER_LOOKS,
    WAKE,
    LiveScore,
    Said,
    Score,
    events_of,
    read_list,
)
from fbi.providers.base import RawResponse
from fbi.providers.lanes import LANE_OF_JOB

AT = datetime(2027, 1, 2, 20, 0, tzinfo=UTC)
MATCHES = [(1, 901), (2, 902)]


def event(minute: int, kind: str = "Goal", detail: str = "Normal Goal", player: int = 7) -> dict[str, Any]:
    return {"time": {"elapsed": minute, "extra": None}, "team": {"id": 50}, "player": {"id": player}, "assist": {"id": None}, "type": kind, "detail": detail}


def entry(pid: int, status: str = "1H", home: int | None = 0, away: int | None = 0, events: list[Any] | None = None, elapsed: int = 20) -> dict[str, Any]:
    return {"fixture": {"id": pid, "status": {"short": status, "elapsed": elapsed, "extra": None}}, "goals": {"home": home, "away": away}, "events": events}


def said(*entries: dict[str, Any]) -> dict[int, Said]:
    return read_list({"response": list(entries)}, {901, 902})


def answer(*entries: dict[str, Any]) -> RawResponse:
    return RawResponse(endpoint="/fixtures", params={}, fetched_at=AT, http_status=200, results_count=len(entries), payload_hash="h", file_path="x", bytes_written=1,
                       body={"response": list(entries)})


def held(home: int = 0, away: int = 0, status: str = "1H") -> dict[int, Score]:
    return {901: Score(status, home, away), 902: Score("1H", 0, 0)}


def test_the_list_says_the_status_the_score_and_the_events_of_our_matches_only() -> None:
    goal, card = event(12), event(30, "Card", "Yellow Card", 9)
    one, same = entry(901, "2H", 1, None, [goal, card]), entry(901, "2H", 1, None, [card, goal, "?"])
    got = said(one, entry(777, "1H", 3, 3), entry(902, elapsed=-38), {"fixture": {}}, "?")  # type: ignore[arg-type]
    assert set(got) == {901}, "a match of others says nothing, nor does a minute that cannot be"
    assert got[901].score == Score("2H", 1, 0) and got[901].state == LiveMatchState(901, "2H", 20, None, 1, None)
    assert events_of(one) == events_of(same) and len(got[901].events) == 2, "whatever the order they come in"
    assert events_of(entry(901, events=[event(12, player=8)])) != events_of(entry(901, events=[goal])), "the scorer was corrected"
    assert events_of(entry(901)) == ()


def test_only_the_match_where_something_moved_is_read() -> None:
    memory = LiveScore()
    quiet = said(entry(901), entry(902))
    assert memory.moved(MATCHES, quiet, held()) == []
    assert memory.moved(MATCHES, said(entry(901, home=1), entry(902)), held()) == [(1, 901)], "a goal"
    assert memory.moved(MATCHES, said(entry(901, "HT"), entry(902)), held()) == [(1, 901)], "the first half ended"
    assert LiveScore().moved([(1, 901)], said(entry(901)), {901: Score("NS", 0, 0)}) == [(1, 901)], "it has begun"


def test_an_event_moves_a_match_once_we_know_the_ones_it_had() -> None:
    memory, card = LiveScore(), event(30, "Card", "Yellow Card")
    with_card = said(entry(901, events=[card]), entry(902))
    assert memory.moved(MATCHES, with_card, held()) == [], "never read by this worker: nothing to compare with"
    memory.read([901, 902], answer(entry(901), entry(902)), 1)
    assert memory.moved(MATCHES, with_card, held()) == [(1, 901)]
    memory.read([901], answer(entry(901, events=[card])), 2)
    assert memory.moved(MATCHES, with_card, held()) == []


def test_one_change_is_asked_for_a_few_times_and_another_one_begins_again() -> None:
    memory, goal = LiveScore(), said(entry(901, home=1), entry(902))
    asked = [memory.moved(MATCHES, goal, held()) for _ in range(ASKS_MAX + 2)]
    assert asked == [[(1, 901)]] * ASKS_MAX + [[], []], "a read that does not say it is left to the pass of the minute"
    assert memory.moved(MATCHES, said(entry(901, home=2), entry(902)), held()) == [(1, 901)]
    assert memory.moved(MATCHES, said(entry(901, home=2), entry(902)), held(home=2)) == [], "held: nothing to ask"


def test_a_match_that_leaves_the_list_has_ended() -> None:
    memory = LiveScore()
    assert memory.moved(MATCHES, said(entry(902)), held()) == [], "never on the list: it has not begun, or the provider does not follow it"
    memory.moved(MATCHES, said(entry(901), entry(902)), held())
    gone = [memory.moved(MATCHES, said(entry(902)), held()) for _ in range(ASKS_MAX + 1)]
    assert gone == [[(1, 901)]] * ASKS_MAX + [[]]
    assert memory.moved(MATCHES, said(entry(901), entry(902)), held()) == [] and memory.moved(MATCHES, said(entry(902)), held()) == [(1, 901)], "it came back, and left again"


def test_a_goal_taken_away_is_believed_the_second_time_the_list_says_it() -> None:
    memory, fewer = LiveScore(), said(entry(901, home=1), entry(902))
    assert memory.moved(MATCHES, fewer, held(home=2)) == []
    assert memory.at_least() == {901: 2, 902: 0}, "until then no reading takes it away"
    assert memory.moved(MATCHES, fewer, held(home=2)) == [(1, 901)] and memory.at_least()[901] == 1
    memory.moved(MATCHES, said(entry(901, home=2), entry(902)), held(home=2))
    assert memory.moved(MATCHES, fewer, held(home=2)) == [], "it was a list from before: the count begins again"


def test_the_same_answer_given_twice_does_not_take_a_goal_away() -> None:
    """BE-157: 29 Dec 2026, 20:30:12 and 20:30:30, the same answer to the letter; at 20:30:50 the two goals were there again."""
    memory, old, new = LiveScore(), said(entry(901, home=1), entry(902)), said(entry(901, home=2), entry(902))
    assert [memory.moved(MATCHES, old, held(home=2), answer="a") for _ in range(2)] == [[], []] and memory.at_least()[901] == 2
    assert memory.moved(MATCHES, new, held(home=2), answer="b") == [], "the goal never went"
    assert memory.moved(MATCHES, old, held(home=2), answer="c") == [] and memory.moved(MATCHES, old, held(home=2), answer="d") == [(1, 901)], "two answers do take it away"


def test_the_same_answer_three_times_is_believed() -> None:
    """At half time nothing else changes in the list, so another answer may take minutes."""
    memory, fewer = LiveScore(), said(entry(901, "HT", home=1), entry(902))
    assert [memory.moved(MATCHES, fewer, held(home=2, status="HT"), answer="a") for _ in range(FEWER_LOOKS)] == [[]] * (FEWER_LOOKS - 1) + [[(1, 901)]]
    assert memory.at_least()[901] == 1 and memory.moved(MATCHES, fewer, held(home=2, status="HT"), answer="b") == [(1, 901)], "until we hold it"


def test_a_reading_is_held_to_the_goals_of_the_list_three_times_and_then_believed() -> None:
    memory, goal = LiveScore(), said(entry(901, home=1), entry(902))
    for _ in range(BEHIND_MAX):
        memory.moved(MATCHES, goal, held())
        assert memory.at_least()[901] == 1
        memory.read([901], answer(entry(901, home=0)), 1)
    memory.moved(MATCHES, goal, held())
    assert 901 not in memory.at_least(), "a minute of reads against the list: the read is right"
    memory.read([901], answer(entry(901, home=0)), 1)
    memory.moved(MATCHES, goal, held())
    assert 901 not in memory.at_least(), "and it stays so while they do not agree"
    memory.read([901], answer(entry(901, home=1)), 1)
    memory.moved(MATCHES, goal, held(home=1))
    assert memory.at_least()[901] == 1
    memory.without_the_list()
    assert memory.at_least() == {}


def test_what_is_known_of_a_match_goes_when_we_no_longer_follow_it() -> None:
    memory = LiveScore()
    memory.read([901, 902], answer(entry(901, events=[event(5)]), entry(902)), 1)
    memory.forget_all_but({902})
    assert memory.moved(MATCHES, said(entry(901), entry(902)), held()) == [], "nothing to compare its events with any more"
    assert memory.moved(MATCHES, said(entry(901), entry(902, events=[event(9)])), held()) == [(2, 902)]


def test_every_match_is_read_whole_once_a_minute() -> None:
    memory, minute = LiveScore(), timedelta(seconds=60)
    seconds = [0, 20, 40, 59.8, 80, 100, 120.1, 140, 185]
    assert [s for s in seconds if memory.whole_due(AT + timedelta(seconds=s), every=minute)] == [0, 59.8, 120.1, 185], "a timer a moment early is on time"
    assert memory.whole_due(AT - timedelta(hours=1), every=minute), "a clock put back does not stop the follow"


def test_the_job_wakes_every_20_seconds_only_with_its_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib

    assert scheduler.LIVE_SCORE is False and scheduler.LIVE_WAKE_SECONDS == scheduler.LIVE_MATCH_SECONDS == 60
    monkeypatch.setenv("FBI_LIVE_SCORE", "1")
    try:
        on = importlib.reload(scheduler)
        assert on.LIVE_SCORE is True and on.LIVE_WAKE_SECONDS == WAKE.total_seconds() == 20 and on.LIVE_MATCH_SECONDS == 60
    finally:
        monkeypatch.delenv("FBI_LIVE_SCORE")
        importlib.reload(scheduler)


def test_its_requests_go_in_the_lane_of_the_matches_in_play() -> None:
    assert LANE_OF_JOB["live_score"] == LANE_OF_JOB["live_match_capture"] == "directo"
    assert "live_score" in scheduler.WORKER_JOB_TYPES
