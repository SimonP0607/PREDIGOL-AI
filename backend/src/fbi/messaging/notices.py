"""The owner's notices about the readers' side (plan UX, A5; UX-536): counts and a button to the console, never a reader's
address, alias or words (``tests/integration/test_messaging.py`` writes distinctive ones and looks for them).

The messenger drafts them every cycle into ``audit.notifications`` (its role may insert there); the worker's
notifier sends every queued row to the owner's channel, as it does with its own (fbi.notify.service). A notice is
keyed so that drafting it again is free. At once, what needs him now:

    ticket_new        a privacy request or an urgent support ticket (access) opened since the    - per newest one
                      last notice (A14: section 32, «aviso inmediato al dueño»); and what was asked
                      to the readers' bot (UX-537) that is not in the owner's chat with it (UX-564)
    outbox_failing    messages that failed in 24 h, or over an hour late while sending is on - once a day (UTC)
                      (also: sending switched on without a provider)
    synthetic_failed  the synthetic journey failed twice in a row or more                       - once per streak
                      and, when it passes again, that it does                                   - once per notice

And once a morning (Bogotá, from 07:00), in one message (``lifecycle_daily``) that the notifier completes with PrediGol's
side (fbi.notify.morning): the payments to confirm, the support tickets waiting, the privacy requests within 3 business
days of their legal deadline or past it, the readers at risk, the memberships that end (A8) and the invitations nobody
used; who came in yesterday; and what is new for the readers. Until UX-536 each of those was a message of its own
(``ticket_new:waiting``, ``privacy_due``, ``membership_due``, ``lifecycle_daily``): the kinds stay for their history.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row

from fbi.customer import events, lifecycle, membership, support, telegram, updates, workdays
from fbi.customer.privacy import bogota_today
from fbi.messaging.templates import long_date
from fbi.notify import morning as summary
from fbi.notify.morning import listed
from fbi.notify.morning import n as _n
from fbi.notify.service import DO, STATE_BUTTON, Draft, button, owner_time, technical

log = structlog.get_logger(__name__)

DUE_WITHIN_BUSINESS_DAYS = 3
MORNING_HOUR = 7
"""The morning's message waits for the morning in Bogotá: «each morning the day's count» (section 22)."""
STUCK_AFTER = timedelta(hours=1)
ON_ITS_WAY = timedelta(minutes=2)
"""How long a question to the readers' bot may take to be in the owner's chat before he is told here."""
SYNTHETIC_STREAK = 2
KIND_WORDS: dict[str, tuple[str, str]] = {
    "privacy_query": ("consulta sobre sus datos", "consultas sobre sus datos"),
    "privacy_claim": ("reclamo sobre sus datos", "reclamos sobre sus datos"),
    "privacy_deletion": ("solicitud de borrar sus datos", "solicitudes de borrar sus datos"),
    "support": ("aviso de que no puede entrar", "avisos de que no pueden entrar"),
}
NEWS_WORDS: Final[dict[str, str]] = {"new": "Nuevo", "improvement": "Mejora", "fix": "Arreglo"}
"""What an entry of Novedades is, as the page calls it; a notice to the readers is not told to who wrote it."""


def _day(value: date) -> str:
    return long_date(value.isoformat(), "es")


def ticket_new(conn: psycopg.Connection[Any]) -> list[Draft]:
    """At once: the privacy requests (their legal deadline runs) and the urgent support tickets opened since the last
    notice. The other support tickets wait for the morning's message."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT coalesce(max((payload->>'last_id')::bigint), 0) AS last FROM audit.notifications "
                    "WHERE kind = 'ticket_new'")
        last = int((cur.fetchone() or {"last": 0})["last"])
        cur.execute("SELECT t.id, t.kind, t.category, coalesce(t.extended_to, t.due_on) AS deadline FROM customer.support_tickets t WHERE t.id > %s AND t.status = 'open' "
                    "AND NOT EXISTS (SELECT 1 FROM customer.ticket_messages m WHERE m.ticket_id = t.id AND m.channel = 'telegram') ORDER BY t.id", (last,))
        rows = [r for r in cur.fetchall() if r["kind"] != "support" or r["category"] in support.URGENT]
    if not rows:
        return []
    kinds = Counter(str(r["kind"]) for r in rows)
    parts = [_n(n, *KIND_WORDS.get(k, ("solicitud", "solicitudes"))) for k, n in sorted(kinds.items(), key=lambda k: k[0] != "support")]
    deadlines = [r["deadline"] for r in rows if r["deadline"] is not None]
    if set(kinds) == {"support"}:
        title = "Un lector no puede entrar a su cuenta" if len(rows) == 1 else f"{len(rows)} avisos de lectores que no pueden entrar"
        body = "Escribió desde la ayuda: respóndele hoy mismo." if len(rows) == 1 else "Escribieron desde la ayuda: respóndeles hoy mismo."
    else:
        title = "Un lector te escribió sobre sus datos" if len(rows) == 1 else f"{len(rows)} mensajes nuevos de lectores"
        body = f"{listed(parts)}." + (f" La ley te da plazo hasta el {_day(min(deadlines))}." if deadlines else "")
    newest = int(rows[-1]["id"])
    return [Draft("ticket_new", f"ticket_new:{newest}", title, body,
                  {"last_id": newest, "count": len(rows), "buttons": button("Responder", "/admin/support", DO)})]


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
    """One is late when its turn passed over an hour ago, or when it was tried and is still here; never by its age alone: on a full day the
    notices that can wait are kept for tomorrow on purpose (outbox.hold_notices), and they are not a fault to tell the owner of."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("""
            SELECT count(*) FILTER (WHERE status = 'failed' AND updated_at > %s - interval '24 hours') AS failed,
                   count(*) FILTER (WHERE status = 'queued' AND created_at < %s AND (attempts > 0 OR next_attempt_at < %s)) AS stuck,
                   (SELECT last_error FROM customer.messages_outbox
                     WHERE status IN ('failed', 'queued') AND last_error IS NOT NULL
                     ORDER BY updated_at DESC LIMIT 1) AS last_error
              FROM customer.messages_outbox
             WHERE status IN ('failed', 'queued')
        """, (at, at - STUCK_AFTER, at - STUCK_AFTER))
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


def _lasted(took: timedelta) -> str:
    """«14 minutos», «1 hora», «2 horas y 5 minutos»."""
    hours, minutes = divmod(max(1, round(took.total_seconds() / 60)), 60)
    return listed([*([_n(hours, "hora", "horas")] if hours else []), *([_n(minutes, "minuto", "minutos")] if minutes else [])])


def synthetic_failed(conn: psycopg.Connection[Any]) -> list[Draft]:
    """The synthetic journey cannot do what a reader does; and, once told, that it can again."""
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
            f"Desde el {owner_time(first['started_at'])} la visita de prueba no puede entrar, o no ve Inicio, un partido o los picks.\n"
            f"Dile a Seguridad: «la visita de prueba falla».{technical(last['last_error'])}",
            {"runs": len(streak), "first_run_id": int(first["id"]), "since": first["started_at"].isoformat(), "buttons": STATE_BUTTON})]
    if streak or not runs or runs[0]["status"] != "completed":
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT dedup_key, payload FROM audit.notifications WHERE kind = 'synthetic_failed' ORDER BY id DESC LIMIT 1")
        told = cur.fetchone()
    if told is None or told["payload"].get("again"):
        return []
    since = told["payload"].get("since")
    passed = min(r["started_at"] for r in runs if r["status"] == "completed" and (since is None or r["started_at"] > datetime.fromisoformat(since)))
    return [Draft("synthetic_failed", f"{told['dedup_key']}:again", "PrediGol ya funciona otra vez",
                  f"Falló durante {_lasted(passed - datetime.fromisoformat(since))}." if since else "La visita de prueba volvió a pasar.",
                  {"again": True})]


# ── the morning's message ─────────────────────────────────────────────────────────────


def _payments(conn: psycopg.Connection[Any]) -> int:
    row = conn.cursor(row_factory=tuple_row).execute("SELECT count(*) FROM customer.payment_requests WHERE status = 'submitted'").fetchone()
    return int(row[0]) if row else 0


def _support(conn: psycopg.Connection[Any], at: datetime) -> dict[str, int]:
    live = [t for t in support.inbox(conn, status="waiting", limit=10_000, words=False) if t.kind == "support"]
    return {"waiting": len(live), "late": sum(1 for t in live if t.late(at))}


def _privacy(conn: psycopg.Connection[Any], at: datetime) -> tuple[list[date], int]:
    """The legal deadlines that fall within ``DUE_WITHIN_BUSINESS_DAYS``, and how many are past."""
    today = bogota_today(at)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT coalesce(extended_to, due_on) AS deadline FROM customer.support_tickets "
                    "WHERE status = 'open' AND kind LIKE 'privacy\\_%%' AND coalesce(extended_to, due_on) <= %s",
                    (workdays.add_business_days(today, DUE_WITHIN_BUSINESS_DAYS),))
        deadlines = [r["deadline"] for r in cur.fetchall()]
    return sorted(d for d in deadlines if d >= today), sum(1 for d in deadlines if d < today)


def _needs(conn: psycopg.Connection[Any], *, at: datetime, today: date) -> tuple[list[str], list[tuple[str, str]], dict[str, int]]:
    """What waits for the owner, the most urgent first: its lines, the button of each and the counts behind them."""
    paid, asked = _payments(conn), _support(conn, at)
    soon, late = _privacy(conn, at)
    states = lifecycle.counts(conn, day=today) if lifecycle.enabled() else dict.fromkeys(lifecycle.STATES, 0)
    cover = membership.owner_counts(conn, at=at, today_bounds=events.day_bounds(today))
    lines: list[str] = []
    buttons: list[tuple[str, str]] = []

    def need(line: str, label: str | None = None, page: str = "") -> None:
        lines.append(line)
        if label is not None and all(page != p for _, p in buttons):
            buttons.append((label, page))

    if paid:
        need(_n(paid, "pago por confirmar", "pagos por confirmar"), "Confirmar el pago" if paid == 1 else "Confirmar los pagos", "/admin/payments")
    if late:
        need(_n(late, "solicitud de datos sin responder y con el plazo legal vencido", "solicitudes de datos sin responder y con el plazo legal vencido"),
             "Responder", "/admin/support")
    if soon:
        need(f"{_n(len(soon), 'solicitud de datos', 'solicitudes de datos')} por responder: el plazo legal termina el {_day(soon[0])}", "Responder", "/admin/support")
    if asked["waiting"]:
        need(_n(asked["waiting"], "pregunta por responder", "preguntas por responder") + (f", {asked['late']} fuera de plazo" if asked["late"] else ""),
             "Responder", "/admin/support")
    if states["at_risk"]:
        need(_n(states["at_risk"], "cliente en riesgo", "clientes en riesgo"), "Ver al cliente" if states["at_risk"] == 1 else "Ver a los clientes",
             "/admin/users?view=at_risk")
    ends = [_n(count, one, many) for count, one, many in (
        (cover["ending_today"], "termina hoy", "terminan hoy"),
        (max(0, states["expiring"] - cover["ending_today"] - cover["in_grace"]), "termina pronto", "terminan pronto"),
        (cover["in_grace"], "está en sus 3 días de gracia", "están en sus 3 días de gracia"),
        (cover["expired_today"], "pasó a acceso limitado", "pasaron a acceso limitado"),
        (cover["will_not_renew"], "avisó que no renueva", "avisaron que no renuevan")) if count]
    if ends:
        need(f"Membresías: {listed(ends)}", "Ver las membresías", "/admin/users?membership=due")
    if states["invited"]:
        need(_n(states["invited"], "invitación sin activar", "invitaciones sin activar"))
    return lines, buttons, {"payments": paid, "support": asked["waiting"], "support_late": asked["late"], "privacy_soon": len(soon), "privacy_late": late,
                            "at_risk": states["at_risk"], "expiring": states["expiring"], "invited": states["invited"], **cover}


def _yesterday(conn: psycopg.Connection[Any], day: date) -> list[str]:
    """Who came in and how many are new: numbers of the day, never who."""
    start, end = events.day_bounds(day)
    row = conn.cursor(row_factory=tuple_row).execute(
        "SELECT (SELECT count(*) FROM customer.activity_daily WHERE day = %s), "
        "(SELECT count(*) FROM auth.users WHERE role = 'USER' AND status IN ('active', 'invited') AND created_at >= %s AND created_at < %s)",
        (day, start, end)).fetchone()
    came, new = (int(row[0]), int(row[1])) if row else (0, 0)
    if events.mode() == "off":
        return [_n(new, "cuenta nueva", "cuentas nuevas")] if new else []
    if not came:
        return ["No entró ningún lector" + (f", y hay {_n(new, 'cuenta nueva', 'cuentas nuevas')}" if new else "")]
    return [_n(came, "lector entró", "lectores entraron") + (f", {_n(new, 'cuenta nueva', 'cuentas nuevas')}" if new else "")]


def _news(conn: psycopg.Connection[Any], today: date) -> tuple[list[str], list[str]]:
    """What the readers find new since the last message: the newest titles of Novedades, and the ids of all of them so that none is told twice."""
    cur = conn.cursor(row_factory=tuple_row).execute("SELECT payload->'told' FROM audit.notifications WHERE kind = %s AND dedup_key >= %s AND payload ? 'told'",
                                                     (summary.KIND, summary.key(today - timedelta(days=7))))
    told = {str(i) for (ids,) in cur.fetchall() for i in ids}
    fresh = [u for u in updates.between(today - timedelta(days=1), today) if u.kind in NEWS_WORDS and u.id not in told]
    lines = [f"{NEWS_WORDS[u.kind]}: {u.title_es}" for u in fresh[:summary.NEWS_SHOWN]]
    if len(fresh) > len(lines):
        lines.append(f"Y {_n(len(fresh) - len(lines), 'novedad', 'novedades')} más")
    return lines, [u.id for u in fresh]


def morning(conn: psycopg.Connection[Any], *, at: datetime) -> list[Draft]:
    """The owner's morning (UX-536): the readers' half. It is written every morning, also when nothing waits: that nothing does is what he wants to
    read, and a morning without a message then means that something is wrong."""
    local = at.astimezone(events.BOGOTA)
    today = local.date()
    if local.hour < MORNING_HOUR or local.time() >= summary.UNTIL:
        return []
    with conn.cursor(row_factory=tuple_row) as cur:
        if cur.execute("SELECT 1 FROM audit.notifications WHERE dedup_key = %s", (summary.key(today),)).fetchone():
            return []
        owner = cur.execute("SELECT display_name FROM auth.users WHERE role = 'SUPER_ADMIN' AND status = 'active' ORDER BY id LIMIT 1").fetchone()
    lines, buttons, counts = _needs(conn, at=at, today=today)
    news, told = _news(conn, today)
    parts = {"needs": lines, "yesterday": _yesterday(conn, today - timedelta(days=1)), "news": news}
    first = [[label, page, *([DO] if i == 0 else [])] for i, (label, page) in enumerate(buttons[:2])]
    return [Draft(summary.KIND, summary.key(today), summary.greeting(str(owner[0]).split()[0] if owner else None), summary.compose(today, parts),
                  {"day": today.isoformat(), "parts": parts, "buttons": [*([first] if first else []), [list(summary.CONSOLE)]], "told": told, "counts": counts})]


def collect(conn: psycopg.Connection[Any], *, at: datetime, sending: bool, provider: bool) -> list[Draft]:
    return [*ticket_new(conn), *asked_by_telegram(conn, at=at), *outbox_failing(conn, at=at, sending=sending, provider=provider), *synthetic_failed(conn), *morning(conn, at=at)]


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
