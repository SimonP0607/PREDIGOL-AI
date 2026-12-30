"""The owner's week (UX-603): one message on Mondays at five past seven, where four reports of the system arrived one after another before a quarter past eight.

As the morning's, two processes write it: the messenger counts the readers of the seven days before (``fbi.messaging.notices.week``) and the worker adds the
rest as it sends it - how the picks ended, his own parlays in two lines, how the server has been and what the AI cost. The reports themselves are not lost: a button
asks the bot for each (``fbi.notify.menu``), whole and as their own modules write them.

The worker's half reads what the messenger may not; nothing here writes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import tuple_row

from fbi.notify import service, side, words

log = structlog.get_logger(__name__)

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


def buttons(first: date) -> list[list[list[str]]]:
    return [[["Mis parlays, completo", f"{service.ASK}parlays"]], [["Unidades de prueba", f"{service.ASK}stakes"]], [["Ver la semana en la consola", "/admin/analytics"]]]


def compose(first: date, last: date, parts: Mapping[str, Sequence[str]]) -> str:
    return "\n\n".join([words.week_words(first, last), *("\n".join([title, *(f"• {line}" for line in parts[part])]) for part, title in HEADINGS.items() if parts.get(part))])


def picks_lines(days: Sequence[Any]) -> list[str]:
    """«12: 7 ganados, 4 perdidos y 1 devuelto», «+1,84 unidades», with one unit each at the price it was given."""
    from fbi.notify import picks_day

    given = [p for d in days for p in d.given]
    if not given:
        return ["No hubo picks"]
    every = picks_day.Picks(tuple(given))
    gain = sum((_unit(p) for p in given if p.ended), Decimal(0))
    evaluation = " en evaluación" if all(d.evaluation for d in days if d.given) else ""
    return [f"{len(given)}{evaluation}: {every.ways()}", *([words.units(gain)] if any(p.ended for p in given) else [])]


def _unit(p: Any) -> Decimal:
    """What a unit on a pick gave: the price less the unit, half of it when half came back, nothing for one returned."""
    gain = {"WIN": p.odds - 1, "HALF_WIN": (p.odds - 1) / 2, "HALF_LOSS": Decimal("-0.5"), "LOSS": Decimal(-1)}
    return Decimal(gain.get(str(p.ended), 0))


def picks_of(conn: psycopg.Connection[Any], first: date, last: date) -> list[str]:
    from fbi.notify import picks_day

    return picks_lines([picks_day.picks(conn, first + timedelta(days=i)) for i in range((last - first).days + 1)])


def parlay_lines(parlays: Sequence[Any], first: date, last: date) -> list[str]:
    """The owner's own, made in the week: «4: 1 ganado y 3 perdidos» with their units, «2 se cayeron por una sola selección»."""
    made = [p for p in parlays if first <= p.created_at.astimezone(words.ZONE).date() <= last]
    if not made:
        return ["No hiciste ninguno"]
    how = Counter("WON" if p.status in ("WON", "PARTIAL_VOID") else p.status if p.status in ("LOST", "VOID") else "OPEN" for p in made)
    ways = [words.n(how[k], one, many) for k, one, many in (("WON", "ganado", "ganados"), ("LOST", "perdido", "perdidos"), ("VOID", "anulado", "anulados"),
                                                            ("OPEN", "por terminar", "por terminar")) if how[k]]
    units = sum((p.units for p in made if p.units is not None), Decimal(0))
    missed = [sum(leg.status in ("LOSS", "HALF_LOSS") for leg in p.legs) for p in made if p.status == "LOST"]
    by_one = missed.count(1)
    return [f"{len(made)}: {words.listed(ways)}" + (f", {words.units(units)}" if how["WON"] or how["LOST"] else ""),
            *([f"{words.n(by_one, 'se cayó', 'se cayeron')} por una sola selección"] if by_one else [])]


def parlays_of(conn: psycopg.Connection[Any], first: date, last: date, at: datetime) -> list[str]:
    from fbi.ops import owner_parlays

    owner = owner_parlays.owner_id()
    return [] if owner is None else parlay_lines(owner_parlays.load(conn, owner, until=at), first, last)


def server_lines(kept: Mapping[str, Any], *, when: str = "") -> list[str]:
    """«2 fallas, la más larga de 14 minutos. Ninguna sigue abierta», «Disco al 61 %: alcanza hasta marzo»: from what the server leaves. ``when``: of what days the
    failures are, where the message does not say it."""
    lines = []
    if (faults := kept.get("faults")) is not None:
        still = int(kept.get("open") or 0)
        longest = f", la más larga de {words.lasted(timedelta(minutes=int(kept['longest_min'])))}" if faults and kept.get("longest_min") else ""
        said = "ninguna falla" if not faults else f"{words.n(int(faults), 'falla', 'fallas')}{longest}. {'Ninguna sigue abierta' if not still else f'{still} sin resolver'}"
        lines.append(f"{when} {said}" if when else said[:1].upper() + said[1:])
    if (disk := kept.get("disk_pct")) is not None:
        until = kept.get("disk_until")
        lines.append(f"Disco al {int(disk)} %" + (f": alcanza hasta {_until(date.fromisoformat(str(until)))}" if until else ""))
    return lines


def _until(d: date) -> str:
    return f"{words.MONTHS[d.month - 1]}{'' if d.year == datetime.now(words.ZONE).year else f' de {d.year}'}"


def system_of(conn: psycopg.Connection[Any], first: date, at: datetime) -> list[str]:
    from fbi.ai import budget_v3

    kept = side.read(conn, "server", at=at)
    start = datetime.combine(first, time(), tzinfo=words.ZONE)
    cost = sum(budget_v3.costs_by_day(conn, "production", start, start + timedelta(days=7)).values(), Decimal(0))
    return [*([] if kept is None else server_lines(kept.payload)), *([f"IA: {words.dollars(cost)} en la semana"] if cost else [])]


def finish(conn: psycopg.Connection[Any], payload: Mapping[str, Any], *, at: datetime) -> tuple[str, dict[str, Any]]:
    """The whole text, with the worker's half added; a part that cannot be read is left out and said in the log."""
    first, last = (date.fromisoformat(x) for x in payload["week"])

    def read(name: str, what: Callable[[], list[str]]) -> list[str]:
        try:
            with conn.transaction():
                return what()
        except Exception as exc:
            log.error("week.part_failed", part=name, error=type(exc).__name__)
            return []

    whole = {"readers": payload["parts"].get("readers", ()), "picks": read("picks", lambda: picks_of(conn, first, last)),
             "parlays": read("parlays", lambda: parlays_of(conn, first, last, at)), "system": read("system", lambda: system_of(conn, first, at))}
    return compose(first, last, whole), {**payload, "buttons": buttons(first), "bold": list(HEADINGS.values())}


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
