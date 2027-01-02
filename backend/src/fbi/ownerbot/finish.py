"""The worker's half of the owner's two messages (UX-536, UX-603), added as they are sent.

The morning's (``fbi.notify.morning``): how many matches were read yesterday and what they gave, how the picks ended or why there were none, today's
matches, whether something is failing, last night's copy and what the AI has cost. The week's (``fbi.notify.week``): how the picks ended, his own parlays in
two lines, how the server has been and what the AI cost.

The messenger's half stays as it left it. A part that cannot be read is left out and said in the log, never a reason to be left without the message; and one
the channel does not take is finished again, with the news of then, on the next run. Nothing here writes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.ai import budget_v3, competition_watch, user_budget
from fbi.notify import coherence, service, side, words
from fbi.notify import morning as the_morning
from fbi.notify import week as the_week
from fbi.notify.words import listed, n
from fbi.ops import owner_parlays
from fbi.ownerbot import picks_day, reports

log = structlog.get_logger(__name__)


def _read(conn: psycopg.Connection[Any], name: str, what: Callable[[], list[str]]) -> list[str]:
    """One part, in a savepoint of its own: what cannot be read is left out, and neither the message nor the others are lost with it."""
    try:
        with conn.transaction():
            return what()
    except Exception as exc:
        log.error("owner_message.part_failed", part=name, error=type(exc).__name__)
        return []


# ── the morning ──────────────────────────────────────────────────────────────────────────────────────────────────────────


def picks_word(found: picks_day.Picks) -> str:
    """«3 picks: 2 ganados y 1 perdido», «1 pick, en evaluación: ganado»."""
    ways = found.ways()
    return f"{n(len(found.given), 'pick', 'picks')}{', en evaluación' if found.evaluation else ''}: {ways[2:] if len(found.given) == 1 else ways}"


NO_PICKS: Final = "No hubo picks."


def picks_lines(found: picks_day.Picks, seen: picks_day.Matches) -> list[str]:
    """How many matches were read and what they gave: how the picks ended or, on a day without them, what the matches lacked and which came closest."""
    lines = [f"Se {'analizó' if seen.read == 1 else 'analizaron'} {n(seen.read, 'partido', 'partidos')}, de los {seen.priced} con cuotas"] if seen.read else []
    if found.given:
        return [*lines, picks_word(found)]
    if not seen.lacks:
        return [*lines, "No hubo picks"]
    return [f"{NO_PICKS} De {n(seen.read, 'partido analizado', 'partidos analizados')}, {seen.why()}", *([] if seen.near is None else [f"El que más cerca estuvo: {seen.near.text()}"])]


def _picks(conn: psycopg.Connection[Any], day: date, at: datetime) -> list[str]:
    return picks_lines(picks_day.picks(conn, day, at=at), picks_day.matches(conn, day, at=at))


def _matches(conn: psycopg.Connection[Any], day: date, at: datetime) -> list[str]:
    """What the day brings: how many matches have a price and when the first is."""
    seen = picks_day.matches(conn, day, at=at)
    return [] if seen.first is None else [f"{n(seen.priced, 'partido', 'partidos')} con cuotas. El primero, a {words.the_hour(seen.first)}"]


def _readings(conn: psycopg.Connection[Any], at: datetime) -> list[str]:
    """How many regulations have to be read from today on: the owner asked on 21 Dec 2026 to be told of each one from its day. Which ones, behind a button."""
    due = reports.planned(competition_watch.watch_items(conn, at=at) or ())
    return [f"Intelligence tiene {n(len(due), 'reglamento', 'reglamentos')} por leer"] if due else []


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


def morning(conn: psycopg.Connection[Any], payload: Mapping[str, Any], at: datetime) -> tuple[str, dict[str, Any]]:
    """The whole text, with PrediGol's side added, and what the message carries."""
    parts: the_morning.Parts = payload["parts"]
    day = date.fromisoformat(payload["day"])
    before = day - timedelta(days=1)
    picks = _read(conn, "picks", lambda: _picks(conn, before, at))
    state = " ".join([*_read(conn, "health", lambda: health(conn, at)), *_read(conn, "server", lambda: server(conn, at))])
    due = _read(conn, "readings", lambda: _readings(conn, at))
    whole = {"needs": parts.get("needs", ()), "yesterday": [*picks, *parts.get("yesterday", ())],
             "today": [*_read(conn, "matches", lambda: _matches(conn, day, at)), *parts.get("today", ()), *due],
             "system": [*([state] if state else []), *_read(conn, "coherence", lambda: coherence.morning_line(conn, before)),
                        *_read(conn, "spend", lambda: user_budget.month_lines(conn, at))]}
    asked, which = [["Ver lo analizado", f"{service.ASK}seen:{before.isoformat()}"]], [["Ver los reglamentos", f"{service.ASK}competitions"]]
    buttons = [*(row for row in payload.get("buttons", ()) if row not in (asked, which))]
    if any(line.startswith(NO_PICKS) for line in picks):
        buttons.append(asked)
    if due:
        buttons.append(which)
    return the_morning.compose(whole), {**payload, "buttons": buttons}


# ── the week ─────────────────────────────────────────────────────────────────────────────────────────────────────────────


def week_buttons() -> list[list[list[str]]]:
    return [[["Mis parlays, completo", f"{service.ASK}parlays"]], [["Unidades de prueba", f"{service.ASK}stakes"]], [["Ver la semana en la consola", "/admin/analytics"]]]


def week_picks(days: Sequence[picks_day.Picks]) -> list[str]:
    """«12: 7 ganados, 4 perdidos y 1 devuelto», «+1,84 unidades», with one unit each at the price it was given."""
    given = [p for d in days for p in d.given]
    if not given:
        return ["No hubo picks"]
    gain = sum((_unit(p) for p in given if p.ended), Decimal(0))
    evaluation = " en evaluación" if all(d.evaluation for d in days if d.given) else ""
    return [f"{len(given)}{evaluation}: {picks_day.Picks(tuple(given)).ways()}", *([words.units(gain)] if any(p.ended for p in given) else [])]


def _unit(p: picks_day.Pick) -> Decimal:
    """What a unit on a pick gave: the price less the unit, half of it when half came back, nothing for one returned."""
    won = (p.odds or Decimal(1)) - 1
    gain = {"WIN": won, "HALF_WIN": won / 2, "HALF_LOSS": Decimal("-0.5"), "LOSS": Decimal(-1)}
    return Decimal(gain.get(str(p.ended), 0))


def picks_of(conn: psycopg.Connection[Any], first: date, last: date, at: datetime) -> list[str]:
    return week_picks([picks_day.picks(conn, first + timedelta(days=i), at=at) for i in range((last - first).days + 1)])


def parlay_lines(parlays: Sequence[owner_parlays.Parlay], first: date, last: date) -> list[str]:
    """The owner's own, made in the week: «4: 1 ganado y 3 perdidos» with their units, «2 se cayeron por una sola selección»."""
    made = [p for p in parlays if first <= p.created_at.astimezone(words.ZONE).date() <= last]
    if not made:
        return ["No hiciste ninguno"]
    how = Counter("WON" if p.status in ("WON", "PARTIAL_VOID") else p.status if p.status in ("LOST", "VOID") else "OPEN" for p in made)
    ways = [n(how[k], one, many) for k, one, many in (("WON", "ganado", "ganados"), ("LOST", "perdido", "perdidos"), ("VOID", "anulado", "anulados"),
                                                      ("OPEN", "por terminar", "por terminar")) if how[k]]
    units = sum((p.profit_units for p in made if p.profit_units is not None), Decimal(0))
    missed = [sum(leg.status in ("LOSS", "HALF_LOSS") for leg in p.legs) for p in made if p.status == "LOST"]
    by_one = missed.count(1)
    return [f"{len(made)}: {listed(ways)}" + (f", {words.units(units)}" if how["WON"] or how["LOST"] else ""),
            *([f"{n(by_one, 'se cayó', 'se cayeron')} por una sola selección"] if by_one else [])]


def parlays_of(conn: psycopg.Connection[Any], first: date, last: date, at: datetime) -> list[str]:
    owner = owner_parlays.owner_id()
    return [] if owner is None else parlay_lines(owner_parlays.load(conn, owner, until=at), first, last)


def server_lines(kept: Mapping[str, Any], *, when: str = "") -> list[str]:
    """«2 fallas, la más larga de 14 minutos. Ninguna sigue abierta», «Disco al 61 %: alcanza hasta marzo»: from what the server leaves. ``when``: of what days the
    failures are, where the message does not say it."""
    lines = []
    if (faults := kept.get("faults")) is not None:
        still = int(kept.get("open") or 0)
        longest = f", la más larga de {words.lasted(timedelta(minutes=int(kept['longest_min'])))}" if faults and kept.get("longest_min") else ""
        said = "ninguna falla" if not faults else f"{n(int(faults), 'falla', 'fallas')}{longest}. {'Ninguna sigue abierta' if not still else f'{still} sin resolver'}"
        lines.append(f"{when} {said}" if when else said[:1].upper() + said[1:])
    if (disk := kept.get("disk_pct")) is not None:
        until = kept.get("disk_until")
        lines.append(f"Disco al {int(disk)} %" + (f": alcanza hasta {_until(date.fromisoformat(str(until)))}" if until else ""))
    return lines


def _until(d: date) -> str:
    return f"{words.MONTHS[d.month - 1]}{'' if d.year == datetime.now(words.ZONE).year else f' de {d.year}'}"


def system_of(conn: psycopg.Connection[Any], first: date, at: datetime) -> list[str]:
    kept = side.read(conn, "server", at=at)
    start = datetime.combine(first, time(), tzinfo=words.ZONE)
    cost = sum(budget_v3.costs_by_day(conn, "production", start, start + timedelta(days=7)).values(), Decimal(0))
    return [*([] if kept is None else server_lines(kept.payload)), *([f"IA: {words.dollars(cost)} en la semana"] if cost else [])]


def week(conn: psycopg.Connection[Any], payload: Mapping[str, Any], at: datetime) -> tuple[str, dict[str, Any]]:
    """The whole text, with the worker's half added, and what the message carries."""
    first, last = (date.fromisoformat(x) for x in payload["week"])
    whole = {"readers": payload["parts"].get("readers", ()), "picks": _read(conn, "week_picks", lambda: picks_of(conn, first, last, at)),
             "parlays": _read(conn, "week_parlays", lambda: parlays_of(conn, first, last, at)), "system": _read(conn, "week_system", lambda: system_of(conn, first, at))}
    return the_week.compose(first, last, whole), {**payload, "buttons": week_buttons(), "bold": list(the_week.HEADINGS.values())}
