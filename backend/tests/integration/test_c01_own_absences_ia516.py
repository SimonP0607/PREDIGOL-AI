"""IA-516 in a real database: C-01 2.0.0 gives each side of a match its own absent, not the whole report of the match (UX, 22-dec-2026:
in Fulham - Brighton, 7885, Brighton's four absent were Fulham's too). The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.repositories import fetch_one
from fbi.api.services import match_intelligence as mi
from fbi.api.services import match_intelligence_v2 as m2
from fbi.api.services import profiles
from tests.integration import profiles_world
from tests.integration.conftest import Seed
from tests.integration.profiles_world import AT

pytestmark = pytest.mark.integration


def test_each_side_of_the_match_has_its_own_absent(db: psycopg.Connection[Any], seed: Seed) -> None:
    world = profiles_world.build(db, seed.payload_hash)
    db.execute("INSERT INTO core.player_availability_obs (fixture_id, source, provider_player_id, observed_at, status, "
               "provider_fixture_id, provider_team_id, player_name, absence_type, reason, payload_hash, origin, "
               "normalizer_version) VALUES (%s, 'api-football', 99477, %s, 'LISTED', 99510, 99302, 'R. Rival', "
               "'Missing Fixture', 'Knock', %s, 'answer', 'test')", (world.next_fixture_id, AT - timedelta(hours=4), seed.payload_hash))
    fx = fetch_one(db, mi.FIXTURE_SQL, {"f": world.next_fixture_id})
    assert fx is not None and fx["home_pid"] is not None and fx["away_pid"] is not None
    got = m2.read_availability(db, fx, AT)
    by_team = {int(fx[f"{side}_team_id"]): [e.name for e in got[side].unavailable.items] for side in mi.SIDES}  # type: ignore[union-attr]
    assert by_team == {world.club_id: ["B. Ejemplo"], world.rival_id: ["R. Rival"]}
    # what it gave before: the report of the match whole, the same list to the two sides
    whole = profiles._team_availability(db, world.club_id, {"fixture_id": world.next_fixture_id}, [], AT)
    assert {"B. Ejemplo", "R. Rival"} <= {e.name for e in whole.unavailable.items}  # type: ignore[union-attr]
