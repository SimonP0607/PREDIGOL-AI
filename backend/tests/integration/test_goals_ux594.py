"""«Goles de tus equipos» (UX-594): each goal of a match in play and its end, for who follows one of its teams or rang its bell for them.

* A score that is not the one read before is a goal: «¡Gol de …!» to who follows the team that scored, «Gol de …» to the rest; one taken back says so;
  the end is told once, and by whom when it was decided on penalties. A reading that moves only the minute says nothing.
* Once per reader and per reading, however many times the messenger looks. What was read more than five minutes ago is not told late.
* A match that began before the quiet hours is told until it ends; one that begins inside them, only to who rang its bell.
* They are not counted in the day's ceiling; on a device the last one of a match takes the place of the one before; «Avisos» keeps how each match ended.
* The category has its switch, the bell rings for the goals too, and in a match in play only for them.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.customer import push as rules
from fbi.messaging import push_jobs
from tests.integration.test_customer_push import (
    OTHER,
    READER,
    Browser,
    World,
    client,
    code,
    database,
    dispatch,
    fresh,
    notices,
    uid,
    world,
)

pytestmark = pytest.mark.integration
__all__ = ["database", "fresh", "world"]

EVENING = datetime(2026, 12, 30, 1, 0, tzinfo=UTC)
"""Eight in the evening in Colombia."""


def read(dsn: str, fixture: int, at: datetime, status: str, minute: int | None, home: int | None, away: int | None, extra: int | None = None) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("INSERT INTO core.fixture_live_states (fixture_id, observed_at, status_short, elapsed, extra, goals_home, goals_away, payload_hash) "
                     "VALUES (%s, %s, %s, %s, %s, %s, %s, 'pushB7')", (fixture, at, status, minute, extra, home, away))


def look(dsn: str, at: datetime) -> int:
    with psycopg.connect(dsn) as conn:
        done = push_jobs.goals_now(conn, at=at)
        conn.commit()
        return done


def follow(dsn: str, email: str, world: World, *teams: str) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        for team in teams:
            conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id) VALUES (%s, 'team', %s, %s)", (uid(dsn, email), world.ids[team], world.ids[team]))


def told(dsn: str, email: str) -> list[tuple[str, str]]:
    return [(n["title"], n["body"]) for n in notices(dsn, uid(dsn, email)) if n["category"] == "goals"]


@pytest.fixture()
def readers(fresh: str) -> Iterator[dict[str, Browser]]:
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("DELETE FROM core.fixture_live_states")
    devices = {}
    for email in (READER, OTHER):
        devices[email] = Browser()
        assert client(email).post("/api/v1/me/push/devices", json=devices[email].body()).status_code == 201
    yield devices


def test_each_goal_the_one_taken_back_and_the_end(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("nacional", "millonarios", EVENING, "live")
    follow(fresh, READER, world, "nacional")
    follow(fresh, OTHER, world, "millonarios")
    minute = timedelta(minutes=1)
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    assert look(fresh, EVENING + minute) == 0, "nobody scored yet"
    read(fresh, match, EVENING + 34 * minute, "1H", 34, 1, 0)
    at = EVENING + 34 * minute + timedelta(seconds=20)
    assert (look(fresh, at), look(fresh, at + timedelta(seconds=15))) == (2, 0), "once"
    read(fresh, match, EVENING + 40 * minute, "1H", 40, 1, 0)
    assert look(fresh, EVENING + 41 * minute) == 0, "only the minute moved"
    read(fresh, match, EVENING + 47 * minute, "1H", 45, 1, 1, extra=2)
    look(fresh, EVENING + 47 * minute)
    read(fresh, match, EVENING + 49 * minute, "1H", 45, 1, 0, extra=4)
    look(fresh, EVENING + 49 * minute)
    read(fresh, match, EVENING + 110 * minute, "FT", 90, 1, 0)
    look(fresh, EVENING + 111 * minute)
    look(fresh, EVENING + 112 * minute)
    end = ("Terminó: Atlético Nacional 1-0 Millonarios", "Mira los goles, las estadísticas y la crónica.")
    assert told(fresh, READER) == [
        ("¡Gol de Atlético Nacional!", "Atlético Nacional 1-0 Millonarios · 34'"), ("Gol de Millonarios", "Atlético Nacional 1-1 Millonarios · 45+2'"),
        ("Gol anulado", "Sigue Atlético Nacional 1-0 Millonarios · 45+4'"), end]
    assert [t for t, _ in told(fresh, OTHER)] == ["Gol de Atlético Nacional", "¡Gol de Millonarios!", "Gol anulado", end[0]]
    dispatch(fresh, EVENING + 113 * minute)
    with psycopg.connect(fresh) as conn:
        for kind in ("all", "matches"):
            listed = rules.inbox(conn, uid(fresh, READER), at=EVENING + timedelta(hours=3), kind=kind)
            assert ([n["title"] for n in listed["items"]], listed["total"]) == ([end[0]], 1), "a goal is news while the match goes on"


def test_on_a_device_the_last_one_takes_the_place_of_the_one_before_and_none_counts(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("santafe", "junior", EVENING, "live")
    follow(fresh, READER, world, "junior")
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    tags, words = [], []
    for n in range(1, 6):
        at = EVENING + timedelta(minutes=10 * n)
        read(fresh, match, at, "1H", 10 * n, 0, n)
        look(fresh, at + timedelta(seconds=15))
        report, seen = dispatch(fresh, at + timedelta(seconds=16))
        assert (report.sent, len(seen)) == (1, 1), "five goals are five notices, past the three a day of the others"
        payload = readers[READER].read(seen[0].content)
        tags.append(payload["tag"])
        words.append(payload["title"])
        assert seen[0].headers["urgency"] == "high" and payload["url"] == f"/matches/{match}"
    assert set(tags) == {f"goals:{match}"} and set(words) == {"¡Gol de Junior!"}


def test_penalties_say_who_won(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("junior", "nacional", EVENING, "live")
    follow(fresh, READER, world, "nacional")
    read(fresh, match, EVENING, "ET", 118, 2, 2)
    read(fresh, match, EVENING + timedelta(minutes=9), "PEN", 120, 2, 2)
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, pen_home, pen_away) "
                     "VALUES (%s, 2, 2, 2, 2, 3, 4)", (match,))
    look(fresh, EVENING + timedelta(minutes=10))
    assert told(fresh, READER) == [("Atlético Nacional gana por penales", "2-2 con Junior, y 4-3 en los penales.")]


@pytest.mark.parametrize(("kickoff", "goal", "rung", "tells"), [
    (EVENING + timedelta(hours=1), EVENING + timedelta(hours=2, minutes=30), False, True),  # nine in the evening: told at half past ten too
    (EVENING + timedelta(hours=7), EVENING + timedelta(hours=8), False, False),  # three in the morning
    (EVENING + timedelta(hours=7), EVENING + timedelta(hours=8), True, True)])
def test_at_night(readers: dict[str, Browser], fresh: str, world: World, kickoff: datetime, goal: datetime, rung: bool, tells: bool) -> None:
    match = world.match("nacional", "junior", kickoff, "live")
    follow(fresh, READER, world, "nacional")
    if rung:
        with psycopg.connect(fresh, autocommit=True) as conn:
            conn.execute("INSERT INTO customer.match_alerts (user_id, fixture_id, minutes_before, goals) VALUES (%s, %s, NULL, true)", (uid(fresh, READER), match))
    read(fresh, match, kickoff, "1H", 1, 0, 0)
    read(fresh, match, goal, "2H", 60, 1, 0)
    assert look(fresh, goal + timedelta(seconds=20)) == int(tells)
    report, _ = dispatch(fresh, goal + timedelta(seconds=30))
    assert report.sent == int(tells)


def test_what_was_read_long_ago_is_not_told_late_and_a_category_left_is_not_told(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("nacional", "santafe", EVENING, "live")
    follow(fresh, READER, world, "nacional")
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    read(fresh, match, EVENING + timedelta(minutes=5), "1H", 5, 1, 0)
    assert look(fresh, EVENING + timedelta(minutes=11)) == 0
    assert client(READER).put("/api/v1/me/push/categories", json={"goals": False}).json()["goals"] is False
    read(fresh, match, EVENING + timedelta(minutes=12), "1H", 12, 2, 0)
    assert look(fresh, EVENING + timedelta(minutes=12, seconds=20)) == 0


def test_the_bell_also_for_the_goals(readers: dict[str, Browser], fresh: str, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime.now(UTC)
    reader = client(READER)
    to_come, playing, over = (world.match("santafe", "millonarios", now + timedelta(hours=2)), world.match("junior", "millonarios", now - timedelta(minutes=30), "live"),
                              world.match("junior", "santafe", now - timedelta(hours=3), "finished"))

    def ring(match: int, **body: Any) -> Any:
        return reader.put(f"/api/v1/me/match-alerts/{match}", json=body)
    said = ring(to_come, minutes_before=30, goals=True).json()
    assert (said["on"], said["minutes_before"], said["goals"]) == (True, 30, True)
    assert ring(to_come, minutes_before=15).json()["goals"] is False, "a page from before says nothing of the goals"
    assert ring(playing, minutes_before=None, goals=True).json()["goals"] is True
    assert reader.get(f"/api/v1/me/match-alerts/{playing}").json()["on"] is True
    assert code(ring(playing, minutes_before=30, goals=True)) == "match_started" == code(ring(over, minutes_before=None, goals=True))
    assert code(ring(to_come, minutes_before=None)) == "bad_minutes"
    read(fresh, playing, now - timedelta(minutes=2), "1H", 28, 0, 0)
    read(fresh, playing, now - timedelta(minutes=1), "1H", 29, 0, 1)
    assert look(fresh, now) == 1 and told(fresh, READER) == [("Gol de Millonarios", "Junior 0-1 Millonarios · 29'")]
    assert rules.CAPPED == ("result", "lineup", "digest", "picks", "pools")
