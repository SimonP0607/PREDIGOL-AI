"""BE-153 against a real PostgreSQL: the list says what moved, only that is read, and a reading from before never reaches the reader."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from apps.worker import scheduler

from fbi.core.errors import ProviderError
from fbi.ingestion import live_score
from fbi.ingestion.live_match import fixtures_to_follow
from fbi.ingestion.live_score import BEHIND_MAX, LiveScore, follow
from fbi.providers.base import RawResponse
from tests.integration.test_live_match import FakeProvider, _body, fixture_in_play

__all__ = ["fixture_in_play"]

Match = tuple[int, int, dict[str, int]]


class Feed(FakeProvider):
    """The list and the read, each one saying what the test wants."""

    def __init__(self, conn: psycopg.Connection, listed: list[Any], bodies: list[dict[str, Any]]) -> None:
        super().__init__(conn, bodies)
        self.listed = listed
        self.lists = 0
        self.same = False
        """Whether the list is the same answer every time, to the letter."""

    async def fetch_live_fixtures(self) -> RawResponse:
        body = self.listed.pop(0)
        if isinstance(body, Exception):
            raise body
        self.lists += 1
        return RawResponse(endpoint="/fixtures", params={"live": "all"}, fetched_at=datetime.now(UTC), http_status=200, results_count=1,
                           payload_hash="list-never-stored" if self.same else f"list-never-stored-{self.lists}", file_path=None, bytes_written=0, body=body)  # type: ignore[arg-type]


@pytest.fixture
def conn(migrated_database: str, fixture_in_play: Match) -> Iterator[psycopg.Connection]:
    fid, _, meta = fixture_in_play
    with psycopg.connect(migrated_database) as c:
        c.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (datetime.now(UTC) - timedelta(minutes=105), fid))
        c.commit()
        meta["ko"] = int((datetime.now(UTC) - timedelta(minutes=105)).timestamp())
        yield c
        c.rollback()
        c.execute("DELETE FROM core.fixture_live_states WHERE fixture_id = %s", (fid,))
        c.execute("DELETE FROM core.fixtures WHERE id = %s", (fid,))
        c.execute("DELETE FROM raw.ingestion_payloads WHERE run_id IN (SELECT id FROM raw.ingestion_runs WHERE job_type = 'live_score')")
        c.execute("DELETE FROM raw.ingestion_runs WHERE job_type = 'live_score'")
        c.commit()


def say(match: Match, short: str, home: int, away: int, *, elapsed: int = 80, cards: int = 0) -> dict[str, Any]:
    _, pid, meta = match
    body = _body(pid, meta["league"], meta["season"], 77001, 77002, short=short, elapsed=elapsed, gh=home, ga=away, kickoff=datetime.fromtimestamp(meta["ko"], UTC))
    body["response"][0]["events"] = [
        {"time": {"elapsed": 10 + n, "extra": None}, "team": {"id": 77001}, "player": {"id": n, "name": "A"}, "assist": {"id": None, "name": None}, "type": "Goal",
         "detail": "Normal Goal", "comments": None} for n in range(1, home + away + 1)
    ] + [{"time": {"elapsed": 60 + n, "extra": None}, "team": {"id": 77002}, "player": {"id": 90 + n, "name": "B"}, "assist": {"id": None, "name": None}, "type": "Card",
          "detail": "Yellow Card", "comments": None} for n in range(cards)]
    return body


def none_in_play() -> dict[str, Any]:
    return {"response": []}


def score(conn: psycopg.Connection, fid: int) -> tuple[str, int, int]:
    row = conn.execute("SELECT status_short, goals_home, goals_away FROM core.fixture_live_states WHERE fixture_id = %s ORDER BY observed_at DESC LIMIT 1", (fid,)).fetchone()
    assert row is not None
    return row[0], row[1], row[2]


def runs(conn: psycopg.Connection) -> dict[str, int]:
    return {str(t): int(n) for t, n in conn.execute("SELECT job_type, count(*) FROM raw.ingestion_runs WHERE job_type IN ('live_score', 'live_match_capture') GROUP BY 1")}


async def test_between_two_minutes_only_what_moved_is_read(conn: psycopg.Connection, fixture_in_play: Match) -> None:
    fid, pid, _ = fixture_in_play
    matches, memory, before = [(fid, pid)], LiveScore(), runs(conn)
    zero, goal, card, end = say(fixture_in_play, "2H", 0, 0), say(fixture_in_play, "2H", 1, 0), say(fixture_in_play, "2H", 1, 0, cards=1), say(fixture_in_play, "FT", 1, 0, elapsed=90, cards=1)
    feed = Feed(conn, [zero, zero, goal, card, card, none_in_play()], [zero, goal, card, end])

    whole = await follow(conn, feed, matches, whole=True, memory=memory)
    assert whole.states_written == 1 and score(conn, fid) == ("2H", 0, 0)
    quiet = await follow(conn, feed, matches, whole=False, memory=memory)
    assert quiet.run_id is None and quiet.requests == 0 and len(feed.calls) == 1, "nothing moved: the list, and no more"
    scored = await follow(conn, feed, matches, whole=False, memory=memory)
    assert scored.states_written == 1 and score(conn, fid) == ("2H", 1, 0) and feed.calls[-1] == [pid]
    await follow(conn, feed, matches, whole=False, memory=memory)
    assert conn.execute("SELECT count(*) FROM core.fixture_events WHERE fixture_id = %s", (fid,)).fetchone() == (2,), "the card, a few seconds after it was shown"
    assert (await follow(conn, feed, matches, whole=False, memory=memory)).run_id is None
    ended = await follow(conn, feed, matches, whole=False, memory=memory)
    assert ended.ended == [fid] and score(conn, fid) == ("FT", 1, 0), "it left the list: read at once, and handed to the settlement"
    assert fixtures_to_follow(conn, at=datetime.now(UTC)) == [] and not feed.listed and not feed.bodies

    after = runs(conn)
    assert after.get("live_match_capture", 0) - before.get("live_match_capture", 0) == 1, "a read of some matches is not said to be a read of all"
    assert after.get("live_score", 0) - before.get("live_score", 0) == 3
    assert conn.execute("SELECT count(*) FROM raw.ingestion_payloads WHERE hash LIKE 'list-never-stored%'").fetchone() == (0,)


async def test_a_reading_from_before_does_not_take_a_goal_away(conn: psycopg.Connection, fixture_in_play: Match) -> None:
    """28 Dec 2026: the read said 1-1, and 25 seconds later 0-0 again, while the list said 1-1 both times."""
    fid, pid, _ = fixture_in_play
    matches, memory = [(fid, pid)], LiveScore()
    zero, one = say(fixture_in_play, "2H", 0, 0), say(fixture_in_play, "2H", 1, 1)
    old, new = say(fixture_in_play, "2H", 0, 0, elapsed=82), say(fixture_in_play, "2H", 1, 1, elapsed=83)
    feed = Feed(conn, [zero, one, one, one, one], [zero, one, old, new])
    await follow(conn, feed, matches, whole=True, memory=memory)
    await follow(conn, feed, matches, whole=False, memory=memory)
    assert score(conn, fid) == ("2H", 1, 1)
    minute = await follow(conn, feed, matches, whole=True, memory=memory)
    assert minute.behind == [pid] and minute.states_written == 0 and score(conn, fid) == ("2H", 1, 1)
    assert conn.execute("SELECT count(*) FROM core.fixture_events WHERE fixture_id = %s", (fid,)).fetchone() == (2,), "nor its events"
    assert conn.execute("SELECT notes FROM raw.ingestion_runs WHERE id = %s", (minute.run_id,)).fetchone() == ("1 followed, 1 requests, 1 reading(s) from before declined",)
    again = await follow(conn, feed, matches, whole=False, memory=memory)
    assert again.behind == [] and conn.execute("SELECT elapsed FROM core.fixture_live_states WHERE fixture_id = %s ORDER BY observed_at DESC LIMIT 1", (fid,)).fetchone() == (83,)


async def test_a_goal_that_was_taken_away_goes_when_the_list_says_it_twice(conn: psycopg.Connection, fixture_in_play: Match) -> None:
    fid, pid, _ = fixture_in_play
    matches, memory = [(fid, pid)], LiveScore()
    one, zero = say(fixture_in_play, "2H", 1, 0), say(fixture_in_play, "2H", 0, 0, elapsed=84)
    feed = Feed(conn, [one, zero, zero], [one, zero])
    await follow(conn, feed, matches, whole=True, memory=memory)
    first = await follow(conn, feed, matches, whole=False, memory=memory)
    assert first.run_id is None and score(conn, fid) == ("2H", 1, 0)
    await follow(conn, feed, matches, whole=False, memory=memory)
    assert score(conn, fid) == ("2H", 0, 0)


async def test_an_answer_from_before_given_twice_does_not_take_a_goal_away(conn: psycopg.Connection, fixture_in_play: Match) -> None:
    """BE-157: the minute's pass falls on the second time the same old answer comes; its own read is from before too, and it is declined."""
    fid, pid, _ = fixture_in_play
    matches, memory = [(fid, pid)], LiveScore()
    one, zero = say(fixture_in_play, "2H", 1, 0), say(fixture_in_play, "2H", 0, 0, elapsed=79)
    feed = Feed(conn, [one, zero, zero, one], [one, zero, one])
    await follow(conn, feed, matches, whole=True, memory=memory)
    feed.same = True
    await follow(conn, feed, matches, whole=False, memory=memory)
    minute = await follow(conn, feed, matches, whole=True, memory=memory)
    assert minute.behind == [pid] and minute.states_written == 0 and score(conn, fid) == ("2H", 1, 0)
    feed.same = False
    assert (await follow(conn, feed, matches, whole=False, memory=memory)).behind == [] and score(conn, fid) == ("2H", 1, 0), "asked for again, and there it is"


async def test_a_read_that_never_agrees_with_the_list_is_believed_in_the_end(conn: psycopg.Connection, fixture_in_play: Match) -> None:
    fid, pid, _ = fixture_in_play
    matches, memory = [(fid, pid)], LiveScore()
    listed, reads = say(fixture_in_play, "2H", 2, 0), [say(fixture_in_play, "2H", 1, 0, elapsed=70 + n) for n in range(BEHIND_MAX + 1)]
    feed = Feed(conn, [listed] * (BEHIND_MAX + 1), reads)
    for _ in range(BEHIND_MAX):
        report = await follow(conn, feed, matches, whole=True, memory=memory)
        assert report.behind == [pid] and report.states_written == 0
    assert (await follow(conn, feed, matches, whole=True, memory=memory)).behind == [] and score(conn, fid) == ("2H", 1, 0)


async def test_without_the_list_the_minute_goes_on_as_always(conn: psycopg.Connection, fixture_in_play: Match) -> None:
    fid, pid, _ = fixture_in_play
    matches, memory, zero = [(fid, pid)], LiveScore(), say(fixture_in_play, "2H", 0, 0)
    feed = Feed(conn, [ProviderError("/fixtures: HTTP 500"), ProviderError("/fixtures: HTTP 500")], [zero])
    assert (await follow(conn, feed, matches, whole=False, memory=memory)).run_id is None and feed.calls == []
    assert (await follow(conn, feed, matches, whole=True, memory=memory)).states_written == 1 and score(conn, fid) == ("2H", 0, 0)
    nobody = Feed(conn, [], [])
    assert (await follow(conn, nobody, [], whole=True, memory=memory)).requests == 0, "nothing in play: not even the list"


async def test_the_job_of_the_worker_asks_the_list_only_with_its_switch(conn: psycopg.Connection, fixture_in_play: Match, migrated_database: str,
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    fid = fixture_in_play[0]
    zero, goal = say(fixture_in_play, "2H", 0, 0), say(fixture_in_play, "2H", 1, 0)
    feed = Feed(conn, [zero, goal], [zero, say(fixture_in_play, "2H", 0, 0, elapsed=81), goal])

    async def aclose() -> None: ...
    feed.aclose = aclose  # type: ignore[attr-defined]
    monkeypatch.setattr("scripts.capture_odds._client", lambda: None)
    monkeypatch.setattr("fbi.providers.api_football.ApiFootballProvider", lambda client: feed)
    monkeypatch.setattr(scheduler, "_connect", lambda: psycopg.connect(migrated_database))
    monkeypatch.setattr(scheduler, "_request_settlement", lambda *a: None)
    monkeypatch.setattr(scheduler, "LIVE_MATCH_RESERVE", 0)
    monkeypatch.setattr(live_score, "MEMORY", LiveScore())

    await scheduler._live_match_tick()
    assert len(feed.calls) == 1 and len(feed.listed) == 2, "off: the follow of the minute, and no list"
    monkeypatch.setattr(scheduler, "LIVE_SCORE", True)
    await scheduler._live_match_tick()
    assert len(feed.calls) == 2 and len(feed.listed) == 1, "on, the first wake-up: whole"
    await scheduler._live_match_tick()
    assert len(feed.calls) == 3 and not feed.listed and score(conn, fid) == ("2H", 1, 0), "the next one: the goal"
