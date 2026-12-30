"""The owner's morning (UX-536, UX-603): one message at seven in Bogotá with everything that can wait for it, instead of one message for each thing: what
needs him, what happened yesterday, what the day brings and how PrediGol is.

Two processes write it, because neither may read what the other reads (SEG-020). The messenger counts the readers' side - what waits for the owner,
who came in yesterday, whose membership ends today - and leaves it in ``audit.notifications`` (kind ``lifecycle_daily``; fbi.messaging.notices.morning).
The worker's notifier, which sends every message, adds PrediGol's side as it sends it (``finish``): how many matches were read and what they gave, how
the picks ended or why there were none, today's matches, whether something is failing, last night's copy and what the AI has cost. That last part is
handed to it by the worker (``Spend``): the messenger loads this module too, and nothing it loads may reach the AI.

Counts and pages of the console: never a reader's name, address or words. A part that cannot be read is left out and said in the log, never a reason
to be left without the message; and when the messenger has left nothing by ``WITHOUT_IT`` the notifier writes the message without its half and says so
(``missing``): the day nothing arrives must not be the day the messenger is what broke.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row

from fbi.notify import coherence, service, side, words
from fbi.notify.words import listed, n

if TYPE_CHECKING:
    from fbi.notify import picks_day

log = structlog.get_logger(__name__)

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
Spend = Callable[[psycopg.Connection[Any], datetime], list[str]]
"""What the AI has cost this month, in lines (``fbi.ai.user_budget.month_lines``)."""


def key(day: date) -> str:
    return f"{KIND}:{day.isoformat()}"


def greeting(name: str | None) -> str:
    return f"Buenos días, {name}" if name else "Buenos días"


def compose(parts: Parts) -> str:
    """The text under the greeting: what waits for him - or that nothing does - and the rest, one point each."""
    return "\n\n".join([*([] if parts.get("needs") else [NOTHING]),
                        *("\n".join([title, *(f"• {line}" for line in parts[part])]) for part, title in HEADINGS.items() if parts.get(part))])


# ── PrediGol's side: the worker's ────────────────────────────────────────────────────────────────────────────────────────

def picks_word(found: picks_day.Picks) -> str:
    """«3 picks: 2 ganados y 1 perdido», «1 pick, en evaluación: ganado»."""
    ways = found.ways()
    return f"{n(len(found.given), 'pick', 'picks')}{', en evaluación' if found.evaluation else ''}: {ways[2:] if len(found.given) == 1 else ways}"


def picks_lines(found: picks_day.Picks, seen: picks_day.Matches) -> list[str]:
    """How many matches were read and what they gave: how the picks ended or, on a day without them, what the matches lacked and which came closest."""
    lines = [f"Se {'analizó' if seen.read == 1 else 'analizaron'} {n(seen.read, 'partido', 'partidos')}, de los {seen.priced} con cuotas"] if seen.read else []
    if found.given:
        return [*lines, picks_word(found)]
    if not seen.lacks:
        return [*lines, "No hubo picks"]
    return [f"No hubo picks. De {n(seen.read, 'partido analizado', 'partidos analizados')}, {seen.why()}", *([] if seen.near is None else [f"El que más cerca estuvo: {seen.near.text()}"])]


def _picks(conn: psycopg.Connection[Any], day: date, at: datetime) -> list[str]:
    from fbi.notify import picks_day

    return picks_lines(picks_day.picks(conn, day), picks_day.matches(conn, day, at=at))


def _matches(conn: psycopg.Connection[Any], day: date, at: datetime) -> list[str]:
    """What the day brings: how many matches have a price and when the first is."""
    from fbi.notify import picks_day

    seen = picks_day.matches(conn, day, at=at)
    return [] if seen.first is None else [f"{n(seen.priced, 'partido', 'partidos')} con cuotas. El primero, a {words.the_hour(seen.first)}"]


def health(conn: psycopg.Connection[Any], at: datetime) -> list[str]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(service.REPEATED_FAILURES_SQL, (at,))
        failing = sorted(service.task_name(str(r["job_type"])) for r in cur.fetchall())
    return [f"Falla: {listed(failing)}. Avísale a PM." if failing else "Todo funciona."]


def server(conn: psycopg.Connection[Any], at: datetime) -> list[str]:
    """Last night's copy, as the server left it (``fbi.notify.side``); nothing while it leaves none."""
    kept = side.read(conn, "server", at=at)
    copy = None if kept is None or not kept.payload.get("backup_at") else datetime.fromisoformat(str(kept.payload["backup_at"]))
    if copy is None:
        return []
    return ["Copia de seguridad de anoche, lista." if at - copy < timedelta(hours=26) else f"No hay copia de seguridad desde el {words.day(copy.astimezone(words.ZONE).date())}. "
            "Avísale a Seguridad."]


def finish(conn: psycopg.Connection[Any], payload: Mapping[str, Any], *, at: datetime, spend: Spend | None = None) -> tuple[str, dict[str, Any]]:
    """The whole text, with PrediGol's side added. The messenger's half stays as it was: a message the channel does not take is finished again, with the
    news of then, on the next run."""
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
    before = day - timedelta(days=1)
    picks = read("picks", lambda: _picks(conn, before, at))
    state = " ".join([*read("health", lambda: health(conn, at)), *read("server", lambda: server(conn, at))])
    whole = {"needs": parts.get("needs", ()), "yesterday": [*picks, *parts.get("yesterday", ())],
             "today": [*read("matches", lambda: _matches(conn, day, at)), *parts.get("today", ())],
             "system": [*([state] if state else []),
                        *read("coherence", lambda: coherence.morning_line(conn, before)), *(read("spend", lambda: spend(conn, at)) if spend else [])]}
    asked = [["Ver lo analizado", f"{service.ASK}seen:{before.isoformat()}"]]
    buttons = [*(row for row in payload.get("buttons", ()) if row != asked)]
    if any(line.startswith("No hubo picks.") for line in picks):
        buttons.append(asked)
    return compose(whole), {**payload, "buttons": buttons}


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
