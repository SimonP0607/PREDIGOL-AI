"""UX-384 and UX-408 against a real database: a match says of a player the season his own page says, also in a league without the provider's
sheets, where the provider's own total is short; and what it marks of him (IA-275) reads that same season, where his club's matches tell who
played them."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.repositories import fetch_all
from fbi.api.services import center

from .conftest import Seed
from .test_player_appearances_ux379 import AT, IDLE, MATE, RIVAL, SCORER, World, world

pytestmark = pytest.mark.integration
__all__ = ["world"]


def next_match(w: World, seed: Seed) -> int:
    """The club's next match at home: its scorer and a man who never left the bench are out, and the rival's scorer too."""
    fixture = w.match(w.second, w.club, w.rival, -7, (0, 0))
    w.db.execute("UPDATE core.fixtures SET status_group = 'scheduled', status_short = 'NS' WHERE id = %s", (fixture,))
    w.db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (fixture,))
    provider = w.one("SELECT provider_fixture_id FROM core.fixtures WHERE id = %s", (fixture,))
    for pid, team in ((SCORER, w.club), (IDLE, w.club), (RIVAL, w.rival)):
        w.db.execute("INSERT INTO core.player_absences (source, provider_fixture_id, provider_player_id, fixture_id, provider_team_id, player_name, "
                     "absence_type, reason, payload_hash, fetched_at) SELECT 'api-football', %s, %s, %s, provider_team_id, 'x', 'Missing Fixture', "
                     "'Knee Injury', %s, %s FROM core.teams WHERE id = %s", (provider, pid, fixture, seed.payload_hash, AT, team))
        w.db.execute("INSERT INTO core.player_season_stats (provider_player_id, provider_league_id, season, provider_team_id, observed_at, appearances, "
                     "lineups, minutes, goals, assists, yellow_cards, red_cards, payload_hash, normalizer_version) SELECT %s, 979101, 2034, provider_team_id, "
                     "%s, 1, 1, 90, 1, 0, 0, 0, %s, 'test' FROM core.teams WHERE id = %s", (pid, AT, seed.payload_hash, team))
    clear_cache()
    return fixture


def absent(db: psycopg.Connection[Any], fixture: int) -> dict[int, Any]:
    page = center.match_center(db, fixture).data
    assert page is not None
    ids = {r["id"]: r["pid"] for r in fetch_all(db, "SELECT id, provider_player_id AS pid FROM core.players WHERE provider_player_id > 979400", {})}
    return {ids[a.player_id]: a for a in page.absences.data}


def test_an_absence_says_the_season_his_page_says(db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    fixture = next_match(world, seed)
    told = absent(db, fixture)
    his = told[SCORER].season
    assert (his.appearances, his.lineups, his.minutes, his.goals, his.team_matches) == (3, 2, 129, 3, 3)
    page = center.player(db, world.ids[SCORER], at=AT).data
    assert page is not None and (page.seasons.data[0].apps, page.seasons.data[0].minutes, page.seasons.data[0].goals) == (3, 129, 3)
    assert (told[IDLE].season.appearances, told[IDLE].season.goals) == (1, 1), "a man no match names keeps the provider's"
    other = told[RIVAL].season
    assert (other.appearances, other.lineups, other.minutes, other.goals, other.team_matches) == (None, None, None, 1, 3), (
        "one of the rival's three matches does not tell who played: his goals, and not how many matches (UX-385)")
    monkeypatch.setattr(center, "_counted_seasons", lambda *_: {})
    clear_cache()
    provider = absent(db, fixture)
    assert (provider[SCORER].season.appearances, provider[SCORER].season.goals) == (1, 1), "the provider's own total"
    assert [provider[p].importance for p in (SCORER, IDLE)] == [[], []], "one goal each marks no scorer (from three, IA-589), and one start of three matches"


def test_the_marks_read_the_season_the_line_says(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    """UX-408: he started two of the three matches and scored the three goals; the provider's own total gave him one of each."""
    fixture = next_match(world, seed)
    told = absent(db, fixture)
    assert told[SCORER].importance == ["scorer", "starter"]
    assert told[IDLE].importance == [], "his one goal, by the provider, is no longer the most of the side"
    assert center.absence_marks(db, fixture)["home"] == {SCORER: ["scorer", "starter"], IDLE: []}, "the reading, the chronicle and the picks"


def test_a_club_whose_matches_do_not_tell_who_played_is_marked_as_before(db: psycopg.Connection[Any], world: World, seed: Seed,
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """UX-408, Intelligence's condition: two of the rival's three matches (less than 80 %) tell who played them, so the marks read the
    provider's own total, whole: what the matches count of him (a goal, and no word of his starts) takes nothing from him."""
    fixture = next_match(world, seed)
    db.execute("UPDATE core.player_season_stats SET lineups = 3, goals = 4 WHERE provider_player_id = %s", (RIVAL,))
    clear_cache()
    told = absent(db, fixture)[RIVAL]
    assert told.season is not None and (told.season.lineups, told.season.goals) == (None, 1), "his line says what his page says"
    after = center.absence_marks(db, fixture)["away"]
    monkeypatch.setattr(center, "_counted_seasons", lambda *_: {})
    clear_cache()
    before = center.absence_marks(db, fixture)["away"]
    assert told.importance == after[RIVAL] == before[RIVAL] == ["scorer", "starter"]


def test_a_line_up_says_it_too(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    fixture = next_match(world, seed)
    world.lineup(fixture, "home", [MATE], [SCORER])
    page = center.match_center(db, fixture).data
    assert page is not None
    men = {p.provider_player_id: p.season for p in page.lineups.data[0].players}
    assert [(s.appearances, s.lineups, s.minutes, s.goals) for s in (men[MATE], men[SCORER]) if s] == [(3, 3, 151, 0), (3, 2, 129, 3)]
