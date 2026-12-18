"""BE-123 (PM-08-05) over the real application: ``GET /teams/{id}/schedule-difficulty`` answers 404 while ``FBI_SCHEDULE_DIFFICULTY`` is
off; on, the index of the next rivals as faced, with the league's mean to compare, the formula and the sentence that it is not a forecast;
``not_available`` with ``sin_partidos`` without rated rivals coming; 404 for an unknown team."""

from __future__ import annotations

import statistics
from datetime import timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.api.services import schedule_difficulty as svc
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_schedule_difficulty import AT, fixture, run, season, team

pytestmark = pytest.mark.integration
ROUTE = "/api/v1/teams/{t}/schedule-difficulty"


def client(db: psycopg.Connection[Any]) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def world(db: psycopg.Connection[Any]) -> tuple[int, int, int, list[float], list[float]]:
    cs = season(db)
    me, a, b = team(db), team(db), team(db)
    ra = [1700.0 + 5 * k for k in range(12)]   # a: last 1755, rated on 12
    rb = [1600.0 - 3 * k for k in range(12)]   # b: last 1567
    run(db, AT - timedelta(days=1), {a: ra, b: rb}, cs)
    fixture(db, cs, me, a, AT + timedelta(days=3))   # at home: a gives up 65
    fixture(db, cs, b, me, AT + timedelta(days=10))  # away: b has 65
    return cs, me, a, ra, rb


def test_off_the_route_answers_404(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_SCHEDULE_DIFFICULTY", raising=False)
    clear_cache()
    _cs, me, *_ = world(db)
    assert client(db).get(ROUTE.format(t=me)).status_code == 404


def test_on_the_index_of_the_next_rivals_against_the_league(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_SCHEDULE_DIFFICULTY", "1")
    monkeypatch.setattr(svc, "_now", lambda: AT)
    clear_cache()
    _cs, me, a, ra, rb = world(db)
    answer = client(db).get(ROUTE.format(t=me))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["status"] == "ok"
    data = body["data"]
    assert data["version"] == "schedule-difficulty-v1" and data["team_id"] == me
    assert [(r["venue"], r["elo_faced"]) for r in data["rivals"]] == [("home", ra[-1] - 65), ("away", rb[-1] + 65)]
    assert data["rivals"][0]["opponent"]["id"] == a
    index = statistics.fmean([ra[-1] - 65, rb[-1] + 65])
    assert data["difficulty"]["index"] == pytest.approx(round(index, 1)) and data["difficulty"]["state"] == "medido"
    assert data["difficulty"]["home"] == {"n": 1, "index": round(ra[-1] - 65, 1)}
    league = data["league"]
    assert league["competition"]["name"] == "L" and league["season"] == 2026 and league["rated_teams"] == 2
    assert league["mean"] == pytest.approx(round(statistics.fmean([ra[-1], rb[-1]]), 1))
    assert league["gap"] == pytest.approx(round(index - statistics.fmean([ra[-1], rb[-1]]), 1), abs=0.11)
    assert "no un pronóstico" in data["formula"] and "no un pronóstico de resultados" in data["note"]


def test_no_rated_rival_coming_and_an_unknown_team(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_SCHEDULE_DIFFICULTY", "1")
    monkeypatch.setattr(svc, "_now", lambda: AT)
    clear_cache()
    lonely = team(db)
    body = client(db).get(ROUTE.format(t=lonely)).json()
    assert body["status"] == "not_available" and body["reason"] == "sin_partidos"
    assert body["data"]["rivals"] == [] and body["data"]["league"] is None
    assert client(db).get(ROUTE.format(t=999_999_999)).status_code == 404
