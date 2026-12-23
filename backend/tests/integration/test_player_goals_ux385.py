"""UX-385 against a real database: a man has the same goals in the competition's list of scorers, in his page, in his club's squad and in a
match, also for the matches without a line-up and for the ones the provider gives to a second number of his."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.services import center
from fbi.api.services import player_matches as pm

from .conftest import Seed
from .test_match_player_season_ux384 import absent, next_match
from .test_player_appearances_ux379 import AT, IDLE, MATE, RIVAL, SCORER, SUB, World, world

pytestmark = pytest.mark.integration
__all__ = ["world"]
TWIN, FARMER, FARMHAND = 979498, 979421, 979422
GOAL, CARD, CHANGE = ("Goal", "Normal Goal"), ("Card", "Yellow Card"), ("subst", "Substitution 1")


def scorers(w: World, cs: int) -> dict[int, int]:
    """The competition's list: goals by PrediGol's number of each man."""
    page = center.competition_reference(w.db, w.one("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (cs,))).data
    assert page is not None
    return {r.player_id: r.goals for r in next(x for x in page.leaders.data if x.kind == "topscorers").rows if r.player_id and r.goals}


def seasons(w: World, player: int) -> dict[tuple[str, int, str | None], Any]:
    page = center.player(w.db, player, at=AT).data
    assert page is not None
    return {(s.competition, s.season, s.team): s for s in page.seasons.data}


def squad(w: World, team: int) -> dict[int, Any]:
    return {p.id: p for p in center.players(w.db, q=None, team_id=team, limit=50, offset=0, at=AT).data}


def named(w: World, provider: int, name: str) -> None:
    w.db.execute("UPDATE core.fixture_events SET player_name = %s WHERE provider_player_id = %s", (name, provider))
    clear_cache()


def everywhere_the_same(w: World, cs: int, competition: str, year: int) -> None:
    """The list against the page of each of its men, all his clubs added up."""
    clear_cache()
    listed = scorers(w, cs)
    assert listed, "a list to compare"
    for player, goals in listed.items():
        assert sum(s.goals for key, s in seasons(w, player).items() if key[:2] == (competition, year)) == goals, player


def test_a_match_without_a_line_up_counts(db: psycopg.Connection[Any], world: World) -> None:
    """Montero's three goals of 20-nov-2026: 30 in the list and 27 in his page."""
    w = world
    four = w.match(w.second, w.club, w.rival, 7, (3, 0))
    w.events(four, (5, "home", *GOAL, SCORER, None), (30, "home", *GOAL, SCORER, MATE), (60, "home", *CHANGE, SCORER, SUB), (62, "home", *GOAL, SUB, None))
    five = w.match(w.second, w.rival, w.club, 3, (0, 0))
    w.lineup(five, "away", [SCORER, MATE], [SUB])
    w.lineup(five, "home", [RIVAL])
    w.events(five, (80, "home", *CHANGE, RIVAL, 979412), (81, "home", *CARD, RIVAL, None))
    everywhere_the_same(w, w.second, "Segunda EA", 2034)
    his = seasons(w, w.ids[SCORER])["Segunda EA", 2034, "Club EA Sur"]
    assert (his.goals, his.apps, his.starts, his.minutes) == (5, 5, 4, 129 + 60 + 90), "nobody brought him on: he started it"
    assert seasons(w, w.ids[MATE])["Segunda EA", 2034, "Club EA Sur"].apps == 5, "his pass names him too"
    assert seasons(w, w.ids[SUB])["Segunda EA", 2034, "Club EA Sur"].goals == 1
    assert w.ids[IDLE] not in squad(w, w.club), "nobody names him"
    listed = squad(w, w.club)
    assert [(listed[w.ids[p]].apps, listed[w.ids[p]].goals) for p in (SCORER, MATE, SUB)] == [(5, 5), (5, 0), (2, 1)]
    got = pm.build(db, w.ids[SCORER], at=AT)
    match = next(m for m in got.matches if m.fixture_id == four)
    assert (match.minutes, match.started, match.figures.goals, match.goals_for) == (60, True, 2, 3)
    total = next(f for f in next(s for s in got.splits if s.key == "season").figures if f.key == "goals")
    assert (total.total, total.matches_with_data, total.per_match) == (5, 5, 1.0), "his matches add up to his season"


def test_the_other_number_of_a_man_is_his(db: psycopg.Connection[Any], world: World) -> None:
    """Yacouba Silue: his sheets under one number, his line-ups and his goals under another; 8 in the list and 3 in his page."""
    w = world
    named(w, SCORER, "F. Goleador")
    four = w.match(w.second, w.club, w.rival, 7, (2, 0))
    w.lineup(four, "home", [TWIN, MATE], [SUB])
    w.events(four, (5, "home", *GOAL, TWIN, None), (30, "home", *GOAL, TWIN, MATE), (60, "home", *CHANGE, MATE, SUB))
    five = w.match(w.second, w.club, w.rival, 5, (1, 0))
    w.events(five, (15, "home", *GOAL, TWIN, None), (60, "home", *CHANGE, MATE, SUB))
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, is_substitute, shots_total, "
               "passes_total, goals, rating, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, 'home', 'x', 81, false, 4, 20, 1, 8.1, %s, %s)",
               (five, SCORER, w.h, AT))
    named(w, TWIN, "Fredy Goleador")
    everywhere_the_same(w, w.second, "Segunda EA", 2034)
    his = seasons(w, w.ids[SCORER])["Segunda EA", 2034, "Club EA Sur"]
    assert (his.goals, his.apps, his.starts, his.minutes, str(his.avg_rating)) == (6, 5, 4, 129 + 90 + 81, "8.10")
    got = {m.fixture_id: m for m in pm.build(db, w.ids[SCORER], at=AT).matches}
    assert (got[four].figures.goals, got[five].figures.goals, got[five].figures.shots_total, got[five].minutes) == (2, 1, 4, 81)
    assert squad(w, w.club)[w.ids[SCORER]].goals == 6
    twin = w.player(TWIN, "Fredy Goleador")  # and if the provider gives a file to each
    clear_cache()
    assert seasons(w, twin)["Segunda EA", 2034, "Club EA Sur"].goals == 6
    assert len({w.ids[SCORER], twin} & set(squad(w, w.club))) == 1, "one man, one line"


def farm(w: World) -> tuple[int, int, int, int]:
    """A league the provider writes no line-up of: a club with eight matches, whose scorer is known by its squad alone."""
    league = w.season("Regional EA", 979103, 2034)
    club, rival = w.team(979231, "Club EA Campo"), w.team(979232, "Club EA Monte")
    farmer, hand = w.player(FARMER, "G. Granjero"), w.player(FARMHAND, "P. Peón")
    w.db.execute("UPDATE core.teams SET squad_checked_at = %s WHERE id = %s", (AT, club))
    for pid in (FARMER, FARMHAND):
        w.db.execute("INSERT INTO core.squad_members (team_id, provider_player_id, player_name, position, first_seen_at, last_seen_at, payload_hash) "
                     "VALUES (%s, %s, 'x', 'Attacker', %s, %s, %s)", (club, pid, AT, AT, w.h))
    for week in range(8):
        fixture = w.match(league, club, rival, 60 - 7 * week, (2 if week in (0, 3, 6) else 0, 0))
        lines = [(60, "home", *CHANGE, 979431, 979432), (70, "away", *CARD, 979441, None)]
        if week in (0, 3, 6):
            lines += [(20, "home", *GOAL, FARMER, None), (80, "home", *GOAL, FARMER, None)]
        if week == 7:
            lines.append((75, "home", *CARD, FARMHAND, None))
        w.events(fixture, *lines)
    clear_cache()
    return league, club, farmer, hand


def test_a_league_without_line_ups_has_its_scorers(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    """The seventh division of England: 22 goals in the list and no season in his page."""
    league, club, farmer, hand = farm(world)
    everywhere_the_same(world, league, "Regional EA", 2034)
    his = seasons(world, farmer)["Regional EA", 2034, "Club EA Campo"]
    assert (his.goals, his.apps, his.starts, his.minutes) == (6, None, None, None), "how many he played is not the ones that name him"
    listed = squad(world, club)
    assert [(listed[p].apps, listed[p].minutes, listed[p].goals) for p in (farmer, hand)] == [(None, None, 6), (None, None, None)]
    page = center.player(db, farmer, at=AT).data
    assert page is not None and page.matches.data == [], "the matches he scored in are not his last ones"
    got = pm.build(db, farmer, at=AT)
    whole = next(s for s in got.splits if s.key == "season")
    goals = next(f for f in whole.figures if f.key == "goals")
    assert (len(got.matches), goals.total, goals.per_match, goals.per90) == (3, 6, None, None), "two a match would be too many"
    assert (whole.matches, whole.minutes, got.choices[0].matches, got.choices[0].minutes) == (None, None, None, None), "nor are three all he played"
    assert pm.build(db, farmer, at=AT, scope="all").matches == []


def test_a_match_of_that_league_says_his_goals(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    league, club, _, _ = farm(world)
    fixture = world.match(league, club, world.rival, -7, (0, 0))
    db.execute("UPDATE core.fixtures SET status_group = 'scheduled', status_short = 'NS' WHERE id = %s", (fixture,))
    provider = world.one("SELECT provider_fixture_id FROM core.fixtures WHERE id = %s", (fixture,))
    db.execute("INSERT INTO core.player_absences (source, provider_fixture_id, provider_player_id, fixture_id, provider_team_id, player_name, absence_type, "
               "reason, payload_hash, fetched_at) VALUES ('api-football', %s, %s, %s, 979231, 'x', 'Missing Fixture', 'Knock', %s, %s)",
               (provider, FARMER, fixture, seed.payload_hash, AT))
    clear_cache()
    page = center.match_center(db, fixture).data
    assert page is not None
    season = page.absences.data[0].season
    assert season is not None and (season.goals, season.appearances, season.lineups, season.minutes, season.team_matches) == (6, None, None, None, 8)


def test_a_man_of_two_clubs_has_a_season_with_each(world: World) -> None:
    w = world
    moved = w.match(w.second, w.old, w.rival, 6, (2, 0))
    w.lineup(moved, "home", [SCORER], [979433])
    w.events(moved, (9, "home", *GOAL, SCORER, None), (19, "home", *GOAL, SCORER, None), (60, "home", *CHANGE, SCORER, 979433))
    everywhere_the_same(w, w.second, "Segunda EA", 2034)
    his = {team: s.goals for (_, year, team), s in seasons(w, w.ids[SCORER]).items() if year == 2034}
    assert his == {"Club EA Sur": 3, "Club EA Viejo": 2}


def test_a_live_match_waits_for_its_end(db: psycopg.Connection[Any], world: World) -> None:
    """His sheet of a match in play is in his matches, and his season is the one of the list: of the finished ones."""
    w = world
    live = w.match(w.second, w.club, w.rival, 0, (1, 0))
    db.execute("UPDATE core.fixtures SET status_group = 'live', status_short = '2H', kickoff_at = %s WHERE id = %s", (AT - timedelta(hours=1), live))
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, is_substitute, goals, "
               "payload_hash, fetched_at) VALUES (%s, 'api-football', %s, 'home', 'x', 55, false, 1, %s, %s)", (live, SCORER, w.h, AT))
    clear_cache()
    page = center.player(db, w.ids[SCORER], at=AT).data
    assert page is not None and page.matches.data[0].fixture_id == live and page.seasons.data[0].goals == 3
    assert scorers(w, w.second)[w.ids[SCORER]] == 3


def test_the_tab_and_the_reading_mark_the_same(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    fixture = next_match(world, seed)
    assert absent(db, fixture)[SCORER].importance == center.absence_marks(db, fixture)["home"][SCORER]
    assert RIVAL in absent(db, fixture)
