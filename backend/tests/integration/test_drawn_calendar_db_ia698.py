"""The calendar the DIMAYOR drew for 2027, read with our numbers (IA-698): with the first round listed, the nineteen that are missing; when the provider
lists one more, its matches are the provider's; and when a club of it is in no match of the season, none of it."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.competitions import drawn_calendar
from fbi.competitions import scenario_store as store

pytestmark = pytest.mark.integration

AT = datetime(2027, 1, 24, 12, tzinfo=UTC)
COMP, CS, OURS = 69801, 69801, 698_000
"""Our number of a club is not the provider's: ``OURS`` more."""


def list_round(db: psycopg.Connection[Any], n: int, *, but: int | None = None) -> None:
    [calendar] = drawn_calendar.loaded().of(239, 2027)
    for k, (h, a) in enumerate(calendar.round(n)):
        if but not in (h, a):
            fid = 69_800_000 + 100 * n + k
            db.execute("INSERT INTO core.fixtures (id, provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, status_short, status_group, "
                       "created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, 'NS', 'scheduled', %s)",
                       (fid, fid, CS, OURS + h, OURS + a, datetime(2027, 1, 23, 21, tzinfo=UTC) + timedelta(days=7 * (n - 1)), f"Apertura - {n}", AT - timedelta(days=30)))


@pytest.fixture
def liga(db: psycopg.Connection[Any]) -> Iterator[psycopg.Connection[Any]]:
    db.execute("INSERT INTO core.competitions (id, provider_league_id, name, country, type, entity_scope, competition_type) "
               "VALUES (%s, 239, 'Primera A', 'Colombia', 'league', 'club', 'domestic_league')", (COMP,))
    db.execute("INSERT INTO core.competition_seasons (id, competition_id, season) VALUES (%s, %s, 2027)", (CS, COMP))
    for provider, name in drawn_calendar.loaded().of(239, 2027)[0].clubs.items():
        db.execute("INSERT INTO core.teams (id, provider_team_id, name) VALUES (%s, %s, %s)", (OURS + provider, provider, name))
    yield db


def test_what_the_provider_does_not_list_yet_comes_from_the_draw(liga: psycopg.Connection[Any]) -> None:
    list_round(liga, 1)
    inputs = store.season_inputs(liga, 239, 2027, AT)
    assert inputs is not None and len(inputs.fixtures) == 10 and len(inputs.unlisted) == 190
    first = inputs.unlisted[0]
    assert (first.id, first.round, first.home, first.away) == (-2000, "Apertura - 2", OURS + 1127, OURS + 1137), "Deportivo Cali v Atlético Nacional"
    list_round(liga, 2)
    again = store.season_inputs(liga, 239, 2027, AT)
    assert again is not None and len(again.fixtures) == 20 and again.unlisted == inputs.unlisted[10:], "the same numbers, the ones listed gone"


def test_a_calendar_with_a_club_that_is_not_in_the_season_says_nothing(liga: psycopg.Connection[Any]) -> None:
    list_round(liga, 1, but=1459)
    inputs = store.season_inputs(liga, 239, 2027, AT)
    assert inputs is not None and len(inputs.fixtures) == 9 and inputs.unlisted == ()
