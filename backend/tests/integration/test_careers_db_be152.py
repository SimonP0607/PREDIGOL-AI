"""BE-152 against a real PostgreSQL: what is missing of the players' careers is asked club by club, kept once, and told by ``GET /players/{id}/career``; and the player sheets that
only had zeros, as migration 0209 leaves them (BE-155)."""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.problem import ApiError
from fbi.api.services import player_career
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config.providers import ApiFootballSettings
from fbi.ingestion import careers
from fbi.ingestion.backfill import run_backfill
from fbi.providers.api_football.client import ApiFootballClient
from fbi.providers.api_football.provider import ApiFootballProvider
from fbi.providers.ratelimit import DailyQuota, TokenBucket
from fbi.storage.payload_store import PayloadStore

from .conftest import Seed
from .helpers import scalar
from .test_player_matches_api_be126 import AT, world

NOW = datetime(2026, 12, 28, 6, 17, tzinfo=UTC)
CLUB, OTHER, SIDE = 529_000, 40_000, 26_000
OURS = (154_001, 154_002, 154_003, 154_004)
"""The first three were at the club in 2016; the first one also went with his national side; the fourth was alone at another club in 2015."""
Answers = dict[str, dict[str, Any]]


def stat(team: int, league: int, season: int, apps: int, goals: int = 0, name: str = "La Liga") -> dict[str, Any]:
    return {"team": {"id": team, "name": "Club"}, "league": {"id": league, "season": season, "name": name},
            "games": {"appearences": apps, "lineups": apps, "minutes": apps * 90, "rating": "7.50", "position": "Attacker"}, "goals": {"total": goals, "assists": 0},
            "cards": {"yellow": 0, "red": 0}}


def answer(men: list[tuple[int, list[dict[str, Any]]]], page: int = 1, pages: int = 1) -> dict[str, Any]:
    return {"response": [{"player": {"id": p, "name": f"J{p}"}, "statistics": s} for p, s in men], "errors": [], "paging": {"current": page, "total": pages}}


def source(root: Path, answers: Answers, asked: list[str]) -> ApiFootballProvider:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/players")
        key = "&".join(f"{k}={v}" for k, v in sorted(request.url.params.items()))
        asked.append(key)
        return httpx.Response(200, json={"parameters": key, **answers.get(key, answer([]))})

    async def _no_sleep(_s: float) -> None: ...

    return ApiFootballProvider(ApiFootballClient(ApiFootballSettings(key="k" * 32, plan="free", daily_budget=60, max_retries=0), PayloadStore(root),
                                                 transport=httpx.MockTransport(handler), rate_limiter=TokenBucket(300, sleep=_no_sleep), quota=DailyQuota(budget=60)))


def career(db: psycopg.Connection, seed: Seed, player: int, team: int, seasons: list[int], *, ordinal: int = 0, told: datetime = NOW - timedelta(days=30), name: str = "Club") -> None:
    db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, %s) ON CONFLICT DO NOTHING", (player, f"J{player}"))
    db.execute("INSERT INTO core.player_team_seasons (provider_player_id, observed_at, ordinal, provider_team_id, team_name, team_logo, seasons, payload_hash, normalizer_version) "
               "VALUES (%s, %s, %s, %s, %s, 'https://m/x.png', %s, %s, 't')", (player, told, ordinal, team, name, seasons, seed.payload_hash))


@pytest.fixture
def queue(db: psycopg.Connection, seed: Seed) -> Iterator[psycopg.Connection]:
    set_clock(FrozenClock(NOW))
    db.execute("DELETE FROM core.player_team_seasons WHERE provider_player_id = ANY(%s)", (list(OURS),))
    career(db, seed, OURS[0], CLUB, [2026, 2025, 2016])
    career(db, seed, OURS[0], SIDE, [2016], ordinal=1, name="Argentina")
    career(db, seed, OURS[1], CLUB, [2016, 1980])
    career(db, seed, OURS[2], CLUB, [2016])
    career(db, seed, OURS[3], OTHER, [2015], name="Otro Club")
    db.commit()
    yield db
    set_clock(SystemClock())
    db.rollback()
    for sql in ("DELETE FROM raw.backfill_tasks", "DELETE FROM core.player_career_stats", "DELETE FROM core.player_team_seasons", "DELETE FROM core.player_season_stats",
                "DELETE FROM core.players WHERE provider_player_id BETWEEN 154001 AND 154009", "DELETE FROM raw.provider_quota",
                "DELETE FROM raw.ingestion_payloads WHERE run_id IN (SELECT id FROM raw.ingestion_runs WHERE job_type = 'player_careers')",
                "DELETE FROM raw.ingestion_runs WHERE job_type = 'player_careers'"):
        db.execute(sql)
    db.commit()


def units(db: psycopg.Connection) -> list[tuple[str, int, int | None, str]]:
    return [(str(k), int(s), p, str(st)) for k, s, p, st in
            db.execute("SELECT batch_key, season, page, status FROM raw.backfill_tasks WHERE kind = 'player_careers' ORDER BY priority, id")]


def test_what_is_missing_waits_in_the_queue_once(queue: psycopg.Connection, seed: Seed) -> None:
    assert careers.seed(queue, at=NOW) == 4
    assert units(queue) == [("player:154001", 2025, None, "pending"), ("team:529000", 2016, 1, "pending"), ("player:154001", 2016, None, "pending"),
                            ("player:154004", 2015, None, "pending")], "the season in play and what is older than the source are left; his national side is asked with him"
    assert careers.seed(queue, at=NOW) == 0 and careers.seed(queue, at=NOW + timedelta(days=1)) == 0, "while something waits, nothing is looked for"
    queue.execute("UPDATE raw.backfill_tasks SET status = 'done', last_payload_hash = %s, completed_at = %s", (seed.payload_hash, NOW))
    career(queue, seed, 154_005, CLUB, [2016], told=NOW + timedelta(days=5))
    career(queue, seed, 154_006, CLUB, [2016], told=NOW - timedelta(days=5))
    assert careers.seed(queue, at=NOW) == 0, "once a day"
    assert careers.seed(queue, at=NOW + timedelta(days=6)) == 1
    assert [u[:2] for u in units(queue) if u[3] == "pending"] == [("player:154005", 2016)], "his career came after the club answered; the source did not have the other one"


async def test_a_run_asks_the_clubs_page_by_page_and_keeps_only_our_players(queue: psycopg.Connection, seed: Seed, tmp_path: Path) -> None:
    careers.seed(queue, at=NOW)
    answers = {
        "page=1&season=2016&team=529000": answer([(154_001, [stat(CLUB, 140, 2016, 34, 37), stat(CLUB, 143, 2016, 0)]), (999_111, [stat(CLUB, 140, 2016, 30, 3)])], pages=2),
        "page=2&season=2016&team=529000": answer([(154_002, [stat(CLUB, 140, 2016, 12)])], page=2, pages=2),
        "id=154001&season=2016": answer([(154_001, [stat(CLUB, 140, 2016, 34, 37), stat(SIDE, 34, 2016, 8, 4, name="World Cup - Qualification South America")])]),
        "id=154004&season=2015": answer([(154_004, [stat(OTHER, 39, 2015, 5, 1)])]),
    }
    asked: list[str] = []
    provider = source(tmp_path, answers, asked)
    nothing = await run_backfill(queue, provider, max_requests=20, daily_budget=60)
    assert nothing.attempted == 0 and asked == [], "the hour's history never takes one"
    first = await run_backfill(queue, provider, max_requests=3, daily_budget=60, only=careers.KIND)
    assert (first.done, first.units_created) == (3, 1) and asked == ["id=154001&season=2025", "page=1&season=2016&team=529000", "id=154001&season=2016"]
    second = await run_backfill(queue, provider, max_requests=20, daily_budget=60, only=careers.KIND)
    assert second.done == 2 and set(asked[3:]) == {"page=2&season=2016&team=529000", "id=154004&season=2015"}
    assert {s for *_, s in units(queue)} == {"done"}
    kept = queue.execute("SELECT provider_player_id, season, provider_team_id, provider_league_id, appearances, goals FROM core.player_career_stats ORDER BY 1, 2, 3, 4").fetchall()
    assert kept == [(154_001, 2016, SIDE, 34, 8, 4), (154_001, 2016, CLUB, 140, 34, 37), (154_002, 2016, CLUB, 140, 12, 0), (154_004, 2015, OTHER, 39, 5, 1)]
    assert scalar(queue.execute("SELECT count(*) FROM raw.ingestion_runs WHERE job_type = 'player_careers' AND status = 'completed'")) == 2
    assert scalar(queue.execute("SELECT count(*) FROM raw.ingestion_runs WHERE job_type = 'historical_backfill' AND started_at >= %s", (NOW,))) == 0
    career(queue, seed, 154_007, CLUB, [2016], told=NOW - timedelta(days=30))
    assert careers.seed(queue, at=NOW + timedelta(days=2)) == 0, "asked, and the source did not have him: not again"


async def test_a_page_with_a_figure_that_cannot_be_is_kept(queue: psycopg.Connection, tmp_path: Path) -> None:
    """BE-157: the table refuses a minute below 0, and the page of twenty went with it."""
    odd = stat(CLUB, 140, 2016, 1)
    odd["games"]["minutes"] = -13
    careers.seed(queue, at=NOW)
    page = answer([(OURS[0], [odd]), (OURS[1], [stat(CLUB, 140, 2016, 20)])])
    report = await run_backfill(queue, source(tmp_path, {f"page=1&season=2016&team={CLUB}": page}, []), max_requests=20, daily_budget=60, only=careers.KIND)
    assert report.failed == 0 and {s for *_, s in units(queue)} == {"done"}
    assert queue.execute("SELECT provider_player_id, appearances, minutes FROM core.player_career_stats WHERE provider_team_id = %s ORDER BY 1", (CLUB,)).fetchall() == [
        (OURS[0], 1, None), (OURS[1], 20, 1800)]


def test_what_failed_waits_again_a_day_later_when_nothing_else_does(queue: psycopg.Connection) -> None:
    """BE-157: what stopped it may have been ours."""
    added = careers.seed(queue, at=NOW)
    first = queue.execute("SELECT min(id) FROM raw.backfill_tasks WHERE kind = 'player_careers'").fetchone()
    assert added > 1 and first is not None
    queue.execute("UPDATE raw.backfill_tasks SET status = 'failed', attempts = 3, updated_at = %s WHERE id = %s", (NOW, first[0]))
    queue.commit()
    assert careers.seed(queue, at=NOW + timedelta(days=2)) == 0, "the others wait"
    queue.execute("DELETE FROM raw.backfill_tasks WHERE kind = 'player_careers' AND id <> %s", (first[0],))
    queue.commit()
    assert careers.seed(queue, at=NOW + timedelta(hours=1)) == 0, "it failed an hour ago"
    assert careers.seed(queue, at=NOW + timedelta(days=1, minutes=1)) >= 1
    assert queue.execute("SELECT status, attempts FROM raw.backfill_tasks WHERE id = %s", (first[0],)).fetchone() == ("pending", 0)


async def test_it_leaves_the_last_requests_of_the_day(queue: psycopg.Connection, tmp_path: Path) -> None:
    careers.seed(queue, at=NOW)
    asked: list[str] = []
    report = await run_backfill(queue, source(tmp_path, {}, asked), max_requests=20, daily_budget=60, only=careers.KIND, floor=60)
    assert asked == [] and report.deferred_reason is not None and report.reserve == 60
    assert (await run_backfill(queue, source(tmp_path, {}, asked), max_requests=20, daily_budget=60, only=careers.KIND, floor=58)).attempted == 2


def test_a_later_reading_is_written_over_and_what_the_weekly_sweep_has_is_not_written_twice(queue: psycopg.Connection, seed: Seed) -> None:
    body = answer([(154_001, [stat(CLUB, 140, 2016, 33, 36), stat(CLUB, 2, 2016, 9, 11)])])
    assert careers.apply(queue, body, payload_hash=seed.payload_hash, fetched_at=NOW) == 2
    careers.apply(queue, answer([(154_001, [stat(CLUB, 140, 2016, 34, 37)])]), payload_hash=seed.payload_hash, fetched_at=NOW + timedelta(hours=1))
    careers.apply(queue, body, payload_hash=seed.payload_hash, fetched_at=NOW - timedelta(hours=1))
    assert queue.execute("SELECT provider_league_id, goals FROM core.player_career_stats ORDER BY 1").fetchall() == [(2, 11), (140, 37)], "never an older one over a newer one"
    queue.execute("INSERT INTO core.player_season_stats (provider_player_id, provider_league_id, season, provider_team_id, observed_at, appearances, payload_hash, normalizer_version) "
                  "VALUES (154001, 140, 2025, %s, %s, 30, %s, 't')", (CLUB, NOW, seed.payload_hash))
    assert careers.apply(queue, answer([(154_001, [stat(CLUB, 140, 2025, 30)])]), payload_hash=seed.payload_hash, fetched_at=NOW) == 0


def test_the_page_tells_his_career(queue: psycopg.Connection, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    queue.execute("INSERT INTO raw.league_coverage (provider_league_id, season, league_name, country, payload_hash, observed_at) VALUES (667, 2016, 'Friendlies Clubs', 'World', %s, %s), "
                  "(914, 2016, 'Copa América', 'World', %s, %s) ON CONFLICT DO NOTHING", (seed.payload_hash, NOW, seed.payload_hash, NOW))
    careers.apply(queue, answer([(154_001, [stat(CLUB, 667, 2016, 40, 1), stat(CLUB, 914, 2016, 7, 5), stat(SIDE, 914, 2016, 3)])]), payload_hash=seed.payload_hash, fetched_at=NOW)
    pid = int(scalar(queue.execute("SELECT id FROM core.players WHERE provider_player_id = 154001")))
    got = player_career.build(queue, pid, at=NOW)
    assert [(s.season, s.competition, s.friendly, s.appearances) for s in got.seasons] == [
        (2016, "Copa América", False, 7), (2016, "Copa América", False, 3), (2016, "Friendlies Clubs", True, 40)], "friendlies last"
    assert got.seasons[0].team == "Club" and got.seasons[0].team_logo == "https://m/x.png" and got.seasons[0].competition_id is None
    assert got.missing == [2026, 2025] and got.updated_at == NOW
    monkeypatch.setenv("FBI_PROFILES", "0")
    with pytest.raises(ApiError):
        player_career.public(queue, pid)
    monkeypatch.setenv("FBI_PROFILES", "1")
    assert player_career.public(queue, pid).data.player_id == pid
    with pytest.raises(ApiError):
        player_career.build(queue, 2**40)


def test_a_season_says_whether_it_crosses_the_year(queue: psycopg.Connection, seed: Seed) -> None:
    """UX-566: 2025-26 in one country and 2025 in another. The one in play is dated to its last known match, still in the year it began in: it goes by the one before."""
    clear_cache()
    for league, name, season, start, end, current in ((914, "La que cruza", 2025, "2025-08-15", "2026-05-24", False), (914, "La que cruza", 2026, "2026-08-14", "2026-12-20", True),
                                                      (915, "La del año", 2025, "2025-01-24", "2025-12-16", False), (915, "La del año", 2026, "2026-01-16", "2026-12-20", True)):
        queue.execute("INSERT INTO raw.league_coverage (provider_league_id, season, league_name, start_date, end_date, is_current, payload_hash, observed_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                      "ON CONFLICT (provider, provider_league_id, season) DO UPDATE SET league_name = EXCLUDED.league_name, start_date = EXCLUDED.start_date, end_date = EXCLUDED.end_date, "
                      "is_current = EXCLUDED.is_current", (league, season, name, start, end, current, seed.payload_hash, NOW))
    careers.apply(queue, answer([(OURS[1], [stat(CLUB, league, season, 10) for league, season in ((914, 2025), (914, 2026), (915, 2025), (915, 2026), (916, 2025))])]),
                  payload_hash=seed.payload_hash, fetched_at=NOW)
    pid = int(scalar(queue.execute("SELECT id FROM core.players WHERE provider_player_id = %s", (OURS[1],))))
    said = {(s.season, s.competition): s.crosses_year for s in player_career.build(queue, pid, at=NOW).seasons}
    assert said == {(2026, "La que cruza"): True, (2025, "La que cruza"): True, (2026, "La del año"): False, (2025, "La del año"): False, (2025, None): None}, \
        "and nobody told the dates of the last one"


def test_in_the_competitions_we_hold_his_seasons_are_the_ones_his_page_counts(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    _cs, ids, _fixtures = world(db, seed)
    player = ids["Delantero BE126"]
    alone = player_career.build(db, player, at=AT).seasons
    assert {(s.season, s.competition) for s in alone} == {(2034, "Liga EA")} and sum(s.appearances or 0 for s in alone) == 90, "without the source, his own matches, club by club"
    mine = alone[0]
    held = mine.appearances or 0
    league, team = db.execute("SELECT c.provider_league_id, t.provider_team_id FROM core.competitions c, core.teams t WHERE c.id = %s AND t.id = %s",
                              (mine.competition_id, mine.team_id)).fetchone() or (0, 0)

    def said(apps: int, goals: int) -> None:
        db.execute("DELETE FROM core.player_season_stats")
        db.execute("INSERT INTO core.player_season_stats (provider_player_id, provider_league_id, season, provider_team_id, observed_at, appearances, minutes, goals, saves, payload_hash, "
                   "normalizer_version) VALUES (987701, %s, 2034, %s, %s, %s, 100, %s, 4, %s, 't')", (league, team, AT, apps, goals, seed.payload_hash))
        clear_cache()

    def row() -> tuple[int | None, int | None, int | None]:
        rows = player_career.build(db, player, at=AT).seasons
        assert len(rows) == len(alone), "one row for his season with a club in a competition, whoever says it"
        s = next(s for s in rows if s.team_id == mine.team_id)
        return s.appearances, s.goals, s.saves

    said(held, 77)
    assert row() == (held, mine.goals, 4), "as many matches as the source: his page says one number of goals"
    said(held + 1, 77)
    assert row() == (held + 1, 77, 4), "we hold fewer: the whole season is the source's"


def _zero_sheets() -> tuple[str, ...]:
    path = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "0209_player_careers.py"
    spec = importlib.util.spec_from_file_location("m0209", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found: tuple[str, ...] = module.zero_sheets()
    return found


def test_the_migration_leaves_the_stored_zero_sheets_as_the_writer_does(db: psycopg.Connection[Any], seed: Seed) -> None:
    db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (seed.fixture_id,))

    def sheet(player: int, side: str, **figures: Any) -> None:
        names = ", ".join(figures)
        db.execute(f"INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, minutes, {names}, payload_hash, fetched_at) "
                   f"VALUES (%s, 'api-football', %s, %s, 90, {', '.join(['%s'] * len(figures))}, %s, %s)", (seed.fixture_id, player, side, *figures.values(), seed.payload_hash, NOW))

    sheet(1, "home", passes_total=0, shots_total=0, goals=0, tackles=0, fouls_committed=0, yellow_cards=1, saves=0)
    sheet(2, "home", passes_total=0, shots_total=0, goals=2, tackles=0, fouls_committed=1, yellow_cards=0, saves=None)
    sheet(3, "away", passes_total=31, shots_total=0, goals=0, tackles=0, fouls_committed=0, yellow_cards=0, saves=0)
    db.execute("INSERT INTO core.fixture_player_extras (fixture_id, provider_player_id, observed_at, team_side, offsides, dribbled_past, payload_hash, normalizer_version) VALUES "
               "(%s, 1, %s, 'home', 0, 2, %s, 't'), (%s, 3, %s, 'away', 0, 0, %s, 't')", (seed.fixture_id, NOW, seed.payload_hash, seed.fixture_id, NOW, seed.payload_hash))
    before = int(scalar(db.execute("SELECT count(*) FROM audit.settled_detail_changes")))
    for statement in _zero_sheets():
        db.execute(statement)
    rows = db.execute("SELECT passes_total, shots_total, goals, tackles, fouls_committed, yellow_cards, saves, minutes FROM core.fixture_player_stats WHERE fixture_id = %s "
                      "ORDER BY provider_player_id", (seed.fixture_id,)).fetchall()
    assert rows == [(None, None, 0, None, 0, 1, None, 90), (None, None, 2, None, 1, 0, None, 90), (31, 0, 0, 0, 0, 0, 0, 90)], "a foul was counted: the fouls stay; so does the other side"
    assert db.execute("SELECT offsides, dribbled_past FROM core.fixture_player_extras WHERE fixture_id = %s ORDER BY provider_player_id", (seed.fixture_id,)).fetchall() == [(None, 2), (0, 0)]
    kept = db.execute("SELECT old_row FROM audit.settled_detail_changes ORDER BY id DESC LIMIT 2").fetchall()
    assert int(scalar(db.execute("SELECT count(*) FROM audit.settled_detail_changes"))) == before + 2 and all((r[0] if isinstance(r[0], dict) else json.loads(r[0]))["passes_total"] == 0 for r in kept)
