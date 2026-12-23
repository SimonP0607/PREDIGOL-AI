"""UX-415: a list that names a competition says its country too, and so the page calls «Super Cup» or «Cup» by its name («Supercopa de España», «Copa de
Bélgica») also in a club's record, in a player's seasons and matches and in the past meetings of two sides. Read from a real database, rolled back."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.services import catalog, center

from .conftest import Seed
from .test_player_appearances_ux379 import AT, SCORER, World, world

pytestmark = pytest.mark.integration
__all__ = ["world"]


def test_a_clubs_record_and_a_players_seasons(db: psycopg.Connection[Any], world: World) -> None:
    w = world
    cup = w.one("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                "VALUES (979103, 'Super Cup', 'Spain', 'cup', 'club', 'domestic_cup', true) RETURNING id", ())
    final = w.match(w.one("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2034) RETURNING id", (cup,)), w.club, w.rival, 3, (1, 0))
    w.lineup(final, "home", [SCORER])
    w.lineup(final, "away", [])
    page = catalog.team_detail(db, w.club).data
    assert page.records is not None and page.lifetime is not None
    assert {(r.competition, r.competition_country) for r in page.records.data} >= {("Super Cup", "Spain"), ("Segunda EA", "Colombia")}
    assert page.lifetime.data is not None and page.lifetime.data.competition_country is None  # every competition: of no country
    him = center.player(db, w.ids[SCORER], at=AT).data
    assert him is not None
    assert {(s.competition, s.competition_country) for s in him.seasons.data} >= {("Super Cup", "Spain"), ("Segunda EA", "Colombia")}
    assert {(m.competition, m.competition_country) for m in him.matches.data} >= {("Super Cup", "Spain"), ("Segunda EA", "Colombia")}


def test_the_past_meetings(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:
    page = center.match_center(db, world.match(world.second, world.club, world.rival, 1, (0, 0))).data
    assert page is not None and page.h2h.data
    assert {(m.competition, m.competition_country) for m in page.h2h.data} == {("Segunda EA", "Colombia")}
