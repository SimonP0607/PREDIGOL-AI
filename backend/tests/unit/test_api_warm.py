"""fbi.api.warm: the keeper of the heavy admin reads (AP-A06) - off unless the API's cache is on, one answer at a time,
renewed before it expires, a failure retried later and never raised."""

from __future__ import annotations

import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter

from fbi.ai import outlet_sources
from fbi.api import cache, warm
from fbi.api.routers import football
from fbi.api.services import (
    analytics,
    center,
    challenge_choice,
    explorer,
    matches,
    odds,
    ops,
    pool_keeper,
    streaks,
    transparency,
)
from fbi.competitions import rivalries, round_words, rules


class FakeConn:
    def __init__(self) -> None:
        self.closed = False
        self.rolled_back = False

    def rollback(self) -> None:
        self.rolled_back = True

    def close(self) -> None:
        self.closed = True


@pytest.fixture(autouse=True)
def _clean() -> Any:
    cache.clear()
    yield
    cache.clear()


def test_off_unless_the_api_cache_is_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_API_CACHE", raising=False)
    assert warm.enabled() is False and warm.start() is None
    monkeypatch.setenv("FBI_API_CACHE", "1")
    assert warm.enabled() is True
    for word in ("0", "off", "false", "no"):
        monkeypatch.setenv("FBI_API_WARM", word)
        assert warm.enabled() is False


def test_the_jobs_are_the_heavy_reads_and_renew_before_they_expire() -> None:
    kept = {
        "overview.history": ops.HISTORY_SECONDS, "picks.totals": analytics.TOTALS_SECONDS, "models.consensus": analytics.TOTALS_SECONDS,
        "analytics.competitions": explorer.CACHE_SECONDS, "analytics.coverage": explorer.CACHE_SECONDS,
        "performance": analytics.PERFORMANCE_CACHE_SECONDS, "odds.intelligence": odds.INTELLIGENCE_SECONDS,
        "players.active": center.ACTIVE_SECONDS, "transparency.common": transparency.COMMON_SECONDS, "streaks": streaks.KEPT_SECONDS,
        "challenge": challenge_choice.KEPT_SECONDS, "pools": pool_keeper.KEPT_SECONDS,
        # given at once for a while after they expire (UX-609): what matters is that there is always one at hand
        "home.today": cache.STALE_DAY, "home.board": cache.STALE_DAY, "competitions": cache.STALE_LONG, "matches.today": cache.STALE_PRICE,
    }
    assert {j.name for j in warm.JOBS} == set(kept)
    for job in warm.JOBS:
        assert 0 < job.every_s < kept[job.name]
        # the day's matches ask with today's own dates: their answer is kept too (below)
        assert hasattr(job.read, "recompute") or job.name == "matches.today", "an answer the API keeps"


def test_run_one_computes_on_its_own_connection_and_leaves_the_answer_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    conns: list[FakeConn] = []
    calls: list[int] = []

    @cache.shared(60)
    def heavy(conn: object) -> int:
        calls.append(1)
        return len(calls)

    def connect() -> FakeConn:
        conns.append(FakeConn())
        return conns[-1]

    monkeypatch.setattr(warm, "read_only_connection", connect)
    warm.run_one(warm.Job("heavy", heavy, every_s=30))
    assert len(calls) == 1 and conns[0].closed and conns[0].rolled_back
    assert heavy(object()) == 1 and len(calls) == 1  # the reader finds it ready


def test_no_reader_of_transparency_waits_for_the_blocks_that_are_the_same_for_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """BE-150: the keeper leaves them ready; the page only cuts the published picks in the reader's days, whatever the time zone."""
    monkeypatch.setenv("FBI_API_CACHE", "1")
    monkeypatch.setattr(warm, "read_only_connection", FakeConn)
    computed: list[object] = []

    def common(conn: object, *, at: object) -> str:
        computed.append(conn)
        return "the common blocks"

    monkeypatch.setattr(transparency, "common", common)
    monkeypatch.setattr(transparency, "assemble", lambda conn, *, tz, at, base: (tz, base))
    warm.run_one(next(job for job in warm.JOBS if job.name == "transparency.common"))
    assert len(computed) == 1 and isinstance(computed[0], FakeConn)
    reader: Any = object()
    for tz in ("America/Bogota", "Europe/Madrid"):
        page: Any = transparency.transparency(reader, tz=tz)
        assert page == (tz, "the common blocks")
    assert len(computed) == 1, "computed by the keeper, not by a reader"


def test_who_opens_the_day_finds_its_matches_already_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """BE-162: the keeper asks for the day in Colombia and the page finds that answer, whatever zone its dates are written in."""
    monkeypatch.setenv("FBI_API_CACHE", "1")
    monkeypatch.setattr(warm, "read_only_connection", FakeConn)
    monkeypatch.setattr(warm, "now_utc", lambda: datetime(2026, 12, 31, 3, 0, tzinfo=UTC))
    days: list[tuple[Any, Any]] = []

    def page(conn: object, flt: Any, **asked: Any) -> str:
        days.append((flt.kickoff_after, flt.kickoff_before))
        return "the day"

    monkeypatch.setattr(matches, "page", page)
    warm.run_one(next(job for job in warm.JOBS if job.name == "matches.today"))
    assert days == [(datetime(2026, 12, 30, 5, tzinfo=UTC), datetime(2026, 12, 31, 5, tzinfo=UTC))], "at 03:00 UTC it is still the 30th there"
    reader: Any = object()
    instant = TypeAdapter(datetime).validate_python  # as the route gets it from the address
    for begins, ends in (("2026-12-30T05:00:00.000Z", "2026-12-31T05:00:00.000Z"), ("2026-12-30T00:00:00-05:00", "2026-12-31T00:00:00-05:00")):
        answer: Any = football.get_matches(reader, kickoff_after=instant(begins), kickoff_before=instant(ends), order="asc", limit=200, offset=0)
        assert answer == "the day"
    assert len(days) == 1, "read by the keeper, not by a reader"


def test_the_keeper_asks_for_the_day_word_for_word_as_the_page() -> None:
    script = Path(__file__).resolve().parents[3] / "web/src/lib/earlyScript.ts"
    assert '"/matches?kickoff_after={from}&kickoff_before={to}&order=asc&limit=200&offset=0"' in script.read_text(encoding="utf-8")


def test_the_loop_renews_each_job_when_due_and_retries_a_failure_without_raising(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(warm, "read_rules", lambda: None)
    monkeypatch.setattr(warm, "read_words", lambda: None)
    monkeypatch.setattr(warm, "START_DELAY_S", 0.0)
    monkeypatch.setattr(warm, "POLL_S", 0.01)
    monkeypatch.setattr(warm, "RETRY_S", 0.03)
    ran: dict[str, int] = {"good": 0, "bad": 0}
    both = threading.Event()

    def run_one(job: warm.Job) -> None:
        ran[job.name] += 1
        if job.name == "bad":
            raise RuntimeError("the database said no")
        if ran["good"] >= 2 and ran["bad"] >= 2:
            both.set()

    monkeypatch.setattr(warm, "run_one", run_one)
    stop = threading.Event()
    thread = threading.Thread(
        target=warm._loop,
        args=(stop, (warm.Job("good", lambda c: None, every_s=0.02), warm.Job("bad", lambda c: None, every_s=0.02))),
    )
    thread.start()
    assert both.wait(5), ran  # the good job renewed itself, the bad one was tried again, the loop never died
    stop.set()
    thread.join(5)
    assert not thread.is_alive()


def test_the_loop_stops_at_once_when_asked_before_its_first_read(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []
    monkeypatch.setattr(warm, "read_rules", lambda: called.append("rules"))
    monkeypatch.setattr(warm, "read_words", lambda: called.append("words"))
    monkeypatch.setattr(warm, "run_one", lambda job: called.append(job.name))
    stop = threading.Event()
    stop.set()
    warm._loop(stop, warm.JOBS)
    assert called == ["rules", "words"], "the files are read before the minute of grace (UX-361, IA-599); no answer is"


def test_the_rules_stay_read_and_a_wrong_file_stops_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """UX-361: the files are parsed once per process, before the first reader of a table; a file that does not hold is the request's to
    tell, not the keeper's."""
    rules.library.cache_clear()
    warm.read_rules()
    assert rules.library.cache_info().currsize == 1 and rules.library().files

    def wrong() -> None:
        raise rules.RulesError("39_premier_league/v1.yaml: no")

    monkeypatch.setattr(rules, "library", wrong)
    warm.read_rules()


def test_the_first_match_opened_finds_its_files_read() -> None:
    """IA-599: the classics, the words of the rounds and the names of the outlets are read when the process starts, not by its first reader."""
    kept = (rivalries.rivalries_file, round_words.words_file, outlet_sources._names)
    for read in kept:
        read.cache_clear()
    warm.read_words()
    assert all(read.cache_info().currsize == 1 for read in kept)
    assert outlet_sources.name_of("lanazione.it") == "La Nazione"
