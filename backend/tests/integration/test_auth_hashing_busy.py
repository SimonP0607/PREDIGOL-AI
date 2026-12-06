"""SEG-009 (H-AUT-01): a sign-in that finds every Argon2 slot of its process taken is refused before the database.

It is answered 429 rate_limited with a Retry-After, nothing is written to the audit trail and the address's streak does
not move: the refusal is the server's load, not the address's failure (fbi.auth.passwords.hashing_slot).
"""

from __future__ import annotations

import threading
from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.auth import passwords, service, throttle
from fbi.auth.settings import reset as reset_auth_settings
from fbi.core.config import reset_cache
from tests.integration.helpers import forget_memberships, forget_sign_in_failures

MEMBER = "busy-member@predigol.test"
PASSWORD = "Offside-pass-2026"
SAME_SITE = {"x-requested-with": "predigol"}


@pytest.fixture(scope="module")
def database(migrated_database: str) -> Iterator[str]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_API_LOGIN_RATE_LIMIT", "1000")
    mp.setenv("FBI_AUTH_MFA_ROLES", "")
    reset_cache()
    reset_auth_settings()
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("DELETE FROM auth.sessions")
        conn.execute("DELETE FROM auth.audit_events")
        forget_memberships(conn)
        conn.execute("DELETE FROM auth.users")
    service.create_user_unattended(email=MEMBER, display_name="Busy", role="USER", password=PASSWORD,
                                   language="es", timezone="America/Bogota")
    yield migrated_database
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("DELETE FROM auth.sessions")
        conn.execute("DELETE FROM auth.audit_events")
        forget_memberships(conn)
        conn.execute("DELETE FROM auth.users")
    mp.undo()
    reset_cache()
    reset_auth_settings()


@pytest.fixture()
def client(database: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("FBI_AUTH_HASH_CONCURRENCY", "1")
    monkeypatch.setenv("FBI_AUTH_HASH_WAIT_SECONDS", "0.2")
    reset_auth_settings()
    throttle.reset_all()
    forget_sign_in_failures()
    from fbi.api.app import create_app

    with TestClient(create_app(), headers=SAME_SITE) as c:
        yield c
    throttle.reset_all()
    monkeypatch.undo()
    reset_auth_settings()


def _failures(database: str) -> int:
    with psycopg.connect(database) as conn:
        row = conn.execute("SELECT count(*) FROM auth.audit_events WHERE action IN ('login.failed', 'login.locked')"
                           ).fetchone()
    return int(row[0]) if row else 0


def test_a_sign_in_without_a_free_slot_is_answered_429_and_counts_nothing(database: str, client: TestClient) -> None:
    taken, release = threading.Event(), threading.Event()

    def hold() -> None:
        with passwords.hashing_slot():
            taken.set()
            release.wait(10)

    holder = threading.Thread(target=hold)
    holder.start()
    try:
        assert taken.wait(5)
        for password in ("Wrong-pass-2026!", PASSWORD):
            r = client.post("/api/v1/auth/login", json={"email": MEMBER, "password": password})
            assert r.status_code == 429, r.text
            assert r.json()["error"]["code"] == "rate_limited"
            assert int(r.headers["retry-after"]) > 0
        assert _failures(database) == 0, "a refusal for load is nobody's failure"
    finally:
        release.set()
        holder.join()
    ok = client.post("/api/v1/auth/login", json={"email": MEMBER, "password": PASSWORD})
    assert ok.status_code == 200, ok.text
