"""The owner's morning (UX-536, UX-603): one message at seven in Bogotá with everything that can wait for it, instead of one message for each thing: what
needs him, what happened yesterday, what the day brings and how PrediGol is.

Two processes write it, because neither may read what the other reads (SEG-020). The messenger counts the readers' side - what waits for the owner,
who came in yesterday, whose membership ends today - and leaves it in ``audit.notifications`` (kind ``lifecycle_daily``; fbi.messaging.notices.morning).
The worker's notifier, which sends every message, adds PrediGol's side as it sends it (fbi.ownerbot.finish).

Counts and pages of the console: never a reader's name, address or words. When the messenger has left nothing by ``WITHOUT_IT`` the notifier writes
the message without its half and says so (``missing``): the day nothing arrives must not be the day the messenger is what broke.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, time
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.notify import service

KIND: Final = "lifecycle_daily"
WITHOUT_IT: Final = time(7, 30)
"""Half an hour after the messenger should have written its half (it looks every five minutes from seven)."""
UNTIL: Final = time(12, 0)
"""A summary of the morning written in the afternoon is no use: whoever starts the system then waits for tomorrow's."""
HEADINGS: Final[dict[str, str]] = {"needs": "Te necesita", "yesterday": "Ayer", "today": "Hoy", "system": "PrediGol"}
"""The parts of the message, in their order."""
NOTHING: Final = "Hoy no tienes nada pendiente."
CONSOLE: Final = ("Ver el día en la consola", "/admin")

Parts = Mapping[str, Sequence[str]]


def key(day: date) -> str:
    return f"{KIND}:{day.isoformat()}"


def greeting(name: str | None) -> str:
    return f"Buenos días, {name}" if name else "Buenos días"


def compose(parts: Parts) -> str:
    """The text under the greeting: what waits for him - or that nothing does - and the rest, one point each."""
    return "\n\n".join([*([] if parts.get("needs") else [NOTHING]),
                        *("\n".join([title, *(f"• {line}" for line in parts[part])]) for part, title in HEADINGS.items() if parts.get(part))])


def missing(conn: psycopg.Connection[Any], *, at: datetime) -> list[service.Draft]:
    """The morning the messenger has not written its half: the message leaves all the same and says what is not in it."""
    local = at.astimezone(service.OWNER_ZONE)
    if not WITHOUT_IT <= local.time() < UNTIL:
        return []
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT 1 FROM audit.notifications WHERE dedup_key = %s", (key(local.date()),))
        if cur.fetchone() is not None:
            return []
    parts = {"needs": ["No pude leer lo de tus lectores: «Correos y avisos a los lectores» no responde. Avísale a Seguridad."]}
    return [service.Draft(KIND, key(local.date()), greeting(None), compose(parts),
                          {"day": local.date().isoformat(), "parts": parts, "buttons": service.button("Ver el estado", "/admin/system", service.DO)})]
