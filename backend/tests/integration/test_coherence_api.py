"""IA-273 (second audit, C-20): the battery of contradictions of a day in the Admin Console, over a real database. A qualified parlay that
holds the rival's double chance of a match whose home win is a qualified pick is ONE contradiction at the reader level, across modules."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.picks.daily import product_day
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_pick_states import NOW, World
from tests.integration.test_pick_states import world as world

pytestmark = pytest.mark.integration
URL = "/api/v1/admin/intelligence/coherence"


def client(db: psycopg.Connection[Any], role: str = "SUPER_ADMIN") -> TestClient:
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE, raise_server_exceptions=False)


def test_a_parlay_against_a_pick_of_the_same_match_is_one_contradiction(world: World) -> None:
    kickoff = scalar(world.db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (world.fixtures["A"],)))
    day = product_day(kickoff)
    before = client(world.db).get(URL, params={"day": day.isoformat()}).json()["data"]
    assert before["contradictions"]["reader"] == 0 and before["selections"].get("reader", 0) >= 1
    parlay = scalar(world.db.execute(
        "INSERT INTO picks.parlays (kind, day, source, rule_version, status, min_legs, max_legs, window_from, window_to, combined_odds, "
        "p_all_low, expected_log_growth, created_at, ready_at) VALUES ('daily', %s, 'qualified', 'parlay-v5', 'READY', 2, 7, %s, %s, 3.1, "
        "0.3, 0.001, %s, %s) RETURNING id", (day, NOW - timedelta(hours=1), NOW + timedelta(hours=20), NOW - timedelta(hours=1),
                                           NOW - timedelta(hours=1))))
    world.db.execute(
        "INSERT INTO picks.parlay_legs (parlay_id, leg_no, pick_id, fixture_id, market_key, selection, line, added_at, odds, price_at, "
        "p_model, p_low, p_push, p_market, ev, inputs) VALUES (%s, 1, %s, %s, 'DC', 'X2', 0, %s, 1.80, %s, 0.6, 0.55, 0, 0.5, 0.05, '{}')",
        (parlay, world.picks["A"], world.fixtures["A"], NOW - timedelta(hours=1), NOW - timedelta(hours=1)))
    after = client(world.db).get(URL, params={"day": day.isoformat()}).json()["data"]
    assert after["contradictions"]["reader"] == 1 and after["contradictions"]["reader_across_modules"] == 1, after["contradictions"]
    item = next(i for i in after["items"] if i["level"] == "reader")
    assert item["fixture_id"] == world.fixtures["A"] and {item["a"]["selection"], item["b"]["selection"]} == {"Home", "X2"}
    assert client(world.db, "USER").get(URL).status_code in (401, 403)
