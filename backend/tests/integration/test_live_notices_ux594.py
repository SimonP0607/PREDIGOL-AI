"""The readers' notices, in depth (UX-594): what happens in a match, how much each reader is told of it and what stays on their phone.

* A match in play is told while it happens - that it begins, each goal with who scored it, the one taken back, a man sent off, the half-time and the
  end - once per reader and per reading. What was read more than five minutes ago is not told late.
* Three places decide, and the closest one wins: the profile («Lo importante», «Todo», «Elijo yo»), one team, one match - which may be silenced.
* A goal told before anybody knew who scored it is written again, without a sound, in the place of the first one.
* A match that began before the quiet hours is told until it ends; one that begins inside them, only to who rang its bell.
* On a device the last notice of a match takes the place of the one before, and the results that end together go in one: none is lost.
* Before the match: that it changed its hour, that it was put off, its line-ups and - for who asks - its chronicle.
* In «Avisos», a match is one card with everything that was told of it.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, time, timedelta
from typing import Any

import httpx
import psycopg
import pytest

from fbi.customer import push as rules
from fbi.messaging import push_jobs
from tests.integration.helpers import scalar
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
    run_jobs,
    save,
    uid,
    world,
)

pytestmark = pytest.mark.integration
__all__ = ["database", "fresh", "world"]

EVENING = datetime(2026, 12, 30, 1, 0, tzinfo=UTC)
"""Eight in the evening in Colombia."""
MINUTE = timedelta(minutes=1)
NACIONAL, MILLONARIOS, SANTAFE, JUNIOR = "Atlético Nacional", "Millonarios", "Santa Fe", "Junior"


def read(dsn: str, fixture: int, at: datetime, status: str, minute: int | None, home: int | None, away: int | None, extra: int | None = None) -> None:
    """A reading of a match in play, as the worker leaves it every twenty seconds when something moved."""
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("INSERT INTO core.fixture_live_states (fixture_id, observed_at, status_short, elapsed, extra, goals_home, goals_away, payload_hash) "
                     "VALUES (%s, %s, %s, %s, %s, %s, %s, 'pushB7')", (fixture, at, status, minute, extra, home, away))


def event(dsn: str, fixture: int, seq: int, minute: int, side: str, name: str | None, at: datetime, detail: str = "Normal Goal", kind: str = "Goal") -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, player_name, event_type, detail, payload_hash, fetched_at) "
                     "VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, 'pushB7', %s)", (fixture, seq, minute, side, name, kind, detail, at))


def look(dsn: str, at: datetime) -> int:
    with psycopg.connect(dsn) as conn:
        done = push_jobs.live_now(conn, at=at)
        conn.commit()
        return done


def follow(dsn: str, email: str, world: World, *teams: str) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        for team in teams:
            conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id) VALUES (%s, 'team', %s, %s)", (uid(dsn, email), world.ids[team], world.ids[team]))


def told(dsn: str, email: str) -> list[tuple[str, str, str]]:
    return [(n["category"], n["title"], n["body"]) for n in notices(dsn, uid(dsn, email))]


@pytest.fixture()
def readers(fresh: str) -> Iterator[dict[str, Browser]]:
    with psycopg.connect(fresh, autocommit=True) as conn:
        for table in ("core.fixture_live_states", "core.fixture_events", "core.fixture_kickoff_changes"):
            conn.execute(f"DELETE FROM {table}")
    devices = {}
    for email in (READER, OTHER):
        devices[email] = Browser()
        assert client(email).post("/api/v1/me/push/devices", json=devices[email].body()).status_code == 201
    yield devices


# ── a match in play ───────────────────────────────────────────────────────────────────

def test_a_match_from_its_beginning_to_its_end(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("nacional", "millonarios", EVENING, "live")
    follow(fresh, READER, world, "nacional")
    follow(fresh, OTHER, world, "millonarios")
    client(READER).put("/api/v1/me/push/level", json={"level": "all"})

    def at(minute: int, status: str, home: int, away: int, clock: int | None = None, extra: int | None = None) -> int:
        """That reading, and what the messenger does with it - and fifteen seconds later, nothing more."""
        moment = EVENING + minute * MINUTE
        read(fresh, match, moment, status, minute if clock is None else clock, home, away, extra)
        done = look(fresh, moment + timedelta(seconds=20))
        assert look(fresh, moment + timedelta(seconds=35)) == 0, "once"
        return done
    read(fresh, match, EVENING - 5 * MINUTE, "NS", None, 0, 0)
    assert at(1, "1H", 0, 0) == 1, "that it begins, only to who gets everything"
    event(fresh, match, 1, 34, "home", "C. Moreno", EVENING + 34 * MINUTE)
    assert at(34, "1H", 1, 0) == 2
    assert at(40, "1H", 1, 0) == 0, "only the minute moved"
    assert at(47, "HT", 1, 0, 45) == 1
    event(fresh, match, 2, 57, "away", "A. Castro", EVENING + 73 * MINUTE)
    assert at(73, "2H", 1, 1, 57) == 2
    event(fresh, match, 3, 64, "home", "L. Herrera", EVENING + 80 * MINUTE, "Red Card", "Card")
    assert at(80, "2H", 1, 1, 64) == 2
    assert at(84, "2H", 1, 2, 68) == 2
    assert at(86, "2H", 1, 1, 70) == 2
    assert at(110, "FT", 1, 1, 90) == 2
    goals = "C. Moreno 34'"
    assert told(fresh, READER) == [
        ("start", f"Empezó {NACIONAL}\u2013{MILLONARIOS}", "Te avisamos de cada gol."),
        ("goals", f"¡Gol de {NACIONAL}! 1\u20130", "C. Moreno, 34'."),
        ("half", f"Descanso: {NACIONAL} 1\u20130 {MILLONARIOS}", f"{goals}."),
        ("goals", f"Gol de {MILLONARIOS}: 1\u20131", f"A. Castro, 57'. Antes: {goals}."),
        ("reds", f"Roja a L. Herrera, de {NACIONAL}", "64'. Van 1\u20131."),
        ("goals", f"Gol de {MILLONARIOS}: 1\u20132", "Minuto 68."),
        ("goals", "Gol anulado: sigue 1\u20131", f"Era de {MILLONARIOS}, 70'."),
        ("end", f"Terminó: {NACIONAL} 1\u20131 {MILLONARIOS}", f"{goals}; A. Castro 57'.")]
    theirs = told(fresh, OTHER)
    assert [c for c, *_ in theirs] == ["goals", "goals", "reds", "goals", "goals", "end"], "«Lo importante»: neither the start nor the half-time"
    assert [t for _, t, _ in theirs][:2] == [f"Gol de {NACIONAL}: 1\u20130", f"¡Gol de {MILLONARIOS}! 1\u20131"]


def test_who_scored_is_said_when_it_is_known_without_a_sound_and_in_the_same_place(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("santafe", "junior", EVENING, "live")
    follow(fresh, READER, world, "junior")
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    read(fresh, match, EVENING + 23 * MINUTE, "1H", 23, 0, 1)
    now = EVENING + 23 * MINUTE + timedelta(seconds=20)
    assert look(fresh, now) == 1
    first = readers[READER].read(dispatch(fresh, now)[1][0].content)
    assert (first["title"], first["body"], first["silent"]) == (f"¡Gol de {JUNIOR}! 0\u20131", "Minuto 23.", False)
    assert look(fresh, now + MINUTE) == 0, "nobody has said it yet"
    event(fresh, match, 1, 23, "away", "J. Vega", now + 2 * MINUTE)
    assert look(fresh, now + 2 * MINUTE) == 1
    report, seen = dispatch(fresh, now + 2 * MINUTE)
    again = readers[READER].read(seen[0].content)
    assert (again["title"], again["body"], again["silent"], again["tag"]) == (first["title"], "J. Vega, 23'.", True, first["tag"]) and report.sent == 1
    assert seen[0].headers["urgency"] == "low"
    assert look(fresh, now + 3 * MINUTE) == 0 and len(told(fresh, READER)) == 1, "the same notice, not another"
    # a goal nobody named and another after it: the first one is no longer what the reader sees
    read(fresh, match, now + 10 * MINUTE, "1H", 33, 0, 2)
    look(fresh, now + 10 * MINUTE)
    read(fresh, match, now + 12 * MINUTE, "1H", 35, 0, 3)
    look(fresh, now + 12 * MINUTE)
    for seq, minute in ((2, 33), (3, 35)):
        event(fresh, match, seq, minute, "away", "J. Vega", now + 13 * MINUTE)
    assert look(fresh, now + 13 * MINUTE) == 1
    assert [b for _, _, b in told(fresh, READER)][1:] == ["Minuto 33.", "J. Vega, 35'. Antes: J. Vega 23' y J. Vega 33'."]


def test_on_a_device_the_last_one_takes_the_place_of_the_one_before_and_none_is_lost(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("santafe", "junior", EVENING, "live")
    follow(fresh, READER, world, "junior")
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    seen_there: list[dict[str, Any]] = []
    for n in range(1, 6):
        at = EVENING + 10 * n * MINUTE
        read(fresh, match, at, "1H", 10 * n, 0, n)
        look(fresh, at + timedelta(seconds=15))
        report, seen = dispatch(fresh, at + timedelta(seconds=16))
        assert (report.sent, len(seen)) == (1, 1), "five goals are five notices: until UX-594 the fourth of a day was lost"
        seen_there.append(readers[READER].read(seen[0].content))
        assert seen[0].headers["urgency"] == "high"
    assert {p["tag"] for p in seen_there} == {f"match:{match}"} and {p["url"] for p in seen_there} == {f"/matches/{match}"}
    assert seen_there[0]["match"] == match
    assert seen_there[0]["actions"] == [{"action": "open", "title": "Ver el partido"}, {"action": "mute", "title": "Silenciar este partido"}]


def test_penalties_say_who_won(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("junior", "nacional", EVENING, "live")
    follow(fresh, READER, world, "nacional")
    read(fresh, match, EVENING + 100 * MINUTE, "ET", 118, 2, 2)
    read(fresh, match, EVENING + 140 * MINUTE, "PEN", 120, 2, 2)
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, pen_home, pen_away) "
                     "VALUES (%s, 2, 2, 2, 2, 3, 4)", (match,))
    look(fresh, EVENING + 141 * MINUTE)
    assert told(fresh, READER) == [("end", f"{NACIONAL} gana en penaltis", f"2\u20132 con {JUNIOR}, y 4\u20133 en los penaltis.")]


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


def test_a_man_sent_off_long_ago_and_a_goal_read_long_ago_are_not_told_late(readers: dict[str, Browser], fresh: str, world: World) -> None:
    match = world.match("nacional", "santafe", EVENING, "live")
    follow(fresh, READER, world, "nacional")
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    read(fresh, match, EVENING + 5 * MINUTE, "1H", 5, 1, 0)
    assert look(fresh, EVENING + 11 * MINUTE) == 0
    # the list of events is written again whole each time it changes
    read(fresh, match, EVENING + 60 * MINUTE, "2H", 50, 1, 0)
    event(fresh, match, 1, 20, "away", "L. Peña", EVENING + 60 * MINUTE, "Second Yellow card", "Card")
    assert look(fresh, EVENING + 60 * MINUTE + timedelta(seconds=20)) == 0


# ── who decides ───────────────────────────────────────────────────────────────────────

def test_the_closest_choice_wins(readers: dict[str, Browser], fresh: str, world: World) -> None:
    """The profile, one team, one match (the owner's board: «Gana el más concreto»)."""
    match = world.match("nacional", "junior", EVENING, "live")
    follow(fresh, READER, world, "nacional", "santafe")
    reader, n = client(READER), 0

    def goal() -> list[str]:
        nonlocal n
        n += 1
        at = EVENING + 6 * n * MINUTE
        read(fresh, match, at, "1H", 6 * n, n, 0)
        before = len(told(fresh, READER))
        look(fresh, at + timedelta(seconds=20))
        return [c for c, *_ in told(fresh, READER)[before:]]
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    assert goal() == ["goals"]
    assert reader.put("/api/v1/me/push/categories", json={"goals": False}).json()["goals"] is False
    assert goal() == [], "not in their profile"
    team = f"/api/v1/me/push/teams/{world.ids['nacional']}"
    assert reader.put(team, json={"mode": "own", "topics": ["story", "goals"]}).json() == {"team_id": world.ids["nacional"], "mode": "own", "topics": ["goals", "story"]}
    assert goal() == ["goals"], "but of this team, yes"
    alert = f"/api/v1/me/match-alerts/{match}"
    muted = reader.put(alert, json={"muted": True}).json()
    assert (muted["on"], muted["muted"], muted["goals"], muted["minutes_before"]) == (False, True, False, None)
    assert goal() == [], "and of this match, nothing"
    assert reader.delete(alert).status_code == 204 and goal() == ["goals"]
    assert reader.put(team, json={"mode": "none"}).json()["topics"] == [] and goal() == []
    said = reader.put(alert, json={"minutes_before": None, "goals": True, "more": True})
    assert (said.status_code == 422 and code(said) == "match_started") or said.json()["goals"] is True
    assert reader.put(team, json={"mode": "profile"}).json() == {"team_id": world.ids["nacional"], "mode": "profile", "topics": ["lineup", "reds", "end"]}
    assert code(reader.put(f"/api/v1/me/push/teams/{world.ids['junior']}", json={"mode": "none"})) == "not_followed"
    assert {t["team_id"]: t["mode"] for t in reader.get("/api/v1/me/push").json()["teams"]} == {world.ids["nacional"]: "profile", world.ids["santafe"]: "profile"}


def test_the_levels_and_what_elijo_yo_starts_from(readers: dict[str, Browser], fresh: str) -> None:
    reader = client(READER)
    everything = reader.put("/api/v1/me/push/level", json={"level": "all"}).json()
    assert everything["level"] == "all" and all(everything["categories"].values())
    mine = reader.put("/api/v1/me/push/level", json={"level": "mine"}).json()
    assert mine["level"] == "mine" and all(mine["categories"].values()), "from what they had"
    assert reader.put("/api/v1/me/push/categories", json={"story": False}).json()["story"] is False
    assert reader.put("/api/v1/me/push/level", json={"level": "important"}).json()["categories"]["start"] is False
    back = reader.put("/api/v1/me/push/level", json={"level": "mine"}).json()["categories"]
    assert back["start"] is False and back["goals"] is True
    assert reader.put("/api/v1/me/push/level", json={"level": "none"}).status_code == 422


@pytest.mark.parametrize(("level", "off"), [("important", []), ("all", []), ("all", ["goals", "result"]), ("mine", ["goals", "result", "picks"]), ("mine", [])])
def test_the_jobs_ask_the_database_what_the_rules_say(fresh: str, level: str, off: list[str]) -> None:
    me = uid(fresh, READER)
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("INSERT INTO customer.preferences (user_id, notice_level, push_off) VALUES (%s, %s, %s) "
                     "ON CONFLICT (user_id) DO UPDATE SET notice_level = EXCLUDED.notice_level, push_off = EXCLUDED.push_off", (me, level, off))
        mine = rules.choices(conn, me)
        nobody = uid(fresh, OTHER)
        conn.execute("DELETE FROM customer.preferences WHERE user_id = %s", (nobody,))
        for category in rules.CATEGORIES:
            sql = f"SELECT {push_jobs.CATEGORY_ON.format(u='a.id')} FROM auth.users a WHERE a.id = %(who)s"
            asks = push_jobs._asks(category)
            assert scalar(conn.execute(sql, {**asks, "who": me})) is mine.wants(category), category
            assert scalar(conn.execute(sql, {**asks, "who": nobody})) is rules.Choices().wants(category), f"{category}, of who has no row"


def test_the_bell_also_for_the_goals_and_for_the_rest(readers: dict[str, Browser], fresh: str, world: World) -> None:
    now = datetime.now(UTC)
    reader = client(READER)
    to_come, playing, over = (world.match("santafe", "millonarios", now + timedelta(hours=2)), world.match("junior", "millonarios", now - timedelta(minutes=30), "live"),
                              world.match("junior", "santafe", now - timedelta(hours=3), "finished"))

    def ring(match: int, **body: Any) -> Any:
        return reader.put(f"/api/v1/me/match-alerts/{match}", json=body)
    said = ring(to_come, minutes_before=30, goals=True).json()
    assert (said["on"], said["minutes_before"], said["goals"], said["more"]) == (True, 30, True, False)
    assert ring(to_come, minutes_before=15).json()["goals"] is False, "a page from before says nothing of the goals"
    assert ring(to_come, minutes_before=None, more=True).json()["more"] is True
    assert ring(playing, minutes_before=None, goals=True).json()["goals"] is True
    assert reader.get(f"/api/v1/me/match-alerts/{playing}").json()["on"] is True
    assert code(ring(playing, minutes_before=30, goals=True)) == "match_started" == code(ring(over, minutes_before=None, goals=True))
    assert code(ring(to_come, minutes_before=None)) == "bad_minutes"
    read(fresh, playing, now - 2 * MINUTE, "1H", 28, 0, 0)
    read(fresh, playing, now - MINUTE, "1H", 29, 0, 1)
    assert look(fresh, now) == 1 and told(fresh, READER) == [("goals", f"Gol de {MILLONARIOS}: 0\u20131", "Minuto 29.")]


def test_a_match_with_something_of_theirs_tells_its_goals_whoever_plays(readers: dict[str, Browser], fresh: str, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_WELLBEING", "1")
    match = world.match("santafe", "junior", EVENING, "live")
    save(fresh, uid(fresh, READER), match, "PENDING", None)
    save(fresh, uid(fresh, OTHER), match, "PENDING", None)
    client(OTHER).put("/api/v1/me/push/categories", json={"saved_goals": False})
    read(fresh, match, EVENING, "1H", 1, 0, 0)
    read(fresh, match, EVENING + 23 * MINUTE, "1H", 23, 1, 0)
    assert look(fresh, EVENING + 23 * MINUTE + timedelta(seconds=20)) == 1
    read(fresh, match, EVENING + 110 * MINUTE, "FT", 90, 1, 0)
    assert look(fresh, EVENING + 111 * MINUTE) == 0, "how it ended is what their pick will say"
    assert told(fresh, READER) == [("saved_goals", f"Gol de {SANTAFE}: 1\u20130", "Minuto 23. Tienes un pick en este partido.")]
    # «solo fútbol»: what they saved is a pick, and they asked to see none
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("INSERT INTO customer.wellbeing (user_id, football_only) VALUES (%s, true) ON CONFLICT (user_id) DO UPDATE SET football_only = true", (uid(fresh, READER),))
    try:
        second = world.match("nacional", "junior", EVENING + timedelta(days=1), "live")
        save(fresh, uid(fresh, READER), second, "PENDING", None)
        read(fresh, second, EVENING + timedelta(days=1), "1H", 1, 0, 0)
        read(fresh, second, EVENING + timedelta(days=1, minutes=9), "1H", 9, 1, 0)
        assert look(fresh, EVENING + timedelta(days=1, minutes=10)) == 0
    finally:
        with psycopg.connect(fresh, autocommit=True) as conn:
            conn.execute("DELETE FROM customer.wellbeing WHERE user_id = %s", (uid(fresh, READER),))


# ── before the match ──────────────────────────────────────────────────────────────────

def moved(dsn: str, fixture: int, before: datetime, after: datetime, at: datetime) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (after, fixture))
        conn.execute("INSERT INTO core.fixture_kickoff_changes (fixture_id, observed_at, before_kickoff, after_kickoff) VALUES (%s, %s, %s, %s)", (fixture, at, before, after))


def test_a_match_that_changes_its_hour_or_is_put_off(readers: dict[str, Browser], fresh: str, world: World) -> None:
    at = datetime(2027, 3, 9, 15, 0, tzinfo=UTC)
    saturday, sunday = datetime(2027, 3, 14, 1, 20, tzinfo=UTC), datetime(2027, 3, 14, 21, 0, tzinfo=UTC)
    follow(fresh, READER, world, "junior")
    match = world.match("junior", "nacional", saturday)
    moved(fresh, match, saturday, sunday, at - timedelta(hours=1))
    few = world.match("junior", "santafe", at + timedelta(hours=5))
    moved(fresh, few, at + timedelta(hours=5), at + timedelta(hours=5, minutes=10), at - timedelta(hours=1))
    off = world.match("millonarios", "junior", at + timedelta(days=2))
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("UPDATE core.fixtures SET status_short = 'PST', status_group = 'postponed', updated_at = %s WHERE id = %s", (at, off))
    assert run_jobs(fresh, at).changes == 2 and run_jobs(fresh, at).changes == 0, "each once, and ten minutes are no news"
    assert sorted(told(fresh, READER)) == [
        ("change", f"Aplazado: {MILLONARIOS}\u2013{JUNIOR}", "Todavía no hay nueva fecha."),
        ("change", f"{JUNIOR}\u2013{NACIONAL} cambió de hora", "Ahora es el domingo 14 a las 16:00. Antes: sábado 13, 20:20.")]
    assert told(fresh, OTHER) == []
    client(READER).put("/api/v1/me/push/categories", json={"lineup": False})
    moved(fresh, match, sunday, saturday, at + timedelta(hours=1))
    assert run_jobs(fresh, at + timedelta(hours=2)).changes == 0, "it goes with the line-ups: «Antes del partido»"


def test_the_chronicle_on_the_day_of_the_match_for_who_asks(readers: dict[str, Browser], fresh: str, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    at = datetime(2027, 3, 13, 14, 0, tzinfo=UTC)
    follow(fresh, READER, world, "junior")
    follow(fresh, OTHER, world, "junior")
    client(READER).put("/api/v1/me/push/categories", json={"story": True})
    today, tomorrow, without = (world.match("junior", "nacional", at + timedelta(hours=11, minutes=20)), world.match("santafe", "junior", at + timedelta(hours=30)),
                                world.match("millonarios", "junior", at + timedelta(hours=6)))
    monkeypatch.setattr(push_jobs, "STORIES_SQL", push_jobs.STORIES_SQL.replace("ai.user_narratives", "stories_for_the_test"))
    with psycopg.connect(fresh, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS stories_for_the_test")
        conn.execute("CREATE TABLE stories_for_the_test (fixture_id bigint, status text, version text)")
        conn.execute("GRANT SELECT ON stories_for_the_test TO PUBLIC")
        conn.execute("INSERT INTO stories_for_the_test VALUES (%s, 'ok', 'user-narrative-v3'), (%s, 'ok', 'user-narrative-v3'), (%s, 'rejected', 'user-narrative-v3'), "
                     "(%s, 'ok', 'user-narrative-v4')", (today, tomorrow, without, without))
    try:
        report = run_jobs(fresh, at)
        assert (report.stories, report.errors) == (1, []) and run_jobs(fresh, at + timedelta(hours=1)).stories == 0
        assert told(fresh, READER) == [("story", f"Ya está la crónica de {JUNIOR}\u2013{NACIONAL}", "Qué se juegan, cómo llegan y quién falta. Es hoy a las 20:20.")]
        [seen] = dispatch(fresh, at)[1]
        assert readers[READER].read(seen.content)["silent"] is True
    finally:
        with psycopg.connect(fresh, autocommit=True) as conn:
            conn.execute("DROP TABLE stories_for_the_test")


# ── on the device, and after it ───────────────────────────────────────────────────────

def test_the_results_that_end_together_go_in_one(readers: dict[str, Browser], fresh: str, world: World) -> None:
    me = uid(fresh, READER)
    at = datetime(2026, 12, 29, 20, 0, tzinfo=UTC)
    played = world.match("nacional", "millonarios", at - timedelta(hours=2), "finished")
    for line, status in enumerate(("WIN", "LOSS", "WIN")):
        save(fresh, me, played, status, at, line=line)
    run_jobs(fresh, at)
    report, seen = dispatch(fresh, at)
    [payload] = [readers[READER].read(r.content) for r in seen]
    assert (payload["title"], payload["body"], payload["url"], payload["tag"]) == ("Terminaron 3 de tus picks", "2 ganados y 1 perdido.", "/my-picks", "result:2026-12-29")
    assert report.sent == 3 and {n["status"] for n in notices(fresh, me)} == {"sent"}
    save(fresh, me, played, "LOSS", at + timedelta(minutes=40), line=3)
    run_jobs(fresh, at + timedelta(minutes=41))
    [later] = [readers[READER].read(r.content) for r in dispatch(fresh, at + timedelta(minutes=41))[1]]
    assert (later["title"], later["body"]) == ("Terminaron 4 de tus picks", "2 ganados y 2 perdidos."), "in the place of the one of an hour ago"
    save(fresh, me, played, "WIN", at + timedelta(hours=5), line=4)
    run_jobs(fresh, at + timedelta(hours=5))
    [alone] = [readers[READER].read(r.content) for r in dispatch(fresh, at + timedelta(hours=5))[1]]
    assert alone["title"].startswith("Ganado · "), "hours later, on its own"


def test_the_hours_a_reader_chose(readers: dict[str, Browser], fresh: str) -> None:
    reader, me = client(READER), uid(fresh, READER)
    said = reader.put("/api/v1/me/push/quiet", json={"start": 13, "end": 15}).json()
    assert (said["quiet_start"], said["quiet_end"]) == ("13:00", "15:00")
    nap = datetime(2026, 12, 29, 19, 0, tzinfo=UTC)  # two in the afternoon in Bogotá

    def queue(key: str, at: datetime) -> datetime:
        with psycopg.connect(fresh) as conn:
            rules.queue(conn, user_id=me, category="picks", key=key, title="Hoy hay 3 picks", body="El primero.", url="/picks", at=at, expires_at=at + timedelta(hours=9),
                        zone="America/Bogota")
            conn.commit()
        return next(n["not_before"] for n in notices(fresh, me) if n["dedup_key"] == key)  # type: ignore[no-any-return]
    assert queue("picks:1", nap) == nap + timedelta(hours=1)
    assert queue("picks:2", datetime(2026, 12, 30, 5, 0, tzinfo=UTC)) == datetime(2026, 12, 30, 5, 0, tzinfo=UTC), "midnight is theirs now"
    assert reader.put("/api/v1/me/push/quiet", json={"start": 8, "end": 8}).json()["quiet_start"] == "08:00"
    assert queue("picks:3", nap) == nap, "from an hour to the same one: none"
    assert reader.put("/api/v1/me/push/quiet", json={"start": 24, "end": 8}).status_code == 422


def test_the_check_says_what_the_server_sees(readers: dict[str, Browser], fresh: str, world: World) -> None:
    follow(fresh, READER, world, "junior", "nacional")
    reader = client(READER)
    reader.put(f"/api/v1/me/push/teams/{world.ids['junior']}", json={"mode": "none"})
    said = reader.get("/api/v1/me/push/check").json()
    assert (said["devices"], said["last_title"], said["teams"], said["teams_muted"]) == (1, None, 2, 1)
    assert said["quiet_now"] is (rules.quiet_until(datetime.now(UTC), "America/Bogota") is not None)
    noon = datetime(2026, 12, 29, 17, 0, tzinfo=UTC)
    with psycopg.connect(fresh) as conn:
        rules.queue(conn, user_id=uid(fresh, READER), category="picks", key="picks:9", title="Hoy hay 3 picks", body="El primero.", url="/picks", at=noon,
                    expires_at=noon + timedelta(hours=2), zone="America/Bogota")
        conn.commit()
    dispatch(fresh, noon, lambda _: httpx.Response(400))
    said = reader.get("/api/v1/me/push/check").json()
    assert (said["last_title"], said["last_arrived"]) == ("Hoy hay 3 picks", False)


def test_in_avisos_a_match_is_one_card(readers: dict[str, Browser], fresh: str, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_INBOX", "1")
    now = datetime.now(UTC).replace(microsecond=0)
    kickoff = datetime.combine((now - timedelta(days=1)).date(), time(17, 0), tzinfo=UTC)  # yesterday at noon in Bogotá
    match = world.match("junior", "nacional", kickoff, "live")
    follow(fresh, READER, world, "junior")
    read(fresh, match, kickoff, "1H", 1, 0, 0)
    event(fresh, match, 1, 34, "home", "C. Moreno", kickoff + 34 * MINUTE)
    for minute, status, home in ((34, "1H", 1), (110, "FT", 1)):
        read(fresh, match, kickoff + minute * MINUTE, status, min(minute, 90), home, 0)
        look(fresh, kickoff + minute * MINUTE + timedelta(seconds=20))
        payload = readers[READER].read(dispatch(fresh, kickoff + minute * MINUTE + timedelta(seconds=30))[1][0].content)
    world.result(match, 1, 0)
    reader = client(READER)
    box = reader.get("/api/v1/me/inbox").json()
    assert [(i["match_id"], i["moment"], i["line"]) for i in box["items"]] == [(match, None, "Terminó 1\u20130"), (match, "34'", f"Gol de {JUNIOR}, C. Moreno")]
    [there] = box["matches"]
    assert (there["fixture_id"], there["home"]["name"], there["away"]["name"], there["goals_home"], there["goals_away"]) == (match, JUNIOR, NACIONAL, 1, 0)
    assert (box["total"], box["unread"], payload["badge"]) == (2, 1, 1), "two lines, one card"
    assert reader.get("/api/v1/me/inbox", params={"filter": "matches"}).json()["total"] == 2
    assert reader.get("/api/v1/me/inbox", params={"filter": "account"}).json()["total"] == 0
    assert reader.post("/api/v1/me/inbox/read", json={"ids": [i["id"] for i in box["items"]]}).json() == {"unread": 0}
