"""How a season ends, in a real database (IA-696, migration 0221): the engine's step leaves its reading and the figures of the table made of the
same seasons; the clubs new to the league are told apart by the league they come from; a past day worked out now uses the results of that day and
nothing after, once; the newest row is the one of now and the newest of each day makes the line; the table refuses to be changed, and going back
drops it only while it is empty. The transaction of each test is rolled back; the migration runs on a scratch database."""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import psycopg
import pytest
from alembic import command
from alembic.config import Config

from fbi.competitions import scenario_store as store
from fbi.competitions import season_outlook as so
from fbi.competitions import season_strengths as ss
from tests.integration.conftest import ADMIN_URL, REPO_ROOT, _dsn

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 20, 12, tzinfo=UTC)
START = datetime(2026, 8, 15, 19, tzinfo=UTC)
CLUBS = list(range(69601, 69621))
GONE, UP = 69621, 69620
"""The club that went down last summer, and the one that came up in its place (it played in the second division: league 141)."""
COMP, SECOND, NOW, BEFORE, THEIRS = 69501, 69502, 69601, 69600, 69602
SIMS = 120
LEAGUE = 140


@pytest.fixture
def season(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> Iterator[psycopg.Connection[Any]]:
    """Spain's first division of 2026/27 (league 140), a round a week, played until ``AT``; the whole season before it; and the second division's."""
    monkeypatch.setenv(store.SWITCH, "shadow")
    for comp, league, name in ((COMP, LEAGUE, "La Liga"), (SECOND, 141, "Segunda División")):
        db.execute("INSERT INTO core.competitions (id, provider_league_id, name, country, type, entity_scope, competition_type) "
                   "VALUES (%s, %s, %s, 'Spain', 'league', 'club', 'domestic_league')", (comp, league, name))
    for cs, comp, year in ((BEFORE, COMP, 2025), (NOW, COMP, 2026), (THEIRS, SECOND, 2025)):
        db.execute("INSERT INTO core.competition_seasons (id, competition_id, season) VALUES (%s, %s, %s)", (cs, comp, year))
    for t in (*CLUBS, GONE):
        db.execute("INSERT INTO core.teams (id, provider_team_id, name) VALUES (%s, %s, %s)", (t, t, f"Club {t}"))
    rng = np.random.default_rng(6)
    n = 69_000_000

    def add(cs: int, clubs: list[int], first: datetime, *, until: datetime, rounds: int = 38) -> None:
        nonlocal n
        ring = clubs[1:]
        for r in range(rounds):
            turn = [clubs[0], *(ring[(k + r) % len(ring)] for k in range(len(ring)))]
            for i in range(len(clubs) // 2):
                h, a = turn[i], turn[-1 - i]
                h, a = (h, a) if (r // len(ring) + r + i) % 2 == 0 else (a, h)
                n += 1
                ko = first + timedelta(days=7 * r, hours=i % 3)
                done = ko < until
                db.execute("INSERT INTO core.fixtures (id, provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, status_short, "
                           "status_group, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                           (n, n, cs, h, a, ko, f"Regular Season - {r + 1}", "FT" if done else "NS", "finished" if done else "scheduled", first - timedelta(days=60)))
                if done:  # loaded in November: the day a result was recorded says nothing of the day it was known
                    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)",
                               (n, int(rng.poisson(1.9 - (h - CLUBS[0]) * 0.05)), int(rng.poisson(1.5 - (a - CLUBS[0]) * 0.04)),
                                max(ko + timedelta(hours=2), datetime(2026, 11, 1, tzinfo=UTC))))

    add(BEFORE, [*CLUBS[:-1], GONE], START - timedelta(days=364), until=AT)
    add(THEIRS, [UP, GONE], START - timedelta(days=364), until=AT, rounds=3)
    add(NOW, CLUBS, START, until=AT)
    yield db


def rows(db: psycopg.Connection[Any]) -> list[tuple[Any, ...]]:
    return db.execute(f"SELECT as_of, rebuilt, version, model, sims, jsonb_array_length(content->'tables') FROM {so.TABLE} ORDER BY id").fetchall()


def test_a_step_of_the_engine_leaves_how_the_season_ends(season: psycopg.Connection[Any]) -> None:
    prepared = store.prepare(season, LEAGUE, 2026, at=AT, sims=SIMS)
    assert prepared is not None and prepared.new == {UP: ss.Arrival.FROM_BELOW}, "it played in the division below"
    assert prepared.model["model"] == ss.VERSION and prepared.model["n_train"] == 380 + 190
    reading = store.compute(prepared)
    assert store.write(season, reading, code_version="test") is not None
    assert rows(season) == [(AT, False, so.VERSION, ss.VERSION, SIMS, 1)]
    kept = season.execute(f"SELECT reading ? 'outlook' FROM {store.TABLE} ORDER BY id DESC LIMIT 1").fetchone()
    assert kept == (False,), "once, in its own table"
    now = so.newest(season, NOW)
    assert now is not None and now["as_of"] == AT
    [table] = now["content"]["tables"]
    assert (table["played"], table["left"], len(table["teams"])) == (190, 190, 20) and now["content"]["without"] == []
    assert [(z["kind"], z["first"], z["last"], z["label"]["es"]) for z in table["zones"]][:2] == [("champion", 1, 1, "Campeón"), ("continental", 1, 4, "Champions League")]
    told = {t["team"]: o["probabilidad"] for t in reading["tables"][0]["teams"] for o in t["objetivos"] if o["objetivo"] == "titulo"}
    assert {t["team"]: t["zones"][0] for t in table["teams"]} == pytest.approx(told, abs=1e-4), "the same seasons as the reading's"
    assert store.write(season, store.compute(prepared), code_version="test") is None and len(rows(season)) == 1, "the same inputs are written once"


def test_a_past_day_is_worked_out_with_what_was_known_that_day_and_once(season: psycopg.Connection[Any]) -> None:
    first = store.rebuild(season, LEAGUE, 2026, now=AT, sims=SIMS, limit=3)
    assert (first["written"], first["without"], first["there"]) == (3, 0, 0)
    line = so.line(season, NOW)
    assert [r["day"].isoformat() for r in line] == ["2026-08-14", "2026-08-15", "2026-08-22"] and all(r["rebuilt"] for r in line)
    assert [r["content"]["tables"][0]["played"] for r in line] == [0, 10, 20], "a round a week: the eve, and the end of each match day"
    assert sum(t["points"] for t in line[0]["content"]["tables"][0]["teams"]) == 0
    again = store.rebuild(season, LEAGUE, 2026, now=AT, sims=SIMS, limit=1)
    assert (again["there"], again["written"]) == (3, 1), "a day that has its figures is not worked out again"
    # what was said of a past day does not move with what came later
    later = season.execute("SELECT id FROM core.fixtures WHERE competition_season_id = %s AND kickoff_at > %s AND status_group = 'finished'",
                           (NOW, line[2]["as_of"])).fetchall()
    season.execute("UPDATE core.fixture_results SET goals_home = 9, goals_away = 0 WHERE fixture_id = ANY(%s)", ([i for i, in later],))
    prepared = store.prepare(season, LEAGUE, 2026, at=line[2]["as_of"], sims=SIMS, focus=(), rebuilt=True)
    assert prepared is not None and so.named(store.compute(prepared)["outlook"]["content"]) == line[2]["content"]


def test_the_line_keeps_the_last_of_each_day_and_the_newest_is_the_one_of_now(season: psycopg.Connection[Any]) -> None:
    content = {"tables": [{"key": "k", "zones": []}], "without": []}
    for hour, mark in ((3, "a"), (12, "b"), (20, "c")):
        so.write(season, competition_season_id=NOW, league_id=LEAGUE, season=2026, at=AT.replace(hour=hour), sims=1, input_hash=mark * 64, content=content)
    so.write(season, competition_season_id=NOW, league_id=LEAGUE, season=2026, at=AT - timedelta(days=9), sims=1, input_hash="d" * 64, content=content, rebuilt=True)
    assert [(r["day"].isoformat(), r["as_of"].hour) for r in so.line(season, NOW)] == [("2026-12-11", 12), ("2026-12-19", 3), ("2026-12-20", 20)], "the day of Bogotá"
    newest = so.newest(season, NOW)
    assert newest is not None and newest["as_of"].hour == 20 and not newest["rebuilt"], "a past day worked out later is not the one of now"
    assert so.newest(season, BEFORE) is None and so.line(season, BEFORE) == []
    assert so.write(season, competition_season_id=NOW, league_id=LEAGUE, season=2026, at=AT, sims=1, input_hash="e" * 64, content={"tables": [], "without": []}) is None


def test_the_last_thing_said_of_a_season_is_how_it_ended(season: psycopg.Connection[Any]) -> None:
    """IA-699: with no match left on its calendar the engine's step does not read it any more, and its newest figures would be the ones of the eve."""
    sooner = START + timedelta(days=7 * 37) - (AT - timedelta(days=1))  # the whole season is played: its last round was yesterday
    season.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at - %s, created_at = created_at - %s, status_short = 'FT', status_group = 'finished' "
                   "WHERE competition_season_id = %s", (sooner, sooner, NOW))
    season.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) SELECT f.id, 1, 0 FROM core.fixtures f WHERE f.competition_season_id = %s "
                   "AND NOT EXISTS (SELECT 1 FROM core.fixture_results r WHERE r.fixture_id = f.id)", (NOW,))
    season.execute("UPDATE core.fixture_results r SET settled_at = f.kickoff_at + interval '2 hours' FROM core.fixtures f WHERE f.id = r.fixture_id AND f.competition_season_id = %s",
                   (NOW,))
    assert store.last_word(season, at=AT, sims=SIMS) == {"seasons": 0, "written": 0, "errors": []}, "nothing was ever said of it"
    eve = store.prepare(season, LEAGUE, 2026, at=AT - timedelta(days=5), sims=SIMS)
    assert eve is not None and store.write(season, store.compute(eve), code_version="test") is not None
    before = so.newest(season, NOW)
    assert before is not None and before["content"]["tables"][0]["left"] == 10 and before["sims"] == SIMS
    assert store.last_word(season, at=AT, sims=SIMS, code_version="test") == {"seasons": 1, "written": 1, "errors": []}
    newest = so.newest(season, NOW)
    assert newest is not None and (newest["as_of"], newest["sims"], newest["rebuilt"]) == (AT, 0, False), "nothing was left to play out"
    [table] = newest["content"]["tables"]
    assert (table["played"], table["left"]) == (380, 0) and [t["decided"][0] for t in table["teams"]] == ["in"] + ["out"] * 19
    assert store.last_word(season, at=AT + timedelta(hours=1), sims=SIMS) == {"seasons": 1, "written": 0, "errors": []}, "once"
    assert store.last_word(season, at=AT + timedelta(days=40), sims=SIMS)["seasons"] == 0, "and for a month"


def test_a_second_team_is_told_by_its_name_and_a_change_of_it_is_another_reading(season: psycopg.Connection[Any]) -> None:
    before = store.prepare(season, LEAGUE, 2026, at=AT, sims=SIMS)
    season.execute("UPDATE core.teams SET name = 'Real Sociedad II' WHERE id = %s", (CLUBS[3],))
    after = store.prepare(season, LEAGUE, 2026, at=AT, sims=SIMS)
    assert before is not None and after is not None
    assert not before.inputs.barred and sorted(after.inputs.barred) == [CLUBS[3]] and before.hash != after.hash
    [table] = store.compute(after)["outlook"]["content"]["tables"]
    assert [t["team"] for t in table["teams"] if t["second_team"]] == [CLUBS[3]]


def _cfg() -> Config:
    cfg = Config(os.path.join(REPO_ROOT, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(REPO_ROOT, "migrations"))
    return cfg


def test_0221_adds_one_append_only_table_and_goes_back_only_while_it_is_empty(migrated_database: str) -> None:
    scratch, previous = "fbi_test_m0221", os.environ.get("FBI_DATABASE_URL")

    def drop() -> None:
        with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
            admin.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()", (scratch,))
            admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')

    def shape(c: psycopg.Connection[Any]) -> list[tuple[Any, ...]]:
        return c.execute("SELECT table_schema, table_name, column_name, data_type, is_nullable FROM information_schema.columns WHERE table_schema NOT IN "
                         "('pg_catalog', 'information_schema') AND (table_schema, table_name) <> ('intel', 'season_outlooks') ORDER BY 1, 2, ordinal_position").fetchall()

    drop()
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{scratch}"')
    dsn = _dsn(scratch)
    os.environ["FBI_DATABASE_URL"] = dsn.replace("postgresql://", "postgresql+psycopg://")
    try:
        command.upgrade(_cfg(), "0221")
        with psycopg.connect(dsn, autocommit=True) as c:
            after = shape(c)
        command.downgrade(_cfg(), "-1")
        with psycopg.connect(dsn, autocommit=True) as c:
            assert shape(c) == after and c.execute("SELECT to_regclass('intel.season_outlooks')").fetchone() == (None,)
        command.upgrade(_cfg(), "0221")
        with psycopg.connect(dsn, autocommit=True) as c:
            c.execute("INSERT INTO core.competitions (id, provider_league_id, name, type, entity_scope, competition_type) VALUES (1, 140, 'P', 'league', 'club', 'domestic_league')")
            c.execute("INSERT INTO core.competition_seasons (id, competition_id, season) VALUES (1, 1, 2026)")
            so.write(c, competition_season_id=1, league_id=LEAGUE, season=2026, at=AT, sims=1, input_hash="a" * 64, content={"tables": [{}], "without": []})
            for change in (f"UPDATE {so.TABLE} SET sims = 2", f"DELETE FROM {so.TABLE}"):
                with pytest.raises(psycopg.errors.CheckViolation):
                    c.execute(change)
            with pytest.raises(psycopg.errors.CheckViolation):
                so.write(c, competition_season_id=1, league_id=LEAGUE, season=2026, at=datetime.now(UTC) + timedelta(days=1), sims=1, input_hash="a" * 64,
                         content={"tables": [{}], "without": []})
        with pytest.raises(Exception, match="0221 downgrade refused"):
            command.downgrade(_cfg(), "-1")
    finally:
        drop()
        if previous is None:
            os.environ.pop("FBI_DATABASE_URL", None)
        else:
            os.environ["FBI_DATABASE_URL"] = previous
