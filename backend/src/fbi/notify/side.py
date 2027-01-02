"""What each side of PrediGol leaves for the owner's bot (UX-603), in ``audit.owner_side``: one row a part, written over.

The worker's bot answers «¿cómo van los lectores?» and may not read them (SEG-020), so the messenger leaves its half here every five minutes: counts
and the lines of his message, never a name, an address or a word of theirs. The server leaves its own (``server``: last night's copy, the disk, the
failures of the week), written by its script as the owner of the database; until it does, those lines are not said. And ``quiet``: until when the owner
asked the bot to make no sound."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import tuple_row

Part = Literal["readers", "server", "quiet"]
PARTS: Final[tuple[Part, ...]] = ("readers", "server", "quiet")
FRESH: Final[Mapping[str, timedelta]] = {"readers": timedelta(minutes=20), "server": timedelta(hours=30)}
"""How old a part may be and still be told as of now."""


@dataclass(frozen=True, slots=True)
class Side:
    at: datetime
    payload: dict[str, Any]


def keep(conn: psycopg.Connection[Any], part: Part, payload: Mapping[str, Any], *, at: datetime) -> None:
    """The part, written over. The new values are given twice and not taken from ``EXCLUDED``: reading them there asks for SELECT on the column, and the messenger
    may not read what the other parts left (its block of ``grants.sql``, SEG-020)."""
    conn.execute("INSERT INTO audit.owner_side (part, at, payload) VALUES (%(part)s, %(at)s, %(payload)s) ON CONFLICT (part) DO UPDATE SET at = %(at)s, payload = %(payload)s",
                 {"part": part, "at": at, "payload": json.dumps(payload)})


def read(conn: psycopg.Connection[Any], part: Part, *, at: datetime | None = None) -> Side | None:
    """The part as it was left; None when there is none or, with ``at``, when it is too old to say how things are."""
    with conn.cursor(row_factory=tuple_row) as cur:
        row = cur.execute("SELECT at, payload FROM audit.owner_side WHERE part = %s", (part,)).fetchone()
    if row is None or (at is not None and part in FRESH and at - row[0] > FRESH[part]):
        return None
    return Side(row[0], dict(row[1]))


def quiet_until(conn: psycopg.Connection[Any], *, at: datetime) -> datetime | None:
    """Until when the owner asked for no sound, while it lasts."""
    kept = read(conn, "quiet")
    until = None if kept is None else datetime.fromisoformat(str(kept.payload["until"]))
    return until if until is not None and until > at else None
