"""RP-9.2 on a real database: EXP-E2 reads the key absentees of the official line-up, the last 1X2 price BEFORE the line-up was seen and the 90-minute result."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from scripts import exp_run

from fbi.research import exp_conditions, exp_e2

from .conftest import Seed
from .knowledge_world import World

pytestmark = pytest.mark.integration

KICK = datetime(2026, 12, 1, 18, tzinfo=UTC)
SEEN = KICK - timedelta(hours=1)
SINCE = date(2026, 11, 26)
FAR = datetime(2100, 1, 1, tzinfo=UTC)
HOME_PROVIDER = 989710


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> World:
    return World(db, seed)


def absent(w: World, fid: int, player: int, *, kind: str = "Missing Fixture", status: str = "LISTED", team: int = HOME_PROVIDER, at: datetime = SEEN - timedelta(hours=4)) -> None:
    w.cur.execute("INSERT INTO core.player_availability_obs (fixture_id, source, provider_player_id, observed_at, status, provider_fixture_id, provider_team_id, player_name, "
                  "absence_type, reason, payload_hash, origin, normalizer_version) VALUES (%s, 'api-football', %s, %s, %s, 1, %s, %s, %s, 'Knee', %s, 'answer', 'v1')",
                  (fid, player, at, status, team, f"Man {player}", kind, w.hash))


def stats(w: World, player: int, starts: int, position: str, *, team: int = HOME_PROVIDER, at: datetime = SEEN - timedelta(days=1)) -> None:
    w.cur.execute("INSERT INTO core.player_season_stats (provider_player_id, provider_league_id, season, provider_team_id, observed_at, appearances, lineups, minutes, position, "
                  "payload_hash, normalizer_version) VALUES (%s, 98971, 2034, %s, %s, %s, %s, %s, %s, %s, 'v1')", (player, team, at, starts, starts, starts * 80, position, w.hash))


def price(w: World, fid: int, p: float, at: datetime, *, books: int = 5) -> None:
    w.quote(fid, "1X2", "Home", 0.0, p, at, books=books)


def match(w: World, goals: tuple[int, int] = (2, 0)) -> int:
    fid = w.match(KICK, home=0, away=1, goals=goals)
    w.sheet(fid, "home", "4-4-2", [1, 2, 3], fetched=SEEN)
    price(w, fid, 0.6, SEEN - timedelta(hours=2))
    return fid


def test_a_regular_starter_listed_out_and_not_in_the_line_up_is_a_case_with_the_price_before_the_line_up(db: psycopg.Connection[Any], world: World) -> None:
    fid = match(world)
    price(world, fid, 0.9, SEEN + timedelta(minutes=10))  # after the line-up: it already knew
    absent(world, fid, 50)
    stats(world, 50, 20, "Goalkeeper")
    found = exp_e2.load(db, since=SINCE, until=FAR)
    assert [(c.fixture, c.side, c.types) for c in found] == [(fid, "home", (exp_e2.GOALKEEPER,))]
    assert found[0].residual == pytest.approx(1.0 - 0.6), "the home side won; the price that did not know the line-up said 0.6"
    assert exp_e2.count(db, SINCE) == 1


@pytest.mark.parametrize("what", ["questionable", "cleared", "starts_few", "in_the_line_up", "in_the_line_up_by_another_number", "price_too_thin", "price_only_after", "before_signature"])
def test_what_is_not_a_key_absence_confirmed_in_the_line_up_is_not_a_case(db: psycopg.Connection[Any], world: World, what: str) -> None:
    fid = match(world)
    absent(world, fid, 50, kind="Questionable" if what == "questionable" else "Missing Fixture", status="CLEARED" if what == "cleared" else "LISTED")
    stats(world, 50, 3 if what == "starts_few" else 20, "Defender")
    if what == "in_the_line_up":
        world.cur.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, is_starter) VALUES (%s, 'home', 'api-football', 50, true)", (fid,))
    if what == "in_the_line_up_by_another_number":
        world.cur.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) VALUES (%s, 'home', 'api-football', 950, 'David Kamara', true)",
                          (fid,))
        world.cur.execute("UPDATE core.player_availability_obs SET player_name = 'D. Kamara' WHERE fixture_id = %s", (fid,))
    if what == "price_too_thin":
        world.cur.execute("UPDATE market.market_consensus SET n_bookmakers = 2 WHERE fixture_id = %s", (fid,))
    if what == "price_only_after":
        world.cur.execute("UPDATE market.market_consensus SET as_of = %s WHERE fixture_id = %s", (SEEN + timedelta(minutes=5), fid))
    since = date(2026, 12, 2) if what == "before_signature" else SINCE
    assert exp_e2.load(db, since=since, until=FAR) == []


def test_the_experiment_registers_from_the_launcher_script_and_is_not_due_before_its_sample(db: psycopg.Connection[Any], world: World) -> None:
    fid = match(world)
    absent(world, fid, 50)
    stats(world, 50, 20, "Midfielder")
    exp_conditions.unregister("EXP-E2")
    try:
        exp_run.load_plugins()
        state = exp_conditions.check(db, "EXP-E2", at=FAR, model_code="code")
        assert (state.due, state.code, state.required) == (False, "sample", 500)
        assert state.sample == 1
    finally:
        for key in ("EXP-E1", "EXP-E2", "EXP-E3", "EXP-E4", "EXP-E6", "EXP-E7", "EXP-E8", "EXP-E9", "EXP-E10", "EXP-E11"):
            exp_conditions.unregister(key)
