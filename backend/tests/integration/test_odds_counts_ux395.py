"""UX-395: the console's Cuotas knows the matches that have a price without reading every price.

On 23-dic-2026 the captured prices were 14.2 million, of 8,082 matches. The list of matches with a price (``GET /odds``) read them all
twice each minute - ``SELECT DISTINCT fixture_id`` for the list, ``count(DISTINCT fixture_id)`` for its total - and took 5.8 to 7.6 s; the
counts of «Mercado histórico», four of them in one statement, went past the ten seconds the API gives a statement (a 500 the day before).
Now the matches are found hopping along the index from one to the next, and the prices are counted a slice of matches at a time.

Here: the list and the counts are the ones the old statements give, whatever the slice; and a price that arrives while they are counted,
of a match before the first or after the last, is counted once."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row

from fbi.api.repositories import fetch_all
from fbi.api.repositories import odds as repo
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
OLD_LIST = """
    SELECT f.id FROM core.fixtures f JOIN (SELECT DISTINCT fixture_id FROM market.odds_snapshots) o ON o.fixture_id = f.id
     ORDER BY f.kickoff_at DESC, f.id DESC LIMIT %s OFFSET %s"""
OLD_COUNTS = """
    SELECT (SELECT count(*) FROM market.odds_snapshots) AS snapshots,
           (SELECT count(DISTINCT fixture_id) FROM market.odds_snapshots) AS fixtures,
           (SELECT count(*) FROM market.near_close_snapshots) AS near_close,
           (SELECT count(DISTINCT fixture_id) FROM market.market_consensus) AS consensus_fixtures"""


def one(db: psycopg.Connection[Any], sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any]:
    with db.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return dict(cur.fetchall()[0])


def match(db: psycopg.Connection[Any], seed: Seed, number: int, kickoff: datetime, prices: int, *, consensus: bool = False) -> int:
    """A match with this many captured prices, one a minute before the last."""
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                    "status_short, status_group, round) VALUES (%s, %s, %s, %s, %s, 'NS', 'scheduled', 'Regular Season - 9') RETURNING id",
                    (number, seed.season_id, seed.home_team_id, seed.away_team_id, kickoff))
        found = int(scalar(cur))
        for i in range(prices):
            cur.execute("INSERT INTO market.odds_snapshots (fixture_id, bookmaker_id, market_key, selection, line, odds_decimal, captured_at, "
                        "minutes_to_ko, source, payload_hash) VALUES (%s, %s, '1X2', 'Home', 0, 2.10, %s, %s, 'prematch', %s)",
                        (found, seed.bookmaker_id, kickoff - timedelta(minutes=600 + i), 600 + i, seed.payload_hash))
        if consensus:
            cur.execute("INSERT INTO market.market_consensus (fixture_id, market_key, selection, line, as_of, devig_method, p_fair, "
                        "n_bookmakers, overround, best_odds, best_bookmaker_id) VALUES (%s, '1X2', 'Home', 0, %s, 'shin', 0.45, 3, 1.05, 2.10, %s)",
                        (found, kickoff - timedelta(hours=10), seed.bookmaker_id))
    return found


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> dict[str, int]:
    """Five matches, the newest first by kick-off but not by id; one of them has no price."""
    return {
        "old": match(db, seed, 97_001, NOW - timedelta(days=9), 3, consensus=True),
        "next": match(db, seed, 97_002, NOW + timedelta(days=2), 4, consensus=True),
        "none": match(db, seed, 97_003, NOW + timedelta(days=1), 0),
        "today": match(db, seed, 97_004, NOW, 1),
        "week": match(db, seed, 97_005, NOW - timedelta(days=5), 2),
    }


def test_the_matches_with_a_price_are_the_same_ones_the_newest_first(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    listed = repo.fixtures_with_odds(db, limit=200, offset=0)
    ours = [f for f in listed if f in world.values()]
    assert ours == [world["next"], world["today"], world["week"], world["old"]], "by kick-off, and the one without a price is not there"
    with db.cursor() as cur:
        for limit, offset in ((200, 0), (2, 0), (2, 1), (3, 2), (50, 1000)):
            cur.execute(OLD_LIST, (limit, offset))
            assert repo.fixtures_with_odds(db, limit=limit, offset=offset) == [int(r[0]) for r in cur.fetchall()], (limit, offset)


def test_the_counts_are_the_ones_of_reading_every_price(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    old = {k: int(v) for k, v in one(db, OLD_COUNTS).items()}
    assert old["snapshots"] >= 10 and old["fixtures"] >= 4 and old["consensus_fixtures"] >= 2
    assert repo.live_counts(db) == old
    assert list(repo.live_counts(db)) == ["snapshots", "fixtures", "near_close", "consensus_fixtures"], "the order the screen reads"
    assert repo.count_fixtures_with_odds(db) == old["fixtures"]


@pytest.mark.parametrize("step", [1, 2, 3, 4, 500])
def test_the_prices_add_up_whatever_the_slice(db: psycopg.Connection[Any], world: dict[str, int], step: int) -> None:
    total = int(one(db, "SELECT count(*) AS n FROM market.odds_snapshots")["n"])
    fixtures = [int(r["fixture_id"]) for r in fetch_all(
        db, repo.SNAPSHOT_FIXTURES + "SELECT fixture_id FROM seen WHERE fixture_id IS NOT NULL ORDER BY fixture_id")]
    assert fixtures == sorted(set(fixtures)) and set(world.values()) - {world["none"]} <= set(fixtures)
    assert repo.snapshot_count(db, fixtures, step=step) == total


def test_a_price_that_arrives_meanwhile_is_counted_once(db: psycopg.Connection[Any], seed: Seed, world: dict[str, int]) -> None:
    """The matches are listed first and their prices counted after: one of a match that was not in the list - before the first, among
    them or after the last - still falls in one slice, and only one."""
    fixtures = [int(r["fixture_id"]) for r in fetch_all(
        db, repo.SNAPSHOT_FIXTURES + "SELECT fixture_id FROM seen WHERE fixture_id IS NOT NULL ORDER BY fixture_id")]
    late = match(db, seed, 97_006, NOW + timedelta(days=4), 5)
    assert late > max(fixtures)
    total = int(one(db, "SELECT count(*) AS n FROM market.odds_snapshots")["n"])
    for step in (1, 2, 500):
        assert repo.snapshot_count(db, fixtures, step=step) == total
        # and the list as it was before its first and its last match had a price
        assert repo.snapshot_count(db, fixtures[1:-1], step=step) == total


def test_nothing_captured_yet(db: psycopg.Connection[Any]) -> None:
    with db.cursor() as cur:
        cur.execute("DELETE FROM market.near_close_snapshots")
        cur.execute("DELETE FROM market.market_consensus")
        cur.execute("DELETE FROM market.odds_snapshots")
    assert repo.fixtures_with_odds(db, limit=50, offset=0) == []
    assert repo.count_fixtures_with_odds(db) == 0
    assert repo.live_counts(db) == {"snapshots": 0, "fixtures": 0, "near_close": 0, "consensus_fixtures": 0}
