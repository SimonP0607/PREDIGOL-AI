"""IA-265 over a real database: tomorrow's group-1 matches with a market are searched once, in the window, inside the envelope."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.ai import eve_research as eve
from fbi.ai.collectors import Collected

from .conftest import Seed

pytestmark = pytest.mark.integration

AT = datetime(2031, 6, 15, 23, 0, tzinfo=UTC)  # 18:00 Bogotá, the eve of 16 June


def match(db: psycopg.Connection[Any], seed: Seed, n: int, *, competition: int | None = None, market: bool = True) -> int:
    season = seed.season_id
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    if competition is not None:
        comp = db.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) "
                          "VALUES (%s, 'Serie A', 'league', 'club', 'domestic_league', true) RETURNING id", (competition,)).fetchone()
        assert comp is not None
        row = db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2031) RETURNING id",
                         (comp[0],)).fetchone()
        assert row is not None
        season = int(row[0])
    fid = db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                     "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                     (8_650_000 + n, season, seed.home_team_id, seed.away_team_id, AT + timedelta(hours=20 + n))).fetchone()
    assert fid is not None
    if market:
        db.execute("INSERT INTO market.market_consensus (fixture_id, market_key, selection, line, as_of, devig_method, p_fair, n_bookmakers, "
                   "overround, best_odds, best_bookmaker_id) VALUES (%s, '1X2', 'Home', 0, %s, 'shin', 0.45, 5, 1.05, 2.1, %s)",
                   (fid[0], AT - timedelta(hours=1), seed.bookmaker_id))
    return int(fid[0])


def test_tomorrows_group_one_matches_with_a_market_are_searched_once(db: psycopg.Connection[Any], seed: Seed,
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    premier = match(db, seed, 1)
    match(db, seed, 2, market=False)
    match(db, seed, 3, competition=71)  # Serie A of Brazil: group 4, not in the owner's decision
    calls: list[int] = []

    def fake(conn: Any, settings: Any, fixture_id: int, **k: Any) -> Collected:
        calls.append(fixture_id)
        conn.execute("INSERT INTO ai.usage (at, purpose, tier, provider, model, input_tokens, output_tokens, cost_usd, status, fixture_id) "
                     "VALUES (%s, 'web_search', 'search', 'exa', 'exa', 0, 0, %s, 'ok', %s)", (AT, Decimal("0.015"), fixture_id))
        return Collected(created=2, searches=1)

    monkeypatch.setattr(eve, "collect_web", fake)
    assert eve.run(db, at=AT, mode_word="off").searched == 0 and calls == []
    assert eve.run(db, at=AT - timedelta(hours=8), mode_word="on").window is False and calls == []
    first = eve.run(db, at=AT, mode_word="on")
    assert calls == [premier] and first.searched == 1 and first.found == 2
    again = eve.run(db, at=AT + timedelta(minutes=30), mode_word="on")
    assert again.candidates == 0 and calls == [premier], "a match searched today is not searched again"


def test_a_spent_envelope_stops_the_pass_and_the_match_waits_for_its_day(db: psycopg.Connection[Any], seed: Seed,
                                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    match(db, seed, 1)
    match(db, seed, 4)
    calls: list[int] = []

    def spent(conn: Any, settings: Any, fixture_id: int, **k: Any) -> Collected:
        calls.append(fixture_id)
        return Collected(skipped="budget_exa")

    monkeypatch.setattr(eve, "collect_web", spent)
    r = eve.run(db, at=AT, mode_word="on")
    assert len(calls) == 1 and r.searched == 0 and r.skipped == {"budget_exa": 1}
