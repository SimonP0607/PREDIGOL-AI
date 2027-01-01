"""UX-628: a league whose next season is drawn and has not begun. The provider marks it as a season without prices, and the page said «No hay
cuotas disponibles de esta competición» of the Liga BetPlay. It had them last season: they are on their way."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.services import matches

from .conftest import Seed
from .helpers import scalar

AT = datetime(2032, 1, 2, 12, tzinfo=UTC)


def _match(db: psycopg.Connection[Any], seed: Seed, league: int, *, before: bool, kickoff: datetime, status: str = "scheduled") -> tuple[int, int]:
    """A match of the season of 2032 of a league the provider gives no prices of yet; ``before``: whether it had them in 2031."""
    cur = db.cursor()
    cur.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                "VALUES (%s, %s, 'Colombia', 'league', 'club', 'domestic_league', true) RETURNING id", (league, f"League {league}"))
    competition = scalar(cur)
    cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2032, true) RETURNING id", (competition,))
    season = scalar(cur)
    for year, odds in ((2032, False), (2031, before)):
        cur.execute("INSERT INTO raw.league_coverage (provider_league_id, season, odds, payload_hash, observed_at) VALUES (%s, %s, %s, %s, %s)",
                    (league, year, odds, seed.payload_hash, AT - timedelta(days=1)))
    cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id", (league * 10, season, seed.home_team_id, seed.away_team_id, kickoff, status))
    return scalar(cur), season


def _said(db: psycopg.Connection[Any], fixture: int) -> set[str]:
    return {s.status for s in matches.to_come(db, fixture, matches.price_status(db, fixture, AT))}


@pytest.mark.parametrize(("league", "before", "said"), [(97301, True, "PRICE_PENDING"), (97302, False, "NOT_COVERED")])
def test_a_season_that_has_not_begun_waits_for_its_prices_if_the_last_one_had_them(db: psycopg.Connection[Any], seed: Seed, league: int,
                                                                                  before: bool, said: str) -> None:
    fixture, _ = _match(db, seed, league, before=before, kickoff=AT + timedelta(days=21))
    assert {s.status for s in matches.price_status(db, fixture, AT)} == {"NOT_COVERED"}, "the market's own rule does not change"
    assert _said(db, fixture) == {said}


def test_once_it_is_under_way_without_them_it_has_none(db: psycopg.Connection[Any], seed: Seed) -> None:
    fixture, season = _match(db, seed, 97303, before=True, kickoff=AT + timedelta(days=2))
    db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group) "
               "VALUES (973039, %s, %s, %s, %s, 'finished')", (season, seed.away_team_id, seed.home_team_id, AT - timedelta(days=5)))
    assert _said(db, fixture) == {"NOT_COVERED"}
