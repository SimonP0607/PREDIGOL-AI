"""What the owner's bot answers (UX-603): how things are at that moment, one screen a question, with the same words as the messages it sends by itself.

He asks with a button under a message (``fbi.notify.service.ASK``), with one of the commands Telegram shows beside where he writes, or with the word alone. Everything
is read and nothing changes, but for one thing: until when the bot makes no sound. The readers are the messenger's last count (``fbi.notify.side``), five minutes old at
most: this process may not read them. The long reports are counted by their own modules and said in his words (``fbi.notify.reports``)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.notify import morning, picks_day, reports, service, side, week, words

log = structlog.get_logger(__name__)

HUSH: Final = timedelta(hours=2)


@dataclass(frozen=True, slots=True)
class Answer:
    title: str
    body: str
    buttons: service.Buttons = ()
    bold: tuple[str, ...] = ()


def ask(label: str, what: str) -> list[str]:
    return [label, f"{service.ASK}{what}"]


BACK: Final = [ask("↩ Menú", "menu")]
MENU: Final[tuple[tuple[tuple[str, str], ...], ...]] = (
    (("☀️ Hoy", "today"), ("🎯 Picks", "picks")), (("👥 Lectores", "readers"), ("⚙️ Sistema", "system")), (("💵 Gasto", "spend"), ("📊 Semana", "week")))
COMMANDS: Final[tuple[tuple[str, str, str], ...]] = (
    ("hoy", "today", "Tu día, como va ahora"), ("picks", "picks", "Los picks de hoy"), ("lectores", "readers", "Cómo van tus lectores"),
    ("sistema", "system", "Si todo funciona"), ("gasto", "spend", "Lo que va del mes"), ("semana", "week", "Esta semana, hasta hoy"),
    ("silencio", "hush", "No sonar por 2 horas"), ("menu", "menu", "Todo lo que puedes ver"))
"""What Telegram shows beside where he writes: the command, what it asks and what it says of itself."""
WORDS: Final[Mapping[str, str]] = {**{word: what for word, what, _ in COMMANDS}, "start": "menu", "dia": "today", "pick": "picks", "lector": "readers", "pagos": "readers",
                                   "estado": "system", "fallas": "system", "ia": "spend", "dinero": "spend", "parlays": "parlays", "unidades": "stakes",
                                   "busquedas": "searches", "competiciones": "competitions"}
UNKNOWN: Final = "Eso no lo sé contestar. Toca lo que quieras ver."


def heard(text: str) -> str:
    """What a message asks: the first word of it the bot knows, whatever its accents and capitals; ``unknown`` if none."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return next((WORDS[w] for w in re.findall(r"[a-z]+", plain) if w in WORDS), "unknown")


# ── the answers ──────────────────────────────────────────────────────────────────────────────────────────────────────────


def _menu(conn: psycopg.Connection[Any], at: datetime, lead: str = "¿Qué quieres ver?") -> Answer:
    until = side.quiet_until(conn, at=at)
    rows = [[ask(label, what) for label, what in row] for row in MENU]
    rows.append([ask("🔕 No sonar por 2 horas", "hush")] if until is None else [ask("🔔 Volver a sonar", "sound")])
    return Answer(lead, "" if until is None else words.sentence(f"Callado hasta {words.the_hour(until)}"), rows)


def _today(conn: psycopg.Connection[Any], at: datetime, spend: service.Spend | None) -> Answer:
    """His day as it goes: what waits for him, today's matches and picks, and how PrediGol is."""
    day = at.astimezone(words.ZONE).date()
    kept = side.read(conn, "readers", at=at)
    readers = {} if kept is None else kept.payload
    found, seen = picks_day.picks(conn, day), picks_day.matches(conn, day, at=at)
    today = [f"{words.n(seen.priced, 'partido', 'partidos')} con cuotas, {seen.read} analizados"] if seen.priced else ["No hay partidos con cuotas"]
    today.append(morning.picks_word(found) if found.given else "Todavía no hay picks")
    parts = {"needs": readers.get("needs", ()), "today": [*today, *readers.get("today", ()), *readers.get("came", ())], "system": _state(conn, at, spend)}
    buttons = [*readers.get("buttons", ()), [ask("Ver los picks", "picks"), ask("Ver lo analizado", f"seen:{day.isoformat()}")], BACK]
    return Answer("☀️ Tu día, ahora", morning.compose(parts), buttons, tuple(morning.HEADINGS.values()))


def _state(conn: psycopg.Connection[Any], at: datetime, spend: service.Spend | None = None) -> list[str]:
    lines = [*morning.health(conn, at), *morning.server(conn, at)]
    return [" ".join(lines), *(spend(conn, at) if spend is not None else ())]


def _picks(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    day = at.astimezone(words.ZONE).date()
    now_ = picks_day.told(conn, day, at=at)
    if now_ is not None:
        return Answer(f"🎯 {now_.title}", now_.body, [*now_.payload["buttons"], BACK], tuple(now_.payload["bold"]))
    seen = picks_day.matches(conn, day, at=at)
    body = "Hoy todavía no hay picks." + (f"\n\n{seen.gave_words()}" if seen.read else "") + (f" {seen.why()[:1].upper()}{seen.why()[1:]}." if seen.lacks else "")
    near = "" if seen.near is None else f"\n\nEl que más cerca está: {seen.near.text(now=True)}."
    return Answer("🎯 Picks", body + near, [[ask("Ver lo analizado", f"seen:{day.isoformat()}")], BACK])


def _readers(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    kept = side.read(conn, "readers", at=at)
    if kept is None:
        return Answer("👥 Lectores", "Ahora mismo no puedo leerlo: «Correos y avisos a los lectores» no responde.", [service.STATE_BUTTON[0], BACK])
    return Answer("👥 Lectores, ahora", "\n".join(f"• {line}" for line in kept.payload["now"]), [*kept.payload.get("now_buttons", ()), BACK])


FAILING_NOW: Final = "Falla ahora"
UPDATED_SQL: Final = "SELECT code_version, started_at FROM raw.worker_heartbeats ORDER BY last_beat_at DESC LIMIT 1"


def _system(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    with conn.cursor(row_factory=dict_row) as cur:
        failing = [r for r in cur.execute(service.REPEATED_FAILURES_SQL, (at,)).fetchall() if r["job_type"] != service.JOURNEY]
        last = cur.execute(UPDATED_SQL).fetchone()
    kept = side.read(conn, "server", at=at)
    lines = ["Todo funciona."] if not failing else [FAILING_NOW, *(f"• {service.task_name(str(r['job_type']))}, desde {words.when(r['since'], at)}" for r in failing)]
    rest = [*morning.server(conn, at), *([] if kept is None else [f"{x}." for x in week.server_lines(kept.payload, when="En los últimos 7 días:")]),
            *([f"PrediGol se actualizó por última vez {_ago(last['started_at'], at)}"] if last else [])]
    body = "\n".join(lines) + (f"\n\n{words.TELL_PM}" if failing else "") + ("\n\n" + "\n".join(words.sentence(x) for x in rest) if rest else "")
    return Answer("⚙️ Sistema", body, [[*service.STATE_BUTTON[0], ask("Competiciones por revisar", "competitions")], BACK], (FAILING_NOW, words.DO_HEAD))


def _ago(then: datetime, at: datetime) -> str:
    """«hoy a las 2:10 p. m.», «ayer a las …», «el 28 de diciembre a las …»."""
    said = words.when(then, at)
    return f"hoy a {said}" if said.startswith("la") else said


def _spend(conn: psycopg.Connection[Any], at: datetime, spend: service.Spend | None) -> Answer:
    from fbi.ai import budget_v3
    from fbi.ai.config import AiSettings

    lines = [] if spend is None else spend(conn, at)
    exa = budget_v3.exa_budget(conn, at=at, settings=AiSettings.from_env())
    if exa.envelope > 0:
        lines.append(f"Búsquedas: {words.dollars(exa.spent_month)} de {words.dollars(exa.envelope)}. Hoy, {words.dollars(exa.spent_today)}")
    return Answer("💵 Gasto del mes", "\n".join(f"• {x}" for x in lines) or "Todavía no hay gasto este mes.",
                  [[ask("Búsquedas de ayer", "searches"), *service.SPEND_BUTTON[0]], BACK])


def _week(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    """This week up to now; last week's is the message of Monday."""
    today = at.astimezone(words.ZONE).date()
    first = today - timedelta(days=today.weekday())
    kept = side.read(conn, "readers", at=at)
    whole = {"readers": [] if kept is None else kept.payload.get("week", ()), "picks": week.picks_of(conn, first, today), "parlays": week.parlays_of(conn, first, today, at),
             "system": week.system_of(conn, first, at)}
    return Answer("📊 Esta semana, hasta hoy", week.compose(first, today, whole), [*week.buttons(first), BACK], tuple(week.HEADINGS.values()))


def _seen(conn: psycopg.Connection[Any], day: date, at: datetime) -> Answer:
    """What was read of a day's matches: why the ones without a pick gave none, and the ones that came closest."""
    seen, near = picks_day.matches(conn, day, at=at), picks_day.closest(conn, day)
    today = at.astimezone(words.ZONE).date()
    title = f"🔎 Lo analizado {'hoy' if day == today else 'ayer' if day == today - timedelta(days=1) else f'el {words.day(day)}'}"
    if not seen.read:
        return Answer(title, "No se analizó ningún partido con cuotas.", [BACK])
    blocks = [seen.gave_words()]
    if seen.lacks:
        blocks.append("\n".join(["De los que no", *(f"• {seen.lacks[k]} {one if seen.lacks[k] == 1 else many}" for k, (one, many) in picks_day.LACKS.items() if seen.lacks[k])]))
    if near:
        blocks.append("\n".join(["Los que más cerca estuvieron", *(f"• {x.text()}" for x in near)]))
    return Answer(title, "\n\n".join(blocks), [[ask("Las búsquedas de ayer", "searches")], BACK], ("De los que no", "Los que más cerca estuvieron"))


def _parlays(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    from fbi.ops import owner_parlays

    owner = owner_parlays.owner_id()
    if owner is None:
        return Answer("Tus parlays", "Falta decirle a PrediGol cuál es tu cuenta. Avísale a Seguridad.", [BACK])
    made = owner_parlays.report(owner_parlays.load(conn, owner, until=at), at=at)
    return Answer(made.title, made.body, [BACK])


def _stakes(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    from fbi.ops import owner_stakes

    lines, (first, last) = owner_stakes.load(conn, until=at.astimezone(words.ZONE).date()), week.before(at)
    return Answer("Unidades de prueba", reports.stakes(lines, first, last), [BACK],
                  (words.week_words(first, last), "Picks, desde el principio", "Parlays, desde el principio"))


def _searches(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    from fbi.ai import exa_cuts

    return Answer("🔎 Las búsquedas de ayer", reports.searches(exa_cuts.day_report(conn, day=exa_cuts.yesterday(at), at=at)), [BACK], (reports.NOT_SEARCHED, reports.NOT_AGAIN))


def _cut(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    from fbi.ai import exa_cuts
    from fbi.ai.config import AiSettings

    notice = exa_cuts.cut_notice(conn, at=at, settings=AiSettings.from_env())
    return Answer("🔎 Las búsquedas de hoy", "Hoy hay cupo." if notice is None else reports.cut_matches(notice), [BACK], ("Se analizan sin noticias nuevas",))


def _competitions(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    from fbi.ai import competition_watch

    items = competition_watch.watch_items(conn, at=at)
    return Answer("🏆 Competiciones por revisar", "Ahora mismo no se puede leer." if items is None else reports.competitions(items), [BACK])


def _hush(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    until = at + HUSH
    side.keep(conn, "quiet", {"until": until.isoformat()}, at=at)
    return Answer("🔕 Listo", f"No sueno hasta {words.the_hour(until)} Los mensajes te llegan igual, callados. Si PrediGol no abre, sí sueno.", [[ask("🔔 Volver a sonar", "sound")], BACK])


def _sound(conn: psycopg.Connection[Any], at: datetime) -> Answer:
    side.keep(conn, "quiet", {"until": at.isoformat()}, at=at)
    return Answer("🔔 Listo", "Vuelvo a sonar cuando algo te necesite.", [BACK])


def answer(conn: psycopg.Connection[Any], what: str, *, at: datetime, spend: service.Spend | None = None) -> Answer:
    """The answer to what a button or a word asked. One that cannot be read says so: a silence would look like the bot is broken."""
    name, _, more = what.partition(":")
    say: dict[str, Callable[[], Answer]] = {
        "menu": lambda: _menu(conn, at), "unknown": lambda: _menu(conn, at, UNKNOWN), "today": lambda: _today(conn, at, spend), "picks": lambda: _picks(conn, at),
        "readers": lambda: _readers(conn, at), "system": lambda: _system(conn, at), "spend": lambda: _spend(conn, at, spend), "week": lambda: _week(conn, at),
        "seen": lambda: _seen(conn, _day(more, at), at), "parlays": lambda: _parlays(conn, at), "stakes": lambda: _stakes(conn, at),
        "searches": lambda: _searches(conn, at), "cut": lambda: _cut(conn, at), "competitions": lambda: _competitions(conn, at), "hush": lambda: _hush(conn, at),
        "sound": lambda: _sound(conn, at)}
    try:
        with conn.transaction():
            return say.get(name, say["unknown"])()
    except Exception as exc:
        log.error("menu.failed", what=name, error=type(exc).__name__)
        return Answer("No pude leerlo", "Algo no respondió. Inténtalo en un minuto; si sigue igual, avísale a PM.", [service.STATE_BUTTON[0], BACK])


def _day(said: str, at: datetime) -> date:
    try:
        return date.fromisoformat(said)
    except ValueError:
        return at.astimezone(words.ZONE).date()
