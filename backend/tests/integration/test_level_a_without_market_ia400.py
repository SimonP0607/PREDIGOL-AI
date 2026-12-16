"""IA-400 on a real database: with the research order on, a match of level A has its passes due even before the provider prices it (the
Primera A final of 16-dec-2026 had no odds 24 hours before), and nothing else changes: a match with a market is due as before, and a match
of no priority competition without a market is still not due."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import cycle, day

pytestmark = pytest.mark.integration

AT = datetime(2031, 6, 16, 14, tzinfo=UTC)  # 09:00 in Bogotá: the day is open
KICK = datetime(2031, 6, 17, 0, 30, tzinfo=UTC)  # 19:30 in Bogotá, the same day


def league(db: psycopg.Connection[Any], provider: int, name: str, tier: int | None) -> int:
    row = db.execute("SELECT id FROM core.competitions WHERE provider_league_id = %s", (provider,)).fetchone()
    if row is None:
        row = db.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, tier, is_tracked) "
                         "VALUES (%s, %s, 'Colombia', 'league', 'club', 'domestic_league', %s, true) RETURNING id", (provider, name, tier)).fetchone()
    else:
        db.execute("UPDATE core.competitions SET is_tracked = true, tier = %s WHERE id = %s", (tier, row[0]))
    assert row is not None
    season = db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2031) RETURNING id", (row[0],)).fetchone()
    assert season is not None
    return int(season[0])


_n = iter(range(97_400_000, 97_401_000))


def match(db: psycopg.Connection[Any], season: int, *, priced: bool, bookmaker: int) -> int:
    teams = [db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (n, f"Equipo {n}")).fetchone()
             for n in (next(_n), next(_n))]
    row = db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                     "VALUES (%s, %s, %s, %s, %s) RETURNING id", (next(_n), season, teams[0][0], teams[1][0], KICK)).fetchone()  # type: ignore[index]
    assert row is not None
    if priced:
        db.execute("INSERT INTO market.market_consensus (fixture_id, market_key, selection, line, as_of, devig_method, p_fair, n_bookmakers, "
                   "overround, best_odds, best_bookmaker_id) VALUES (%s, '1X2', 'Home', 0, %s, 'shin', 0.5, 6, 0.05, 2.0, %s)",
                   (row[0], AT - timedelta(hours=1), bookmaker))
    return int(row[0])


def test_a_level_a_match_without_a_price_is_due_only_when_the_research_order_says_so(db: psycopg.Connection[Any], seed: Any) -> None:
    colombia = league(db, 239, "Primera A", 1)
    other = league(db, 97_399, "Liga sin prioridad", None)
    final = match(db, colombia, priced=False, bookmaker=seed.bookmaker_id)
    priced = match(db, other, priced=True, bookmaker=seed.bookmaker_id)
    unpriced = match(db, other, priced=False, bookmaker=seed.bookmaker_id)
    before = {d.fixture.fixture_id: d.pass_kind for d in day.due_passes(db, at=AT)}
    assert final not in before and unpriced not in before and before.get(priced) == "first", "without the order: a market, as it always was"
    after = {d.fixture.fixture_id: d.pass_kind for d in day.due_passes(db, at=AT, also=cycle._level_a)}
    assert after.get(final) == "first", "the Primera A final is researched before the provider prices it"
    assert after.get(priced) == "first" and unpriced not in after, "a match of no priority competition still needs a market"
