"""SQL for the auth schema. No business rule lives here - only reads and writes."""

from __future__ import annotations

from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.auth.settings import session_settings

Row = dict[str, Any]
Conn = psycopg.Connection[Any]

USER_COLUMNS = ("u.id, u.email, u.display_name, u.password_hash, u.role, u.status, u.language, u.timezone, "
                "u.created_at, u.updated_at, u.last_login_at, u.password_changed_at, u.failed_logins, "
                "u.locked_until, u.locked_until > now() AS is_locked, u.must_change_password, u.mfa_required, "
                "u.totp_secret, u.totp_enabled_at, u.totp_last_step, "
                "(SELECT count(*) FROM auth.recovery_codes r WHERE r.user_id = u.id AND r.used_at IS NULL)::int "
                "AS recovery_codes_left")

SESSION_STAGES = ("mfa", "enroll", "password", "full")


def _one(conn: Conn, sql: str, params: tuple[Any, ...] | dict[str, Any]) -> Row | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None


def _all(conn: Conn, sql: str, params: tuple[Any, ...] | dict[str, Any] = ()) -> list[Row]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


# ── accounts ─────────────────────────────────────────────────────────────────────────

def user_by_email(conn: Conn, email: str) -> Row | None:
    return _one(conn, f"SELECT {USER_COLUMNS} FROM auth.users u WHERE u.email = %s", (email,))


def addresses_from(conn: Conn, houses: tuple[str, ...], first: str) -> list[Row]:
    """The accounts whose address is of one of these houses and begins with this letter: few, for ``fbi.auth.mailbox`` to tell which one reaches the same mailbox."""
    return _all(conn, "SELECT id, email, role FROM auth.users WHERE split_part(email, '@', 2) = ANY(%s) AND left(email, 1) = %s ORDER BY id", (list(houses), first))


def user_by_id(conn: Conn, user_id: int, *, for_update: bool = False) -> Row | None:
    lock = " FOR UPDATE OF u" if for_update else ""
    return _one(conn, f"SELECT {USER_COLUMNS} FROM auth.users u WHERE u.id = %s{lock}", (user_id,))


class DisplayNameTakenError(Exception):
    """The nickname is another account's already (unique ignoring case and spaces among the accounts not deleted,
    ``users_display_name_ci_key``). The callers turn it into their own refusal."""


NAME_INDEX = "users_display_name_ci_key"


def display_name_taken(conn: Conn, name: str, *, except_user_id: int | None = None) -> bool:
    """Whether another account (not deleted) already has this nickname, ignoring case and surrounding spaces."""
    row = _one(conn, "SELECT 1 AS taken FROM auth.users WHERE lower(btrim(display_name)) = lower(btrim(%s)) "
                     "AND status <> 'deleted' AND id <> %s LIMIT 1", (name, except_user_id or 0))
    return row is not None


def free_display_name(conn: Conn, base: str) -> str:
    """``base`` if nobody has it, else ``base-2``, ``base-3``... (within 80 characters). For the nickname the service
    derives from an address, never for one a person typed: that one is refused when taken."""
    base = base.strip()[:80]
    candidate, n = base, 1
    while display_name_taken(conn, candidate):
        n += 1
        suffix = f"-{n}"
        candidate = base[: 80 - len(suffix)] + suffix
    return candidate


def insert_user(conn: Conn, *, email: str, display_name: str, password_hash: str, role: str,
                language: str, timezone: str, must_change_password: bool = False, status: str = "active",
                origin: str = "admin", first_name: str | None = None, last_name: str | None = None,
                phone_e164: str | None = None) -> Row:
    try:
        row = _one(conn, """
            INSERT INTO auth.users AS u (email, display_name, password_hash, role, language, timezone,
                                         must_change_password, status, origin, first_name, last_name, phone_e164)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        """, (email, display_name, password_hash, role, language, timezone, must_change_password, status, origin,
              first_name, last_name, phone_e164))
    except psycopg.errors.UniqueViolation as exc:
        if exc.diag.constraint_name == NAME_INDEX:
            raise DisplayNameTakenError from exc
        raise
    assert row is not None
    user = user_by_id(conn, int(row["id"]))
    assert user is not None
    return user


UPDATABLE = {"display_name", "role", "status", "language", "timezone", "password_hash", "must_change_password",
             "mfa_required"}


def update_user(conn: Conn, user_id: int, fields: dict[str, Any]) -> Row | None:
    sets = [k for k in fields if k in UPDATABLE]
    if not sets:
        return user_by_id(conn, user_id)
    assignments = ", ".join(f"{k} = %({k})s" for k in sets)
    extra = ", password_changed_at = now()" if "password_hash" in sets else ""
    params = {k: fields[k] for k in sets} | {"id": user_id}
    try:
        cur = conn.execute(f"UPDATE auth.users AS u SET {assignments}, updated_at = now(){extra} "
                           f"WHERE u.id = %(id)s", params)
    except psycopg.errors.UniqueViolation as exc:
        if exc.diag.constraint_name == NAME_INDEX:
            raise DisplayNameTakenError from exc
        raise
    if cur.rowcount == 0:
        return None
    return user_by_id(conn, user_id)


def mark_login(conn: Conn, user_id: int) -> None:
    conn.execute("UPDATE auth.users SET last_login_at = now(), failed_logins = 0, locked_until = NULL "
                 "WHERE id = %s", (user_id,))


# ── an address's sign-in streak, shared by every API process ────────────────────────────────

FAILURE_ACTIONS = ("login.failed", "mfa.failed")
"""A wrong password (for any address, with or without an account) and a wrong second-factor code."""
RESET_ACTIONS = ("login.succeeded", "user.unlocked", "password.reset")
"""What ends a streak, as it ends the account's own count (mark_login, unlock)."""
STREAK_HORIZON_DAYS = 30
"""How far back a streak is read: older failures are forgotten, for every address alike."""


def _in(actions: tuple[str, ...]) -> str:
    """A list of this module's constant action names, written into SQL (never a value from a request)."""
    return ", ".join(f"'{a}'" for a in actions)


KNOWN_IP_DAYS = 90
"""How long a client address the account signed in from stays "known" to it (the same 90 days as a known device,
account_mail.KNOWN_DEVICE_DAYS): from there the address-wide lock does not apply (SEG-009, H-AUT-02)."""

# The action lists are written into the SQL as constants, never sent as parameters: the partial index of revision 0094
# (auth.audit_events (email, at DESC) for these five actions) is used only when the planner sees them.
# The first half reads the rows of the address. The second reads the account's rows written WITHOUT an address -
# before A1, the owner's unlock and password reset wrote none; from A1 every row a streak is made of has its address -
# through the same index (its NULL entries): the same few old rows for an address with an account as for one without,
# so neither its cost nor its time tells whether the address has an account, and nobody can grow it (third review of
# A1: through the index of every action of the account, it read the account's whole month, and someone with the
# password could grow it at will).
# SEG-009 (H-AUT-02 of the audit of 18 Nov 2026): the same rows, read three ways. `streak`/`last_at` count every
# failure of the address (all client IPs) since what last ended them, as before. `ip_streak`/`ip_last_at` count only the
# failures that came from the asking client's IP, since what last ended THAT IP's streak: its own finished sign-in, or
# an unlock or a password reset (those end every streak) - another client's success ends the address-wide count but not
# this IP's. `known` tells whether the address finished a sign-in from this IP in the last KNOWN_IP_DAYS. Everything is
# read by address, never by whether the address has an account (R12): an address without one has no row of success, so
# for it `known` is always false - alike for the holder of any address that has never signed in from there.
ADDRESS_STREAK_SQL = f"""
    WITH account AS (SELECT id FROM auth.users WHERE email = %(a)s),
    recent AS (
        SELECT e.at, e.action, e.ip FROM auth.audit_events e
         WHERE e.email = %(a)s AND e.at > now() - make_interval(days => %(h)s)
           AND e.action IN ({_in(FAILURE_ACTIONS + RESET_ACTIONS)})
        UNION ALL
        SELECT e.at, e.action, e.ip FROM auth.audit_events e
         WHERE e.target_user_id = (SELECT id FROM account) AND e.email IS NULL
           AND e.at > now() - make_interval(days => %(h)s)
           AND e.action IN ({_in(FAILURE_ACTIONS + RESET_ACTIONS)})),
    reset AS (SELECT max(at) AS at,
                     max(at) FILTER (WHERE action <> 'login.succeeded' OR ip IS NOT DISTINCT FROM %(ip)s) AS ip_at
                FROM recent WHERE action IN ({_in(RESET_ACTIONS)}))
    SELECT count(*) FILTER (WHERE r.action IN ({_in(FAILURE_ACTIONS)})
                              AND (reset.at IS NULL OR r.at > reset.at))::int AS streak,
           max(r.at) FILTER (WHERE r.action IN ({_in(FAILURE_ACTIONS)})
                               AND (reset.at IS NULL OR r.at > reset.at)) AS last_at,
           count(*) FILTER (WHERE r.action IN ({_in(FAILURE_ACTIONS)}) AND r.ip IS NOT DISTINCT FROM %(ip)s
                              AND (reset.ip_at IS NULL OR r.at > reset.ip_at))::int AS ip_streak,
           max(r.at) FILTER (WHERE r.action IN ({_in(FAILURE_ACTIONS)}) AND r.ip IS NOT DISTINCT FROM %(ip)s
                               AND (reset.ip_at IS NULL OR r.at > reset.ip_at)) AS ip_last_at,
           EXISTS (SELECT 1 FROM auth.audit_events k
                    WHERE k.email = %(a)s AND k.action = 'login.succeeded' AND k.ip = %(ip)s
                      AND k.at > now() - make_interval(days => %(k)s)) AS known,
           now() AS now
      FROM reset LEFT JOIN recent r ON true
"""


def lock_signups(conn: Conn) -> None:
    """One registration at a time, until the transaction ends (SEG-050): two forms at once would each count the day before the other's account is written. Taken before the
    lock of the address, which nobody who holds it asks for after this one."""
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('signups', 7041))")


def lock_address(conn: Conn, address: str) -> None:
    """One sign-in decision at a time per address, until the transaction ends (review of A1): two attempts of the
    same address in two processes would each read the streak before the other's failure is written."""
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 7041))", (address[:254],))


def address_streak(conn: Conn, address: str, *, ip: str | None = None) -> Row:
    """The consecutive sign-in failures of an address since what last ended them, the time of the last one and the
    database's now - read from the audit trail every API process writes (plan UX, A1; R12). The API runs several
    worker processes and restarts: a count kept in one process's memory would lock an address without an account
    later than one with (the account's own count is in the database), and tell which addresses have accounts. The
    trail already records every failure with its address, with or without an account, and from A1 every row that
    ends a streak too (a success, an unlock, a password reset); the rows an account got without an address before A1
    are read by its id. With the asking client's `ip` (as record_event stores it), also that IP's own streak and
    whether the address signed in from it lately (SEG-009, H-AUT-02; see ADDRESS_STREAK_SQL)."""
    row = _one(conn, ADDRESS_STREAK_SQL, {"a": address[:254], "h": STREAK_HORIZON_DAYS,
                                          "ip": (ip or None) and ip[:64], "k": KNOWN_IP_DAYS})
    assert row is not None
    return row


def set_failures(conn: Conn, user_id: int, *, streak: int, lock_minutes: int) -> Row:
    """The account's own count follows the address's streak (address_streak + the failure being recorded): the
    Admin Console reads it. Its lock is the streak's - set, or cleared below the threshold - never one of its own."""
    row = _one(conn, """
        UPDATE auth.users SET failed_logins = %(s)s,
               locked_until = CASE WHEN %(m)s > 0 THEN now() + make_interval(mins => %(m)s) END
        WHERE id = %(id)s
        RETURNING failed_logins, locked_until, COALESCE(locked_until > now(), false) AS is_locked
    """, {"s": streak, "m": lock_minutes, "id": user_id})
    assert row is not None
    return row


def unlock(conn: Conn, user_id: int) -> None:
    conn.execute("UPDATE auth.users SET failed_logins = 0, locked_until = NULL, updated_at = now() WHERE id = %s",
                 (user_id,))


def set_totp(conn: Conn, user_id: int, sealed_secret: bytes, step: int) -> None:
    conn.execute("UPDATE auth.users SET totp_secret = %s, totp_enabled_at = now(), totp_last_step = %s, "
                 "updated_at = now() WHERE id = %s", (sealed_secret, step, user_id))


def accept_totp_step(conn: Conn, user_id: int, step: int) -> bool:
    """Record the step of an accepted code - only if it is newer than the last one (no replay, even under a race)."""
    cur = conn.execute("UPDATE auth.users SET totp_last_step = %s WHERE id = %s "
                       "AND (totp_last_step IS NULL OR totp_last_step < %s)", (step, user_id, step))
    return cur.rowcount == 1


def clear_totp(conn: Conn, user_id: int) -> None:
    conn.execute("UPDATE auth.users SET totp_secret = NULL, totp_enabled_at = NULL, totp_last_step = NULL, "
                 "updated_at = now() WHERE id = %s", (user_id,))
    conn.execute("DELETE FROM auth.recovery_codes WHERE user_id = %s", (user_id,))


def replace_recovery_codes(conn: Conn, user_id: int, hashes: list[str]) -> None:
    conn.execute("DELETE FROM auth.recovery_codes WHERE user_id = %s", (user_id,))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO auth.recovery_codes (user_id, code_hash) VALUES (%s, %s)",
                        [(user_id, h) for h in hashes])


def use_recovery_code(conn: Conn, user_id: int, code_hash: str) -> bool:
    cur = conn.execute("UPDATE auth.recovery_codes SET used_at = now() "
                       "WHERE user_id = %s AND code_hash = %s AND used_at IS NULL", (user_id, code_hash))
    return cur.rowcount == 1


IDLE_ALIVE = ("s.last_seen_at > now() - make_interval(hours => CASE WHEN u.role = 'SUPER_ADMIN' "
              "THEN %(admin_idle)s ELSE %(idle)s END)")
"""A session used within its idle limit: the same test session_principal applies before letting a request in, so a
session listed or counted is one that can still be used."""


def _idle(idle_hours: int | None, admin_idle_hours: int | None) -> dict[str, int]:
    """The idle limits to apply, from the session settings unless the caller gives them."""
    cfg = session_settings()
    return {"idle": cfg.idle_hours if idle_hours is None else idle_hours,
            "admin_idle": cfg.admin_idle_hours if admin_idle_hours is None else admin_idle_hours}


def list_users(conn: Conn, *, idle_hours: int | None = None, admin_idle_hours: int | None = None) -> list[Row]:
    return _all(conn, f"""
        SELECT {USER_COLUMNS},
               (SELECT count(*) FROM auth.sessions s
                 WHERE s.user_id = u.id AND s.revoked_at IS NULL AND s.expires_at > now()
                   AND s.stage = 'full' AND {IDLE_ALIVE})::int AS active_sessions
        FROM auth.users u ORDER BY u.created_at, u.id
    """, _idle(idle_hours, admin_idle_hours))


def count_active_super_admins(conn: Conn, *, excluding: int | None = None) -> int:
    row = _one(conn, "SELECT count(*)::int AS n FROM auth.users WHERE role = 'SUPER_ADMIN' AND status = 'active' "
                     "AND (%s::bigint IS NULL OR id <> %s)", (excluding, excluding))
    return int(row["n"]) if row else 0


def role_exists(conn: Conn, role: str) -> bool:
    return _one(conn, "SELECT 1 AS x FROM auth.roles WHERE key = %s", (role,)) is not None


# ── sessions ─────────────────────────────────────────────────────────────────────────

def insert_session(conn: Conn, *, session_id: str, user_id: int, ttl_minutes: int, stage: str,
                   user_agent: str | None, ip: str | None, mfa_verified: bool = False) -> Row:
    assert stage in SESSION_STAGES
    row = _one(conn, """
        INSERT INTO auth.sessions (id, user_id, expires_at, user_agent, ip, stage, mfa_verified_at)
        VALUES (%s, %s, now() + make_interval(mins => %s), %s, %s, %s, CASE WHEN %s THEN now() END)
        RETURNING id, user_id, created_at, expires_at, stage
    """, (session_id, user_id, ttl_minutes, user_agent, ip, stage, mfa_verified))
    assert row is not None
    return row


def session_principal(conn: Conn, session_id: str, *, idle_hours: int, admin_idle_hours: int,
                      touch_minutes: int) -> Row | None:
    """The live session and its user, or None. Read-only: safe on the API's read-only connection."""
    return _one(conn, """
        SELECT s.id AS session_id, s.expires_at, s.last_seen_at, s.stage, s.mfa_attempts,
               s.last_seen_at < now() - make_interval(mins => %s) AS needs_touch,
               u.id, u.email, u.display_name, u.role, u.status, u.language, u.timezone, u.mfa_required,
               u.must_change_password, u.totp_enabled_at IS NOT NULL AS mfa_enabled,
               (SELECT count(*) FROM auth.recovery_codes r WHERE r.user_id = u.id AND r.used_at IS NULL)::int
                 AS recovery_codes_left
        FROM auth.sessions s JOIN auth.users u ON u.id = s.user_id
        WHERE s.id = %s AND s.revoked_at IS NULL AND s.expires_at > now()
          AND s.last_seen_at > now() - make_interval(hours => CASE WHEN u.role = 'SUPER_ADMIN' THEN %s ELSE %s END)
          AND u.status = 'active'
    """, (touch_minutes, session_id, admin_idle_hours, idle_hours))


def session_for_update(conn: Conn, session_id: str) -> Row | None:
    return _one(conn, """
        SELECT s.id, s.user_id, s.stage, s.mfa_attempts, s.pending_totp_secret, s.expires_at
        FROM auth.sessions s
        WHERE s.id = %s AND s.revoked_at IS NULL AND s.expires_at > now()
        FOR UPDATE
    """, (session_id,))


def bump_mfa_attempts(conn: Conn, session_id: str) -> int:
    row = _one(conn, "UPDATE auth.sessions SET mfa_attempts = mfa_attempts + 1 WHERE id = %s "
                     "RETURNING mfa_attempts", (session_id,))
    return int(row["mfa_attempts"]) if row else 0


def set_pending_secret(conn: Conn, session_id: str, sealed: bytes | None) -> None:
    conn.execute("UPDATE auth.sessions SET pending_totp_secret = %s WHERE id = %s", (sealed, session_id))


def touch_session(conn: Conn, session_id: str) -> None:
    conn.execute("UPDATE auth.sessions SET last_seen_at = now() WHERE id = %s AND revoked_at IS NULL",
                 (session_id,))


def revoke_session(conn: Conn, session_id: str, reason: str) -> int:
    cur = conn.execute("UPDATE auth.sessions SET revoked_at = now(), revoked_reason = %s "
                       "WHERE id = %s AND revoked_at IS NULL", (reason, session_id))
    return cur.rowcount


def revoke_user_sessions(conn: Conn, user_id: int, reason: str, *, keep: str | None = None) -> int:
    cur = conn.execute("UPDATE auth.sessions SET revoked_at = now(), revoked_reason = %s "
                       "WHERE user_id = %s AND revoked_at IS NULL AND (%s::text IS NULL OR id <> %s)",
                       (reason, user_id, keep, keep))
    return cur.rowcount


def revoke_user_session_by_prefix(conn: Conn, user_id: int, prefix: str, reason: str) -> int:
    cur = conn.execute("UPDATE auth.sessions SET revoked_at = now(), revoked_reason = %s "
                       "WHERE user_id = %s AND revoked_at IS NULL AND left(id, %s) = %s",
                       (reason, user_id, len(prefix), prefix))
    return cur.rowcount


def list_sessions(conn: Conn, user_id: int, *, idle_hours: int | None = None,
                  admin_idle_hours: int | None = None) -> list[Row]:
    """The sessions of an account that can still be used: not revoked, not past their absolute expiry and not dead
    from idleness."""
    return _all(conn, f"""
        SELECT left(s.id, 16) AS id, s.created_at, s.last_seen_at, s.expires_at, s.ip, s.user_agent, s.stage,
               s.mfa_verified_at IS NOT NULL AS mfa_verified, s.id AS full_id
        FROM auth.sessions s JOIN auth.users u ON u.id = s.user_id
        WHERE s.user_id = %(user)s AND s.revoked_at IS NULL AND s.expires_at > now() AND {IDLE_ALIVE}
        ORDER BY s.last_seen_at DESC
    """, {"user": user_id, **_idle(idle_hours, admin_idle_hours)})


# ── audit ────────────────────────────────────────────────────────────────────────────

def record_event(conn: Conn, action: str, *, actor_user_id: int | None = None, target_user_id: int | None = None,
                 email: str | None = None, ip: str | None = None, detail: dict[str, Any] | None = None) -> None:
    conn.execute(
        "INSERT INTO auth.audit_events (action, actor_user_id, target_user_id, email, ip, detail) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (action, actor_user_id, target_user_id, (email or None) and email[:254], (ip or None) and ip[:64],
         Jsonb(detail or {})),
    )


# The families the console's audit filters by (plan maestro UX/UI 2026, decision 12): a reading of the trail by the first
# word of each action. Nothing is recorded differently; an action outside every family still shows under «all».
AUDIT_FAMILIES: dict[str, tuple[str, ...]] = {
    "access": ("login.%", "logout", "mfa.%", "password.%", "session.%", "signup.%"),
    "accounts": ("user.%", "account.%", "preferences.%", "privacy.%"),
    "membership": ("membership.%",),
    "console": ("admin.%", "customer.%"),
}


def _family_patterns(family: str | None) -> list[str] | None:
    return list(AUDIT_FAMILIES[family]) if family else None


def list_events(conn: Conn, *, limit: int, offset: int, action: str | None = None,
                target_user_id: int | None = None, family: str | None = None) -> list[Row]:
    patterns = _family_patterns(family)
    return _all(conn, """
        SELECT e.id, e.at, e.action, e.email, e.ip, e.detail,
               a.email AS actor_email, t.email AS target_email
        FROM auth.audit_events e
        LEFT JOIN auth.users a ON a.id = e.actor_user_id
        LEFT JOIN auth.users t ON t.id = e.target_user_id
        WHERE (%s::text IS NULL OR e.action = %s) AND (%s::bigint IS NULL OR e.target_user_id = %s)
          AND (%s::text[] IS NULL OR e.action LIKE ANY(%s::text[]))
        ORDER BY e.at DESC, e.id DESC LIMIT %s OFFSET %s
    """, (action, action, target_user_id, target_user_id, patterns, patterns, limit, offset))


def count_events(conn: Conn, *, action: str | None = None, target_user_id: int | None = None,
                 family: str | None = None) -> int:
    patterns = _family_patterns(family)
    row = _one(conn, "SELECT count(*)::int AS n FROM auth.audit_events WHERE (%s::text IS NULL OR action = %s) "
                     "AND (%s::bigint IS NULL OR target_user_id = %s) "
                     "AND (%s::text[] IS NULL OR action LIKE ANY(%s::text[]))",
               (action, action, target_user_id, target_user_id, patterns, patterns))
    return int(row["n"]) if row else 0


ACCESS_ACTIONS = ("login.succeeded", "login.failed", "login.refused", "login.locked", "mfa.verified", "mfa.failed",
                  "mfa.recovery_code_used", "logout", "password.changed", "session.revoked", "mfa.enrolled",
                  "password.reset", "user.unlocked", "user.activated")


def access_history(conn: Conn, user_id: int, *, limit: int) -> list[Row]:
    return _all(conn, """
        SELECT e.at, e.action, e.ip, e.detail->>'user_agent' AS user_agent, e.detail->>'reason' AS reason
        FROM auth.audit_events e
        WHERE e.target_user_id = %s AND e.action = ANY(%s)
        ORDER BY e.at DESC, e.id DESC LIMIT %s
    """, (user_id, list(ACCESS_ACTIONS), limit))
