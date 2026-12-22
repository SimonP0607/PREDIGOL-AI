"""BE-127 against a real database and over the real application: ``GET /competitions/{id}/player-leaders`` sums the season's sheets read
with the rule of BE-125 into goals, assists, shots, shots on target, key passes, dribbles and yellow cards in total and per 90 and the
provider's mean rating; 404 while ``FBI_PROFILES`` is off, for an unknown competition or a season without player statistics."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.api.problem import ApiError
from fbi.api.services import player_leaders as svc
from fbi.api.services import season_players
from tests.integration.signed_in import SAME_SITE, signed_in

from .conftest import Seed
from .test_player_matches_api_be126 import AT, world

pytestmark = pytest.mark.integration
ROUTE = "/api/v1/competitions/{c}/player-leaders"


def _competition(db: psycopg.Connection[Any], cs: int) -> int:
    row = db.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (cs,)).fetchone()
    assert row is not None
    return int(row[0])


def test_the_leaders_from_the_sheets(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    monkeypatch.setattr(season_players, "_now", lambda: AT)
    cs, ids, _ = world(db, seed)
    got = svc.leaders(db, _competition(db, cs), None, 10)
    assert got.season == 2034 and (got.matches, got.played, got.unnamed) == (90, 90, 0) and got.competition.name == "Liga EA"
    lists = {(x.metric, x.mode): x for x in got.lists}
    shots = lists[("shots_total", "total")].entries
    assert [(e.player_id, e.value, e.matches_with_data) for e in shots] == [(ids["Delantero BE126"], 90.0, 89)], "a 0 leads nothing"
    per90 = lists[("shots_total", "per90")].entries
    assert per90[0].player_id == ids["Delantero BE126"] and per90[0].value == 1.084 and per90[0].minutes_with_data == 7470, "90 * 90 / 7470"
    assert all(e.player_id != ids["Defensa BE126"] for x in got.lists for e in x.entries), "a sheet without detail measures nothing"
    goals = lists[("goals", "per90")].entries
    assert [(e.player_id, e.value, e.total) for e in goals] == [(ids["Delantero BE126"], 0.366, 30)], "30 * 90 / 7380: its events name nobody, so the sheets'"
    assert lists[("assists", "total")].entries == [], "a counter the season never records"
    rating = lists[("rating", "mean")].entries
    assert [(e.player_id, e.value, e.matches_with_data) for e in rating] == [(ids["Delantero BE126"], 7.2, 90)]
    assert shots[0].team is not None and shots[0].team.name.startswith("Club EA")


def test_unknown_competition_or_season_is_404(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    monkeypatch.setattr(season_players, "_now", lambda: AT)
    cs, _ids, _ = world(db, seed)
    with pytest.raises(ApiError):
        svc.leaders(db, 2**61, None, 10)
    with pytest.raises(ApiError):
        svc.leaders(db, _competition(db, cs), 2033, 10)


def client(db: psycopg.Connection[Any]) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def test_the_route_follows_the_profiles_switch(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    clear_cache()
    monkeypatch.setattr(season_players, "_now", lambda: AT)
    cs, _ids, _ = world(db, seed)
    competition = _competition(db, cs)
    monkeypatch.delenv("FBI_PROFILES", raising=False)
    assert client(db).get(ROUTE.format(c=competition)).status_code == 404
    monkeypatch.setenv("FBI_PROFILES", "1")
    answer = client(db).get(ROUTE.format(c=competition) + "?limit=1")
    assert answer.status_code == 200, answer.text
    data = answer.json()["data"]
    assert data["version"] == "player-leaders-v1" and data["min_minutes"] == 450 and len(data["lists"]) == 15
    assert all(len(x["entries"]) <= 1 for x in data["lists"])
    assert client(db).get(ROUTE.format(c=competition) + "?limit=0").status_code == 422
