"""UX-630 on a database: the national sides «Equipos» opens with, in one answer."""

from __future__ import annotations

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from tests.integration.signed_in import SAME_SITE, signed_in

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "0")


def test_each_country_s_own_side_in_the_order_asked_and_nobody_else(db: psycopg.Connection) -> None:
    rows = [(9_001, "Colombia", "Colombia", True), (9_002, "Colombia W", "Colombia", True), (9_003, "Colombia U20", "Colombia", True),
            (9_004, "Deportivo Colombia", "Colombia", False), (9_005, "South Africa", "South-Africa", True), (9_006, "Spain", "Spain", True),
            (9_007, "Brazil", "Uruguay", False)]
    for provider, name, country, national in rows:
        db.execute("INSERT INTO core.teams (provider_team_id, name, country, is_national) VALUES (%s, %s, %s, %s) "
                   "ON CONFLICT (provider_team_id) DO UPDATE SET name = EXCLUDED.name", (provider, name, country, national))
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(signed_in(app), headers=SAME_SITE)
    answer = client.get("/api/v1/teams/nations", params={"name": ["Spain", "Brazil", "South Africa", "Colombia", "Narnia"]})
    assert answer.status_code == 200
    assert [(t["provider_team_id"], t["name"], t["country"]) for t in answer.json()["data"]] == [
        (9_006, "Spain", "Spain"), (9_005, "South Africa", "South-Africa"), (9_001, "Colombia", "Colombia")]
    assert client.get("/api/v1/teams/nations", params={"name": ["Narnia"]}).json()["status"] == "empty"
    assert client.get("/api/v1/teams/nations").status_code == 422, "it names them"


def test_it_reads_by_the_index_of_the_name(db: psycopg.Connection) -> None:
    from fbi.api.repositories.catalog import NATIONS
    db.execute("SET LOCAL enable_seqscan = off")
    plan = "\n".join(r[0] for r in db.execute("EXPLAIN " + NATIONS, {"names": ["spain"]}).fetchall())
    assert "lower" in plan and "Index" in plan, plan
