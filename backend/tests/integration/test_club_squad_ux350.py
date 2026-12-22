"""UX-350: ``GET /players?team_id=`` is a club's squad NOW with each man's season for it - not everyone who played for it in 400 days.
In production Manchester City's list held 57 names: 31 of men whom another club lists today, sixteen of them there only because a cup
tie against Newcastle was stored with its sides swapped."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.contracts.center import PlayerSummary
from fbi.api.services import center
from tests.integration import profiles_world
from tests.integration.conftest import Seed
from tests.integration.profiles_world import AT, World

pytestmark = pytest.mark.integration

LEFT, SWAPPED, NEW = 99411, 99412, 99413


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> World:
    w = profiles_world.build(db, seed.payload_hash)
    h = seed.payload_hash
    for pid, name in ((LEFT, "S. Fue"), (SWAPPED, "D. Rival"), (NEW, "N. Nuevo")):
        db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, %s)", (pid, name))
    sheet(db, w.finished[0], "home", LEFT, h)
    sheet(db, w.finished[0], "home", SWAPPED, h)  # the club was at home: the rival's man, on the wrong side
    member(db, w.club_id, NEW, 30, "Midfielder", h)
    member(db, w.rival_id, SWAPPED, 5, "Defender", h)
    # the season before and a friendly of this one: neither is «this season»
    sheet(db, fixture(db, w, w.old_season_id, 99530, days=350), "home", w.striker_pid, h)
    friendly = db.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type) VALUES "
                          "(99103, 'Amistosos de clubes', 'friendly', 'club', 'domestic_cup') RETURNING id").fetchone()
    assert friendly is not None
    season = db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id",
                        (friendly[0],)).fetchone()
    assert season is not None
    sheet(db, fixture(db, w, int(season[0]), 99531, days=90), "home", w.striker_pid, h)
    return w


def fixture(db: psycopg.Connection[Any], w: World, season_id: int, provider_id: int, *, days: int) -> int:
    row = db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                     "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id",
                     (provider_id, season_id, w.club_id, w.rival_id, AT - timedelta(days=days))).fetchone()
    assert row is not None
    return int(row[0])


def sheet(db: psycopg.Connection[Any], fixture_id: int, side: str, pid: int, h: str) -> None:
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, "
               "is_substitute, goals, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, %s, 'x', 90, false, 0, %s, %s)",
               (fixture_id, pid, side, h, AT - timedelta(days=1)))


def member(db: psycopg.Connection[Any], team_id: int, pid: int, shirt: int, position: str, h: str) -> None:
    db.execute("INSERT INTO core.squad_members (team_id, provider_player_id, player_name, shirt_number, position, age, first_seen_at, "
               "last_seen_at, payload_hash) VALUES (%s, %s, 'x', %s, %s, 20, %s, %s, %s)",
               (team_id, pid, shirt, position, AT - timedelta(days=9), AT - timedelta(days=2), h))


def checked(db: psycopg.Connection[Any], *teams: int) -> None:
    db.execute("UPDATE core.teams SET squad_checked_at = %s WHERE id = ANY(%s)", (AT - timedelta(days=2), list(teams)))


def of_team(db: psycopg.Connection[Any], team_id: int) -> dict[int, PlayerSummary]:
    answer = center.players(db, q=None, team_id=team_id, limit=50, offset=0, at=AT)
    return {p.provider_player_id: p for p in answer.data}


def test_a_clubs_list_is_its_squad_today_with_this_season(db: psycopg.Connection[Any], world: World) -> None:
    checked(db, world.club_id, world.rival_id)
    got = of_team(db, world.club_id)
    assert list(got) == [world.striker_pid, world.rookie_pid, NEW], "who left and the rival's man are not in it; most minutes first"
    striker, new = got[world.striker_pid], got[NEW]
    assert (striker.apps, striker.minutes, striker.shirt_number) == (6, 540, 9), "neither the season before nor a friendly"
    assert (new.apps, new.minutes, new.position, new.shirt_number) == (0, None, "Midfielder", 30), "listed, without a match yet"
    assert {p.club_source for p in got.values()} == {"squad"}


def test_without_a_stored_squad_it_is_who_played_and_no_other_club_lists(db: psycopg.Connection[Any], world: World) -> None:
    checked(db, world.rival_id)
    got = of_team(db, world.club_id)
    assert set(got) == {world.striker_pid, world.rookie_pid, LEFT}
    assert got[world.striker_pid].apps == 8 and got[world.striker_pid].shirt_number is None
    assert {p.club_source for p in got.values()} == {"appearances"}


def test_a_national_side_is_who_played_for_it(db: psycopg.Connection[Any], world: World) -> None:
    checked(db, world.club_id, world.rival_id, world.nation_id)
    assert {pid: p.apps for pid, p in of_team(db, world.nation_id).items()} == {world.striker_pid: 1}
