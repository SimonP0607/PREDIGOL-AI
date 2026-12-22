"""UX-359 (plan de correcciones UX, AP-A06 «Consola rápida»): the console's Overview, Picks and Jobs read their tables through the
indexes, and the totals of the whole history once.

In production Picks took 18 to 23 s, or answered 500 at the ten seconds of the API, and every page of the console waits for
Overview, 6 to 12 s. What they say is the same: these tests fix it.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api import cache
from fbi.api.repositories import analytics as picks_repo
from fbi.api.repositories import ops as ops_repo
from fbi.api.routers.system import JOBS_SQL
from fbi.api.services import analytics, ops, settlement
from fbi.picks.daily import build_daily_sets

from .conftest import Seed
from .helpers import scalar
from .test_daily_records import AT, World

NOW = datetime.now(UTC)
Db = psycopg.Connection[Any]


@pytest.fixture(autouse=True)
def _nothing_kept() -> Iterator[None]:
    cache.clear()
    yield
    cache.clear()


def fixture(db: Db, seed: Seed, provider_id: int, *, group: str = "scheduled", hours: float = 5.0, season: int | None = None) -> int:
    short = {"scheduled": "NS", "live": "2H", "finished": "FT"}[group]
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                    "status_short, status_group) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                    (provider_id, season or seed.season_id, seed.home_team_id, seed.away_team_id, NOW + timedelta(hours=hours), short, group))
        return int(scalar(cur))


def candidate(db: Db, seed: Seed, prediction: int, decision: str, at: datetime, reason: str | None = None) -> int:
    with db.cursor() as cur:
        cur.execute("INSERT INTO picks.pick_candidates (run_id, fixture_id, prediction_id, market_key, selection, bookmaker_id, market_odds, "
                    "p_calibrated, p_market_fair, decision, rejection_reason, evaluated_at) VALUES (%s, %s, %s, '1X2', 'Home', %s, 2.10, 0.41, 0.44, "
                    "%s, %s, %s) RETURNING id", (seed.run_id, seed.fixture_id, prediction, seed.bookmaker_id, decision, reason, at))
        return int(scalar(cur))


@pytest.fixture()
def prediction(db: Db, seed: Seed) -> int:
    with db.cursor() as cur:
        cur.execute("INSERT INTO models.predictions (fixture_id, model_version_id, market_key, selection, p_raw, p_calibrated, feature_set_hash, "
                    "data_cutoff_ts) VALUES (%s, %s, '1X2', 'Home', 0.4, 0.4, 'fh', %s) RETURNING id",
                    (seed.fixture_id, seed.model_version_id, NOW - timedelta(days=1)))
        return int(scalar(cur))


# ------------------------------------------------------------------------------------------------------------------- Picks


def test_the_decisions_read_one_by_one_are_the_ones_the_table_admits(db: Db) -> None:
    """``recent_candidates`` reads the newest of each decision: a decision the table admitted and it did not know would be missing."""
    row = db.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'pick_candidates_decision_check'").fetchone()
    assert row is not None
    assert set(re.findall(r"'(\w+)'::text", row[0])) == set(picks_repo.CANDIDATE_DECISIONS)


def test_the_newest_candidates_of_every_decision_the_newest_first(db: Db, seed: Seed, prediction: int) -> None:
    ahead = NOW + timedelta(days=365)  # after whatever another test of the module left
    first = candidate(db, seed, prediction, "rejected", ahead, "ev below minimum")
    chosen = candidate(db, seed, prediction, "selected", ahead + timedelta(minutes=1))
    same_minute = [candidate(db, seed, prediction, d, ahead + timedelta(minutes=2), "stale price" if d == "rejected" else None)
                   for d in ("rejected", "selected", "rejected")]
    rows = picks_repo.recent_candidates(db, limit=5)
    assert [r["id"] for r in rows] == [*reversed(same_minute), chosen, first], "by time, and by id within one time"
    assert rows[0]["fixture"] == "Manchester United v Liverpool" and rows[0]["bookmaker"] == "Bet365"
    assert [r["id"] for r in picks_repo.recent_candidates(db, limit=2)] == [r["id"] for r in rows[:2]]


def test_the_totals_say_the_reason_without_the_figure_observed(db: Db, seed: Seed, prediction: int) -> None:
    before = analytics.pick_totals(db)
    for figure in ("0.012", "0.020"):
        candidate(db, seed, prediction, "rejected", NOW, f"ux359 below minimum (observed {figure})")
    candidate(db, seed, prediction, "rejected", NOW, "ux359 stale")
    candidate(db, seed, prediction, "selected", NOW)
    after = analytics.pick_totals(db)
    assert after.lifecycle.candidates == before.lifecycle.candidates + 4
    assert after.lifecycle.rejected == before.lifecycle.rejected + 3 == after.by_decision["rejected"]
    assert after.rejection_reasons["ux359 below minimum"] == 2 and after.rejection_reasons["ux359 stale"] == 1
    assert list(after.rejection_reasons.values()) == sorted(after.rejection_reasons.values(), reverse=True), "the commonest first"


def test_the_picks_are_counted_by_where_they_stand(db: Db, seed: Seed) -> None:
    before = analytics.pick_totals(db)
    World(db, seed)  # three qualified and four in the shadow
    after = analytics.pick_totals(db)
    assert after.lifecycle.qualified == before.lifecycle.qualified + 3 and after.lifecycle.shadow == before.lifecycle.shadow + 4
    assert after.by_mode["shadow"] == before.by_mode.get("shadow", 0) + 7


def test_the_page_keeps_its_totals_and_reads_its_lists_each_time(
    db: Db, seed: Seed, prediction: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    World(db, seed)
    page = analytics.picks(db, limit=50, offset=0).data
    assert page is not None
    late = candidate(db, seed, prediction, "selected", NOW + timedelta(days=365))
    again = analytics.picks(db, limit=50, offset=0).data
    assert again is not None
    assert again.lifecycle == page.lifecycle, "kept: renewed in the background"
    assert again.recent_candidates.data[0].id == late, "read each time"


# ---------------------------------------------------------------------------------------------------------------- Overview


def test_the_overview_counts_the_history_and_the_matches_ahead(db: Db, seed: Seed) -> None:
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    db.execute("UPDATE core.fixtures SET status_group = 'cancelled', status_short = 'CANC'")
    ended = fixture(db, seed, 35901, group="finished", hours=-30)
    fixture(db, seed, 35902, group="finished", hours=-31)
    fixture(db, seed, 35903, hours=5)
    fixture(db, seed, 35904, hours=24 * 6)
    fixture(db, seed, 35905, hours=24 * 8)
    fixture(db, seed, 35906, hours=-1)                  # it should have begun an hour ago
    fixture(db, seed, 35907, group="live", hours=-5)    # it cannot still be playing
    fixture(db, seed, 35908, group="live", hours=-1)
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, 1, 0)", (ended,))
    body = ops.overview(db).data
    assert body is not None
    f = body.fixtures
    assert (f.upcoming_24h, f.upcoming_7d, f.awaiting_result) == (1, 2, 2)
    assert (f.finished, f.finished_with_result) == (2, 1)
    assert f.next_fixture is not None and f.next_fixture.provider_fixture_id == 35903
    d = body.database
    assert d.fixtures == db.execute("SELECT count(*) FROM core.fixtures").fetchone()[0]  # type: ignore[index]
    assert d.raw_payloads == db.execute("SELECT count(*) FROM raw.ingestion_payloads").fetchone()[0]  # type: ignore[index]
    assert d.fixtures_with_result == 1 and d.competitions_tracked >= 1 and d.revision


def test_the_size_of_the_history_is_kept_and_what_is_due_is_not(db: Db, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    first = ops.overview(db).data
    fixture(db, seed, 35911, hours=5)
    second = ops.overview(db).data
    assert first is not None and second is not None
    assert second.database.fixtures == first.database.fixtures
    assert second.fixtures.upcoming_24h == first.fixtures.upcoming_24h + 1


def run(db: Db, job: str, status: str, ago: timedelta, error: str | None = None) -> None:
    db.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, finished_at, last_error) VALUES ('t', %s, %s, %s, %s, %s)",
               (job, status, NOW - ago, NOW - ago + timedelta(seconds=4), error))


def test_when_each_thing_last_arrived_is_found_however_old_it_is(db: Db, seed: Seed) -> None:
    newest = NOW + timedelta(hours=1)
    for n, (endpoint, at) in enumerate((("/a", NOW - timedelta(days=9)), ("/zz", newest), ("/odds", NOW - timedelta(days=2)))):
        db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, fetched_at, http_status, file_path, bytes) VALUES (%s, %s, %s, %s, 200, 'x', 1)",
                   (f"ux359-{n}", seed.run_id, endpoint, at))
    run(db, "fixtures_sync", "completed", timedelta(days=12))
    run(db, "fixtures_sync", "failed", timedelta(minutes=5))
    run(db, "odds_capture", "partial", timedelta(minutes=9))
    got = ops_repo.freshness(db)
    assert got["last_payload_at"] == newest, "the newest of any endpoint"
    assert got["last_fixtures_sync_at"] == NOW - timedelta(days=12) + timedelta(seconds=4), "a failed run brought nothing"
    assert got["last_odds_capture_at"] == NOW - timedelta(minutes=9) + timedelta(seconds=4)
    assert got["last_results_sync_at"] is None and got["last_snapshot_at"] is None
    old = NOW - timedelta(days=40)
    db.execute("INSERT INTO market.odds_snapshots (fixture_id, bookmaker_id, market_key, selection, odds_decimal, captured_at, minutes_to_ko, source, payload_hash) "
               "VALUES (%s, %s, '1X2', 'Home', 2.1, %s, 30, 'prematch', %s)", (seed.fixture_id, seed.bookmaker_id, old, seed.payload_hash))
    assert ops_repo.freshness(db)["last_snapshot_at"] == old, "no price of the last hours: the newest there is"


# -------------------------------------------------------------------------------------------------------------------- Jobs


def test_a_job_shows_how_its_last_run_ended(db: Db) -> None:
    run(db, "ux359_job", "failed", timedelta(days=3), "TimeoutError")
    run(db, "ux359_job", "completed", timedelta(hours=2))
    run(db, "ux359_other", "completed", timedelta(hours=3))
    run(db, "ux359_other", "failed", timedelta(hours=1), "ValueError")
    cur = db.execute(JOBS_SQL)
    names = [c.name for c in cur.description or []]
    rows = [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
    by = {r["job_type"]: r for r in rows}
    clean, broken = by["ux359_job"], by["ux359_other"]
    assert (clean["last_status"], clean["last_error"], clean["runs_24h"], clean["failed_24h"]) == ("completed", None, 1, 0)
    assert (broken["last_status"], broken["last_error"], broken["failed_24h"]) == ("failed", "ValueError", 1)
    assert broken["last_success_at"] == NOW - timedelta(hours=3) and clean["mean_duration_ms"] == 4000
    order = [r["last_started_at"] for r in rows]
    assert order == sorted(order, reverse=True), "the job that ran last goes first"


# -------------------------------------------------------------------------------------------------------------- Settlement


def test_only_the_matches_that_ended_with_a_bet_open_are_waiting(db: Db, seed: Seed) -> None:
    w = World(db, seed)
    w.review_all()
    build_daily_sets(db, at=AT)
    later = AT + timedelta(hours=12)
    for name in ("F1", "F3", "F4"):
        db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (w.fixtures[name],))
    db.execute("UPDATE picks.picks SET status = 'settled' WHERE id = %s", (w.picks["F4"],))
    db.execute("DELETE FROM picks.daily_set_items WHERE fixture_id = %s", (w.fixtures["F4"],))
    db.execute("INSERT INTO core.fixture_live_states (fixture_id, observed_at, status_short, payload_hash) VALUES (%s, %s, 'FT', 'h1')",
               (w.fixtures["F1"], AT + timedelta(hours=4)))
    body = settlement.latency(db, days=7, at=later).data
    assert body is not None
    waiting = {r.fixture_id: r for r in body.waiting}
    assert set(waiting) == {w.fixtures["F1"], w.fixtures["F3"]}, "F4 ended with nothing open; the others have not ended"
    f1 = waiting[w.fixtures["F1"]]
    items = db.execute("SELECT count(*) FROM picks.daily_set_items WHERE fixture_id = %s AND status = 'PENDING'", (w.fixtures["F1"],)).fetchone()
    assert items is not None and (f1.open_picks, f1.open_items) == (1, items[0]) and items[0] > 0
    assert (f1.home, f1.away, f1.ended_at) == ("F1-H", "F1-A", AT + timedelta(hours=4))
    assert waiting[w.fixtures["F3"]].ended_at is None
