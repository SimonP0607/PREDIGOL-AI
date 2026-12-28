"""BE-155: a player sheet with a 0 in everything is a sheet without detail, and it is stored as one (NULL, never a 0).

Pusamania Borneo - Arema FC (27 Dec 2026): 42 players, every one with 0 passes and 0 shots; the home side had five shots. The page of each
player said «0 tiros», and from that day on every NULL of the season was read as a 0."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg

from fbi.ingestion.details import (
    PLAYER_STAT_COLUMNS,
    TOLD_ALWAYS,
    apply_fixture_details,
    zero_sheet_columns,
)
from fbi.people.player_sheet import DETAIL_MARK, SideSheet, detailed_sides
from fbi.providers.api_football.details import FixtureDetail, PlayerStatsRef
from tests.integration.conftest import Seed

T0 = datetime(2026, 12, 27, 14, 0, tzinfo=UTC)
ZERO: dict[str, Decimal | int | bool | None] = {
    **dict.fromkeys(PLAYER_STAT_COLUMNS, 0), "minutes": 90, "rating": None, "is_captain": False, "is_substitute": False}


def payload(db: psycopg.Connection, seed: Seed, h: str, at: datetime) -> str:
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, "
               "bytes) VALUES (%s, %s, '/fixtures', '{}', %s, 200, %s, 1) ON CONFLICT DO NOTHING", (h, seed.run_id, at, h))
    return h


def player(n: int, team: int, extras: dict[str, str | int | None] | None = None, **values: Any) -> PlayerStatsRef:
    return PlayerStatsRef(provider_fixture_id=1001, provider_team_id=team, provider_player_id=n, name=f"P {n}", values=ZERO | values,
                          extras=extras or {})


def apply(db: psycopg.Connection, seed: Seed, h: str, at: datetime, *players: PlayerStatsRef) -> None:
    apply_fixture_details(db, [FixtureDetail(provider_fixture_id=1001, stats=(), events=(), lineups=(), players=players,
                                             blocks_present=frozenset({"players"}))],
                          payload_hash=payload(db, seed, h, at), fetched_at=at)


def stored(db: psycopg.Connection, seed: Seed, n: int) -> tuple[Any, ...]:
    row = db.execute("SELECT passes_total, shots_total, tackles, goals, yellow_cards, minutes FROM core.fixture_player_stats "
                     "WHERE fixture_id = %s AND provider_player_id = %s", (seed.fixture_id, n)).fetchone()
    assert row is not None
    return tuple(row)


def test_a_sheet_of_zeros_is_stored_without_the_counters_nobody_counted(db: psycopg.Connection, seed: Seed) -> None:
    home, away = 33, 40
    apply(db, seed, "be155-zero", T0, player(1, home, goals=1), player(2, home, yellow_cards=1), player(3, home),
          player(4, away, passes_total=31, shots_total=0))
    # the goals, the cards and the minutes are the match's: they stay, their 0 too
    assert stored(db, seed, 1) == (None, None, None, 1, 0, 90)
    assert stored(db, seed, 2) == (None, None, None, 0, 1, 90)
    assert stored(db, seed, 3) == (None, None, None, 0, 0, 90)
    # the other side of the same match has its passes: its 0 is a 0
    assert stored(db, seed, 4) == (31, 0, 0, 0, 0, 90)


def test_the_detail_that_comes_later_replaces_it(db: psycopg.Connection, seed: Seed) -> None:
    apply(db, seed, "be155-first", T0, player(1, 33), player(2, 33))
    apply(db, seed, "be155-later", T0 + timedelta(hours=3), player(1, 33, passes_total=12, shots_total=2), player(2, 33))
    assert stored(db, seed, 1)[:2] == (12, 2)
    assert stored(db, seed, 2)[:2] == (0, 0)


def test_the_extras_of_a_sheet_of_zeros_keep_the_position_and_not_the_zeros(db: psycopg.Connection, seed: Seed) -> None:
    said: dict[str, str | int | None] = {"position_played": "G", "offsides": 0, "dribbled_past": 0, "penalties_won": 0,
                                         "penalties_committed": 0, "penalties_saved": 1}
    apply(db, seed, "be155-extras", T0, player(1, 33, extras=said))
    row = db.execute("SELECT position_played, offsides, dribbled_past, penalties_saved FROM core.fixture_player_extras "
                     "WHERE fixture_id = %s AND provider_player_id = 1", (seed.fixture_id,)).fetchone()
    assert row is not None and tuple(row) == ("G", None, None, 1)


def test_a_counter_somebody_has_is_measured_for_the_whole_side() -> None:
    unsaid = zero_sheet_columns([ZERO | {"shots_total": 2}, ZERO])
    assert "shots_total" not in unsaid and {"passes_total", "tackles", "duels_total"} <= unsaid
    assert not unsaid & TOLD_ALWAYS


def test_a_sheet_with_passes_or_without_a_written_zero_is_left_as_it_is() -> None:
    assert zero_sheet_columns([ZERO | {"passes_total": 1}, ZERO]) == frozenset()
    assert zero_sheet_columns([ZERO | {"passes_total": None}]) == frozenset()  # the sheet without detail as it always came
    assert zero_sheet_columns([]) == frozenset()


def test_a_written_zero_is_not_a_detailed_side() -> None:
    def side(passes: float | None) -> SideSheet:
        return SideSheet(fixture_id=1, team_side="home", kickoff_at=T0, counts={DETAIL_MARK: passes})

    assert detailed_sides([side(0.0)]) == detailed_sides([side(None)]) == set()
    assert detailed_sides([side(0.0), side(7.0)]) == {(1, "home")}
