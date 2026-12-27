"""IA-600 over the real application: 404 while the switch is off; before the line-ups it says it waits for them; with what the pass of IA-584 said, each man who
starts with his lines; one who falls out of the line-up is not said, and a match nobody spoke of says so."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.familylevel import starters
from tests.integration.conftest import Seed
from tests.integration.knowledge_world import World
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_families_forecast import catalogue, small_window, w  # noqa: F401  (the world and its fixtures)
from tests.integration.test_family_own_ia567 import KEYS
from tests.integration.test_starters_ia584 import (
    AWAY,
    GOAL_KEYS,
    HOME,
    KICKOFF,
    SOON,
    lived,
    say,
    sheets,
)

pytestmark = pytest.mark.integration
ROUTE = "/api/v1/matches/{f}/starters"


def client(db: psycopg.Connection[Any]) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    clear_cache()
    return TestClient(app, headers=SAME_SITE)


def test_closed_it_answers_404(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_STARTERS_READERS", raising=False)
    assert client(db).get(ROUTE.format(f=seed.fixture_id)).status_code == 404
    monkeypatch.setenv("FBI_STARTERS_READERS", "on")
    assert client(db).get(ROUTE.format(f=seed.fixture_id)).status_code == 200
    assert client(db).get(ROUTE.format(f=999_999_999)).status_code == 404, "no such match"


def test_each_man_who_starts_with_his_lines(db: psycopg.Connection[Any], w: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv("FBI_STARTERS_READERS", "on")
    catalogue(db, (*KEYS, *GOAL_KEYS))
    fid = lived(w)
    waiting = client(db).get(ROUTE.format(f=fid)).json()
    assert (waiting["status"], waiting["reason"], waiting["data"]["home"]) == ("empty", "esperando_alineaciones", [])

    sheets(w, fid, HOME, AWAY, SOON - timedelta(minutes=1))
    db.execute("UPDATE core.fixture_lineup_players SET player_name = 'Jugador ' || provider_player_id WHERE fixture_id = %s", (fid,))
    unsaid = client(db).get(ROUTE.format(f=fid)).json()
    assert (unsaid["status"], unsaid["reason"]) == ("not_available", "sin_cifra_de_titulares")

    say(db, SOON)
    body = client(db).get(ROUTE.format(f=fid)).json()
    assert body["status"] == "ok" and datetime.fromisoformat(body["data"]["said_at"]) == SOON < KICKOFF
    home, away = body["data"]["home"], body["data"]["away"]
    assert {m["provider_player_id"] for m in home} == set(HOME[:11]) and {m["provider_player_id"] for m in away} == set(AWAY[:11])
    assert [m["position"] for m in home] == ["G", *"DDDD", *"MMM", *"FFF"]
    for man in (*home, *away):
        assert man["name"] and [(x["stat"], x["at_least"]) for x in man["lines"]] == [
            (stat, int(line + 0.5)) for stat in ("goals", "assists", "shots_on", "fouls") for line in starters.LINES[stat]]
        assert all(0 <= x["probability"] < 1 and x["pct"] == round(100 * x["probability"]) for x in man["lines"])
    scorer = max((*home, *away), key=lambda m: m["lines"][0]["probability"])
    assert scorer["provider_player_id"] == HOME[0], "he scores every goal of his team"

    # he is hurt warming up: the line-up changes, and until it is said again nobody is said in his place
    db.execute("UPDATE core.fixture_lineup_players SET is_starter = false WHERE fixture_id = %s AND provider_player_id = %s", (fid, HOME[0]))
    after = client(db).get(ROUTE.format(f=fid)).json()["data"]["home"]
    assert len(after) == 10 and HOME[0] not in {m["provider_player_id"] for m in after}
