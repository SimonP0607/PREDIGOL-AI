"""The owner's week (UX-603): one message on Mondays at five past seven, where four reports of the system arrived one after another before a quarter past eight.

As the morning's, two processes write it: the messenger counts the readers of the seven days before (``fbi.messaging.notices.week``) and the worker adds the
rest as it sends it (``fbi.ownerbot.finish``). The reports themselves are not lost: a button asks the bot for each, whole."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, time, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.notify import service, words

KIND: Final = "week"
AT: Final = time(7, 5)
WITHOUT_IT: Final = time(7, 40)
UNTIL: Final = time(20, 0)
HEADINGS: Final[dict[str, str]] = {"readers": "Lectores", "picks": "Picks", "parlays": "Tus parlays", "system": "PrediGol"}
TITLE: Final = "Tu semana"


def key(monday: date) -> str:
    return f"{KIND}:{monday.isoformat()}"


def before(at: datetime) -> tuple[date, date]:
    """Monday to Sunday of the week before ``at``'s, in Bogotá."""
    today = at.astimezone(words.ZONE).date()
    monday = today - timedelta(days=today.weekday())
    return monday - timedelta(days=7), monday - timedelta(days=1)


def compose(first: date, last: date, parts: Mapping[str, Sequence[str]]) -> str:
    return "\n\n".join([words.week_words(first, last), *("\n".join([title, *(f"• {line}" for line in parts[part])]) for part, title in HEADINGS.items() if parts.get(part))])


def missing(conn: psycopg.Connection[Any], *, at: datetime) -> list[service.Draft]:
    """The Monday the messenger has not written its half: the message leaves all the same, without the readers."""
    local = at.astimezone(words.ZONE)
    if local.weekday() != 0 or not WITHOUT_IT <= local.time() < UNTIL:
        return []
    first, last = before(at)
    with conn.cursor(row_factory=tuple_row) as cur:
        if cur.execute("SELECT 1 FROM audit.notifications WHERE dedup_key = %s", (key(first),)).fetchone() is not None:
            return []
    parts = {"readers": ["No pude leer lo de tus lectores"]}
    return [service.Draft(KIND, key(first), TITLE, compose(first, last, parts), {"week": [first.isoformat(), last.isoformat()], "parts": parts})]
