"""A person opens their own account (tramo 1 of the user's flow, UX-038): registration, the e-mail's confirmation and a
new confirmation link.

What this is, and what it is not. Registering makes an account that is ``pending``: it cannot sign in, has no
membership, no trial and no access to anything. Confirming the address (a one-use link, 24 hours, and the password the
person chose) makes it ``active`` and starts its one free trial, as the activation of an invitation does (UX-631: the
terms say «Empiezas con una prueba gratuita, con acceso completo y sin tarjeta»; until then it was for the invited
only). What comes after the trial is the owner's act, as for everybody (the payment request, UX-037 onwards). Four
things stay apart: registered, e-mail confirmed, payment requested, payment verified.

* **A switch with locks.** ``FBI_SIGNUP``, born off: off, these routes do not exist (404). On, it opens only if what
  must stand behind an open door stands: the e-mail works (``FBI_SELF_SERVICE``), the consent gate is on with no text
  in draft, the membership is enforced - otherwise an account without a period would see everything - and the payment
  is ready: the owner's details, a price and final terms, the same locks that keep the reader's «ya pagué» closed
  (``payment_requests.locks()``) - otherwise a person would register and find no way to pay. ``locks()`` names what is
  missing; the sign-in page asks ``is_open()``.
* **The same answer whatever the address.** Registering answers 202 whether the address is new, awaits confirmation
  or already has an account: a new one is created and sent its link, one awaiting confirmation is sent a new link, and
  an active one is told by e-mail that it already has an account. The nickname is checked first, for every address, so
  that its refusal says nothing about addresses.
* **Consent at the point of collection.** The four required consents are ticked on the form, each with the version of
  the text shown; they are written in the same transaction as the account (source ``signup``), with the version, the
  sha256 and the sentence, or neither exists.
* **Limits.** Per client, five registrations an hour (in memory, a salted hash of the IP, as recovery does); per day,
  ``FBI_SIGNUP_DAILY_CAP`` new accounts (default 100) and never more than the day's e-mails can confirm
  (``FBI_EMAIL_DAILY_CAP``: with the 90 of the free plan, 72 on a day with no other e-mail) - ``places`` counts the ones
  that are left and the door pauses itself, it does not need the owner awake.
* **Unconfirmed accounts do not pile up.** After seven days an account that never confirmed is closed (its row stays,
  as the consents point at it): ``purge_unconfirmed``, born in ``dry`` (``FBI_SIGNUP_PURGE``), run by the messenger.
* **Only what is needed.** The mobile number is for the owner's records and is never used to send anything. The
  account's name and nickname are the only free text; the nickname is unique (the owner's decision of 7 Nov 2026).
"""

from __future__ import annotations

import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast

import structlog

from fbi.auth import account_mail, names, passwords, store, throttle, tokens
from fbi.auth.db import write_connection
from fbi.auth.recovery import accept_link, client_key, link_invalid
from fbi.auth.service import (
    EMAIL_RE,
    LANGUAGES,
    AuthError,
    Principal,
    _count_failure,
    _lock_streak_of,
    _next_stage,
    _open_session,
    _wait,
    normalize_email,
    valid_timezone,
)
from fbi.auth.settings import auth_settings
from fbi.customer import consents, events, legal, membership, payment_requests
from fbi.customer.db import CustomerError
from fbi.messaging import outbox

log = structlog.get_logger("auth.signup")

SWITCH = "FBI_SIGNUP"
DAILY_CAP_ENV = "FBI_SIGNUP_DAILY_CAP"
DEFAULT_DAILY_CAP = 100
PURGE_ENV = "FBI_SIGNUP_PURGE"
UNCONFIRMED_DAYS = 7
"""An account that never confirmed its address is closed after this many days."""

SIGNUPS = throttle.FailureWindow(max_failures=5, window_s=3600)
"""Registrations one client may attempt in an hour, whatever the addresses (every attempt counts)."""

DEFAULT_TIMEZONE = "America/Bogota"
NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\u2019\-][^\W\d_]+)*$")
COLOMBIAN_MOBILE_RE = re.compile(r"^\+573[0-9]{9}$")
E164_RE = re.compile(r"^\+[1-9][0-9]{7,14}$")

PurgeMode = Literal["dry", "on", "off"]


# ── the switch and its locks ──────────────────────────────────────────────────────────

def enabled() -> bool:
    """FBI_SIGNUP, born off."""
    return os.environ.get(SWITCH, "0").strip().lower() in ("1", "true", "yes", "on")


def locks() -> list[str]:
    """What must stand behind an open door and does not (closed list of codes; empty: nothing is missing)."""
    missing: list[str] = []
    if not tokens.self_service_enabled():
        missing.append("email_off")
    if consents.gate_mode() != "on" or not consents.gate_enabled():
        missing.append("consent_gate_not_final")
    if not membership.enforced():
        missing.append("membership_not_enforced")
    missing.extend(payment_requests.locks())
    return missing


def is_open() -> bool:
    return enabled() and not locks()


def require_open() -> None:
    if not is_open():
        raise AuthError(404, "not_found")


def asked_cap() -> int:
    """FBI_SIGNUP_DAILY_CAP: the new accounts in 24 hours, whatever the e-mails hold."""
    raw = os.environ.get(DAILY_CAP_ENV, "").strip()
    return int(raw) if raw.isdigit() and 1 <= int(raw) <= 10000 else DEFAULT_DAILY_CAP


def mails_each() -> int:
    """The e-mails a new account spends on its first day: the link that confirms it and, with a plan that holds it, the welcome. With the
    free plan the page welcomes, and says until when the free days go: one e-mail each is twice as many people a day (UX-631)."""
    return 2 if outbox.roomy() else 1


def daily_cap() -> int:
    """The accounts a whole day holds: the ones asked for, and never more than its e-mails can confirm (UX-631). A fifth of the e-mails is kept for
    everybody else - a forgotten password, a payment."""
    return min(asked_cap(), outbox.daily_cap() * 4 // 5 // mails_each())


def places(conn: Any, at: datetime) -> int:
    """How many new accounts still fit now. Past the day's e-mails a person would wait for a link that leaves the next day, and not know why; the
    door says so first. What other people's e-mails spent today counts too: on a day with many of them fewer accounts fit."""
    mails = (outbox.left_today(conn, at) - outbox.daily_cap() // 5) // mails_each()
    return max(0, min(asked_cap() - _today_count(conn), mails))


def purge_mode() -> PurgeMode:
    raw = os.environ.get(PURGE_ENV, "dry").strip().lower()
    if raw in ("on", "1", "true", "yes"):
        return "on"
    return "off" if raw in ("off", "0", "false", "no") else "dry"


def reset_all() -> None:
    """The windows of this process (tests)."""
    with SIGNUPS._lock:
        SIGNUPS._hits.clear()


def consent_boxes(locale: legal.Locale) -> list[dict[str, Any]]:
    """The boxes the form shows - the required purposes, each with the sentence the server will store, the document
    it points at and the version in force. The optional ones (statistics, the weekly summary) are the profile's, offered
    once the person is in: a registration asks only for what it must."""
    boxes: list[dict[str, Any]] = []
    for purpose in legal.PURPOSES:
        if not purpose.required:
            continue
        doc, sentence = legal.statement(purpose.kind, locale)
        boxes.append({"kind": purpose.kind, "document": purpose.document, "version": doc.version,
                      "sha256": doc.sha256, "statement": sentence, "required": True,
                      "withdrawable": purpose.withdrawable, "changes": None})
    return boxes


# ── what a person types ───────────────────────────────────────────────────────────────

def clean_name(raw: str) -> str | None:
    name = " ".join(raw.split())
    return name if 1 <= len(name) <= 60 and NAME_RE.match(name) else None


def normalize_phone(raw: str) -> str | None:
    """E.164 from what a person types. Without a country code a Colombian mobile (10 digits starting with 3) is
    assumed - the beta is Colombian; a number that starts with ``+57`` must be a mobile. None when it is not a phone."""
    text = re.sub(r"[\s().\-]", "", raw)
    if text.startswith("00"):
        text = "+" + text[2:]
    if not text.startswith("+"):
        if not re.fullmatch(r"3[0-9]{9}", text):
            return None
        text = "+57" + text
    if text.startswith("+57"):
        return text if COLOMBIAN_MOBILE_RE.match(text) else None
    return text if E164_RE.match(text) else None


@dataclass(frozen=True, slots=True)
class Registration:
    first_name: str
    last_name: str
    email: str
    phone: str
    nickname: str
    password: str
    language: str
    timezone: str
    decisions: Sequence[consents.Decision]


def validate(*, first_name: str, last_name: str, email: str, phone: str, nickname: str, password: str,
             language: str, timezone: str, decisions: Sequence[consents.Decision]) -> Registration:
    """What the form sent, checked and cleaned; raises AuthError (422) naming the first thing wrong - a code the page
    translates. The password is judged last and against the address and the nickname."""
    first, last = clean_name(first_name), clean_name(last_name)
    if first is None:
        raise AuthError(422, "invalid_first_name")
    if last is None:
        raise AuthError(422, "invalid_last_name")
    address = normalize_email(email)
    if not EMAIL_RE.match(address) or len(address) > 254:
        raise AuthError(422, "invalid_email")
    number = normalize_phone(phone)
    if number is None:
        raise AuthError(422, "invalid_phone")
    nick = names.clean(nickname)
    if nick is None:
        raise AuthError(422, "invalid_nickname")
    if language not in LANGUAGES:
        raise AuthError(422, "invalid_language")
    zone = timezone or DEFAULT_TIMEZONE
    if not valid_timezone(zone):
        raise AuthError(422, "invalid_timezone")
    required = {p.kind for p in legal.PURPOSES if p.required}
    granted = {d.kind for d in decisions if d.granted}
    if not required <= granted:
        raise AuthError(422, "consents_required", extra={"missing": sorted(required - granted)})
    try:
        consents.check_decisions(decisions)
    except CustomerError as exc:
        raise AuthError(exc.status, exc.code) from exc
    problems = passwords.password_problems(password, email=address, name=nick)
    if problems:
        raise AuthError(422, "weak_password", problems=problems)
    return Registration(first, last, address, number, nick, password, language, zone, tuple(decisions))


# ── registering ───────────────────────────────────────────────────────────────────────

def accept_registration(ip: str | None) -> None:
    """Before a registration is looked at: the switch with its locks and the client's hourly cap. Every attempt
    counts, whatever the address."""
    require_open()
    key = client_key(ip)
    if SIGNUPS.blocked(key):
        raise AuthError(429, "too_many_attempts", retry_after=SIGNUPS.retry_after(key))
    SIGNUPS.fail(key)


def _today_count(conn: Any) -> int:
    row = conn.execute("SELECT count(*) FROM auth.users WHERE origin = 'signup' "
                       "AND created_at > now() - interval '24 hours'").fetchone()
    return int(row[0]) if row else 0


def register(data: Registration, *, ip: str | None) -> None:
    """A new pending account with its consents and its confirmation link, or - for an address that already has
    something - the quiet equivalent. Raises only for what the person can fix: ``display_name_taken`` and the pause."""
    require_open()
    hashed = passwords.hash_password(data.password)  # the same work whether or not the address exists
    with write_connection() as conn:
        paused = places(conn, datetime.now(UTC)) < 1
        if paused:
            store.record_event(conn, "signup.paused", ip=ip, detail={"cap": daily_cap()})
    if paused:  # raised once the row is committed. Before the address is looked at: past the day's cap everybody gets the same
        # answer, or the pause would tell a stranger which addresses have an account (SEG-028, H-AUT-04)
        raise AuthError(503, "signup_paused", retry_after=3600)
    with write_connection() as conn:
        store.lock_address(conn, data.email)
        if store.display_name_taken(conn, data.nickname):
            raise AuthError(409, "display_name_taken")
        existing = store.user_by_email(conn, data.email)
        if existing is None:
            try:
                row = store.insert_user(conn, email=data.email, display_name=data.nickname, password_hash=hashed,
                                        role="USER", language=data.language, timezone=data.timezone,
                                        status="pending", origin="signup", first_name=data.first_name,
                                        last_name=data.last_name, phone_e164=data.phone)
            except store.DisplayNameTakenError:
                raise AuthError(409, "display_name_taken") from None
            user_id = int(row["id"])
            consents.write_decisions(conn, user_id, data.decisions, locale=cast(legal.Locale, data.language),
                                     source="signup")
            grant = tokens.issue(conn, user_id, "verify")
            assert grant is not None  # a new account has asked for nothing yet
            account_mail.enqueue_link(conn, user_id, "verify", grant)
            store.record_event(conn, "user.registered", actor_user_id=user_id, target_user_id=user_id,
                               email=data.email, ip=ip, detail={"language": data.language, "grant": grant})
        elif existing["status"] == "pending":
            _send_new_link(conn, existing, ip=ip)
        elif existing["status"] in ("active", "invited"):
            outbox.enqueue(conn, user_id=int(existing["id"]), template="account_exists", params={},
                           dedup_key=f"account_exists:{existing['id']}:{datetime.now(UTC):%Y%m%d}")
            store.record_event(conn, "signup.already_registered", target_user_id=existing["id"], ip=ip)
    log.info("auth.signup", ok=True)


def _send_new_link(conn: Any, user: dict[str, Any], *, ip: str | None) -> None:
    grant = tokens.issue(conn, int(user["id"]), "verify")
    if grant is None:
        store.record_event(conn, "account.link_capped", target_user_id=user["id"], ip=ip,
                           detail={"purpose": "verify"})
        return
    account_mail.enqueue_link(conn, int(user["id"]), "verify", grant)
    store.record_event(conn, "signup.link_resent", actor_user_id=user["id"], target_user_id=user["id"], ip=ip,
                       detail={"grant": grant})


def resend(email: str, *, ip: str | None) -> None:
    """After the answer has left: a new confirmation link for an address awaiting it, within its hourly cap. Never
    raises: nobody is waiting for it."""
    address = normalize_email(email)
    if not EMAIL_RE.match(address) or len(address) > 254:
        return
    try:
        with write_connection() as conn:
            user = store.user_by_email(conn, address)
            if user is None or user["status"] != "pending":
                return
            _send_new_link(conn, user, ip=ip)
    except Exception as exc:
        log.error("signup.resend_failed", error=exc.__class__.__name__)


# ── confirming ────────────────────────────────────────────────────────────────────────

def check(link: str, *, ip: str | None) -> dict[str, Any]:
    """Whether a confirmation link works: the address and nickname, for the page to show."""
    accept_link(ip)
    with write_connection() as conn:
        row = tokens.find(conn, link, "verify")
    if row is None:
        raise link_invalid(ip)
    return {k: row[k] for k in ("email", "display_name", "language")}


def confirm(link: str, *, password: str, ip: str | None, user_agent: str | None,
            replace_password: bool = False) -> tuple[str, Principal]:
    """The address is proven and the password is given again: the account becomes active and signed in, and its free
    trial starts, once per account (UX-631). What it can see is decided by the membership's rules, not by this.

    ``replace_password`` is for the person who no longer remembers the one chosen when registering (UX-084): the link
    is the proof of the mailbox, exactly as for a reset, so the password given now REPLACES the stored one - judged by
    the same rules as a new password and written in the same transaction that confirms the address. Whoever registered
    somebody else's address with a password of their own is left with nothing: the stored one is overwritten."""
    accept_link(ip)
    cfg = auth_settings()
    refusal: AuthError | None = None
    result: tuple[str, Principal] | None = None
    with write_connection() as conn:
        row = tokens.find(conn, link, "verify")
        if row is None:
            refusal = link_invalid(ip)
        else:
            user_id = int(row["user_id"])
            address = normalize_email(str(row["email"]))
            _lock_streak_of(conn, address)
            user = store.user_by_id(conn, user_id, for_update=True)
            assert user is not None
            state = store.address_streak(conn, address, ip=ip)
            wait = _wait(state, cfg)
            problems = (passwords.password_problems(password, email=address, name=str(user["display_name"]))
                        if replace_password else [])
            if wait and not replace_password:  # nothing is guessed when the password is replaced: the lock does not apply
                refusal = AuthError(429, "too_many_attempts", retry_after=wait)
            elif replace_password and problems:
                refusal = AuthError(422, "weak_password", problems=problems)
            elif not replace_password and not passwords.verify_password(user["password_hash"], password):
                refusal = _count_failure(conn, state, cfg, address=address, user_id=user_id, ip=ip,
                                         action="login.failed", detail={"reason": "wrong_password", "for": "verify"})
            else:
                changes: dict[str, Any] = {"status": "active"}
                if replace_password:
                    changes["password_hash"] = passwords.hash_password(password)
                store.update_user(conn, user_id, changes)
                if replace_password:
                    store.unlock(conn, user_id)  # the failed tries with the forgotten password end with it
                conn.execute("UPDATE auth.users SET email_verified_at = now() WHERE id = %s", (user_id,))
                tokens.use(conn, int(row["token_id"]))
                tokens.revoke_open(conn, user_id, ("verify",), "superseded")
                store.record_event(conn, "user.email_verified", actor_user_id=user_id, target_user_id=user_id,
                                   email=address, ip=ip, detail={"password_replaced": True} if replace_password else None)
                # as the activation of an invitation: the owner's figures count both doors, and the trial starts with the account
                events.record_server(conn, user_id, "account_activated")
                trial = membership.start_trial(conn, user_id)
                if trial is not None and mails_each() > 1:  # the page says when it ends; the e-mail too, when the day holds it
                    membership.tell(conn, user_id, "welcome", f"welcome:{user_id}", trial)
                fresh = store.user_by_id(conn, user_id)
                assert fresh is not None
                result = _open_session(conn, fresh, stage=_next_stage(fresh, mfa_done=False), ip=ip,
                                       user_agent=user_agent, mfa_verified=False)
    if refusal is not None:
        raise refusal
    assert result is not None
    log.info("auth.email_verified", user_id=result[1].user_id)
    return result


# ── closing what was never confirmed ──────────────────────────────────────────────────

def purge_unconfirmed(conn: Any, *, at: datetime, mode: PurgeMode | None = None) -> tuple[PurgeMode, int]:
    """Accounts that registered and never confirmed their address, past ``UNCONFIRMED_DAYS``: counted (``dry``, the
    default) or closed (``on``) - the row stays, with the address masked, the names and the mobile gone, the nickname
    released and a password nobody knows, as for any anonymised account; its consents stay (they point at it). The
    caller commits."""
    current = purge_mode() if mode is None else mode
    if current == "off":
        return current, 0
    before = at - timedelta(days=UNCONFIRMED_DAYS)
    ids = [int(r[0]) for r in conn.execute("SELECT id FROM auth.users WHERE status = 'pending' AND origin = 'signup' "
                                           "AND created_at < %s ORDER BY id", (before,)).fetchall()]
    if current == "dry" or not ids:
        return current, len(ids)
    closed = 0
    for user_id in ids:
        # the owner's function (migration 0197): the messenger's user of the database may change nothing else of an account
        row = conn.execute("SELECT auth.close_unconfirmed(%s, %s, %s)", (user_id, before, passwords.unusable_hash())).fetchone()
        closed += 1 if row is not None and row[0] else 0
    return current, closed
