"""PM-05-06 (BE-141) against a real database: the list of absences of a match says how long each man had not played for his team."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.services import idle_spells

from .conftest import Seed
from .test_match_player_season_ux384 import absent, next_match
from .test_player_appearances_ux379 import AT, IDLE, MATE, RIVAL, SCORER, SUB, World, world

pytestmark = pytest.mark.integration
__all__ = ["world"]
TWIN = 979498
GOAL, CHANGE = ("Goal", "Normal Goal"), ("subst", "Substitution 1")


def told(db: psycopg.Connection[Any], fixture: int) -> dict[int, tuple[datetime | None, int, int] | None]:
    clear_cache()
    return {man: a.idle and (a.idle.last_played_at, a.idle.missed, a.idle.unknown) for man, a in absent(db, fixture).items()}


def ago(days: int) -> datetime:
    return AT - timedelta(days=days)


def test_each_absence_says_his_last_match_for_the_team(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    fixture = next_match(world, seed)
    assert told(db, fixture) == {
        SCORER: (ago(14), 0, 0),  # in the eleven of the last one, with no sheet and no change written
        IDLE: (None, 3, 0),  # he never left the bench
        RIVAL: (ago(21), 0, 1),  # nobody wrote who played the last one for his side
    }


def test_the_matches_he_missed_are_of_any_competition(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    w = world
    fixture = next_match(w, seed)
    cup = w.season("Copa EA", 979104, 2034)
    tie = w.match(cup, w.old, w.club, 5, (0, 2))
    w.lineup(tie, "away", [MATE], [SCORER, SUB])
    w.events(tie, (60, "away", *CHANGE, MATE, SUB))
    assert told(db, fixture)[SCORER] == (ago(14), 1, 0), "on the bench, and the change of the cup match was another"
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, is_substitute, payload_hash, "
               "fetched_at) VALUES (%s, 'api-football', %s, 'away', 'x', 90, false, %s, %s), (%s, 'api-football', %s, 'away', 'x', 0, true, %s, %s)",
               (tie, IDLE, w.h, AT, tie, SCORER, w.h, AT))
    after = told(db, fixture)
    assert (after[SCORER], after[IDLE]) == ((ago(14), 1, 0), (ago(5), 0, 0)), "the sheet says it: 90 minutes of one and none of the other"


def test_only_the_matches_before_this_one_and_of_his_team(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    w = world
    fixture = next_match(w, seed)
    later = w.match(w.second, w.club, w.rival, -10, (1, 0))
    w.lineup(later, "home", [IDLE], [])
    w.events(later, (5, "home", *GOAL, IDLE, None))
    elsewhere = w.match(w.first, w.old, w.rival, 2, (1, 0))
    w.lineup(elsewhere, "home", [SCORER], [])
    long_ago = w.match(w.second, w.club, w.rival, 401, (1, 0))
    w.lineup(long_ago, "home", [IDLE], [])
    found = told(db, fixture)
    assert (found[IDLE], found[SCORER]) == ((None, 3, 0), (ago(14), 0, 0))
    db.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (AT + timedelta(days=7) - idle_spells.WINDOW, long_ago))
    assert told(db, fixture)[IDLE] == (AT + timedelta(days=7) - idle_spells.WINDOW, 3, 0), "the first day of the window"
    db.execute("UPDATE core.fixtures SET status_group = 'cancelled' WHERE id = %s", (long_ago,))
    assert told(db, fixture)[IDLE] == (None, 3, 0), "a match nobody played"


def test_no_more_matches_than_the_limit(db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    fixture = next_match(world, seed)
    monkeypatch.setattr(idle_spells, "MATCHES", 2)
    found = told(db, fixture)
    assert (found[IDLE], found[SCORER]) == ((None, 2, 0), (ago(14), 0, 0)), "the two newest"


def test_a_match_with_the_sides_the_other_way_round(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    """sides-v2 (BE-136): the line-ups of the last match were given to the other side, and the correction says so."""
    w = world
    fixture = next_match(w, seed)
    wrong = w.match(w.second, w.club, w.rival, 7, (0, 0))
    w.lineup(wrong, "away", [SCORER], [])
    w.lineup(wrong, "home", [RIVAL], [])
    assert told(db, fixture)[SCORER] == (ago(14), 1, 0), "as it came: he is of the other side"
    db.execute("INSERT INTO core.side_corrections (fixture_id, source, block, reason, men, apart, known_from, version) "
               "VALUES (%s, 'api-football', 'lineups', 'matches', 2, 2, %s, 'sides-v2')", (wrong, AT))
    found = told(db, fixture)
    assert (found[SCORER], found[RIVAL]) == ((ago(7), 0, 0), (ago(7), 0, 0))


def test_what_he_played_against_the_team_is_not_for_it(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    """The scorer has signed for the rival: a year ago he played against it, and the sheet of that match has only his side."""
    w = world
    fixture = next_match(w, seed)
    db.execute("UPDATE core.player_absences SET provider_team_id = (SELECT provider_team_id FROM core.teams WHERE id = %s) "
               "WHERE fixture_id = %s AND provider_player_id = %s", (w.rival, fixture, SCORER))
    assert told(db, fixture)[SCORER] == (None, 2, 2), "of the last one and of that one, nobody wrote who played for the rival"


def test_the_other_number_of_a_man_is_his(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    w = world
    fixture = next_match(w, seed)
    w.db.execute("UPDATE core.fixture_events SET player_name = 'F. Goleador' WHERE provider_player_id = %s", (SCORER,))
    last = w.match(w.second, w.club, w.rival, 3, (1, 0))
    w.lineup(last, "home", [TWIN, MATE], [SUB])
    w.events(last, (5, "home", *GOAL, TWIN, None), (60, "home", *CHANGE, MATE, SUB))
    assert told(db, fixture)[SCORER] == (ago(14), 1, 0), "until the two numbers are known to be one man"
    w.db.execute("UPDATE core.fixture_events SET player_name = 'Fredy Goleador' WHERE provider_player_id = %s", (TWIN,))
    assert told(db, fixture)[SCORER] == (ago(3), 0, 0)


def test_an_absence_without_a_player_or_a_team_without_matches_says_nothing(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    w = world
    new = w.team(979299, "Club EA Nuevo")
    fixture = next_match(w, seed)
    db.execute("UPDATE core.fixtures SET away_team_id = %s WHERE id = %s", (new, fixture))
    db.execute("UPDATE core.player_absences SET provider_team_id = 979299 WHERE fixture_id = %s AND provider_player_id = %s", (fixture, RIVAL))
    assert told(db, fixture)[RIVAL] is None, "nothing to count"
    assert idle_spells.of_team(db, w.club, AT, {}) == {}


def test_the_answer_is_kept_for_a_while(db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    clear_cache()
    asked: list[datetime] = []
    real = idle_spells._read

    def counted(conn: Any, team: int, before: datetime, men: Mapping[int, frozenset[int]]) -> dict[int, idle_spells.Idle]:
        asked.append(before)
        return real(conn, team, before, men)

    monkeypatch.setattr(idle_spells, "_read", counted)
    one, two = {SCORER: frozenset({SCORER})}, {SCORER: frozenset({SCORER}), IDLE: frozenset({IDLE})}
    assert idle_spells.of_team(db, world.club, AT, one) == idle_spells.of_team(db, world.club, AT, one)
    assert len(asked) == 1, "the page asks again every few seconds while the match is played"
    assert set(idle_spells.of_team(db, world.club, AT, two)) == {SCORER, IDLE} and len(asked) == 2, "another list of men is another question"
    assert idle_spells.of_team(db, world.club, ago(15), two)[SCORER].last_played_at == ago(21) and len(asked) == 3, "and another match"
    clear_cache()
