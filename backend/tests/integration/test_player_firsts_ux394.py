"""UX-394: a season's first match with each counter is found without reading the season to its end.

``player_matches.season_firsts`` read every sheet of a competition season, and the page of a man reads it for each competition of his
latest matches: three seasons for a goalkeeper of the Premier League, the Champions League and his national team. Where the provider records
every counter, each has its first match in the season's first days, so the season is now read in order, a stretch at a time, until every
counter has one.

Here: whatever the stretch, the first matches are the ones of reading the whole season at once (the query it was, kept below as the
reference) - with counters that come late, one that never comes, sheets without detail, a line of nobody known, a line without minutes,
a match without a settled score and extras observed twice; and the read stops at the stretch where the last counter appears."""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.repositories import fetch_all
from fbi.api.services import player_matches as pm
from fbi.people import player_sheet as ps

from .conftest import Seed
from .test_season_players_ux373 import _fixtures, _players, _sheet
from .test_stats_documents_db import _league

pytestmark = pytest.mark.integration
WHOLE_SEASON_SQL = f"""
WITH s AS (
  SELECT ps.fixture_id, ps.provider_player_id, ps.team_side, f.kickoff_at, {", ".join("ps." + c for c in pm.STATS_COLUMNS)}
    FROM core.fixture_player_stats ps
    JOIN core.fixtures f ON f.id = ps.fixture_id
    JOIN core.players p ON p.provider_player_id = ps.provider_player_id
    JOIN market.fixture_outcomes o ON o.fixture_id = ps.fixture_id AND o.competition_season_id = %(cs)s
                                  AND o.goals_ft_home IS NOT NULL AND o.goals_ft_away IS NOT NULL
   WHERE f.competition_season_id = %(cs)s AND ps.source = 'api-football' AND ps.minutes > 0
),
x AS (
  SELECT DISTINCT ON (e.fixture_id, e.provider_player_id) e.fixture_id, e.provider_player_id, {", ".join("e." + c for c in pm.EXTRA_COLUMNS)}
    FROM core.fixture_player_extras e
   WHERE e.fixture_id IN (SELECT fixture_id FROM s)
   ORDER BY e.fixture_id, e.provider_player_id, e.observed_at DESC
)
SELECT s.fixture_id, s.team_side, min(s.kickoff_at) AS kickoff_at,
       {", ".join(f"bool_or(s.{c} IS NOT NULL) AS {c}" for c in pm.STATS_COLUMNS)},
       {", ".join(f"bool_or(x.{c} IS NOT NULL) AS {c}" for c in pm.EXTRA_COLUMNS)}
  FROM s LEFT JOIN x ON x.fixture_id = s.fixture_id AND x.provider_player_id = s.provider_player_id
 GROUP BY s.fixture_id, s.team_side
"""
"""``FIRSTS_SQL`` as it was before UX-394: every team sheet of the season in one statement."""
STATS = tuple(c for c in ps.ZERO_COUNTS if c in pm.STATS_COLUMNS)
EXTRAS = tuple(c for c in ps.ZERO_COUNTS if c in pm.EXTRA_COLUMNS)


def whole_season(db: psycopg.Connection[Any], cs: int) -> dict[str, datetime]:
    sides = [ps.SideSheet(int(r["fixture_id"]), str(r["team_side"]), r["kickoff_at"],
                          {c: (1.0 if r[c] else None) for c in (*pm.STATS_COLUMNS, *pm.EXTRA_COLUMNS)})
             for r in fetch_all(db, WHOLE_SEASON_SQL, {"cs": cs})]
    return ps.first_matches(sides, ps.detailed_sides(sides))


def extras(db: psycopg.Connection[Any], seed: Seed, fixture: int, player: int, at: datetime, **given: int | None) -> None:
    row = {c: given.get(c) for c in pm.EXTRA_COLUMNS}
    db.execute("INSERT INTO core.fixture_player_extras (fixture_id, provider_player_id, observed_at, team_side, offsides, dribbled_past, "
               "penalties_won, penalties_committed, penalties_saved, payload_hash, normalizer_version) "
               "VALUES (%s, %s, %s, 'home', %s, %s, %s, %s, %s, %s, 't')", (fixture, player, at, *row.values(), seed.payload_hash))


def season(db: psycopg.Connection[Any], seed: Seed, starts: dict[str, int], *, teams: int = 7) -> tuple[int, list[tuple[int, datetime, int, int]]]:
    """A season of ``teams * (teams - 1)`` finished matches, a day apart, with a sheet of four known men each. ``starts``: the match
    (from 0) from which the provider writes a counter; a counter that is not there is never written. Passes and goals, from the first."""
    cs, _teams, _ = _league(db, seed, teams)
    _players(db, 994000, 4)
    matches = _fixtures(db, cs)
    dice = random.Random(394)
    for k, (fid, at, _home, _away) in enumerate(matches):
        for provider, side in ((994000, "home"), (994001, "home"), (994002, "away"), (994003, "away")):
            written = {c: dice.choice((0, 1, 2)) for c in STATS if c in starts and k >= starts[c] and dice.random() < 0.7}
            _sheet(db, seed, fid, provider, side, **{"passes_total": 20 + k, "goals": 1, **written})
            late = {c: dice.choice((0, 1)) for c in EXTRAS if c in starts and k >= starts[c] and dice.random() < 0.7}
            if late:
                # the extras are observed more than once: the newest row is the one that counts
                extras(db, seed, fid, provider, at + timedelta(hours=2))
                extras(db, seed, fid, provider, at + timedelta(hours=5), **late)
    return cs, matches


@pytest.mark.parametrize("step", [1, 2, 5, 24, 1000])
def test_the_first_matches_are_the_ones_of_the_whole_season_whatever_the_stretch(db: psycopg.Connection[Any], seed: Seed, step: int) -> None:
    starts = {"shots_total": 0, "shots_on": 3, "tackles": 11, "saves": 25, "red_cards": 40, "offsides": 2, "penalties_won": 30}
    cs, matches = season(db, seed, starts)
    first, last = matches[0], matches[-1]
    # a side nobody of which has passes has no detail: what its men have is not the provider's way of writing this season
    db.execute("UPDATE core.fixture_player_stats SET passes_total = NULL, dribbles_attempts = 4 WHERE fixture_id = %s AND team_side = 'away'",
               (matches[5][0],))
    # nor does the line of nobody known count, the one without minutes, or a match whose score is not settled
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, payload_hash, fetched_at, "
               "minutes, passes_total, fouls_drawn) VALUES (%s, 'api-football', 995999, 'away', 'x', %s, now(), 90, 30, 2)",
               (first[0], seed.payload_hash))
    db.execute("UPDATE core.fixture_player_stats SET minutes = 0, duels_total = 5 WHERE fixture_id = %s AND provider_player_id = 994002",
               (matches[12][0],))
    db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (last[0],))
    db.execute("UPDATE core.fixture_player_stats SET blocks = 1 WHERE fixture_id = %s AND provider_player_id = 994000", (last[0],))

    want = whole_season(db, cs)
    assert want["passes_total"] == want["goals"] == first[1]
    for counter, k in starts.items():
        assert want[counter] >= matches[k][1], counter
    assert want["red_cards"] > want["tackles"] > want["shots_on"] > first[1], "each from its own match on"
    for never in ("dribbles_attempts", "fouls_drawn", "duels_total", "blocks", "penalties_saved"):
        assert never not in want, never
    assert pm.first_matches(db, cs, step=step) == want


def test_the_season_is_read_no_further_than_its_last_first_match(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every counter is written from the first matches on, as in a league the provider covers whole: of 42 matches, the first stretch."""
    cs, matches = season(db, seed, dict.fromkeys(ps.ZERO_COUNTS, 0))
    read: list[int] = []

    def counted(conn: Any, sql: str, params: Any = None) -> list[dict[str, Any]]:
        rows = fetch_all(conn, sql, params)
        if sql is pm.FIRSTS_SQL:
            read.append(len(params["ids"]))
        return rows

    monkeypatch.setattr(pm, "fetch_all", counted)
    want = whole_season(db, cs)
    assert set(want) == set(ps.ZERO_COUNTS) and max(want.values()) <= matches[pm.FIRSTS_STEP - 1][1]
    assert pm.first_matches(db, cs) == want
    assert read == [pm.FIRSTS_STEP], "one stretch of the season, and not its 42 matches"

    # a counter that comes later is looked for further: twice as many matches each time
    read.clear()
    last_first = max(want, key=lambda c: want[c])
    column = "s" if last_first in STATS else "e"
    table = "core.fixture_player_stats s" if column == "s" else "core.fixture_player_extras e"
    db.execute(f"UPDATE {table} SET {last_first} = NULL FROM core.fixtures f "
               f"WHERE f.id = {column}.fixture_id AND f.competition_season_id = %s AND f.kickoff_at < %s", (cs, matches[30][1]))
    want = whole_season(db, cs)
    assert want[last_first] >= matches[30][1]
    assert pm.first_matches(db, cs) == want
    assert read == [pm.FIRSTS_STEP, min(2 * pm.FIRSTS_STEP, len(matches) - pm.FIRSTS_STEP)]


def test_a_season_without_a_sheet_and_one_that_does_not_exist(db: psycopg.Connection[Any], seed: Seed) -> None:
    cs, _teams, _ = _league(db, seed, 4)
    assert pm.first_matches(db, cs) == {} == whole_season(db, cs)
    assert pm.first_matches(db, 31_999) == {}
