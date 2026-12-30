"""SEG-046: no route answers with a server error to a date at the edge of the calendar, nor to a moment that does not say its zone.

``0001-01-01`` and ``9999-12-31`` are dates, so they pass every check of a field; the day before and the day after are not, and the picks of a day and a reader's own picks -
the list, the file and the summary - went there. The console's news compared a moment without a zone with one that has it. Schemathesis (BE-018) draws eight cases for each
route and never drew these. The routes are read from the API itself: one that takes a date tomorrow is asked here tomorrow."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, Final

import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.core.config import reset_cache
from tests.integration.conftest import Seed
from tests.integration.signed_in import SAME_SITE, signed_in

pytestmark = pytest.mark.integration

EDGES: Final = {
    "date": ("0001-01-01", "9999-12-31"),
    "date-time": ("0001-01-01T00:00:00+14:00", "0001-01-01T00:00:00Z", "9999-12-31T00:00:00Z", "9999-12-31T23:59:59-12:00", "2026-12-28T00:00:00"),
}


@pytest.fixture
def owner(migrated_database: str, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    monkeypatch.setenv("FBI_API_RATE_LIMIT", "100000000")
    monkeypatch.setenv("FBI_API_USER_RATE_LIMIT", "100000000")
    reset_cache()
    yield TestClient(signed_in(create_app(), "SUPER_ADMIN"), headers=SAME_SITE, raise_server_exceptions=False)
    reset_cache()


def _dated(spec: dict[str, Any]) -> Iterator[tuple[str, dict[str, str], dict[str, Any]]]:
    """Every GET with a date in it: its path, its dates and what else it needs."""
    for path, methods in spec["paths"].items():
        dates: dict[str, str] = {}
        rest: dict[str, Any] = {}
        for p in methods.get("get", {}).get("parameters", []):
            kinds = [p["schema"], *p["schema"].get("anyOf", [])]
            formats = {k.get("format") for k in kinds} & set(EDGES)
            if formats:
                dates[p["name"]] = formats.pop()
            elif p.get("required"):
                rest[p["name"]] = next((k["enum"][0] for k in kinds if "enum" in k), 1 if any(k.get("type") == "integer" for k in kinds) else "result.1x2")
        if dates:
            yield path, dates, rest


def test_no_route_breaks_with_the_first_or_the_last_day(owner: TestClient) -> None:
    asked: dict[str, set[int]] = {}
    for path, dates, rest in _dated(owner.app.openapi()):  # type: ignore[attr-defined]
        for n in range(max(len(EDGES[kind]) for kind in dates.values())):
            ends = {name: EDGES[kind][n % len(EDGES[kind])] for name, kind in dates.items()}
            for query in (ends, *({name: value} for name, value in ends.items())):  # all of them, and each one by itself
                url, more = path, dict(rest)
                for name in rest:
                    if "{" + name + "}" in url:
                        url = url.replace("{" + name + "}", str(more.pop(name)))
                asked.setdefault(path, set()).add(owner.get(url, params=more | query).status_code)
    assert len(asked) > 15 and {"/api/v1/daily", "/api/v1/me/picks"} <= set(asked), sorted(asked)
    broken = {path: sorted(codes) for path, codes in asked.items() if max(codes) >= 500}
    assert not broken, broken


def test_the_day_before_the_first_one_is_said_to_be_no_date(owner: TestClient) -> None:
    said = owner.get("/api/v1/daily", params={"day": "0001-01-01"})
    assert said.status_code == 422 and said.json()["error"]["code"] == "invalid"


def test_a_moment_without_a_zone_is_one_of_utc(owner: TestClient) -> None:
    where = "/api/v1/admin/intelligence/news"
    assert owner.get(where, params={"to": "2026-12-28T00:00:00"}).status_code == 200
    said = [owner.get(where, params={"from": f"2026-12-27T00:00:00{zone}", "to": f"2026-12-28T00:00:00{zone}"}).json()["data"] for zone in ("", "Z")]
    for one in said:
        one.pop("freshness")  # when each answer was made
    assert said[0] == said[1]


def test_a_communique_says_the_zone_of_its_hours(owner: TestClient) -> None:
    """The console sends them in UTC. Without a zone nobody knows which hour it is, and it is not kept."""
    told = {"kind": "general", "title_es": "Aviso", "title_en": "Notice", "body_es": "Un aviso.", "body_en": "A notice.", "starts_at": "2026-12-28T10:00:00", "ends_at": "2026-12-28T12:00:00Z"}
    assert owner.post("/api/v1/admin/announcements", json=told).status_code == 422


def test_a_number_that_is_none_is_a_text_to_look_for(owner: TestClient) -> None:
    assert owner.get("/api/v1/admin/intelligence/matches", params={"q": "\u00b2"}).status_code == 200
