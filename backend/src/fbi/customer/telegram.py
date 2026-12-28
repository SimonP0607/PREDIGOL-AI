"""Which Telegram chat is each reader's (UX-537): the link between an account and the private chat with PrediGol's bot (``customer.telegram_links``).

THE LINK. The reader asks for it in their profile, signed in. The page gets a code of 32 random bytes in the address that opens the bot; Telegram hands
it to the bot when they press «Empezar» and the chat becomes theirs. The code works once and for ten minutes, a new one replaces it, and the row keeps
only its SHA-256 (as ``fbi.customer.calendar_feed`` does). A chat is of one account at a time, and no link takes it from the account that has it: whoever
holds the chat unlinks it first (SEG-043: a link sent by somebody else is one tap away, and the owner's chat is where the questions arrive).

WHAT IS KEPT. The number of the chat, since when and whether their notices go there too. Never their name, user name or phone in Telegram. Unlinking -
here, in the bot or by anonymising the account (A7) - deletes the row. So does what closes the account to whoever was in it (SEG-043): a password chosen with a
recovery link or set by the owner, and the account disabled. A chat is not a session, but it reads what its reader reads and asks in their name.

WHAT IT OPENS. The chat reads what its reader reads and can ask, answer their own questions and choose their notices. It never signs in, never changes the
account, its password, its address or a payment, and never sees another reader's. ``FBI_TELEGRAM_READERS_TOKEN`` is the bot's key, written on the server
by the owner: without it nothing here is offered.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.customer.db import CustomerError, write_connection

TOKEN_ENV: Final = "FBI_TELEGRAM_READERS_TOKEN"
"""The key @BotFather gives with the readers' bot. Never the owner's own bot's (``FBI_TELEGRAM_BOT_TOKEN``): each one is stopped or changed alone."""
_TOKEN = re.compile(r"^[0-9]{6,12}:[A-Za-z0-9_-]{30,50}$")
CODE_BYTES: Final = 32
CODE = re.compile(r"^[A-Za-z0-9_-]{43}$")
"""What ``secrets.token_urlsafe(32)`` gives, and what fits in the 64 characters Telegram lets a link carry."""
CODE_LIVES: Final = timedelta(minutes=10)


def token() -> str | None:
    """The bot's key; None when there is none, or what is written cannot be one."""
    raw = os.environ.get(TOKEN_ENV, "").strip()
    return raw if _TOKEN.fullmatch(raw) else None


def bot_id() -> int | None:
    """The bot as Telegram numbers it: what its key begins with."""
    key = token()
    return None if key is None else int(key.split(":", 1)[0])


def webhook_secret(key: str) -> str:
    """What Telegram repeats in its header so that the API knows a call is its own. It comes from the bot's key, so there is one secret to write and not
    two, and a new key changes both."""
    return hmac.new(key.encode(), b"predigol-readers-webhook-v1", hashlib.sha256).hexdigest()


def is_telegram(given: str) -> bool:
    key = token()
    return key is not None and hmac.compare_digest(webhook_secret(key).encode(), given.encode())


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode("ascii")).hexdigest()


# ── the bot ───────────────────────────────────────────────────────────────────────────

def bot(conn: psycopg.Connection[Any]) -> str | None:
    """The bot's user name while there is a bot to talk to: its key on the server, and Telegram told where it answers."""
    if token() is None:
        return None
    row = conn.execute("SELECT username FROM customer.telegram_bot").fetchone()
    return str(row[0]) if row else None


def registered(conn: psycopg.Connection[Any], username: str, *, at: datetime) -> None:
    conn.execute("INSERT INTO customer.telegram_bot (username, registered_at) VALUES (%s, %s) "
                 "ON CONFLICT (only_one) DO UPDATE SET username = EXCLUDED.username, registered_at = EXCLUDED.registered_at", (username, at))


# ── the reader's side ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class State:
    bot: str | None
    linked_at: datetime | None
    notices: bool
    blocked: bool


@dataclass(frozen=True, slots=True)
class Reader:
    """Who is on the other side of a chat: what the bot needs to answer, and nothing more."""

    user_id: int
    email: str
    name: str
    super_admin: bool
    language: str
    timezone: str
    notices: bool


def state(conn: psycopg.Connection[Any], user_id: int) -> State:
    row = conn.execute("SELECT linked_at, notices, blocked_at FROM customer.telegram_links WHERE user_id = %s", (user_id,)).fetchone()
    linked, notices, blocked = row or (None, True, None)
    return State(bot=bot(conn), linked_at=linked, notices=bool(notices), blocked=blocked is not None)


def new_code(user_id: int, *, at: datetime) -> str:
    """The code of a new link: the previous one stops working. What was linked stays linked until the code is used."""
    code = secrets.token_urlsafe(CODE_BYTES)
    with write_connection() as conn:
        if bot(conn) is None:
            raise CustomerError(404, "telegram_off", "there is no bot to link")
        conn.execute("INSERT INTO customer.telegram_links (user_id, code_sha256, code_expires_at) VALUES (%s, %s, %s) "
                     "ON CONFLICT (user_id) DO UPDATE SET code_sha256 = EXCLUDED.code_sha256, code_expires_at = EXCLUDED.code_expires_at",
                     (user_id, _hash(code), at + CODE_LIVES))
    return code


def set_notices(user_id: int, on: bool) -> None:
    with write_connection() as conn:
        if conn.execute("UPDATE customer.telegram_links SET notices = %s WHERE user_id = %s AND chat_id IS NOT NULL", (on, user_id)).rowcount == 0:
            raise CustomerError(409, "not_linked", "no Telegram is linked")


def unlink(user_id: int) -> bool:
    """Whether there was a chat to forget. A code that was never used goes too."""
    with write_connection() as conn:
        _leave_the_group(conn, user_id)
        row = conn.execute("DELETE FROM customer.telegram_links WHERE user_id = %s RETURNING chat_id", (user_id,)).fetchone()
    return row is not None and row[0] is not None


def _leave_the_group(conn: psycopg.Connection[Any], user_id: int) -> None:
    """What the group kept of a chat that is about to be nobody's (UX-538). The row of whoever is in it stays: without an account behind it, it tells the messenger
    to take them out, and goes then."""
    conn.execute("DELETE FROM customer.telegram_group_members m USING customer.telegram_links l WHERE l.user_id = %s AND m.chat_id = l.chat_id AND m.state <> 'in'",
                 (user_id,))


# ── the chat's side ───────────────────────────────────────────────────────────────────

READER_SQL: Final = """
SELECT u.id AS user_id, u.email, u.display_name AS name, u.role = 'SUPER_ADMIN' AS super_admin, u.language, u.timezone, l.notices
  FROM customer.telegram_links l JOIN auth.users u ON u.id = l.user_id AND u.status = 'active'
 WHERE {where}
"""


def _reader(conn: psycopg.Connection[Any], where: str, params: tuple[object, ...]) -> Reader | None:
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(READER_SQL.format(where=where), params).fetchone()
    return Reader(**row) if row else None


def reader_of(conn: psycopg.Connection[Any], chat_id: int) -> Reader | None:
    """The reader a chat belongs to: only while their account is active."""
    return _reader(conn, "l.chat_id = %s", (chat_id,))


def chat_of(conn: psycopg.Connection[Any], user_id: int) -> int | None:
    """Where to write to a reader: None without a chat, or while they have the bot stopped."""
    row = conn.execute("SELECT l.chat_id FROM customer.telegram_links l JOIN auth.users u ON u.id = l.user_id AND u.status = 'active' "
                       "WHERE l.user_id = %s AND l.chat_id IS NOT NULL AND l.blocked_at IS NULL", (user_id,)).fetchone()
    return int(row[0]) if row else None


def receives(conn: psycopg.Connection[Any], user_id: int) -> bool:
    """Whether the notices of their devices go to their chat too."""
    return conn.execute("SELECT 1 FROM customer.telegram_links WHERE user_id = %s AND chat_id IS NOT NULL AND notices AND blocked_at IS NULL",
                        (user_id,)).fetchone() is not None and token() is not None


def owner_chat(conn: psycopg.Connection[Any]) -> int | None:
    """The owner's chat with the readers' bot, if he linked his: where he reads the questions and answers them."""
    row = conn.execute("SELECT l.chat_id FROM customer.telegram_links l JOIN auth.users u ON u.id = l.user_id "
                       "WHERE u.role = 'SUPER_ADMIN' AND u.status = 'active' AND l.chat_id IS NOT NULL AND l.blocked_at IS NULL "
                       "ORDER BY u.id LIMIT 1").fetchone()
    return int(row[0]) if row else None


def connect(code: str, chat_id: int, *, at: datetime) -> Reader | None:
    """The chat becomes the reader's whose code it brings; None when the code is unknown, used or late (the same answer for the three). 409 ``chat_taken``
    when it is another account's: nothing changes, and the code still works once the chat is unlinked from that one."""
    if not CODE.fullmatch(code) or chat_id <= 0:
        return None
    with write_connection() as conn:
        row = conn.execute("SELECT l.user_id FROM customer.telegram_links l JOIN auth.users u ON u.id = l.user_id AND u.status = 'active' "
                           "WHERE l.code_sha256 = %s AND l.code_expires_at > %s FOR UPDATE OF l", (_hash(code), at)).fetchone()
        if row is None:
            return None
        taken = conn.execute("SELECT 1 FROM customer.telegram_links l JOIN auth.users u ON u.id = l.user_id AND u.status = 'active' "
                             "WHERE l.chat_id = %s AND l.user_id <> %s", (chat_id, row[0])).fetchone()
        if taken is not None:
            raise CustomerError(409, "chat_taken", "the chat is another account's")
        conn.execute("DELETE FROM customer.telegram_links WHERE chat_id = %s AND user_id <> %s", (chat_id, row[0]))  # of an account that is no longer active
        conn.execute("UPDATE customer.telegram_links SET chat_id = %s, linked_at = %s, blocked_at = NULL, code_sha256 = NULL, code_expires_at = NULL "
                     "WHERE user_id = %s", (chat_id, at, row[0]))
        return _reader(conn, "l.user_id = %s", (row[0],))


def stopped(conn: psycopg.Connection[Any], chat_id: int, *, at: datetime | None) -> None:
    """The reader stopped the bot in Telegram (``at``), or let it write again (None)."""
    conn.execute("UPDATE customer.telegram_links SET blocked_at = %s WHERE chat_id = %s", (at, chat_id))


# ── what the account keeps ────────────────────────────────────────────────────────────

def put_out_since(conn: psycopg.Connection[Any], user_id: int) -> datetime | None:
    """Since when the owner has the account out of the group (UX-564), also with no chat linked: part of the reader's own copy."""
    row = conn.execute("SELECT since FROM customer.telegram_group_put_out WHERE user_id = %s", (user_id,)).fetchone()
    return row[0] if row else None


def export_rows(conn: psycopg.Connection[Any], user_id: int) -> list[dict[str, Any]]:
    """The reader's own copy (A4): since when, and whether their notices go there. The number of the chat is Telegram's name for them: theirs too."""
    with conn.cursor(row_factory=dict_row) as cur:
        return list(cur.execute("SELECT l.chat_id, l.linked_at, l.notices, l.blocked_at, m.state AS group_state, m.since AS group_since "
                                "FROM customer.telegram_links l LEFT JOIN customer.telegram_group_members m ON m.chat_id = l.chat_id "
                                "WHERE l.user_id = %s AND l.chat_id IS NOT NULL", (user_id,)).fetchall())


def forget(conn: psycopg.Connection[Any], user_id: int) -> None:
    """The account disabled or recovered with a new password (SEG-043): its chat is nobody's, and a code still open stops working."""
    _leave_the_group(conn, user_id)
    conn.execute("DELETE FROM customer.telegram_links WHERE user_id = %s", (user_id,))


def erase(conn: psycopg.Connection[Any], user_id: int) -> None:
    """The account anonymised: its chat, and that the owner had it out of the group (UX-564), which outlives any other unlinking."""
    forget(conn, user_id)
    conn.execute("DELETE FROM customer.telegram_group_put_out WHERE user_id = %s", (user_id,))
