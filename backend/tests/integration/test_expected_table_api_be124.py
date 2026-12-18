"""BE-124 (PM-09-06) over the real application: ``GET /competitions/{id}/expected-table`` answers 404 while ``FBI_EXPECTED_TABLE`` is off;
on, the expected table of the season with the xG of the matrix in B or better, ``not_available`` without rows for a league short of B and
for a cup, the season asked or the newest with a finished match, and 404 for an unknown competition or season."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.api.services import expected_table as svc
from fbi.competitions import expected_table as xt
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_expected_table import AT, level, match, setup

pytestmark = pytest.mark.integration
ROUTE = "/api/v1/competitions/{c}/expected-table"


def client(db: psycopg.Connection[Any]) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def competition_of(db: psycopg.Connection[Any], cs: int) -> int:
    row = db.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (cs,)).fetchone()
    assert row is not None
    return int(row[0])


def world(db: psycopg.Connection[Any], kind: str = "league") -> tuple[int, list[int]]:
    cs, (a, b, c), h = setup(db, kind)
    match(db, cs, a, b, (2, 0), (1.8, 0.6), h, day=20)
    match(db, cs, b, c, (1, 1), (1.1, 1.2), h, day=13)
    match(db, cs, c, a, (0, 3), (0.4, 2.2), h, day=6)
    match(db, cs, a, c, (1, 0), (None, 0.9), h, day=3)  # without the xG of both teams: left out and counted
    return cs, [a, b, c]


def test_off_the_route_answers_404(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_EXPECTED_TABLE", raising=False)
    clear_cache()
    cs, _ = world(db)
    level(db, cs, "A")
    assert client(db).get(ROUTE.format(c=competition_of(db, cs))).status_code == 404


def test_on_the_table_of_a_league_with_its_xg_in_b(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EXPECTED_TABLE", "1")
    monkeypatch.setattr(svc, "_now", lambda: AT)
    clear_cache()
    cs, (a, _b, _c) = world(db)
    level(db, cs, "B")
    answer = client(db).get(ROUTE.format(c=competition_of(db, cs)))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["status"] == "ok"
    data = body["data"]
    assert data["visibility"] == "visible" and data["season"] == 2026 and data["competition_season_id"] == cs
    assert data["matches"] == 3 and data["without_xg"] == 1 and len(data["rows"]) == 3
    alfa = next(r for r in data["rows"] if r["team"]["id"] == a)
    mean1, _ = xt.expected_points(1.8, 0.6)
    mean2, _ = xt.expected_points(2.2, 0.4)
    assert alfa["team"]["name"] == "Alfa" and alfa["matches"] == 2 and alfa["points"] == 6
    assert alfa["xpts"] == pytest.approx(round(mean1 + mean2, 2))
    assert data["label"] == "xG de API-Football" and "no un pronóstico ni una señal de valor" in data["note"]
    assert client(db).get(ROUTE.format(c=competition_of(db, cs)) + "?season=2026").json()["data"]["competition_season_id"] == cs


def test_a_league_short_of_b_and_a_cup_have_no_rows(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EXPECTED_TABLE", "1")
    monkeypatch.setattr(svc, "_now", lambda: AT)
    clear_cache()
    cs, _ = world(db)
    level(db, cs, "C")
    body = client(db).get(ROUTE.format(c=competition_of(db, cs))).json()
    assert body["status"] == "not_available" and body["reason"] == "sin_cobertura" and body["data"]["rows"] == []
    cup, _ = world(db, kind="cup")
    level(db, cup, "A")
    body = client(db).get(ROUTE.format(c=competition_of(db, cup))).json()
    assert body["status"] == "not_available" and body["reason"] == "no_es_liga" and body["data"]["rows"] == []


def test_an_unknown_competition_or_season(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EXPECTED_TABLE", "1")
    clear_cache()
    cs, _ = world(db)
    assert client(db).get(ROUTE.format(c=999_999_999)).status_code == 404
    assert client(db).get(ROUTE.format(c=competition_of(db, cs)) + "?season=1999").status_code == 404
