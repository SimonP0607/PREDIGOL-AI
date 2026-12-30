"""The owner's morning (UX-536): one message at seven in Bogotá with everything that can wait for it, instead of one message for each thing.

Two processes write it, because neither may read what the other reads (SEG-020). The messenger counts the readers' side - what waits for the owner,
who came in yesterday, what is new for them - and leaves it in ``audit.notifications`` (kind ``lifecycle_daily``; fbi.messaging.notices.morning): it
takes the place of the morning's four counts, of the support tickets, the privacy deadlines, the memberships and the readers at risk. The worker's
notifier, which sends every message, adds PrediGol's side as it sends it (``finish``): how yesterday's picks ended, whether something is failing, the
last update and what the AI has cost. That last part is handed to it by the worker (``Spend``): the messenger loads this module too, and nothing it
loads may reach the AI.

Counts and pages of the console: never a reader's name, address or words. A part that cannot be read is left out and said in the log, never a reason
to be left without the message; and when the messenger has left nothing by ``WITHOUT_IT`` the notifier writes the message without its half and says so
(``missing``): the day nothing arrives must not be the day the messenger is what broke.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row

from fbi.notify import coherence, service

log = structlog.get_logger(__name__)

KIND: Final = "lifecycle_daily"
WITHOUT_IT: Final = time(7, 30)
"""Half an hour after the messenger should have written its half (it looks every five minutes from seven)."""
UNTIL: Final = time(12, 0)
"""A summary of the morning written in the afternoon is no use: whoever starts the system then waits for tomorrow's."""
HEADINGS: Final[dict[str, str]] = {"needs": "Te necesita", "yesterday": "Ayer", "system": "PrediGol"}
"""The parts of the message, in their order; ``news`` (what is new for the readers) goes inside PrediGol's."""
NOTHING: Final = "Hoy no tienes nada pendiente."
NEWS_SHOWN: Final = 3
CONSOLE: Final = ("Abrir la consola", "/admin")
_DAYS: Final = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
_MONTHS: Final = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")

Parts = Mapping[str, Sequence[str]]
Spend = Callable[[psycopg.Connection[Any], datetime], list[str]]
"""What the AI has cost this month, in lines (``fbi.ai.user_budget.month_lines``)."""


def key(day: date) -> str:
    return f"{KIND}:{day.isoformat()}"


def n(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def listed(words: Sequence[str]) -> str:
    """«a», «a y b», «a, b y c»."""
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} y {words[-1]}"


def day_words(day: date) -> str:
    return f"{_DAYS[day.weekday()]} {day.day} de {_MONTHS[day.month - 1]}"


def greeting(name: str | None) -> str:
    return f"Buenos días, {name}" if name else "Buenos días"


def compose(day: date, parts: Parts) -> str:
    """The text under the greeting: the date, what waits for him - or that nothing does - and the rest, one point each."""
    blocks = [day_words(day), *([] if parts.get("needs") else [NOTHING])]
    return "\n\n".join([*blocks, *("\n".join([title, *(f"• {line}" for line in parts[part])]) for part, title in HEADINGS.items() if parts.get(part))])


# ── PrediGol's side: the worker's ────────────────────────────────────────────────────────────────────────────────────────

PICKS_SQL: Final = """
SELECT i.status, count(*) FROM picks.daily_shown d
  JOIN picks.daily_sets s ON s.day = d.day AND s.source = 'qualified'
  JOIN picks.daily_set_items i ON i.set_id = s.id AND i.rank = d.rank
 WHERE d.day = %s GROUP BY i.status
"""
"""The picks the readers saw that day (``picks.daily_shown``, the same the «Hoy hay picks» notice counts) and how each one ended."""
ENDINGS: Final[tuple[tuple[str, str, str], ...]] = (
    ("WIN", "ganado", "ganados"), ("HALF_WIN", "medio ganado", "medio ganados"), ("LOSS", "perdido", "perdidos"),
    ("HALF_LOSS", "medio perdido", "medio perdidos"), ("PUSH", "devuelto", "devueltos"), ("VOID", "anulado", "anulados"),
    ("PENDING", "sin terminar", "sin terminar"))
VERSION_SQL: Final = "SELECT code_version, started_at FROM raw.worker_heartbeats ORDER BY last_beat_at DESC LIMIT 1"
VERSION_BEFORE_SQL: Final = """
SELECT payload->>'version' FROM audit.notifications WHERE kind = 'lifecycle_daily' AND payload ? 'version' AND dedup_key < %s ORDER BY dedup_key DESC LIMIT 1
"""


def picks_words(ended: Mapping[str, int]) -> str:
    """«3 picks: 2 ganados y 1 perdido»."""
    total = sum(ended.values())
    if not total:
        return "No hubo picks"
    ways = [n(ended[status], one, many) for status, one, many in ENDINGS if ended.get(status)]
    return f"{n(total, 'pick', 'picks')}: {listed(ways) if total > 1 else ways[0].split(' ', 1)[1]}"


def _picks(conn: psycopg.Connection[Any], day: date) -> list[str]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(PICKS_SQL, (day,))
        return [picks_words({str(status): int(count) for status, count in cur.fetchall()})]


def _health(conn: psycopg.Connection[Any], at: datetime) -> list[str]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(service.REPEATED_FAILURES_SQL, (at,))
        failing = sorted(service.task_name(str(r["job_type"])) for r in cur.fetchall())
    return [f"Falla: {listed(failing)}. Avísale a PM." if failing else "Todo funciona."]


def _update(conn: psycopg.Connection[Any], day: date) -> list[str]:
    """When PrediGol was last updated, if it was since the message before: the worker's version is no longer the one that message saw."""
    running = version(conn)
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(VERSION_BEFORE_SQL, (key(day),))
        before = cur.fetchone()
    if running is None or before is None or before[0] == running[0]:
        return []
    local = running[1].astimezone(service.OWNER_ZONE)
    hour = f"{'la' if local.hour % 12 == 1 else 'las'} {service.owner_time(running[1]).split(', ', 1)[1]}"
    return [f"Se actualizó {'ayer ' if local.date() < day else ''}a {hour}"]


def version(conn: psycopg.Connection[Any]) -> tuple[str, datetime] | None:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(VERSION_SQL)
        row = cur.fetchone()
    return None if row is None else (str(row[0]), row[1])


def finish(conn: psycopg.Connection[Any], payload: Mapping[str, Any], *, at: datetime, spend: Spend | None = None) -> tuple[str, dict[str, Any]]:
    """The whole text, with PrediGol's side added, and the payload that remembers which version it saw. The messenger's half stays as it was: a
    message the channel does not take is finished again, with the news of then, on the next run."""
    def read(name: str, what: Callable[[], list[str]]) -> list[str]:
        """One part, in a savepoint of its own: what cannot be read is left out, and neither the message nor the others are lost with it."""
        try:
            with conn.transaction():
                return what()
        except Exception as exc:
            log.error("morning.part_failed", part=name, error=type(exc).__name__)
            return []

    parts: Parts = payload["parts"]
    day = date.fromisoformat(payload["day"])
    health = " ".join([*read("health", lambda: _health(conn, at)), *read("update", lambda: _update(conn, day))])
    whole = {"needs": parts.get("needs", ()),
             "yesterday": [*parts.get("yesterday", ()), *read("picks", lambda: _picks(conn, day - timedelta(days=1)))],
             "system": [*([health] if health else []), *read("coherence", lambda: coherence.morning_line(conn, day - timedelta(days=1))),
                        *parts.get("news", ()), *(read("spend", lambda: spend(conn, at)) if spend else [])]}
    running = version(conn)
    return compose(day, whole), {**payload, **({"version": running[0]} if running else {})}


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
    return [service.Draft(KIND, key(local.date()), greeting(None), compose(local.date(), parts),
                          {"day": local.date().isoformat(), "parts": parts, "buttons": service.button("Ver el estado", "/admin/system", service.DO)})]
