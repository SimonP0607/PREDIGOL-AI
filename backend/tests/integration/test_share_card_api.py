"""The picture of a shared match over HTTP (PM-14-09): off, it is not there; on, anybody gets it without a session, and nothing else opens."""

from __future__ import annotations

import struct
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.routers import share as router
from fbi.api.switches import SHARE_CARD
from fbi.auth.settings import reset as reset_session_settings
from fbi.core.config import reset_cache

pytestmark = pytest.mark.integration

LEAGUE = 7785001


@pytest.fixture(scope="module")
def world(migrated_database: str) -> Iterator[dict[str, int]]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    reset_cache()
    reset_session_settings()
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        def one(sql: str, *values: object) -> int:
            row = conn.execute(sql, values).fetchone()
            assert row is not None
            return int(row[0])

        comp = one("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                   "VALUES (%s, 'Liga Compartida', 'Colombia', 'league', 'club', 'domestic_league', true) RETURNING id", LEAGUE)
        cs = one("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) RETURNING id", comp)
        home, away = (one("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", LEAGUE + i, name)
                      for i, name in ((1, "Club Uno"), (2, "Club Dos")))
        match = one("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, "
                    "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'Clausura - 3', 'NS', 'scheduled') RETURNING id",
                    LEAGUE, cs, home, away, datetime.now(UTC) + timedelta(days=2))
    yield {"match": match, "season": cs, "home": home, "away": away, "competition": comp}
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("DELETE FROM core.fixtures WHERE id = %s", (match,))
        conn.execute("DELETE FROM core.teams WHERE id = ANY(%s)", ([home, away],))
        conn.execute("DELETE FROM core.competition_seasons WHERE id = %s", (cs,))
        conn.execute("DELETE FROM core.competitions WHERE id = %s", (comp,))
    mp.undo()
    reset_cache()
    reset_session_settings()


@pytest.fixture()
def anybody(world: dict[str, int], monkeypatch: pytest.MonkeyPatch) -> TestClient:
    router.ASKED._hits.clear()
    monkeypatch.setenv(SHARE_CARD, "1")
    return TestClient(create_app())


def test_off_there_is_no_picture(world: dict[str, int], anybody: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(SHARE_CARD)
    assert anybody.get(f"/api/v1/share/matches/{world['match']}.png").status_code == 404
    assert anybody.get(f"/api/v1/share/matches/{world['match']}").status_code == 404


def test_the_same_in_words_with_the_address_of_the_picture(world: dict[str, int], anybody: TestClient) -> None:
    r = anybody.get(f"/api/v1/share/matches/{world['match']}")
    assert r.status_code == 200 and set(r.json()) == {"title", "description", "image"} and r.headers["x-robots-tag"] == "noindex"
    assert r.json()["title"] == "Club Uno vs Club Dos" and "Liga Compartida · " in r.json()["description"]
    assert "Clausura · Jornada 3" in r.json()["description"] and r.json()["description"].endswith(" m. en Colombia")
    path = r.json()["image"]
    assert path.startswith(f"/api/v1/share/matches/{world['match']}.png?v=") and anybody.get(path).status_code == 200


def test_whoever_draws_the_preview_of_a_link_gets_it_without_a_session(world: dict[str, int], anybody: TestClient) -> None:
    r = anybody.get(f"/api/v1/share/matches/{world['match']}.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.headers["cache-control"] == "public, max-age=300" and r.headers["x-robots-tag"] == "noindex" and "set-cookie" not in r.headers
    assert r.content[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", r.content[16:24]) == (1200, 630)
    assert anybody.get(f"/api/v1/matches/{world['match']}").status_code == 401, "the match itself stays closed"


def test_what_is_not_a_match_has_none(world: dict[str, int], anybody: TestClient) -> None:
    missing = anybody.get("/api/v1/share/matches/1999999999.png")
    assert missing.status_code == 404 and missing.headers["cache-control"] == "no-store"
    assert anybody.get("/api/v1/share/matches/0.png").status_code == 422 and anybody.get("/api/v1/share/matches/x.png").status_code == 422


def test_a_client_that_asks_for_too_many_waits(world: dict[str, int], anybody: TestClient) -> None:
    answers = [anybody.get("/api/v1/share/matches/1999999999.png").status_code for _ in range(router.ASKED._max)]
    assert set(answers) == {404}
    assert anybody.get(f"/api/v1/share/matches/{world['match']}.png").status_code == 429
