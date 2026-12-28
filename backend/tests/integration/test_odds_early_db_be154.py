"""BE-154 against a real PostgreSQL: a match ten days away that only the provider's map lists is asked, its book is built from that ask, and
nothing the models read moves."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pytest

from fbi.core.clock import SystemClock, set_clock
from fbi.odds.book import held_fixtures, locate_book_in_force
from fbi.odds.book_refresh import RefreshTask, candidates, refresh_only_points
from fbi.odds.quote_current import locate_in_force
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_odds_book import fingerprint, real_body, rows
from tests.integration.test_odds_book_refresh import MODEL_TABLES, book_asks, provider_for, refresh
from tests.integration.test_odds_quotes_extract import add_fixture

KO = datetime(2026, 10, 22, 19, 0, tzinfo=UTC)
WINDOWS = (4320, 2880, 1440, 720, 360, 180)


@pytest.fixture()
def held(db: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> Iterator[psycopg.Connection]:
    monkeypatch.setattr(db, "commit", lambda: None)
    try:
        yield db
    finally:
        set_clock(SystemClock())


def listed(db: psycopg.Connection, seed: Seed, pid: int, at: datetime) -> None:
    """The provider's map says this match has prices."""
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, bytes) "
               "VALUES ('be154', %s, '/odds/mapping', '{}', %s, 200, 'be154', 1) ON CONFLICT DO NOTHING", (seed.run_id, at))
    db.execute("INSERT INTO market.odds_mapping_seen (provider_fixture_id, provider_league_id, season, fixture_date, first_seen_at, payload_hash, "
               "normalizer_version) VALUES (%s, 39, 2026, %s, %s, 'be154', 'test')", (pid, KO, at))


def test_before_t_72_hours_the_map_says_which_matches_have_prices(held: psycopg.Connection, seed: Seed) -> None:
    at = KO - timedelta(days=10)
    league = scalar(held.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (seed.season_id,)))
    held.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (league,))
    in_map, not_in_map = add_fixture(held, seed, 860001, KO), add_fixture(held, seed, 860002, KO)
    tomorrow = add_fixture(held, seed, 860003, at + timedelta(hours=30))
    listed(held, seed, 860001, at)
    listed(held, seed, 860003, at)
    early = {c.fixture_id: c for c in candidates(held, at=at, points=refresh_only_points(WINDOWS, early=True), tolerance=45)}
    assert early[in_map].priced and not early[not_in_map].priced
    assert not early[tomorrow].priced, "inside the three days the capture's own answer still decides"
    without = {c.fixture_id for c in candidates(held, at=at, points=refresh_only_points(WINDOWS), tolerance=45)}
    assert in_map not in without and tomorrow in without


async def test_its_book_is_built_from_that_ask_and_nothing_the_models_read_moves(held: psycopg.Connection, seed: Seed, tmp_path: Path) -> None:
    pid, at = 860011, KO - timedelta(days=10)
    fixture_id = add_fixture(held, seed, pid, KO)
    from fbi.odds.quote_taxonomy import sync_definitions

    sync_definitions(held)
    before = {t: fingerprint(held, t, o) for t, o in MODEL_TABLES.items()}
    report = await refresh(held, tmp_path, provider_for(tmp_path, {pid: real_body(pid)}),
                           [RefreshTask(fixture_id, pid, KO, 14_400, 14_400)], at=at)
    assert (report.asked, report.priced, report.fixtures_built) == (1, 1, 1) and not report.errors
    assert [a["window_minutes"] for a in book_asks(held, pid)] == [14_400]
    assert {t: fingerprint(held, t, o) for t, o in MODEL_TABLES.items()} == before
    located = locate_book_in_force(held, fixture_id)
    assert located is not None and located.in_force.state == "priced" and located.in_force.checked_at == at
    built = rows(held, fixture_id)
    assert built and {r["checked_at"] for r in built.values()} == {at}
    assert fixture_id in held_fixtures(held, kickoff_from=at)
    capture = locate_in_force(held, fixture_id)
    assert capture is not None and capture.in_force.state == "never_asked", "the capture's own reading knows nothing of it"
