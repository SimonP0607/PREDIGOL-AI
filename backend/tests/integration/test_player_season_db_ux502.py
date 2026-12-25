"""UX-502 against a real database: the season a man is in is the one of his club's competition, though the qualifiers of a cup of next year, or a
one-match trophy of his club, bear a higher number."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.services import center

from .test_player_appearances_ux379 import AT, SCORER, World, world

pytestmark = pytest.mark.integration
__all__ = ["world"]


def test_the_highest_number_is_not_the_season_he_is_in(db: psycopg.Connection[Any], world: World) -> None:
    def seasons() -> list[tuple[str, int, bool | None, bool | None]]:
        detail = center.player(db, world.ids[SCORER], at=AT).data
        assert detail is not None
        return [(s.competition, s.season, s.national, s.current) for s in detail.seasons.data]

    def played(season: int, team: int, days: int, minutes: int) -> None:
        fixture = world.match(season, team, world.rival, days, (1, 0))
        db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, is_substitute, "
                   "passes_total, goals, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, 'home', 'x', %s, false, 20, 0, %s, %s)",
                   (fixture, SCORER, minutes, world.h, AT))

    assert seasons() == [("Segunda EA", 2034, False, True), ("Primera EA", 2033, False, False)]
    nation = world.one("INSERT INTO core.teams (provider_team_id, name, is_national) VALUES (979209, 'Selección EA', true) RETURNING id", ())
    cup, trophy = world.season("Copa EA - Clasificación", 979103, 2035), world.season("Trofeo EA", 979104, 2035)
    for days in (10, 7, 4):
        played(cup, nation, days, 90)
    played(trophy, world.club, 2, 90)
    assert seasons() == [("Copa EA - Clasificación", 2035, True, True), ("Trofeo EA", 2035, False, True), ("Segunda EA", 2034, False, True),
                         ("Primera EA", 2033, False, False)], "his league goes on being the season he is in: 129 minutes, against the trophy's 90"
