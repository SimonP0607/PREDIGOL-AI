"""IA-271 (second audit, C-22): «Por qué estas dos» - the explanations kept of PrediGol's parlays (IA-259), read in the Admin Console.
Reading only; SUPER_ADMIN only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.chronicle import parlay_explanation_job as job
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_pick_states import World, stored_parlay
from tests.integration.test_pick_states import world as world

pytestmark = pytest.mark.integration

LIST = "/api/v1/admin/intelligence/parlays/explanations"
SHADOW = {"decision": None, "enforced": False, "mode": "shadow"}


def client(db: psycopg.Connection[Any], role: str = "SUPER_ADMIN") -> TestClient:
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE, raise_server_exceptions=False)


def test_before_anything_is_kept_the_list_says_sin_dato(world: World) -> None:
    body = client(world.db).get(LIST).json()["data"]
    assert body["available"] is True and body["no_data"] == "sin dato" and body["totals"]["stored"] == 0 and body["items"] == []


def test_a_kept_parlay_is_listed_and_read_exactly_as_kept(world: World) -> None:
    parlay = stored_parlay(world, "daily", {"S": SHADOW, "D": SHADOW})
    job.run(world.db, at=datetime.now(UTC), mode_word="shadow", code_version="test")
    c = client(world.db)
    body = c.get(LIST).json()["data"]
    assert body["totals"]["stored"] >= 1 and sum(body["totals"]["by_verdict"].values()) == body["totals"]["stored"]
    pid = body["items"][0]["parlay_id"]
    one = c.get(f"/api/v1/admin/intelligence/parlays/{pid}/explanation").json()["data"]
    assert one["parlay_id"] == pid and one["kept_before_first_match"] is True and one["read_version"] == "parlay-explanations-read-v1" and one["version"].startswith("parlay-explanation-v")
    assert isinstance(one["legs"], list) and len(one["legs"]) == one["n_legs"] and isinstance(one["explanation"], dict)
    assert parlay is None or isinstance(parlay, int)
    assert c.get(LIST, params={"verdict": "otra"}).status_code == 422
    assert c.get("/api/v1/admin/intelligence/parlays/999999999/explanation").status_code == 404


def test_only_the_owner_reads_it(world: World) -> None:
    assert client(world.db, role="USER").get(LIST).status_code in (401, 403)
