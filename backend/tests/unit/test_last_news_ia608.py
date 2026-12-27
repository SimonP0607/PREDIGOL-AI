"""IA-608: the last read of the news of a match, about two hours before its kick-off - its switch, its window and its choice (pure)."""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from fbi.ai import collectors, last_news
from fbi.ai import day as ai_day
from fbi.ai.config import AiSettings
from fbi.ai.day import DayFixture
from fbi.ops import flow, job_book, run_watchdog

AT = datetime(2031, 6, 16, 17, 0, tzinfo=UTC)


def fx(i: int, league: int | None, *, minutes: int = 120, club: str | None = None, market: bool = True) -> DayFixture:
    return DayFixture(i, AT + timedelta(minutes=minutes), 1, "x", None, 5, "A", "B", market, None, 5, 1.0, False, league, club)


def test_born_off_and_only_on_turns_it_on() -> None:
    assert last_news.mode({}) == "off" and last_news.mode({last_news.SWITCH: "shadow"}) == "off" and last_news.mode({last_news.SWITCH: "on"}) == "on"


def test_it_ends_before_the_final_pass_may_begin_and_starts_after_the_second_one() -> None:
    assert last_news.UNTIL == ai_day.FINAL_FROM and last_news.FROM < ai_day.PRE_FROM
    assert timedelta(minutes=last_news.EVERY_MINUTES) * 2 <= last_news.FROM - last_news.UNTIL, "a pass that is late still finds the match"


def test_only_level_a_in_its_window_the_nearest_first() -> None:
    fixtures = [fx(1, 39, minutes=149), fx(2, 39, minutes=101), fx(3, 39, minutes=100), fx(4, 39, minutes=151), fx(5, 999_001),
                fx(6, 999_001, club="A"), fx(7, 999_001, club="B"), fx(8, 239, market=False)]
    assert [f.fixture_id for f in last_news.near(fixtures, at=AT)] == [2, 6, 8, 1], (
        "the Premier League, a big club in a small cup and Colombia's Primera A, priced or not; not at a hundred minutes, nor before its hour")


def test_a_match_searched_a_moment_ago_waits_and_a_pass_is_bounded() -> None:
    fixtures = [fx(1, 39), fx(2, 39), fx(3, 39)]
    searched = {1: AT - timedelta(minutes=89), 2: AT - timedelta(minutes=90)}
    assert [f.fixture_id for f in last_news.eligible(fixtures, at=AT, searched=searched)] == [2, 3], "searched long enough ago, or never"
    many = [fx(100 + i, 39) for i in range(30)]
    assert len(last_news.eligible(many, at=AT, searched={})) == last_news.MAX_PER_RUN


@pytest.mark.parametrize(("days", "back"), [(collectors.SEARCH_DAYS, 7), (collectors.LAST_DAYS, 1)])
def test_the_last_search_asks_for_the_last_day_alone(monkeypatch: pytest.MonkeyPatch, days: int, back: int) -> None:
    asked: list[dict[str, str]] = []

    def exa(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content))
        return httpx.Response(200, content=json.dumps({"results": [], "costDollars": {"total": 0.007}}))

    monkeypatch.setenv("EXA_API_KEY", "k")
    search = collectors.default_search(dataclasses.replace(AiSettings.from_env(), search="exa"), httpx.MockTransport(exa), days=days)
    assert search is not None
    search("Club A Club B", AT)
    assert asked[0]["startPublishedDate"][:10] == (AT - timedelta(days=back)).date().isoformat()


def test_the_job_is_registered_where_a_job_must_be() -> None:
    from apps.worker import scheduler

    assert last_news.JOB in scheduler.WORKER_JOB_TYPES and last_news.JOB in job_book.BOOKED_JOB_TYPES and last_news.JOB in run_watchdog.JOB_TIMEOUTS
    assert any(last_news.JOB in jobs for jobs in flow.STAGE_JOBS.values())
