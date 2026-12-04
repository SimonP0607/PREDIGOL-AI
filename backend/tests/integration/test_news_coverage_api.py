"""IA-269 (second audit, C-16): the coverage of the news store and the health of its ingestion in the Admin Console. Reading only;
SUPER_ADMIN only. The sources that wait for the owner's signature are a blocker with its count; «España» and «Spain» are one country."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.api.services import news_coverage
from tests.integration.signed_in import SAME_SITE, signed_in

pytestmark = pytest.mark.integration

URL = "/api/v1/admin/intelligence/news/coverage"


def client(db: psycopg.Connection[Any], role: str = "SUPER_ADMIN") -> TestClient:
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE, raise_server_exceptions=False)


def test_an_empty_store_answers_with_zeros_and_no_blocker(db: psycopg.Connection[Any]) -> None:
    body = client(db).get(URL).json()["data"]
    assert body["version"] == news_coverage.VERSION and body["blockers"] == []
    assert body["stories"]["total"] == 0 and body["routes"] == [] and body["ingestion"]["sources_read"] == 0


def test_readers_never_see_it(db: psycopg.Connection[Any]) -> None:
    assert client(db, "USER").get(URL).status_code in (401, 403)


def test_stories_count_one_country_per_name(db: psycopg.Connection[Any]) -> None:
    at = datetime.now(UTC) - timedelta(hours=1)
    for i, country in enumerate(("España", "Spain", "Spain", "Colombia")):
        db.execute("INSERT INTO news.stories (story_key, version, at, first_seen_at, claim_type, category, level, lang, country, status, "
                   "decided_by, written_by) VALUES (%s, 1, %s, %s, 'contexto', 'actualidad', 'un_medio', 'es', %s, 'activa', 'system', "
                   "'test')", (f"st-cov{i}", at, at, country))
    body = client(db).get(URL).json()["data"]["stories"]
    assert body["by_country"] == [{"country": "Spain", "stories": 3}, {"country": "Colombia", "stories": 1}]
    assert body["country_labels_merged"] == 1
