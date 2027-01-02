"""The owner changes the address a reader signs in with, over HTTP against the migrated database and with the e-mail provider simulated (UX-544).

What Security asked for on 26 Dec 2026 is what is proved here: only the owner, with his password and his code, saying why and how he checked who it is;
nothing changes until the new mailbox confirms it with a button; the mailbox in use is told and can annul it; no address travels in the queue; no link for a
new password leaves in the day after; a request stops with another, with a new password, with the account disabled or erased; and the address asked for is
kept no longer than it is needed.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from scripts import db_maintenance

from fbi.auth import crypto, email_change, service, tokens, totp
from fbi.auth.db import write_connection
from fbi.messaging import webhooks
from fbi.messaging.provider import Outgoing
from tests.integration.test_account_access import (  # noqa: F401  (the accounts, the mailbox and their fixtures)
    NEW_PASSWORD,
    OWNER,
    PASSWORD,
    account,
    anon,
    database,
    deliver,
    error,
    fresh,
    link_in,
    lock,
    one,
    queued,
    rows,
    signed_in,
)

BEFORE, AFTER = "reader@a7.test", "reader.new@a7.test"
WHY = "Perdió el acceso a su correo de siempre"
HOW = "Le escribí al WhatsApp de su ficha y me dijo el día de su último pago"
CONFIRM, KEEP = "/confirm-new-email", "/keep-my-email"


@pytest.fixture()
def owner(fresh: str) -> Iterator[TestClient]:  # noqa: F811
    yield signed_in(OWNER)


def ask(owner: TestClient, user_id: int, email: str = AFTER, **other: Any) -> Any:
    return owner.post(f"/api/v1/admin/customers/{user_id}/email",
                      json={"email": email, "reason": WHY, "checked": HOW, "password": PASSWORD, **other})


def sent_by_path(messages: list[Outgoing]) -> dict[str, Outgoing]:
    return {path: m for m in messages for path in (CONFIRM, KEEP) if f"{path}#t=" in m.text}


def asked(owner: TestClient, dsn: str, user_id: int, email: str = AFTER) -> tuple[str, str]:
    """A request whose two e-mails have left: the link that confirms it and the one that annuls it."""
    r = ask(owner, user_id, email)
    assert r.status_code == 202, r.text
    out = sent_by_path(deliver(dsn))
    return link_in(out[CONFIRM], CONFIRM), link_in(out[KEEP], KEEP)


def post(path: str, link: str) -> Any:
    return anon().post(f"/api/v1/auth/email-change{path}", json={"token": link})


def address_of(dsn: str, user_id: int) -> str:
    return str(one(dsn, "SELECT email FROM auth.users WHERE id = %s", (user_id,))["email"])


def state(owner: TestClient, user_id: int) -> dict[str, Any]:
    found = owner.get(f"/api/v1/admin/customers/{user_id}").json()["email_change"]
    assert found is not None
    return dict(found)


# ── asking ────────────────────────────────────────────────────────────────────────────

def test_asking_changes_nothing_and_writes_to_both_mailboxes(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    r = ask(owner, reader, " Reader.New@A7.test ", reason=f"{WHY}, que era {BEFORE}")
    assert r.status_code == 202, r.text
    now = r.json()["data"]
    assert (now["state"], now["address"], now["delivery"], now["expires_at"]) == ("pending", AFTER, "queued", None)
    assert address_of(fresh, reader) == BEFORE

    assert [(t, p) for _, t, p in queued(fresh)] and all("@" not in json.dumps(p) for _, _, p in queued(fresh)), "no address in the queue"
    out = sent_by_path(deliver(fresh))
    assert (out[CONFIRM].to, out[KEEP].to) == (AFTER, BEFORE)
    assert BEFORE not in out[CONFIRM].text and "Reader" not in out[CONFIRM].text, "a mistyped address reaches a stranger"
    assert AFTER not in out[KEEP].text, "the mailbox in use is not told which one it is"
    pending = state(owner, reader)
    left = datetime.fromisoformat(pending["expires_at"]) - datetime.now(UTC)
    assert (pending["delivery"], timedelta(hours=23) < left <= timedelta(hours=24)) == ("sent", True)

    line = one(fresh, "SELECT actor_user_id, target_user_id, email, detail FROM auth.audit_events WHERE action = 'user.email_change_asked'")
    assert (line["target_user_id"], line["email"]) == (reader, None)
    assert line["detail"] == {"reason": f"{WHY}, que era r…r@a7.test", "checked": HOW, "from": "r…r@a7.test", "to": "r…w@a7.test",
                              "grant": line["detail"]["grant"]}
    who = one(fresh, "SELECT u.email FROM auth.audit_events e JOIN auth.users u ON u.id = e.actor_user_id WHERE e.action = 'customer.email_change'")
    assert who["email"] == OWNER, "his password was asked, and it is written"
    # and on their devices, for whoever has a mailbox that no longer works (SEG-043)
    notice = one(fresh, "SELECT category, title, body FROM customer.push_notices WHERE user_id = %s AND dedup_key LIKE 'account:email_change:%%'", (reader,))
    assert notice["category"] == "security" and notice["title"] == "Pidieron cambiar el correo de tu cuenta" and "@" not in notice["body"]


def test_only_the_owner_asks_and_never_for_an_owners_account(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    assert ask(anon(), reader).status_code == 401
    assert ask(signed_in(BEFORE), reader).status_code == 403
    himself = int(one(fresh, "SELECT id FROM auth.users WHERE email = %s", (OWNER,))["id"])
    other = account("second.owner@a7.test", role="SUPER_ADMIN")
    for admin in (himself, other):
        assert ask(owner, admin).status_code == 404, "an owner is not a customer"
    actor = service.principal_from_token(psycopg.connect(fresh), next(iter(owner.cookies.values())))
    assert actor is not None
    for admin, code in ((himself, "cannot_change_own_email"), (other, "cannot_change_admin_email")):
        with pytest.raises(service.AuthError) as refused:
            email_change.ask(actor, admin, email=AFTER, reason=WHY, checked=HOW, password=PASSWORD, code=None, ip=None)
        assert refused.value.code == code
    assert queued(fresh) == []


def test_what_is_refused_costs_the_owner_no_code(owner: TestClient, fresh: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    reader, _ = account(BEFORE), account("taken@a7.test")
    for body, status, code in (({"email": "no-es-un-correo"}, 422, "invalid_email"), ({"email": "x@deleted.invalid"}, 422, "invalid_email"),
                               ({"reason": "   Me lo pidió él  "}, 202, None), ({"reason": "corto"}, 422, "reason_missing"),
                               ({"checked": "         "}, 422, "checked_missing"), ({"email": BEFORE.upper()}, 409, "same_email"),
                               ({"email": "taken@a7.test"}, 409, "email_taken")):
        r = ask(owner, reader, **body)
        assert r.status_code == status, r.text
        assert code is None or error(r) == code
    asked_for = one(fresh, "SELECT count(*) AS n FROM auth.audit_events WHERE action = 'customer.email_change'")["n"]
    assert asked_for == 1, "the refusals came before his password was looked at"

    assert error(ask(owner, reader, password="not-the-password")) == "wrong_password"
    owner.patch(f"/api/v1/admin/users/{reader}", json={"status": "disabled"})
    assert error(ask(owner, reader)) == "account_not_active"
    owner.patch(f"/api/v1/admin/users/{reader}", json={"status": "active"})
    monkeypatch.setenv(tokens.SWITCH, "0")
    assert error(ask(owner, reader)) == "self_service_off"


def test_with_a_second_factor_the_owner_gives_its_code_too(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader, secret = account(BEFORE), totp.new_secret()
    himself = int(one(fresh, "SELECT id FROM auth.users WHERE email = %s", (OWNER,))["id"])
    with write_connection() as conn:
        conn.execute("UPDATE auth.users SET totp_secret = %s, totp_enabled_at = now(), totp_last_step = NULL WHERE id = %s",
                     (crypto.seal_totp(himself, secret), himself))
    try:
        assert error(ask(owner, reader)) == "invalid_code"
        assert ask(owner, reader, code=totp.code_at(secret, totp.step_at())).status_code == 202
    finally:
        with write_connection() as conn:
            conn.execute("UPDATE auth.users SET totp_secret = NULL, totp_enabled_at = NULL, totp_last_step = NULL WHERE id = %s", (himself,))


def test_three_requests_a_day_for_each_reader(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader, other = account(BEFORE), account("other@a7.test")
    for n in range(3):
        assert ask(owner, reader, f"try{n}@a7.test").status_code == 202
    r = ask(owner, reader, "try3@a7.test")
    assert (r.status_code, error(r)) == (429, "daily_limit")
    assert 23 * 3600 < int(r.headers["retry-after"]) <= 24 * 3600, "and it says from when"
    assert ask(owner, other).status_code == 202
    open_ones = rows(fresh, "SELECT address FROM auth.account_tokens WHERE user_id = %s AND purpose = 'email_change' AND revoked_at IS NULL", (reader,))
    assert [r["address"] for r in open_ones] == ["try2@a7.test"], "each request takes the place of the one before, and its address goes"
    assert one(fresh, "SELECT count(address) AS n FROM auth.account_tokens WHERE user_id = %s", (reader,))["n"] == 1


# ── confirming ────────────────────────────────────────────────────────────────────────

def test_the_new_mailbox_confirms_it_with_a_button_and_the_account_changes(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    session = signed_in(BEFORE)
    with write_connection() as conn:
        conn.execute("INSERT INTO customer.preferences (user_id, email_status, email_status_at) VALUES (%s, 'bounced', now())", (reader,))
        old_reset = tokens.issue(conn, reader, "reset")
    confirm, _ = asked_when_it_bounces(owner, fresh, reader)

    seen = post("/check", confirm)
    assert (seen.status_code, seen.json()) == (200, {"email": AFTER})
    assert address_of(fresh, reader) == BEFORE, "looking at the link changes nothing: antivirus open them"

    done = post("", confirm)
    assert done.status_code == 200, done.text
    wait = datetime.fromisoformat(done.json()["reset_from"]) - datetime.now(UTC)
    assert (done.json()["email"], timedelta(hours=23) < wait <= timedelta(hours=24)) == (AFTER, True)
    account_now = one(fresh, "SELECT email, email_verified_at, status FROM auth.users WHERE id = %s", (reader,))
    assert (account_now["email"], account_now["email_verified_at"] is not None, account_now["status"]) == (AFTER, True, "active")

    assert session.get("/api/v1/auth/me").status_code == 401, "every session ended"
    assert anon().post("/api/v1/auth/login", json={"email": BEFORE, "password": PASSWORD}).status_code == 401
    signed_in(AFTER)  # with the password of always
    assert one(fresh, "SELECT revoked_reason FROM auth.account_tokens WHERE id = %s", (old_reset,))["revoked_reason"] == "email_changed"
    assert one(fresh, "SELECT email_status FROM customer.preferences WHERE user_id = %s", (reader,))["email_status"] == "ok"
    assert error(post("", confirm)) == "link_invalid", "it works once"

    told = [m for m in deliver(fresh) if "/login" in m.text and m.to == BEFORE]
    assert len(told) == 1 and AFTER not in told[0].text and "57 301" not in told[0].text and "+573016355952" in told[0].text
    line = one(fresh, "SELECT actor_user_id, detail FROM auth.audit_events WHERE action = 'user.email_changed'")
    assert (line["actor_user_id"], line["detail"]["from"], line["detail"]["to"], line["detail"]["sessions_revoked"]) == (reader, "r…r@a7.test", "r…w@a7.test", 1)
    ended = state(owner, reader)
    assert (ended["state"], ended["address"], ended["delivery"]) == ("changed", None, None)
    held = rows(fresh, "SELECT purpose, address FROM auth.account_tokens WHERE user_id = %s AND address IS NOT NULL", (reader,))
    assert held == [{"purpose": "email_keep", "address": BEFORE}], "of the two, only the former one, to tell it"
    with write_connection() as conn:
        assert tokens.expire_addresses(conn, at=datetime.now(UTC) + timedelta(hours=23)) == 0
        assert tokens.expire_addresses(conn, at=datetime.now(UTC) + timedelta(hours=25)) == 1
    assert state(owner, reader)["state"] == "changed"


def asked_when_it_bounces(owner: TestClient, dsn: str, user_id: int) -> tuple[str, str | None]:
    """A request of a reader whose mailbox no longer works: the link for the new one leaves all the same, and nothing goes to the old one."""
    assert ask(owner, user_id).status_code == 202
    out = sent_by_path(deliver(dsn))
    assert set(out) == {CONFIRM} and out[CONFIRM].to == AFTER
    return link_in(out[CONFIRM], CONFIRM), None


def test_whoever_tried_the_new_address_before_it_was_theirs_starts_clean(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    confirm, _ = asked(owner, fresh, reader)
    lock(AFTER)
    assert post("", confirm).status_code == 200
    signed_in(AFTER)


def test_an_address_that_got_an_account_meanwhile_is_not_taken_from_it(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    confirm, keep = asked(owner, fresh, reader)
    account(AFTER)
    r = post("", confirm)
    assert (r.status_code, error(r)) == (410, "link_invalid"), "the page says no more than of any link that does not work"
    assert (address_of(fresh, reader), state(owner, reader)["state"]) == (BEFORE, "taken"), "the owner does see why"
    assert error(post("/keep", keep)) == "link_invalid"
    assert one(fresh, "SELECT count(address) AS n FROM auth.account_tokens")["n"] == 0


# ── «No fui yo» ───────────────────────────────────────────────────────────────────────

def test_the_mailbox_in_use_annuls_it_while_nobody_has_confirmed_it(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    session = signed_in(BEFORE)
    confirm, keep = asked(owner, fresh, reader)
    assert error(post("/keep", confirm)) == error(post("", keep)) == "link_invalid", "each link does one thing"
    assert post("/keep", keep).status_code == 204
    assert error(post("", confirm)) == error(post("/check", confirm)) == error(post("/keep", keep)) == "link_invalid"
    assert (address_of(fresh, reader), state(owner, reader)["state"]) == (BEFORE, "kept")
    assert session.get("/api/v1/auth/me").status_code == 200, "nothing of the account moved"
    assert one(fresh, "SELECT actor_user_id AS who FROM auth.audit_events WHERE action = 'user.email_kept'")["who"] == reader
    assert one(fresh, "SELECT count(address) AS n FROM auth.account_tokens")["n"] == 0


def test_once_confirmed_it_can_no_longer_be_annulled_from_the_old_one(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    confirm, keep = asked(owner, fresh, reader)
    assert post("", confirm).status_code == 200
    assert error(post("/keep", keep)) == "link_invalid"
    assert address_of(fresh, reader) == AFTER


# ── the day after ─────────────────────────────────────────────────────────────────────

def test_no_link_for_a_new_password_leaves_in_the_day_after(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    confirm, _ = asked(owner, fresh, reader)
    assert post("", confirm).status_code == 200
    deliver(fresh)
    for _ in range(3):
        assert anon().post("/api/v1/auth/password/forgot", json={"email": AFTER}).status_code == 202, "the same answer as always"
    told = deliver(fresh)
    assert [m.to for m in told] == [AFTER] and "/reset-password" not in told[0].text and "#t=" not in told[0].text, "it says from when, once, and no link"
    assert one(fresh, "SELECT count(*) AS n FROM auth.account_tokens WHERE purpose = 'reset'")["n"] == 0
    assert anon().post("/api/v1/auth/password/forgot", json={"email": BEFORE}).status_code == 202
    assert deliver(fresh) == [], "the former address is nobody's now"

    with write_connection() as conn:
        conn.execute("UPDATE auth.account_tokens SET sent_at = sent_at - interval '25 hours', used_at = used_at - interval '25 hours' "
                     "WHERE purpose = 'email_change'")
    anon().post("/api/v1/auth/password/forgot", json={"email": AFTER})
    assert ["/reset-password#t=" in m.text for m in deliver(fresh)] == [True]


# ── what stops a request ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("what", ["another", "own_password", "temporary_password", "disabled", "erased", "owner"])
def test_a_request_stops(owner: TestClient, fresh: str, what: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    confirm, keep = asked(owner, fresh, reader)
    if what == "another":
        assert ask(owner, reader, "third@a7.test").status_code == 202
    elif what == "own_password":
        r = signed_in(BEFORE).post("/api/v1/auth/me/password", json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
        assert r.status_code == 204, r.text
    elif what == "temporary_password":
        assert owner.post(f"/api/v1/admin/users/{reader}/password", json={}).status_code == 200
    elif what == "disabled":
        owner.patch(f"/api/v1/admin/users/{reader}", json={"status": "disabled"})
        owner.patch(f"/api/v1/admin/users/{reader}", json={"status": "active"})
    elif what == "erased":
        assert owner.post(f"/api/v1/admin/users/{reader}/anonymise", json={"confirm": BEFORE}).status_code == 200
    else:
        r = owner.delete(f"/api/v1/admin/customers/{reader}/email")
        assert (r.status_code, r.json()["data"]["state"]) == (200, "cancelled")
        assert error(owner.delete(f"/api/v1/admin/customers/{reader}/email")) == "nothing_pending"
    assert error(post("", confirm)) == error(post("/keep", keep)) == "link_invalid"
    assert address_of(fresh, reader) != AFTER
    kept = [r["address"] for r in rows(fresh, "SELECT address FROM auth.account_tokens WHERE address IS NOT NULL")]
    assert kept == (["third@a7.test"] if what == "another" else [])


def test_a_request_nobody_confirms_expires_and_its_address_goes(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader, waiting = account(BEFORE), account("waiting@a7.test")
    confirm, _ = asked(owner, fresh, reader)
    assert ask(owner, waiting, "never.sent@a7.test").status_code == 202  # its e-mail never leaves
    with write_connection() as conn:
        assert tokens.expire_addresses(conn, at=datetime.now(UTC) + timedelta(hours=23)) == 0
        assert tokens.expire_addresses(conn, at=datetime.now(UTC) + timedelta(hours=24, minutes=1)) == 2
    assert one(fresh, "SELECT count(address) AS n FROM auth.account_tokens")["n"] == 0
    assert error(post("", confirm)) == "link_invalid"
    for user in (reader, waiting):
        ended = state(owner, user)
        assert (ended["state"], ended["address"]) == ("expired", None)
    assert deliver(fresh, at=datetime.now(UTC) + timedelta(hours=25)) == [], "and an e-mail that had not left yet does not leave"


# ── the mailboxes ─────────────────────────────────────────────────────────────────────

def test_what_happens_to_the_new_mailbox_says_nothing_of_the_accounts(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    asked(owner, fresh, reader)
    sent = one(fresh, "SELECT provider_id FROM customer.messages_outbox WHERE template = 'email_change_confirm'")
    with write_connection() as conn:
        outcome = webhooks.apply_event(conn, {"type": "email.bounced", "data": {"email_id": sent["provider_id"], "bounce": {"type": "Permanent"}}})
    assert outcome.applied
    assert rows(fresh, "SELECT email_status FROM customer.preferences WHERE user_id = %s", (reader,)) == []
    assert state(owner, reader)["delivery"] == "bounced", "the owner sees that the address he typed does not work"


def test_an_erased_account_keeps_no_former_address_in_the_trail(owner: TestClient, fresh: str, tmp_path: Path,  # noqa: F811
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    reader = account(BEFORE)
    signed_in(BEFORE)
    confirm, _ = asked(owner, fresh, reader)
    assert post("", confirm).status_code == 200
    signed_in(AFTER)
    assert owner.post(f"/api/v1/admin/users/{reader}/anonymise", json={"confirm": AFTER}).status_code == 200
    assert one(fresh, "SELECT count(address) AS n FROM auth.account_tokens")["n"] == 0
    assert {r["email"] for r in rows(fresh, "SELECT email FROM auth.audit_events WHERE target_user_id = %s AND email IS NOT NULL", (reader,))} == {
        BEFORE, f"deleted-{reader}@deleted.invalid"}, "the application masks the last one; the former one waits for the night"

    (tmp_path / "predigol-x.dump").write_bytes(b"x")
    (tmp_path / "predigol-x.json").write_text(json.dumps({"created_at": datetime.now(UTC).isoformat()}))
    monkeypatch.setenv("FBI_EVENTS_PURGE", "on")
    with psycopg.connect(fresh) as conn:
        assert db_maintenance.cmd_retention(conn, confirm=True, backups=tmp_path) == 0
        conn.execute("DELETE FROM audit.storage_cleanups")  # what this night wrote: other tests count theirs
    assert {r["email"] for r in rows(fresh, "SELECT email FROM auth.audit_events WHERE target_user_id = %s AND email IS NOT NULL", (reader,))} == {
        f"deleted-{reader}@deleted.invalid"}


def test_the_owner_sees_the_last_request_for_a_month(owner: TestClient, fresh: str) -> None:  # noqa: F811
    reader = account(BEFORE)
    assert owner.get(f"/api/v1/admin/customers/{reader}").json()["email_change"] is None
    asked(owner, fresh, reader)
    with psycopg.connect(fresh) as conn:
        conn.execute("SET LOCAL fbi.auth_maintenance = 'on'")
        conn.execute("UPDATE auth.audit_events SET at = at - interval '31 days' WHERE action = 'user.email_change_asked'")
    assert owner.get(f"/api/v1/admin/customers/{reader}").json()["email_change"] is None
