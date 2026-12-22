"""UX-369: what the console reads from the prices - each competition's coverage, the captures of the system page and the counts of
the quality screen. The prices of the last day are read once, and older ones only when that day has none: the answers are the same."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.repositories import center, fetch_one
from fbi.api.repositories.ops import coverage_by_competition
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.quality.metrics import data_quality_snapshot
from tests.integration.conftest import Seed

NOW = datetime(2026, 9, 6, 12, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)


@pytest.fixture()
def tracked(db: psycopg.Connection, seed: Seed) -> Iterator[psycopg.Connection]:
    """The seed's competition followed, its season current and its one match played long ago without a price."""
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    db.execute("UPDATE core.competition_seasons SET is_current = true WHERE id = %s", (seed.season_id,))
    db.execute("UPDATE core.fixtures SET kickoff_at = %s, status_short = 'FT', status_group = 'finished' WHERE id = %s",
               (NOW - 300 * DAY, seed.fixture_id))
    set_clock(FrozenClock(NOW))
    try:
        yield db
    finally:
        set_clock(SystemClock())
        db.rollback()


def match(db: psycopg.Connection, seed: Seed, number: int, kickoff: datetime, status: str = "scheduled") -> int:
    row = db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
        (770_000 + number, seed.season_id, seed.home_team_id, seed.away_team_id, kickoff, status)).fetchone()
    assert row is not None
    return int(row[0])


def price(db: psycopg.Connection, seed: Seed, fixture_id: int, at: datetime, market: str = "1X2", selection: str = "Home") -> None:
    db.execute(
        "INSERT INTO market.odds_snapshots (fixture_id, bookmaker_id, market_key, selection, line, odds_decimal, captured_at, "
        "minutes_to_ko, source, payload_hash) VALUES (%s, %s, %s, %s, 0, 2.10, %s, 180, 'prematch', %s)",
        (fixture_id, seed.bookmaker_id, market, selection, at, seed.payload_hash))


def coverage(db: psycopg.Connection, seed: Seed) -> dict[str, Any]:
    (row,) = [r for r in coverage_by_competition(db, NOW, 96) if r["competition_id"] == seed.competition_id]
    return {k: v for k, v in row.items() if k not in ("competition_id", "competition", "season")}


def test_a_competition_with_prices_today(tracked: psycopg.Connection, seed: Seed) -> None:
    soon = match(tracked, seed, 1, NOW + 30 * HOUR)
    match(tracked, seed, 2, NOW + 40 * HOUR)
    match(tracked, seed, 3, NOW + 97 * HOUR)
    match(tracked, seed, 4, NOW - 5 * HOUR)
    match(tracked, seed, 5, NOW - 4 * HOUR, "live")
    match(tracked, seed, 6, NOW - 1 * HOUR, "live")
    played = match(tracked, seed, 7, NOW - 20 * HOUR, "finished")
    price(tracked, seed, soon, NOW - 42 * HOUR)
    price(tracked, seed, soon, NOW - 2 * HOUR)
    price(tracked, seed, soon, NOW - 2 * HOUR, "DC", "1X")
    price(tracked, seed, played, NOW - 23 * HOUR)
    assert coverage(tracked, seed) == {
        "fixtures_in_horizon": 2, "fixtures_with_odds": 1, "bookmakers_seen_24h": 1, "markets_seen_24h": 2,
        "last_capture_at": NOW - 2 * HOUR, "fixtures_awaiting_result": 2}


def test_a_resting_competition_keeps_the_moment_of_its_last_price(tracked: psycopg.Connection, seed: Seed) -> None:
    """The match with a price that is played the latest is one put off for two months: its price is not the last one."""
    put_off = match(tracked, seed, 1, NOW + 60 * DAY)
    price(tracked, seed, put_off, NOW - 30 * DAY)
    for number, days in enumerate((40, 25, 12, 10), start=2):
        played = match(tracked, seed, number, NOW - days * DAY, "finished")
        price(tracked, seed, played, NOW - days * DAY - 3 * HOUR)
    match(tracked, seed, 8, NOW + 20 * DAY)
    assert coverage(tracked, seed) == {
        "fixtures_in_horizon": 0, "fixtures_with_odds": 0, "bookmakers_seen_24h": 0, "markets_seen_24h": 0,
        "last_capture_at": NOW - 10 * DAY - 3 * HOUR, "fixtures_awaiting_result": 0}


def test_a_competition_that_never_had_a_price(tracked: psycopg.Connection, seed: Seed) -> None:
    match(tracked, seed, 1, NOW + 30 * HOUR)
    assert coverage(tracked, seed) == {
        "fixtures_in_horizon": 1, "fixtures_with_odds": 0, "bookmakers_seen_24h": 0, "markets_seen_24h": 0,
        "last_capture_at": None, "fixtures_awaiting_result": 0}


def test_the_system_page_counts_the_captures(tracked: psycopg.Connection, seed: Seed) -> None:
    def captures(at: datetime) -> tuple[Any, ...]:
        row = fetch_one(tracked, center.CAPTURES, {"at": at})
        assert row is not None
        return tuple(row[k] for k in ("prematch_1h", "prematch_24h", "prematch_last", "live_tick_last"))

    soon = match(tracked, seed, 1, NOW + 30 * HOUR)
    for ago in (timedelta(minutes=30), 5 * HOUR, 3 * DAY):
        price(tracked, seed, soon, NOW - ago)
    for started in (NOW - 3 * DAY, NOW - 2 * HOUR):
        tracked.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, finished_at) "
                        "VALUES ('live', 'live_odds_capture', 'completed', %s, %s)", (started, started + timedelta(minutes=1)))
    last, tick = NOW - timedelta(minutes=30), NOW - 2 * HOUR + timedelta(minutes=1)
    assert captures(NOW) == (1, 2, last, tick)
    assert captures(NOW + 3 * DAY) == (0, 0, last, tick), "a day without captures: the last ones, from the week and the ledger"
    assert captures(NOW + 8 * DAY) == (0, 0, None, tick)


def test_the_quality_screen_counts_the_prices_of_the_day(tracked: psycopg.Connection, seed: Seed) -> None:
    soon = match(tracked, seed, 1, NOW + 30 * HOUR)
    match(tracked, seed, 2, NOW + 40 * HOUR)
    empty = data_quality_snapshot(tracked)
    assert (empty.bookmakers_seen_24h, empty.markets_seen_24h, empty.snapshots_24h) == (0, 0, 0)
    for at in (NOW - 42 * HOUR, NOW - 6 * HOUR, NOW - 2 * HOUR):
        price(tracked, seed, soon, at)
        price(tracked, seed, soon, at, "DC", "1X")
    snap = data_quality_snapshot(tracked)
    assert (snap.bookmakers_seen_24h, snap.markets_seen_24h, snap.snapshots_24h) == (1, 2, 4)
    assert (snap.fixtures_expected, snap.fixtures_with_odds) == (2, 1)
