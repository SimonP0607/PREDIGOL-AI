"""Fase 0 del módulo Jugadores (BE-128) against a real database: which competition seasons a short pass recomputes, from when, and that the
worker's catch-up after a restart still counts only whole passes."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.stats import recalc

from .conftest import Seed

S = datetime(2034, 3, 1, 21, 0, tzinfo=UTC)
"""The start of the last pass in these tests (far in the future: no other row of the table comes after it)."""


def _season(cur: psycopg.Cursor[Any], n: int) -> int:
    cur.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                "VALUES (%s, %s, 'Colombia', 'league', 'club', 'domestic_league', true) RETURNING id", (988000 + n, f"Liga R{n}"))
    comp = cur.fetchone()[0]  # type: ignore[index]
    cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2034, true) RETURNING id", (comp,))
    return int(cur.fetchone()[0])  # type: ignore[index]


def _match(cur: psycopg.Cursor[Any], seed: Seed, cs: int, n: int, kickoff: datetime, *, result_at: datetime | None,
           player_at: datetime | None = None, team_at: datetime | None = None) -> int:
    """A match of ``cs``: with a result settled at ``result_at`` (None: not finished) and statistics stored at the times given."""
    cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s), (%s, %s) RETURNING id",
                (988100 + 2 * n, f"Club R{n}a", 988101 + 2 * n, f"Club R{n}b"))
    home, away = (r[0] for r in cur.fetchall())
    finished = result_at is not None
    cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                "status_short, status_group) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (9881000 + n, cs, home, away, kickoff, "FT" if finished else "2H", "finished" if finished else "live"))
    fid = int(cur.fetchone()[0])  # type: ignore[index]
    if finished:
        cur.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away, settled_at) "
                    "VALUES (%s, 1, 0, 0, 0, %s)", (fid, result_at))
    if player_at is not None:
        cur.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, minutes, goals, "
                    "payload_hash, fetched_at) VALUES (%s, 'api-football', %s, 'home', 90, 1, %s, %s)",
                    (fid, 988500 + n, seed.payload_hash, player_at))
    if team_at is not None:
        cur.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, shots, payload_hash, fetched_at) "
                    "VALUES (%s, 'home', 'api-football', 9, %s, %s)", (fid, seed.payload_hash, team_at))
    return fid


def test_only_the_seasons_with_a_finished_match_that_brought_something_new(db: psycopg.Connection[Any], seed: Seed) -> None:
    cur = db.cursor()
    before, after = S - timedelta(hours=2), S + timedelta(minutes=20)
    players = _season(cur, 1)
    _match(cur, seed, players, 1, S - timedelta(hours=2), result_at=before, player_at=after)
    team = _season(cur, 2)
    _match(cur, seed, team, 2, S - timedelta(hours=3), result_at=before, team_at=after)
    result = _season(cur, 3)
    _match(cur, seed, result, 3, S - timedelta(hours=1), result_at=after)
    old = _season(cur, 4)
    _match(cur, seed, old, 4, S - timedelta(hours=5), result_at=before, player_at=before, team_at=before)
    live = _season(cur, 5)
    _match(cur, seed, live, 5, S - timedelta(minutes=50), result_at=None, player_at=after)
    long_ago = _season(cur, 6)
    _match(cur, seed, long_ago, 6, S - recalc.LOOKBACK - timedelta(days=1), result_at=before, player_at=after)
    turned, turned_before = _season(cur, 7), _season(cur, 8)   # their lists were found to be the other way round (BE-136)
    for n, (cs, at) in enumerate(((turned, after), (turned_before, before)), start=7):
        cur.execute("INSERT INTO core.side_corrections (fixture_id, source, block, reason, men, apart, known_from, version, built_at) "
                    "VALUES (%s, 'api-football', 'statistics', 'matches', 22, 22, %s, 'sides-v2', %s)",
                    (_match(cur, seed, cs, n, S - timedelta(hours=5), result_at=before, player_at=before), S - timedelta(hours=5), at))
    found = recalc.seasons_since(db, S, S + timedelta(minutes=40))
    mine = {players, team, result, old, live, long_ago, turned, turned_before}
    assert found & mine == {players, team, result, turned}, "a match in play, a match with nothing new and one too old do not count"


def test_a_season_too_big_for_a_short_pass_waits_for_the_night(db: psycopg.Connection[Any], seed: Seed,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    cur = db.cursor()
    small, big = _season(cur, 11), _season(cur, 12)
    _match(cur, seed, small, 11, S - timedelta(hours=2), result_at=S + timedelta(minutes=5))
    for n in range(3):
        _match(cur, seed, big, 20 + n, S - timedelta(days=n, hours=2), result_at=S + timedelta(minutes=5))
    monkeypatch.setattr(recalc, "MAX_MATCHES", 2)
    assert recalc.split_large(db, {small, big}) == ({small}, {big})
    assert recalc.split_large(db, set()) == (set(), set())


def test_from_the_start_of_the_last_pass_that_finished(db: psycopg.Connection[Any]) -> None:
    db.execute("INSERT INTO analytics.stat_runs (started_at, finished_at, calc_version, code_version) VALUES "
               "(%s, %s, 'stats-docs-v1', 'abc'), (%s, %s, 'stats-docs-v1', 'abc+recalc'), (%s, NULL, 'stats-docs-v1', 'abc+recalc')",
               (S - timedelta(hours=14), S - timedelta(hours=13, minutes=35), S, S + timedelta(minutes=2), S + timedelta(minutes=30)))
    assert recalc.last_pass_start(db) == S, "a short pass counts, an unfinished one does not"


@contextmanager
def _borrowed(conn: psycopg.Connection[Any]) -> Iterator[psycopg.Connection[Any]]:
    yield conn


def test_the_workers_catch_up_counts_only_whole_passes(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    monkeypatch.setattr(scheduler, "_connect", lambda: _borrowed(db))
    db.execute("DELETE FROM analytics.stat_runs WHERE finished_at > now() - interval '20 hours'")
    db.execute("INSERT INTO analytics.stat_runs (started_at, finished_at, calc_version, code_version) VALUES "
               "(now() - interval '2 hours', now() - interval '110 minutes', 'stats-docs-v1', 'abc+recalc')")
    assert scheduler._stats_pass_needed() is True, "a short pass is not a whole pass: the catch-up still runs"
    db.execute("INSERT INTO analytics.stat_runs (started_at, finished_at, calc_version, code_version) VALUES "
               "(now() - interval '8 hours', now() - interval '7 hours 35 minutes', 'stats-docs-v1', 'abc')")
    assert scheduler._stats_pass_needed() is False
