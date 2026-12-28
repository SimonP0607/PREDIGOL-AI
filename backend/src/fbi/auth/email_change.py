"""The owner changes the address a reader signs in with (UX-544), and whoever holds the mailboxes has the last word.

Handing over the address of an account is handing over the account: with «¿Olvidaste tu contraseña?» on, whoever has the new mailbox chooses a password
and gets in. The risk is somebody who talks the owner into it by WhatsApp, passing for the reader. So (Security, 26 Dec 2026):

* **Only a SUPER_ADMIN asks**, never for their own account nor another SUPER_ADMIN's, proving who they are once more (password and second factor)
  and writing why and how they checked who it was. Both are kept in the trail; any address written in them is masked.
* **Asking changes nothing.** The new address gets a one-use link of 24 hours (``email_change``) and the address in use a notice with another
  (``email_keep``, «No fui yo») that annuls the request while it is not confirmed. The reader's devices and their Telegram are told too (SEG-043): the
  mailbox in use is often the one that no longer works.
* **It is confirmed with a button**, not by opening the link - mail scanners open links -, and then everything is looked at again: the account is
  still active and a reader's, and nobody else has the address. Every session ends, every other link stops working, and the password and the second
  factor stay as they were. The former address is told that it changed, not to which.
* **For the next 24 hours no link to choose a password leaves** (``fbi.auth.tokens.reset_held_until``): who knows the password gets in at once; who
  wanted to steal the account gets nothing from the new mailbox while the reader reads the notice in the former one.
* **A request stops** with another request, a new password, the account disabled or deleted, or the owner's own hand.

The address asked for lives in the row of its link and leaves it when it is confirmed, annulled or expired. The trail keeps both addresses masked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.auth import account_mail, store, tokens
from fbi.auth.db import write_connection
from fbi.auth.recovery import accept_link, link_invalid
from fbi.auth.roles import Role
from fbi.auth.service import (
    EMAIL_RE,
    AuthError,
    Principal,
    _lock_streak_of,
    normalize_email,
    reauthenticate,
)
from fbi.customer import push

log = structlog.get_logger("auth.email_change")

REAUTH: Final = "customer.email_change"
"""What the owner's own trail says when he proves who he is to ask for a change (``customer.email_change_refused``: a wrong password)."""
ASKED: Final = "user.email_change_asked"
CANCELLED: Final = "user.email_change_cancelled"
KEPT: Final = "user.email_kept"
"""«No fui yo»: whoever has the address in use annulled the request."""
CHANGED: Final = "user.email_changed"

PER_DAY: Final = 3
"""Requests for one account in 24 hours."""
TEXT_MIN: Final = 10
TEXT_MAX: Final = 500
SHOWN_DAYS: Final = 30
"""How long the reader's file says how the last request ended."""

State = Literal["pending", "changed", "kept", "cancelled", "taken", "expired"]
_ENDED: Final[dict[str, State]] = {"refused": "kept", "address_taken": "taken"}
"""How a request that was annulled ended, by the reason its row keeps; any other is «cancelled»."""
_ADDRESS = re.compile(r"[^\s@<>()\"',;:]+@[^\s@<>()\"',;:]+")


@dataclass(frozen=True, slots=True)
class EmailChange:
    """The last request for an account, as the reader's file tells it."""

    state: State
    asked_at: datetime
    ended_at: datetime | None
    address: str | None
    """The address asked for, only while the request is pending: afterwards nobody keeps it."""
    expires_at: datetime | None
    delivery: str | None
    """What became of the e-mail with the link (``customer.messages_outbox.status``), while the request is pending."""


def masked(address: str) -> str:
    """An address as the trail keeps it: enough to recognise it, not to write to it. «s…n@gmail.com»."""
    local, _, domain = address.partition("@")
    return f"{local[:1]}…{local[-1:] if len(local) > 2 else ''}@{domain}"


def _text(raw: str, what: str) -> str:
    """What the owner wrote, on one line and with every address in it masked."""
    text = " ".join(raw.split())
    if len(text) < TEXT_MIN:
        raise AuthError(422, f"{what}_missing")
    return _ADDRESS.sub(lambda m: masked(m.group(0)), text)[:TEXT_MAX]


def _askable(conn: psycopg.Connection[Any], actor: Principal, user_id: int, address: str, *,
             for_update: bool = False) -> dict[str, Any]:
    """The account whose address may change to this one, or why not."""
    target = store.user_by_id(conn, user_id, for_update=for_update)
    if target is None:
        raise AuthError(404, "user_not_found")
    if target["status"] == "deleted":
        raise AuthError(409, "account_deleted")
    if user_id == actor.user_id:
        raise AuthError(409, "cannot_change_own_email")
    if target["role"] == Role.SUPER_ADMIN:
        raise AuthError(409, "cannot_change_admin_email")
    if target["status"] != "active":
        raise AuthError(409, "account_not_active")
    if normalize_email(str(target["email"])) == address:
        raise AuthError(409, "same_email")
    if store.user_by_email(conn, address) is not None:
        raise AuthError(409, "email_taken")
    row = conn.execute("SELECT count(*), min(at) FROM auth.audit_events WHERE action = %s AND target_user_id = %s "
                       "AND at > now() - interval '24 hours'", (ASKED, user_id)).fetchone()
    if row is not None and int(row[0]) >= PER_DAY:
        free = row[1] + timedelta(hours=24) - datetime.now(UTC)
        raise AuthError(429, "daily_limit", retry_after=max(60, int(free.total_seconds())))
    return target


def ask(actor: Principal, user_id: int, *, email: str, reason: str, checked: str, password: str, code: str | None,
        ip: str | None) -> EmailChange:
    """The owner asks for the change: the links leave and nothing changes yet. What can be refused without asking the owner for his code is
    refused first, so that a mistyped address does not cost him one."""
    if not tokens.self_service_enabled():
        raise AuthError(409, "self_service_off")
    address = normalize_email(email)
    if not EMAIL_RE.match(address) or len(address) > 254 or address.endswith(".invalid"):
        raise AuthError(422, "invalid_email")
    why, how = _text(reason, "reason"), _text(checked, "checked")
    with write_connection() as conn:
        _askable(conn, actor, user_id, address)
    reauthenticate(actor, password=password, code=code, ip=ip, action=REAUTH)
    with write_connection() as conn:
        found = store.user_by_id(conn, user_id)
        if found is not None:
            _lock_streak_of(conn, str(found["email"]))  # its sign-ins first, as every step that then locks the account
            tokens.lock_account(conn, user_id)
        target = _askable(conn, actor, user_id, address, for_update=True)
        change = tokens.issue(conn, user_id, "email_change", address=address)
        keep = tokens.issue(conn, user_id, "email_keep")
        if change is None or keep is None:
            raise AuthError(429, "too_many_links", retry_after=3600)
        account_mail.enqueue_link(conn, user_id, "email_change", change)
        account_mail.enqueue_link(conn, user_id, "email_keep", keep)
        push.email_change_notice(conn, user_id=user_id, language=target.get("language"), zone=target.get("timezone"), grant=change, at=datetime.now(UTC))
        store.record_event(conn, ASKED, actor_user_id=actor.user_id, target_user_id=user_id, ip=ip,
                           detail={"reason": why, "checked": how, "from": masked(str(target["email"])),
                                   "to": masked(address), "grant": change})
        now = last(conn, user_id)
        assert now is not None
    log.info("auth.email_change_asked", user_id=user_id)
    return now


def cancel(actor: Principal, user_id: int, *, ip: str | None) -> EmailChange | None:
    """The owner takes a request back before it is confirmed."""
    with write_connection() as conn:
        if store.user_by_id(conn, user_id, for_update=True) is None:
            raise AuthError(404, "user_not_found")
        before = last(conn, user_id)
        if before is None or before.state != "pending":
            raise AuthError(409, "nothing_pending")
        tokens.revoke_open(conn, user_id, tokens.EMAIL_CHANGE, "cancelled")
        store.record_event(conn, CANCELLED, actor_user_id=actor.user_id, target_user_id=user_id, ip=ip)
        return last(conn, user_id)


_LAST_SQL = """
    SELECT e.at AS asked_at, t.address, t.expires_at, t.used_at, t.revoked_at, t.revoked_reason, o.status AS delivery,
           COALESCE(t.expires_at, t.created_at + %(life)s) > now() AS alive
      FROM (SELECT at, detail->>'grant' AS number FROM auth.audit_events
             WHERE action = %(asked)s AND target_user_id = %(user)s AND at > now() - make_interval(days => %(days)s)
             ORDER BY at DESC, id DESC LIMIT 1) e
      LEFT JOIN auth.account_tokens t ON t.id::text = e.number AND t.user_id = %(user)s AND t.purpose = 'email_change'
      LEFT JOIN customer.messages_outbox o ON o.dedup_key = 'email_change_confirm:' || e.number
"""


def last(conn: psycopg.Connection[Any], user_id: int) -> EmailChange | None:
    """The last request for an account in SHOWN_DAYS and how it is or how it ended; None when there was none. A request whose row is gone
    expired: the messenger deletes the ones nobody confirmed (``fbi.auth.tokens.expire_addresses``)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_LAST_SQL, {"asked": ASKED, "user": user_id, "days": SHOWN_DAYS, "life": tokens.LIFETIME["email_change"]})
        row = cur.fetchone()
    if row is None:
        return None
    state: State
    if row["used_at"] is not None:
        state = "changed"
    elif row["revoked_at"] is not None:
        state = _ENDED.get(str(row["revoked_reason"]), "cancelled")
    else:
        state = "pending" if row["alive"] else "expired"
    pending = state == "pending"
    ended = row["used_at"] or row["revoked_at"]
    if state == "expired":
        ended = row["expires_at"] or row["asked_at"] + tokens.LIFETIME["email_change"]
    return EmailChange(state=state, asked_at=row["asked_at"], ended_at=None if pending else ended,
                       address=row["address"] if pending else None, expires_at=row["expires_at"] if pending else None,
                       delivery=row["delivery"] if pending else None)


# ── what the holders of the two mailboxes do ──────────────────────────────────────────

def check(link: str, *, ip: str | None) -> dict[str, Any]:
    """Which address a link confirms, for its page to say it. Nothing of the account: a mistyped address reaches a stranger."""
    accept_link(ip)
    with write_connection() as conn:
        row = tokens.find(conn, link, "email_change")
    if row is None:
        raise link_invalid(ip)
    return {"email": row["address"]}


def _locked(conn: psycopg.Connection[Any], link: str, purpose: tokens.Purpose) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """A link that works and its account, both locked: the address's sign-ins first, then the account's links, the account and this link -
    the order in which the owner's request takes them. None when it does not work."""
    user_id = tokens.account_of(conn, link)
    found = store.user_by_id(conn, user_id) if user_id is not None else None
    if user_id is None or found is None:
        return None
    _lock_streak_of(conn, str(found["email"]))
    tokens.lock_account(conn, user_id)
    user = store.user_by_id(conn, user_id, for_update=True)
    row = tokens.find(conn, link, purpose)
    return (row, user) if row is not None and user is not None else None


def confirm(link: str, *, ip: str | None) -> dict[str, Any]:
    """The account changes its address. The answer says the new one and from when a new password can be asked for."""
    accept_link(ip)
    done: dict[str, Any] | None = None
    with write_connection() as conn:
        locked = _locked(conn, link, "email_change")
        if locked is not None and locked[1]["role"] != Role.SUPER_ADMIN:
            row, user = locked
            user_id, grant, former, address = int(user["id"]), int(row["token_id"]), str(user["email"]), str(row["address"])
            try:
                with conn.transaction():  # somebody may have taken the address since it was asked for
                    conn.execute("UPDATE auth.users SET email = %s, email_verified_at = now(), failed_logins = 0, locked_until = NULL, "
                                 "updated_at = now() WHERE id = %s", (address, user_id))
            except psycopg.errors.UniqueViolation:
                tokens.revoke_open(conn, user_id, tokens.EMAIL_CHANGE, "address_taken")
                store.record_event(conn, CANCELLED, target_user_id=user_id, ip=ip, detail={"why": "address_taken", "grant": grant})
            else:
                tokens.use(conn, grant)
                notice = tokens.keep_former(conn, user_id, former)
                tokens.revoke_open(conn, user_id, tuple(tokens.LIFETIME), "email_changed")
                revoked = store.revoke_user_sessions(conn, user_id, "email_changed")
                # What was known of the former address - that it bounces, very often - says nothing of the new one.
                conn.execute("UPDATE customer.preferences SET email_status = 'ok', email_status_at = NULL, updated_at = now() "
                             "WHERE user_id = %s AND email_status <> 'ok'", (user_id,))
                if notice is not None:
                    account_mail.tell_former_address(conn, user_id, notice)
                if int(store.address_streak(conn, address, ip=ip)["streak"]):
                    # Whoever tried the new address before it was theirs starts clean: those failures were for no account.
                    store.record_event(conn, "user.unlocked", actor_user_id=user_id, target_user_id=user_id, email=address, ip=ip,
                                       detail={"by": "email_change"})
                store.record_event(conn, CHANGED, actor_user_id=user_id, target_user_id=user_id, ip=ip,
                                   detail={"from": masked(former), "to": masked(address), "sessions_revoked": revoked, "grant": grant})
                done = {"email": address, "reset_from": tokens.reset_held_until(conn, user_id)}
                log.info("auth.email_changed", user_id=user_id)
    if done is None:
        raise link_invalid(ip)
    return done


def keep(link: str, *, ip: str | None) -> None:
    """«No fui yo»: whoever has the address in use annuls the request. Nothing changes, and the trail says it was they who did it."""
    accept_link(ip)
    kept = False
    with write_connection() as conn:
        locked = _locked(conn, link, "email_keep")
        if locked is not None:
            row, user = locked
            user_id = int(user["id"])
            tokens.use(conn, int(row["token_id"]))
            kept = tokens.revoke_open(conn, user_id, tokens.EMAIL_CHANGE, "refused") > 0
            if kept:
                store.record_event(conn, KEPT, actor_user_id=user_id, target_user_id=user_id, ip=ip)
    if not kept:
        raise link_invalid(ip)
