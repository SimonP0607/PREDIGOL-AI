"""SEG-009 (H-AUT-02 of the audit of 18 Nov 2026): a stranger cannot lock the holder out of their own account.

Until now the lock was per ADDRESS and was checked before the password: five wrong passwords from anywhere locked the
address for everybody, and one more per lock period kept it locked (up to 24 h each time) - anyone who knew the owner's
address could keep the owner out of the console for good. Now the failures are read two ways (fbi.auth.service._wait):

  - per client IP: five in a row from one IP lock that IP out of the address (15 minutes, doubling) - as before for
    the client that fails;
  - per address: twenty in a row from all IPs together lock the address for every IP it has not finished a sign-in from
    in the last 90 days - many IPs guessing one password are still stopped, and the holder's usual network gets in.

Both rules read the address only, never whether it has an account (R12): the answers for an address without one are
the same.
"""

from __future__ import annotations

import base64
from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.auth import service, throttle, totp
from fbi.auth.settings import reset as reset_auth_settings
from fbi.core.config import reset_cache
from tests.integration.helpers import forget_memberships

MEMBER = "holder@predigol.test"
PASSWORD = "Offside-pass-2026"
OWNER = "chair@predigol.test"
OWNER_PW = "Dugout-talk-2026!"
NOBODY = "no-account-here@predigol.test"
WRONG = "Wrong-pass-2026!"
SAME_SITE = {"x-requested-with": "predigol"}
HOME = "203.0.113.10"
"""Where the holder signs in from."""
STRANGERS = [f"198.51.100.{n}" for n in range(1, 9)]
ELSEWHERE = "192.0.2.77"
"""An IP neither the holder nor the stranger used before."""


def _wipe(dsn: str) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        forget_memberships(conn)
        for t in ("auth.sessions", "auth.recovery_codes", "auth.audit_events", "auth.users"):
            conn.execute(f"DELETE FROM {t}")


@pytest.fixture(scope="module")
def database(migrated_database: str) -> Iterator[str]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_API_LOGIN_RATE_LIMIT", "1000")  # the per-minute limit of the API is not what this file tests
    mp.delenv("FBI_AUTH_MFA_ROLES", raising=False)  # production policy: the SUPER_ADMIN uses an authenticator
    reset_cache()
    reset_auth_settings()
    yield migrated_database
    _wipe(migrated_database)
    mp.undo()
    reset_cache()
    reset_auth_settings()


@pytest.fixture()
def accounts(database: str) -> Iterator[None]:
    _wipe(database)
    throttle.reset_all()
    service.create_user_unattended(email=MEMBER, display_name="Holder", role="USER", password=PASSWORD,
                                   language="es", timezone="America/Bogota")
    service.create_user_unattended(email=OWNER, display_name="Chair", role="SUPER_ADMIN", password=OWNER_PW,
                                   language="es", timezone="America/Bogota")
    yield
    throttle.reset_all()


def from_ip(ip: str) -> TestClient:
    from fbi.api.app import create_app

    return TestClient(create_app(), headers=SAME_SITE, client=(ip, 50000))


def attempt(ip: str, email: str, password: str = WRONG) -> int:
    with from_ip(ip) as c:
        return c.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code


def test_a_strangers_failures_lock_the_stranger_not_the_holder(accounts: None) -> None:
    for email in (MEMBER, NOBODY):
        statuses = [attempt(STRANGERS[0], email) for _ in range(6)]
        assert statuses == [401, 401, 401, 401, 429, 429], (email, statuses)
        # from anywhere else the address is not locked: a wrong password is a plain 401, alike with or without an
        # account (R12) ...
        assert attempt(ELSEWHERE, email) == 401, email
    # ... and the holder, even from a network never used before, signs in
    assert attempt(HOME, MEMBER, PASSWORD) == 200


def test_one_failure_per_lock_period_no_longer_keeps_the_holder_out(accounts: None, database: str) -> None:
    """The attack of the audit: once the threshold is reached, one wrong password every lock period kept the address
    locked for days. Now it keeps only the stranger's IP locked."""
    for _ in range(5):
        attempt(STRANGERS[0], MEMBER)
    for _ in range(8):  # eight lock periods later, each with its one failure
        with psycopg.connect(database, autocommit=True) as conn:
            conn.execute("UPDATE auth.audit_events SET at = at - interval '1 day'")
        assert attempt(STRANGERS[0], MEMBER) == 429, "the stranger's IP stays locked, failure after failure"
        assert attempt(HOME, MEMBER, PASSWORD) == 200, "and the holder is never kept out"


def test_many_ips_still_lock_the_address_except_where_the_holder_signs_in(accounts: None) -> None:
    # the holder signed in from home before
    assert attempt(HOME, MEMBER, PASSWORD) == 200
    for email in (MEMBER, NOBODY):
        for ip in STRANGERS[:4]:  # 4 x 5 = 20 wrong passwords from four IPs: the address-wide threshold
            for _ in range(5):
                attempt(ip, email)
        # a fifth IP that never signed in is stopped before any password is checked, even the right one - alike for
        # an address without an account
        assert attempt(STRANGERS[4], email) == 429, email
        assert attempt(ELSEWHERE, email, PASSWORD) == 429, email
    # from the network it signed in from, the holder still gets in
    assert attempt(HOME, MEMBER, PASSWORD) == 200


def test_the_owner_with_a_second_factor_gets_in_from_home_while_strangers_fail(accounts: None, database: str) -> None:
    """The owner is a SUPER_ADMIN: after the password comes the code, and the code's own lock check followed the
    account's row, which the strangers' failures had locked."""
    with from_ip(HOME) as c:
        assert c.post("/api/v1/auth/login", json={"email": OWNER, "password": OWNER_PW}).json()["stage"] == "enroll"
        started = c.post("/api/v1/auth/mfa/enroll/start", json={}).json()
        raw = started["secret"].replace(" ", "")
        secret = base64.b32decode(raw + "=" * (-len(raw) % 8))
        done = c.post("/api/v1/auth/mfa/enroll/confirm", json={"code": totp.code_at(secret, totp.step_at())})
        assert done.status_code == 200, done.text
    for ip in STRANGERS[:5]:
        for _ in range(5):
            attempt(ip, OWNER)
    with psycopg.connect(database) as conn:
        row = conn.execute("SELECT failed_logins, locked_until > now() FROM auth.users WHERE email = %s",
                           (OWNER,)).fetchone()
    # the fifth IP was refused by the address-wide lock without counting: 20 failures, and the console shows the lock
    assert row == (20, True), "the console still shows the account under attack"
    assert attempt(ELSEWHERE, OWNER, OWNER_PW) == 429
    with from_ip(HOME) as c:
        me = c.post("/api/v1/auth/login", json={"email": OWNER, "password": OWNER_PW})
        assert me.status_code == 200 and me.json()["stage"] == "mfa", me.text
        with psycopg.connect(database) as conn:
            last = conn.execute("SELECT totp_last_step FROM auth.users WHERE email = %s", (OWNER,)).fetchone()
        assert last is not None
        step = max(totp.step_at(), int(last[0]) + 1)
        ok = c.post("/api/v1/auth/mfa/verify", json={"code": totp.code_at(secret, step)})
        assert ok.status_code == 200 and ok.json()["stage"] == "full", ok.text


def test_wrong_codes_from_one_ip_still_lock_that_ip(accounts: None) -> None:
    """The second factor's brake is unchanged for the client that fails: five wrong codes end the session and lock
    its IP, even the IP the owner signs in from."""
    with from_ip(HOME) as c:
        c.post("/api/v1/auth/login", json={"email": OWNER, "password": OWNER_PW})
        started = c.post("/api/v1/auth/mfa/enroll/start", json={}).json()
        raw = started["secret"].replace(" ", "")
        secret = base64.b32decode(raw + "=" * (-len(raw) % 8))
        assert c.post("/api/v1/auth/mfa/enroll/confirm",
                      json={"code": totp.code_at(secret, totp.step_at())}).status_code == 200
        c.post("/api/v1/auth/logout")
        c.post("/api/v1/auth/login", json={"email": OWNER, "password": OWNER_PW})
        statuses = [c.post("/api/v1/auth/mfa/verify", json={"code": "000000"}).status_code for _ in range(5)]
        assert statuses == [401, 401, 401, 401, 429]
    assert attempt(HOME, OWNER, OWNER_PW) == 429
    assert attempt(ELSEWHERE, OWNER, OWNER_PW) == 200, "the wrong codes of one IP lock that IP, not the owner's account"
