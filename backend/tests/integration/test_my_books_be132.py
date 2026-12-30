"""«Mis casas» (BE-132; plan de correcciones UX, AP-P10; DM-08) against the migrated database, signed in for real.

* The houses a reader may choose: the ones with a closing price in a match of the last 30 days, by name, each with PrediGol's
  id (Mercados) and the provider's (Cuotas); a house whose last closing price is older, or that never priced, is not offered.
* The reader's houses: kept in the reader's order, up to 10, refused (422, never trimmed) beyond the limit or when a new one has
  no recent price; a save that leaves them out keeps them, ``[]`` clears them; one already kept stays when it stops pricing,
  marked ``recent`` false in the favourites and in the options, and never blocks a save.
* Behind FBI_MY_BOOKS: off, no house is shown and a save leaves them as they are.
* What the account keeps: the houses in the reader's export, with their names, gone when the account is anonymised.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.switches import MY_BOOKS
from fbi.auth import anonymize, service, throttle
from fbi.auth.settings import reset as reset_session_settings
from fbi.core.config import reset_cache
from fbi.customer import favorites, privacy
from tests.integration.conftest import Seed
from tests.integration.helpers import forget_sign_in_failures, scalar
from tests.integration.signed_in import SAME_SITE, principal

pytestmark = pytest.mark.integration

READER = "casas.be132@example.org"
OTHER = "otra.be132@example.org"
OWNER = "owner.be132@predigol.test"
PASSWORD = "Quiet-harbour-2026-long"  # gitleaks:allow - the password of the test accounts this module creates
HOUSES = {"uno": (913201, "Casa Uno"), "dos": (913202, "Casa Dos"), "vieja": (913203, "Casa Vieja"),
          "nunca": (913204, "Casa Sin Precio")}
"""This module's houses: provider id and name. Uno and Dos have a closing price in a match three days ago, Vieja only in one
forty days ago, Sin Precio never."""
LEAGUE, TEAMS, FIXTURES = 9132001, (9132011, 9132012), (9132101, 9132102)


@dataclass(frozen=True)
class World:
    houses: dict[str, int]
    providers: dict[str, int]
    recent_fixture: int
    users: dict[str, int]


def _forget(dsn: str) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        emails = [READER, OTHER, OWNER]
        conn.execute("DELETE FROM customer.favorites WHERE user_id IN (SELECT id FROM auth.users WHERE email = ANY(%s))",
                     (emails,))
        conn.execute("DELETE FROM market.final_prematch_odds WHERE fixture_id IN (SELECT id FROM core.fixtures "
                     "WHERE provider_fixture_id = ANY(%s))", (list(FIXTURES),))
        conn.execute("DELETE FROM core.fixtures WHERE provider_fixture_id = ANY(%s)", (list(FIXTURES),))
        conn.execute("DELETE FROM core.competition_seasons WHERE competition_id IN (SELECT id FROM core.competitions "
                     "WHERE provider_league_id = %s)", (LEAGUE,))
        conn.execute("DELETE FROM core.competitions WHERE provider_league_id = %s", (LEAGUE,))
        conn.execute("DELETE FROM core.teams WHERE provider_team_id = ANY(%s)", (list(TEAMS),))
        conn.execute("DELETE FROM market.bookmakers WHERE provider_bookmaker_id = ANY(%s)",
                     ([p for p, _ in HOUSES.values()],))
        with conn.transaction():
            conn.execute("SET LOCAL fbi.customer_maintenance = 'on'")
            for table in ("customer.preferences", "customer.consents", "customer.messages_outbox"):
                conn.execute(f"DELETE FROM {table} WHERE user_id IN (SELECT id FROM auth.users WHERE email = ANY(%s))",
                             (emails,))
        conn.execute("DELETE FROM auth.sessions WHERE user_id IN (SELECT id FROM auth.users WHERE email = ANY(%s))",
                     (emails,))


@pytest.fixture(scope="module")
def world(migrated_database: str, seed: Seed) -> Iterator[World]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_AUTH_MFA_ROLES", "")
    reset_cache()
    reset_session_settings()
    _forget(migrated_database)
    users: dict[str, int] = {}
    for email, role in ((READER, "USER"), (OTHER, "USER"), (OWNER, "SUPER_ADMIN")):
        with psycopg.connect(migrated_database) as conn:
            found = conn.execute("SELECT id FROM auth.users WHERE email = %s", (email,)).fetchone()
        if found is None:
            service.create_user_unattended(email=email, display_name=email.split("@")[0], role=role, password=PASSWORD,
                                           language="es", timezone="America/Bogota")
    now = datetime.now(UTC)
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        for email in (READER, OTHER, OWNER):
            users[email] = int(scalar(conn.execute("SELECT id FROM auth.users WHERE email = %s", (email,))))
        houses = {k: int(scalar(conn.execute("INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, %s) "
                                             "RETURNING id", (p, n)))) for k, (p, n) in HOUSES.items()}
        league = int(scalar(conn.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, "
                                         "entity_scope, competition_type, is_tracked) VALUES (%s, 'Liga Casas', "
                                         "'Colombia', 'league', 'club', 'domestic_league', true) RETURNING id",
                                         (LEAGUE,))))
        season = int(scalar(conn.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) "
                                         "RETURNING id", (league,))))
        home, away = (int(scalar(conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) "
                                              "RETURNING id", (t, f"Equipo {t}")))) for t in TEAMS)
        kickoffs = [now - timedelta(days=3), now - timedelta(days=40)]
        fixtures = [int(scalar(conn.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
            "status_group) VALUES (%s, %s, %s, %s, %s, 'finished') RETURNING id",
            (provider, season, home, away, kick)))) for provider, kick in zip(FIXTURES, kickoffs, strict=True)]
        for fixture, kick, keys in ((fixtures[0], kickoffs[0], ("uno", "dos")), (fixtures[1], kickoffs[1], ("vieja",))):
            for key in keys:  # the provider's last pre-match price, 85 minutes before kick-off, read after the match
                conn.execute("INSERT INTO market.final_prematch_odds (fixture_id, bookmaker_id, market_key, selection, "
                             "line, odds_decimal, provider_update_at, minutes_to_ko, fetched_at, payload_hash) VALUES "
                             "(%s, %s, '1X2', 'home', 0, 2.10, %s, 85, %s, %s)",
                             (fixture, houses[key], kick - timedelta(minutes=85), kick + timedelta(hours=3),
                              seed.payload_hash))
    yield World(houses=houses, providers={k: p for k, (p, _) in HOUSES.items()}, recent_fixture=fixtures[0], users=users)
    _forget(migrated_database)
    mp.undo()
    reset_cache()
    reset_session_settings()


@pytest.fixture()
def fresh(world: World, migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> World:
    throttle.reset_all()
    forget_sign_in_failures()
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("DELETE FROM customer.favorites WHERE user_id = ANY(%s)", (list(world.users.values()),))
    monkeypatch.setenv(MY_BOOKS, "1")
    return world


def client(email: str) -> TestClient:
    c = TestClient(create_app(), headers=SAME_SITE)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


def mine(items: list[dict[str, Any]], world: World) -> list[dict[str, Any]]:
    """Only this module's houses (another module may leave a house with a recent price behind)."""
    ids = set(world.houses.values())
    return [i for i in items if i["id"] in ids]


def code(r: Any) -> str:
    body = r.json()
    return str(body.get("error", {}).get("code") or body.get("code") or body.get("detail"))


def test_the_options_are_the_houses_with_a_recent_closing_price_by_name_with_both_ids(fresh: World) -> None:
    body = client(READER).get("/api/v1/me/favorites/options").json()
    assert mine(body["bookmakers"], fresh) == [
        {"id": fresh.houses["dos"], "provider_id": fresh.providers["dos"], "name": "Casa Dos", "recent": True, "licensed": False},
        {"id": fresh.houses["uno"], "provider_id": fresh.providers["uno"], "name": "Casa Uno", "recent": True, "licensed": False}], (
        "by name; the house priced forty days ago and the one never priced are not offered")
    names = [b["name"] for b in body["bookmakers"]]
    assert names == sorted(names, key=str.lower)


def test_the_houses_are_kept_in_the_readers_order_and_a_save_without_them_keeps_them(fresh: World) -> None:
    reader = client(READER)
    h = fresh.houses
    r = reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "bookmakers": [h["uno"], h["dos"]]})
    assert r.status_code == 200, r.text
    assert [(b["id"], b["provider_id"], b["recent"]) for b in r.json()["bookmakers"]] == [
        (h["uno"], fresh.providers["uno"], True), (h["dos"], fresh.providers["dos"], True)]
    assert r.json()["max_bookmakers"] == favorites.MAX_BOOKMAKERS == 10
    again = reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "markets": ["BTTS"]})
    assert [b["id"] for b in again.json()["bookmakers"]] == [h["uno"], h["dos"]], "a save that leaves them out keeps them"
    assert [b["id"] for b in reader.get("/api/v1/me/favorites").json()["bookmakers"]] == [h["uno"], h["dos"]]
    cleared = reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "bookmakers": []})
    assert cleared.json()["bookmakers"] == [] and cleared.json()["markets"] == ["BTTS"], "[] clears only the houses"


def test_a_new_house_needs_a_recent_price_and_the_limit_is_refused_never_trimmed(fresh: World) -> None:
    reader = client(READER)
    h = fresh.houses
    for key in ("vieja", "nunca"):
        r = reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "bookmakers": [h["uno"], h[key]]})
        assert r.status_code == 422 and code(r) == "unknown_bookmaker", (key, r.text)
    r = reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "bookmakers": list(range(1, 12))})
    assert r.status_code == 422 and code(r) == "too_many_bookmakers", r.text
    assert reader.get("/api/v1/me/favorites").json()["bookmakers"] == [], "nothing was written by a refused save"


def test_a_kept_house_that_stops_pricing_stays_marked_and_never_blocks_a_save(
        fresh: World, migrated_database: str) -> None:
    reader = client(READER)
    h = fresh.houses
    assert reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [],
                                                    "bookmakers": [h["dos"], h["uno"]]}).status_code == 200
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("DELETE FROM market.final_prematch_odds WHERE fixture_id = %s AND bookmaker_id = %s",
                     (fresh.recent_fixture, h["uno"]))
    try:
        view = reader.get("/api/v1/me/favorites").json()["bookmakers"]
        assert [(b["id"], b["recent"]) for b in view] == [(h["dos"], True), (h["uno"], False)]
        options = mine(reader.get("/api/v1/me/favorites/options").json()["bookmakers"], fresh)
        assert [(b["name"], b["recent"]) for b in options] == [("Casa Dos", True), ("Casa Uno", False)], (
            "the house the reader keeps is offered, marked: «Sin cuotas en los últimos 30 días»")
        kept = reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "bookmakers": [h["uno"]]})
        assert kept.status_code == 200 and [b["id"] for b in kept.json()["bookmakers"]] == [h["uno"]]
        assert client(OTHER).put("/api/v1/me/favorites", json={"leagues": [], "teams": [],
                                                               "bookmakers": [h["uno"]]}).status_code == 422, (
            "another reader cannot add it: it no longer prices")
    finally:
        with psycopg.connect(migrated_database, autocommit=True) as conn:
            conn.execute("INSERT INTO market.final_prematch_odds (fixture_id, bookmaker_id, market_key, selection, line, "
                         "odds_decimal, provider_update_at, minutes_to_ko, fetched_at, payload_hash) SELECT %s, %s, "
                         "market_key, selection, line, odds_decimal, provider_update_at, minutes_to_ko, fetched_at, "
                         "payload_hash FROM market.final_prematch_odds WHERE fixture_id = %s AND bookmaker_id = %s",
                         (fresh.recent_fixture, h["uno"], fresh.recent_fixture, h["dos"]))


def test_with_the_switch_off_no_house_is_shown_and_a_save_leaves_them_as_they_are(
        fresh: World, monkeypatch: pytest.MonkeyPatch) -> None:
    reader = client(READER)
    h = fresh.houses
    assert reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "bookmakers": [h["uno"]]}).status_code == 200
    monkeypatch.setenv(MY_BOOKS, "0")
    assert reader.get("/api/v1/me/favorites").json()["bookmakers"] == []
    assert reader.get("/api/v1/me/favorites/options").json()["bookmakers"] == []
    r = reader.put("/api/v1/me/favorites", json={"leagues": [], "teams": [], "bookmakers": [h["dos"]]})
    assert r.status_code == 200 and r.json()["bookmakers"] == []
    monkeypatch.setenv(MY_BOOKS, "1")
    assert [b["id"] for b in reader.get("/api/v1/me/favorites").json()["bookmakers"]] == [h["uno"]], (
        "the save with the switch off did not touch them")


def test_each_reader_keeps_only_their_own(fresh: World) -> None:
    h = fresh.houses
    assert client(READER).put("/api/v1/me/favorites", json={"leagues": [], "teams": [],
                                                            "bookmakers": [h["uno"]]}).status_code == 200
    assert client(OTHER).get("/api/v1/me/favorites").json()["bookmakers"] == []


def test_the_houses_are_in_the_export_with_their_names_and_go_when_the_account_is_anonymised(
        fresh: World, migrated_database: str) -> None:
    h = fresh.houses
    assert client(OTHER).put("/api/v1/me/favorites", json={"leagues": [], "teams": [],
                                                           "bookmakers": [h["dos"], h["uno"]]}).status_code == 200
    other_id, owner_id = fresh.users[OTHER], fresh.users[OWNER]
    with psycopg.connect(migrated_database) as conn:
        document = privacy.export(conn, other_id)
    assert [(x["kind"], x["id"], x["name"]) for x in document["favorites"]] == [
        ("bookmaker", h["dos"], "Casa Dos"), ("bookmaker", h["uno"], "Casa Uno")]
    anonymize.anonymise(principal("SUPER_ADMIN", user_id=owner_id), other_id, confirm=OTHER, ip=None)
    with psycopg.connect(migrated_database) as conn:
        assert conn.execute("SELECT count(*) FROM customer.favorites WHERE user_id = %s", (other_id,)).fetchone() == (0,)
