"""IA-505: the division each side of a cup tie plays in, read from our calendar and from the list the provider gives for a club."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg

from fbi.competitions import side_division as sd
from tests.integration import calendar_helpers as ch
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar

KICKOFF = datetime(2027, 1, 6, 20, 0, tzinfo=UTC)


def league_season(db: psycopg.Connection[Any], league: int, name: str) -> int:
    """A season of the league the provider numbers so."""
    comp = scalar(db.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) "
                             "VALUES (%s, %s, 'league', 'club', 'domestic_league', true) RETURNING id", (league, name)))
    return int(scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (comp,))))


def test_the_league_near_the_match_says_the_division(db: psycopg.Connection[Any], seed: Seed) -> None:
    first, second = league_season(db, 140, "La Liga"), league_season(db, 141, "Segunda División")
    (big, _), (small, small_provider), (other, other_provider) = ch.team(db, "Real Sociedad"), ch.team(db, "Antequera"), ch.team(db, "Otro")
    ch.fixture(db, first, big, other, KICKOFF + timedelta(days=4))
    assert sd.of_sides(db, small, big, kickoff=KICKOFF) == (None, 1), "nothing is known of a club with no league match around"

    entries = [ch.listed(ch.next_provider_fixture(), home=small_provider, away=other_provider, kickoff=KICKOFF + timedelta(days=5), league=435,
                         league_name="Primera División RFEF - Group 1")]
    ch.read(db, seed, small_provider, entries, at=KICKOFF - timedelta(days=1))
    assert sd.of_sides(db, small, big, kickoff=KICKOFF) == (3, 1), "a league PrediGol does not follow, from the club's own list"

    ch.fixture(db, second, small, other, KICKOFF - timedelta(days=200))  # last season it was a division higher
    assert sd.of_sides(db, small, big, kickoff=KICKOFF) == (3, 1)
    assert sd.of_sides(db, small, big, kickoff=KICKOFF + timedelta(days=60)) == (None, None), "a league that is over says nothing of the next one"


def test_a_side_between_two_leagues_is_of_the_one_it_plays_next(db: psycopg.Connection[Any], seed: Seed) -> None:
    first, second = league_season(db, 140, "La Liga"), league_season(db, 141, "Segunda División")
    (club, _), (other, _) = ch.team(db, "Ascendido"), ch.team(db, "Otro")
    ch.fixture(db, second, club, other, KICKOFF - timedelta(days=2), status="finished", goals=(1, 0))
    ch.fixture(db, first, club, other, KICKOFF + timedelta(days=30))
    assert sd.of_sides(db, club, other, kickoff=KICKOFF) == (1, 1)
