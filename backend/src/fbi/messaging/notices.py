"""The owner's notices about the readers' side (plan UX, A5; UX-536, UX-603): counts and a button to the console, never a reader's
address, alias or words (``tests/integration/test_messaging.py`` writes distinctive ones and looks for them).

The messenger drafts them every cycle into ``audit.notifications`` (its role may insert there); the worker's
notifier sends every queued row to the owner's channel, as it does with its own (fbi.notify.service). A notice is
keyed so that drafting it again is free. At once, what needs him now:

    ticket_new        what a reader wrote from the help since the last notice, with what he was          - per newest one
                      promised (section 32: a privacy request and its legal deadline); and what was
                      asked to the readers' bot (UX-537) that is not in the owner's chat with it (UX-564)
    outbox_failing    messages that failed in 24 h, or waiting over an hour while sending is on           - once a day (UTC)
                      (also: sending switched on without a provider)
    synthetic_failed  the synthetic journey failed twice in a row or more                                 - once per streak
                      and, when it passes again, that it does, written over the first                     - once per notice
    release           what is new for the readers since the last time, without a sound                    - once per entry

Once a morning (Bogotá, for 07:00), in one message (``lifecycle_daily``) that the notifier completes with PrediGol's
side (fbi.notify.morning): the payments to confirm, the support tickets waiting, the privacy requests within 3 business
days of their legal deadline or past it, the readers at risk and the invitations nobody used; who came in yesterday; and
whose membership ends today. Once a week, on Mondays for 07:05, the readers' week (``week``; fbi.notify.week).

And every cycle, over the one before, how the readers are now (``side``, ``audit.owner_side``): what the owner's bot answers
when he asks, because the worker it lives in may not read them.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row

from fbi.customer import events, lifecycle, membership, support, telegram, updates, workdays
from fbi.customer.privacy import bogota_today
from fbi.notify import morning as summary
from fbi.notify import side, words
from fbi.notify import week as weekly
from fbi.notify.service import DO, STATE_BUTTON, Draft, button, technical
from fbi.notify.words import listed
from fbi.notify.words import n as _n

log = structlog.get_logger(__name__)

DUE_WITHIN_BUSINESS_DAYS = 3
MORNING: Final = time(7, 0)
"""The morning's message is for the morning in Bogotá: «each morning the day's count» (section 22)."""
AHEAD: Final = timedelta(minutes=6)
"""It is written a cycle earlier, so that it is there at its hour (``not_before``)."""
STUCK_AFTER = timedelta(hours=1)
ON_ITS_WAY = timedelta(minutes=2)
"""How long a question to the readers' bot may take to be in the owner's chat before he is told here."""
SYNTHETIC_STREAK = 2
ABOUT_DATA: Final[Mapping[str, str]] = {"privacy_query": "Un lector pregunta por sus datos", "privacy_claim": "Un lector reclama por sus datos",
                                        "privacy_deletion": "Un lector pide borrar sus datos"}
ABOUT: Final[Mapping[str, str]] = {"access": "No puede entrar a su cuenta", "account": "Es sobre su cuenta o su membresía", "technical": "Es sobre un error técnico",
                                   "wrong_data": "Es sobre un dato incorrecto", "suggestion": "Es una sugerencia", "complaint": "Es un reclamo"}
"""What a question is about, by the topic its reader chose: never a word of it."""
RELEASE_WORDS: Final = frozenset({"new", "improvement", "fix"})
"""The entries of Novedades that say something is new; a notice to the readers is not told to who wrote it."""


def _day(value: date) -> str:
    return words.day(value)


def _by(due: datetime, at: datetime) -> str:
    """«hoy antes de las 8:00 p. m.», «mañana antes del mediodía», «el lunes antes del mediodía», «hoy mismo»."""
    local, away = due.astimezone(words.ZONE), (due.astimezone(words.ZONE).date() - at.astimezone(words.ZONE).date()).days
    if local.time() == support.SAME_DAY_BY:
        return "hoy mismo" if away <= 0 else "mañana mismo"
    which = "hoy" if away <= 0 else "mañana" if away == 1 else f"el {words.DAYS[local.weekday()]}"
    return f"{which} antes {'del mediodía' if local.time() == time(12) else f'de {words.the_hour(due)}'}"


def ticket_new(conn: psycopg.Connection[Any], *, at: datetime) -> list[Draft]:
    """At once: what a reader wrote from the help since the last notice, with when he was promised an answer."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT coalesce(max((payload->>'last_id')::bigint), 0) AS last FROM audit.notifications "
                    "WHERE kind = 'ticket_new'")
        last = int((cur.fetchone() or {"last": 0})["last"])
        cur.execute("SELECT t.id, t.kind, t.category, t.opened_at, coalesce(t.extended_to, t.due_on) AS deadline FROM customer.support_tickets t WHERE t.id > %s AND t.status = 'open' "
                    "AND NOT EXISTS (SELECT 1 FROM customer.ticket_messages m WHERE m.ticket_id = t.id AND m.channel = 'telegram') ORDER BY t.id", (last,))
        rows = cur.fetchall()
    if not rows:
        return []
    newest, one = int(rows[-1]["id"]), rows[0]
    if len(rows) == 1 and one["kind"] != "support":
        title = ABOUT_DATA.get(str(one["kind"]), "Un lector te escribió sobre sus datos")
        body = f"La ley da hasta el {_day(one['deadline'])}." if one["deadline"] else "Está en la consola."
    elif len(rows) == 1:
        urgent = one["category"] in support.URGENT
        title = "Un lector no puede entrar a su cuenta" if urgent else "Un lector escribió"
        due = support.respond_by(str(one["category"]), one["opened_at"])
        body = ("" if urgent else f"{ABOUT.get(str(one['category']), 'Escribió desde la ayuda')}. ") + words.sentence(f"Le prometimos respuesta {_by(due, at)}")
    else:
        title = f"{len(rows)} lectores escribieron"
        said = [ABOUT_DATA.get(str(r["kind"])) or f"{ABOUT.get(str(r['category']), 'Escribió desde la ayuda')}" for r in rows]
        body = "\n".join(f"• {x}" for x in said[:6]) + (f"\n• Y {len(said) - 6} más" if len(said) > 6 else "")
        promised = [support.respond_by(str(r["category"]), r["opened_at"]) for r in rows if r["kind"] == "support"]
        if promised:
            body += "\n\n" + words.sentence(f"Al primero le prometimos respuesta {_by(min(promised), at)}")
    return [Draft("ticket_new", f"ticket_new:{newest}", title, body, {"last_id": newest, "count": len(rows), "buttons": button("Responder", "/admin/support", DO)})]


ASKED_SQL: Final = """
SELECT t.category, max(m.id) AS newest
  FROM customer.support_tickets t
  JOIN customer.ticket_messages m ON m.ticket_id = t.id AND m.author = 'customer' AND m.channel = 'telegram'
 WHERE t.kind = 'support' AND t.status = 'open' AND m.id > coalesce(t.owner_has, 0) AND m.at <= %(until)s
   AND m.id > (SELECT coalesce(max((payload->>'last_message')::bigint), 0) FROM audit.notifications WHERE kind = 'ticket_new')
 GROUP BY t.id, t.category ORDER BY t.id
"""


def asked_by_telegram(conn: psycopg.Connection[Any], *, at: datetime) -> list[Draft]:
    """At once, whatever it is about: what was asked to the readers' bot, where they wait in a chat, and the owner does not have there - he did not link his own, or
    Telegram did not take it (UX-564)."""
    there = telegram.owner_chat(conn) is not None
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(ASKED_SQL, {"until": at - ON_ITS_WAY if there else at}).fetchall()
    if not rows:
        return []
    one = len(rows) == 1
    title = "Un lector te escribió por Telegram" if one else f"{len(rows)} lectores te escribieron por Telegram"
    lines = [("Su mensaje no llegó a tu chat: está en la consola." if one else "Sus mensajes no llegaron a tu chat: están en la consola.")] if there else []
    if one and rows[0]["category"] in support.URGENT:
        lines.append("No puede entrar a su cuenta: respóndele hoy mismo.")
    else:
        lines.append(f"{'Le' if one else 'Les'} prometimos respuesta en menos de 24 horas.")
    newest = max(int(r["newest"]) for r in rows)
    return [Draft("ticket_new", f"ticket_new:telegram:{newest}", title, " ".join(lines),
                  {"last_message": newest, "count": len(rows), "buttons": button("Responder", "/admin/support", DO)})]


def outbox_failing(conn: psycopg.Connection[Any], *, at: datetime, sending: bool, provider: bool) -> list[Draft]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""
            SELECT count(*) FILTER (WHERE status = 'failed' AND updated_at > %s - interval '24 hours') AS failed,
                   count(*) FILTER (WHERE status = 'queued' AND created_at < %s) AS stuck,
                   (SELECT last_error FROM customer.messages_outbox
                     WHERE status IN ('failed', 'queued') AND last_error IS NOT NULL
                     ORDER BY updated_at DESC LIMIT 1) AS last_error
              FROM customer.messages_outbox
             WHERE status IN ('failed', 'queued')
        """, (at, at - STUCK_AFTER))
        row = cur.fetchone() or {"failed": 0, "stuck": 0, "last_error": None}
    failed = int(row["failed"] or 0)
    stuck = int(row["stuck"] or 0) if sending else 0
    lines = []
    if sending and not provider:
        lines.append("El envío está encendido, pero falta conectar el servicio de correo: nada sale.")
    if failed:
        lines.append(f"{_n(failed, 'correo falló', 'correos fallaron')} en las últimas 24 h.")
    if stuck:
        lines.append(f"{_n(stuck, 'correo espera', 'correos esperan')} desde hace más de una hora.")
    if not lines:
        return []
    return [Draft(
        "outbox_failing", f"outbox_failing:{at:%Y-%m-%d}", "Hay correos a los lectores que no salen",
        " ".join(lines) + technical(row["last_error"]),
        {"failed": failed, "stuck": stuck, "provider": provider, "buttons": button("Ver los correos", "/admin/messages")})]


def synthetic_failed(conn: psycopg.Connection[Any], *, at: datetime) -> list[Draft]:
    """The synthetic journey cannot do what a reader does; and, once told, that it can again, written over the message that told it."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id, status, started_at, last_error FROM raw.ingestion_runs "
                    "WHERE job_type = 'synthetic_journey' AND status <> 'running' ORDER BY started_at DESC, id DESC "
                    "LIMIT 50")
        runs = cur.fetchall()
    streak = []
    for run in runs:
        if run["status"] != "failed":
            break
        streak.append(run)
    if len(streak) >= SYNTHETIC_STREAK:
        first, last = streak[-1], streak[0]
        return [Draft(
            "synthetic_failed", f"synthetic_failed:{first['id']}", "PrediGol falla para tus lectores",
            f"{words.sentence(f'Desde {words.when(first["started_at"], at)}')} La visita de prueba no puede entrar, o no ve Inicio, un partido o los picks.\n\n"
            f"{words.TELL_SECURITY}{technical(last['last_error'])}",
            {"runs": len(streak), "first_run_id": int(first["id"]), "since": first["started_at"].isoformat(), "bold": [words.DO_HEAD], "buttons": STATE_BUTTON})]
    if streak or not runs or runs[0]["status"] != "completed":
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT dedup_key, payload FROM audit.notifications WHERE kind = 'synthetic_failed' ORDER BY id DESC LIMIT 1")
        told = cur.fetchone()
    if told is None or told["payload"].get("again"):
        return []
    since = told["payload"].get("since")
    passed = min(r["started_at"] for r in runs if r["status"] == "completed" and (since is None or r["started_at"] > datetime.fromisoformat(since)))
    took = "La visita de prueba volvió a pasar." if since is None else words.sentence(
        f"Falló durante {words.lasted(passed - datetime.fromisoformat(since))}, {words.span(datetime.fromisoformat(since), passed)}")
    return [Draft("synthetic_failed", f"{told['dedup_key']}:again", "PrediGol ya funciona", f"{took}\n\n{words.NOTHING_TO_DO}", {"again": True, "of": told["dedup_key"]})]


# ── the morning's message ─────────────────────────────────────────────────────────────


def _payments(conn: psycopg.Connection[Any]) -> tuple[int, datetime | None]:
    """How many payments wait to be confirmed, and since when the first."""
    row = conn.cursor(row_factory=tuple_row).execute("SELECT count(*), min(created_at) FROM customer.payment_requests WHERE status = 'submitted'").fetchone()
    return (int(row[0]), row[1]) if row else (0, None)


def _support(conn: psycopg.Connection[Any], at: datetime) -> tuple[int, int, datetime | None]:
    """The questions that wait for an answer, how many are late and when the first of the others was promised one."""
    live = [t for t in support.inbox(conn, status="waiting", limit=10_000, words=False) if t.kind == "support"]
    due = [t.respond_by for t in live if t.first_answer_at is None and not t.late(at)]
    return len(live), sum(1 for t in live if t.late(at)), min((d for d in due if d is not None), default=None)


def _privacy(conn: psycopg.Connection[Any], at: datetime) -> tuple[list[date], int]:
    """The legal deadlines that fall within ``DUE_WITHIN_BUSINESS_DAYS``, and how many are past."""
    today = bogota_today(at)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT coalesce(extended_to, due_on) AS deadline FROM customer.support_tickets "
                    "WHERE status = 'open' AND kind LIKE 'privacy\\_%%' AND coalesce(extended_to, due_on) <= %s",
                    (workdays.add_business_days(today, DUE_WITHIN_BUSINESS_DAYS),))
        deadlines = [r["deadline"] for r in cur.fetchall()]
    return sorted(d for d in deadlines if d >= today), sum(1 for d in deadlines if d < today)


def _since(first: datetime, at: datetime) -> str:
    """«desde ayer», «desde el 28 de diciembre»; nothing for one of today."""
    away = (at.astimezone(words.ZONE).date() - first.astimezone(words.ZONE).date()).days
    return "" if away <= 0 else ", desde ayer" if away == 1 else f", desde el {_day(first.astimezone(words.ZONE).date())}"


def _needs(conn: psycopg.Connection[Any], *, at: datetime, today: date) -> tuple[list[str], list[tuple[str, str]], dict[str, int]]:
    """What waits for the owner, the most urgent first: its lines, the button of each and the counts behind them."""
    (paid, paid_since), (asked, late_answers, promised) = _payments(conn), _support(conn, at)
    soon, late = _privacy(conn, at)
    states = lifecycle.counts(conn, day=today) if lifecycle.enabled() else dict.fromkeys(lifecycle.STATES, 0)
    lines: list[str] = []
    buttons: list[tuple[str, str]] = []

    def need(line: str, label: str | None = None, page: str = "") -> None:
        lines.append(line)
        if label is not None and all(page != p for _, p in buttons):
            buttons.append((label, page))

    if paid:
        need(f"{_n(paid, 'pago por confirmar', 'pagos por confirmar')}{_since(paid_since, at) if paid_since else ''}",
             "Confirmar el pago" if paid == 1 else "Confirmar los pagos", "/admin/payments")
    if late:
        need(_n(late, "solicitud de datos sin responder y con el plazo legal vencido", "solicitudes de datos sin responder y con el plazo legal vencido"),
             "Responder la solicitud" if late == 1 else "Responder las solicitudes", "/admin/support")
    if soon:
        need(f"{_n(len(soon), 'solicitud de datos', 'solicitudes de datos')} por responder: el plazo legal termina el {_day(soon[0])}",
             "Responder la solicitud" if len(soon) == 1 else "Responder las solicitudes", "/admin/support")
    if asked:
        more = (": ya pasó la hora prometida" if late_answers == asked else f", {late_answers} fuera de la hora prometida") if late_answers else (
            f": {'le' if asked == 1 else 'a la primera le'} prometimos respuesta {_by(promised, at)}" if promised is not None else "")
        need(f"{_n(asked, 'pregunta de un lector', 'preguntas de lectores')}{more}", "Responder la pregunta" if asked == 1 else "Responder las preguntas", "/admin/support")
    if states["at_risk"]:
        need(_n(states["at_risk"], "lector en riesgo de irse", "lectores en riesgo de irse"), "Ver quién es" if states["at_risk"] == 1 else "Ver quiénes son", "/admin/users?view=at_risk")
    if states["invited"]:
        need(_n(states["invited"], "invitación sin activar", "invitaciones sin activar"))
    return lines, buttons, {"payments": paid, "support": asked, "support_late": late_answers, "privacy_soon": len(soon), "privacy_late": late,
                            "at_risk": states["at_risk"], "expiring": states["expiring"], "invited": states["invited"]}


def _ends(cover: Mapping[str, int]) -> list[str]:
    """What the day brings of the memberships."""
    one = [("ending_today", "Termina la membresía de un lector", "Termina la membresía de {n} lectores"), ("in_grace", "Un lector está en sus 3 días de gracia", "{n} lectores están en sus 3 días de gracia"),
           ("expired_today", "Un lector pasó a acceso limitado", "{n} lectores pasaron a acceso limitado"), ("will_not_renew", "Un lector avisó que no renueva", "{n} lectores avisaron que no renuevan")]
    return [(first if cover[k] == 1 else many.format(n=cover[k])) for k, first, many in one if cover[k]]


def _came(conn: psycopg.Connection[Any], day: date) -> list[str]:
    """Who came in and how many are new: numbers of the day, never who."""
    start, end = events.day_bounds(day)
    row = conn.cursor(row_factory=tuple_row).execute(
        "SELECT (SELECT count(*) FROM customer.activity_daily WHERE day = %s), "
        "(SELECT count(*) FROM auth.users WHERE role = 'USER' AND status IN ('active', 'invited') AND created_at >= %s AND created_at < %s)",
        (day, start, end)).fetchone()
    came, new = (int(row[0]), int(row[1])) if row else (0, 0)
    fresh = _n(new, "cuenta nueva", "cuentas nuevas")
    if events.mode() == "off":
        return [fresh] if new else []
    return [("No entró ningún lector" if not came else "Entró 1 lector" if came == 1 else f"Entraron {came} lectores") + (f", y hay {fresh}" if new else "")]


def _buttons(found: Sequence[tuple[str, str]], most: int = 2) -> list[list[list[str]]]:
    """One a row, the most urgent green."""
    return [[[label, page, *([DO] if i == 0 else [])]] for i, (label, page) in enumerate(found[:most])]


def morning(conn: psycopg.Connection[Any], *, at: datetime) -> list[Draft]:
    """The owner's morning (UX-536): the readers' half. It is written every morning, also when nothing waits: that nothing does is what he wants to
    read, and a morning without a message then means that something is wrong."""
    local = at.astimezone(events.BOGOTA)
    today = local.date()
    hour = datetime.combine(today, MORNING, tzinfo=words.ZONE)
    if at < hour - AHEAD or local.time() >= summary.UNTIL:
        return []
    with conn.cursor(row_factory=tuple_row) as cur:
        if cur.execute("SELECT 1 FROM audit.notifications WHERE dedup_key = %s", (summary.key(today),)).fetchone():
            return []
        owner = cur.execute("SELECT display_name FROM auth.users WHERE role = 'SUPER_ADMIN' AND status = 'active' ORDER BY id LIMIT 1").fetchone()
    lines, buttons, counts = _needs(conn, at=at, today=today)
    cover = membership.owner_counts(conn, at=at, today_bounds=events.day_bounds(today))
    parts = {"needs": lines, "yesterday": _came(conn, today - timedelta(days=1)), "today": _ends(cover)}
    return [Draft(summary.KIND, summary.key(today), summary.greeting(str(owner[0]).split()[0] if owner else None), summary.compose(parts),
                  {"day": today.isoformat(), "parts": parts, "buttons": [*_buttons(buttons), [list(summary.CONSOLE)]], "counts": {**counts, **cover},
                   "not_before": hour.isoformat()})]


# ── his week, what is new and how the readers are now ─────────────────────────────────


def _week_lines(conn: psycopg.Connection[Any], first: date, last: date, *, compared: bool = True) -> list[str]:
    """The readers of some days, Monday first: how many came, who is new, who renewed and who did not go on, and what was paid."""
    start, end = events.day_bounds(first)[0], events.day_bounds(last)[1]
    ago = timedelta(days=(last - first).days + 1)
    row = conn.cursor(row_factory=tuple_row).execute("""
        SELECT (SELECT count(DISTINCT subject) FROM customer.activity_daily WHERE day BETWEEN %(first)s AND %(last)s),
               (SELECT count(DISTINCT subject) FROM customer.activity_daily WHERE day BETWEEN %(before)s AND %(until)s),
               (SELECT count(*) FROM auth.users WHERE role = 'USER' AND status IN ('active', 'invited') AND created_at >= %(start)s AND created_at < %(end)s),
               (SELECT count(DISTINCT p.user_id) FROM customer.live_membership_periods p WHERE p.kind = 'paid' AND p.created_at >= %(start)s AND p.created_at < %(end)s
                   AND EXISTS (SELECT 1 FROM customer.live_membership_periods q WHERE q.user_id = p.user_id AND q.kind = 'paid' AND q.id < p.id)),
               (SELECT count(*) FROM (SELECT user_id, max(ends_at) AS ends_at FROM customer.live_membership_periods GROUP BY user_id) x
                 WHERE x.ends_at >= %(start)s AND x.ends_at < %(end)s AND x.ends_at < %(now)s),
               (SELECT coalesce(sum(amount), 0) FROM customer.payments WHERE currency = 'COP' AND recorded_at >= %(start)s AND recorded_at < %(end)s),
               (SELECT count(*) FROM customer.payments WHERE currency = 'COP' AND recorded_at >= %(start)s AND recorded_at < %(end)s)
    """, {"first": first, "last": last, "before": first - ago, "until": last - ago, "start": start, "end": end, "now": datetime.now(words.ZONE)}).fetchone()
    came, before, new, renewed, gone, money, paid = (int(row[0]), int(row[1]), int(row[2]), int(row[3]), int(row[4]), Decimal(row[5]), int(row[6])) if row else (0, 0, 0, 0, 0, Decimal(0), 0)
    lines = []
    if events.mode() != "off":
        more = "" if not compared or not before else ", los mismos que la semana anterior" if came == before else f", {abs(came - before)} {'más' if came > before else 'menos'} que la semana anterior"
        lines.append(f"{'No entró ninguno' if not came else 'Entró 1' if came == 1 else f'Entraron {came}'}{more}")
    moves = [*([_n(new, "nuevo", "nuevos")] if new else []), *([_n(renewed, "renovó", "renovaron")] if renewed else []), *([_n(gone, "no siguió", "no siguieron")] if gone else [])]
    if moves:
        lines.append(listed(moves))
    if paid:
        lines.append(f"Recibiste {words.pesos(money)} en {_n(paid, 'pago', 'pagos')}")
    return [*lines, *_asked_the_bot(conn, first, last)]


BOT_TOPICS: Final[dict[str, str]] = {
    "account": "su cuenta", "membership": "la membresía", "football": "partidos y equipos", "picks": "picks", "odds": "cuotas", "learn": "aprender", "games": "los juegos", "notices": "los avisos",
    "trouble": "algo que falla", "care": "cuidarse", "person": "hablar con una persona"}
"""The doors of the readers' bot (``fbi.api.bot``), as the owner is told of them."""
BOT_TOPICS_SHOWN: Final = 3


def _asked_the_bot(conn: psycopg.Connection[Any], first: date, last: date) -> list[str]:
    """How many questions the readers' bot answered, what most of them were about and how many it did not understand (UX-605): figures, never whose they were."""
    rows = conn.cursor(row_factory=tuple_row).execute("SELECT topic, sum(n)::int FROM customer.bot_days WHERE day BETWEEN %s AND %s GROUP BY topic ORDER BY 2 DESC, 1", (first, last)).fetchall()
    unknown = sum(int(n) for topic, n in rows if topic == "unknown")
    known = [(BOT_TOPICS[str(topic)], int(n)) for topic, n in rows if topic in BOT_TOPICS]
    total = sum(n for _, n in known)
    lines = []
    if total:
        most = listed([f"{name} ({n})" for name, n in known[:BOT_TOPICS_SHOWN]])
        lines.append(f"Tu bot contestó {_n(total, 'pregunta', 'preguntas')}, {'de' if len(known) == 1 else 'sobre todo de'} {most}")
    if unknown:
        lines.append(f"{'Una' if unknown == 1 else unknown} no {'la' if unknown == 1 else 'las'} entendió{'' if total else ' tu bot'}")
    return lines


def week(conn: psycopg.Connection[Any], *, at: datetime) -> list[Draft]:
    """The owner's week, on Mondays: the readers' half (``fbi.notify.week`` adds the rest)."""
    local = at.astimezone(words.ZONE)
    hour = datetime.combine(local.date(), weekly.AT, tzinfo=words.ZONE)
    if local.weekday() != 0 or at < hour - AHEAD or local.time() >= weekly.UNTIL:
        return []
    first, last = weekly.before(at)
    if conn.cursor(row_factory=tuple_row).execute("SELECT 1 FROM audit.notifications WHERE dedup_key = %s", (weekly.key(first),)).fetchone():
        return []
    parts = {"readers": _week_lines(conn, first, last)}
    return [Draft(weekly.KIND, weekly.key(first), weekly.TITLE, weekly.compose(first, last, parts),
                  {"week": [first.isoformat(), last.isoformat()], "parts": parts, "not_before": hour.isoformat()})]


def release(conn: psycopg.Connection[Any], *, at: datetime) -> list[Draft]:
    """What the readers find new since the last time he was told, once per entry of Novedades."""
    today = at.astimezone(words.ZONE).date()
    found = conn.cursor(row_factory=tuple_row).execute("SELECT payload->'told' FROM audit.notifications WHERE kind IN ('release', %s) AND created_at > %s AND payload ? 'told'",
                                                       (summary.KIND, at - timedelta(days=14))).fetchall()
    told = {str(i) for (ids,) in found for i in ids}
    fresh = [u for u in updates.between(today - timedelta(days=1), today) if u.kind in RELEASE_WORDS and u.id not in told]
    if not fresh:
        return []
    shown = [f"• {u.title_es}" for u in fresh[:6]] + ([f"• Y {len(fresh) - 6} más"] if len(fresh) > 6 else [])
    return [Draft("release", f"release:{fresh[0].id}", "PrediGol se actualizó", "\n".join([f"Tus lectores ya ven {_n(len(fresh), 'novedad', 'novedades')}:", *shown]),
                  {"told": [u.id for u in fresh], "buttons": button("Ver las novedades", "/updates")})]


RISK_SQL: Final = """
SELECT count(*), count(*) FILTER (WHERE 'silent_7d' = ANY(reasons)) FROM customer.lifecycle_snapshots
 WHERE state = 'at_risk' AND day = (SELECT max(day) FROM customer.lifecycle_snapshots)
"""


def _risk(conn: psycopg.Connection[Any]) -> list[str]:
    row = conn.cursor(row_factory=tuple_row).execute(RISK_SQL).fetchone()
    if row is None or not row[0]:
        return []
    many, silent = int(row[0]), int(row[1])
    why = "" if not silent else ": lleva más de 7 días sin entrar" if many == 1 else f": {'ninguno' if silent == many else silent} {'entra' if silent == many else 'no entran'} hace más de 7 días"
    return [f"{many} en riesgo de irse{why}"]


def keep_side(conn: psycopg.Connection[Any], *, at: datetime) -> None:
    """How the readers are now, written over the last count, for what the owner asks his bot (``fbi.ownerbot.menu``)."""
    today = at.astimezone(words.ZONE).date()
    lines, buttons, counts = _needs(conn, at=at, today=today)
    cover = membership.owner_counts(conn, at=at, today_bounds=events.day_bounds(today))
    now_ = [f"{cover['active']} con membresía activa", *([f"{_n(cover['ending_7d'], 'termina', 'terminan')} en los próximos 7 días"] if cover["ending_7d"] else []),
            *(_risk(conn) if lifecycle.enabled() else []), *_came(conn, today), _n(counts["payments"], "pago por confirmar", "pagos por confirmar") if counts["payments"] else "Ningún pago por confirmar",
            _n(counts["support"], "pregunta sin responder", "preguntas sin responder") if counts["support"] else "Ninguna pregunta sin responder"]
    monday = today - timedelta(days=today.weekday())
    side.keep(conn, "readers", {
        "needs": lines, "buttons": _buttons(buttons), "today": _ends(cover), "came": _came(conn, today), "now": now_,
        "now_buttons": [[["Ver los que terminan", "/admin/users?membership=due"]]] if cover["ending_7d"] else [],
        "week": _week_lines(conn, monday, today, compared=False)}, at=at)


def collect(conn: psycopg.Connection[Any], *, at: datetime, sending: bool, provider: bool) -> list[Draft]:
    return [*ticket_new(conn, at=at), *asked_by_telegram(conn, at=at), *outbox_failing(conn, at=at, sending=sending, provider=provider), *synthetic_failed(conn, at=at),
            *release(conn, at=at), *morning(conn, at=at), *week(conn, at=at)]


def write(conn: psycopg.Connection[Any], drafts: list[Draft]) -> int:
    """Insert the drafts that are new (one savepoint each, so a refused one keeps the others). Commits."""
    new = 0
    for d in drafts:
        try:
            with conn.transaction():
                cur = conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) "
                                   "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (dedup_key) DO NOTHING",
                                   (d.kind, d.dedup_key, d.title, d.body, json.dumps(d.payload)))
                new += max(cur.rowcount, 0)
        except psycopg.Error as exc:
            log.error("notices.refused", kind=d.kind, error=type(exc).__name__)
    conn.commit()
    if new:
        log.info("notices.drafted", new=new, kinds=sorted({d.kind for d in drafts}))
    return new
