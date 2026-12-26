"""The notifier: events in the database -> deduplicated messages -> a channel.

Events are read, never pushed: a shadow pick created, a pick settled, the
first real odds capture, a failed capture, a silent worker, a thin quota. Each
becomes one audit.notifications row keyed by the event, so re-running is
free. Then queued rows go to the configured channel; with none configured
they are marked 'skipped' with the reason, which is what the web app shows.
A message the channel did not take because it did not answer stays queued and
is tried again on the next run, for a day; only then is it 'failed'.

Messages are informational. A shadow pick is announced as research output
with its reasons for not qualifying, never as a bet to place. The ones about
the system are written for the owner (UX-518): in Spanish, in his own hour,
with each task called as the console calls it and what he has to do, if
anything; the machine's words go last, apart.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Final, Protocol, cast
from zoneinfo import ZoneInfo

import httpx
import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.core.clock import now

log = structlog.get_logger(__name__)

SEND_BATCH = 20
KEEP_TRYING = timedelta(hours=24)
"""How long a message waits for a channel that does not answer, one try per run. Until 23 Dec 2026 the first failure was the
last: that day Telegram did not answer for an instant at 12:01 UTC and the owner's morning count was never sent."""
PICKS_ENV = "FBI_NOTIFY_PICKS"
WEB_BASE = os.environ.get("FBI_WEB_BASE_URL", "http://localhost:5173")


def picks_notices_on() -> bool:
    """Whether the owner's chat is told about shadow picks and their settlement (closing plan 4.4, P14). On unless
    ``FBI_NOTIFY_PICKS`` says off, so nothing changes until the owner decides. The switch only decides whom the
    notifier tells: no pick, model, probability, state or settlement reads it, and nothing recorded is changed."""
    return os.environ.get(PICKS_ENV, "on").strip().lower() not in ("off", "0", "false", "no")


# Every kind collect() drafts. audit.notifications.kind is CHECKed against this same list (revision 0067). The two
# run-watchdog kinds were drafted from 5 Oct 2026 05:45 UTC without it: the database refused them, and the refusal
# rolled back every other message of the run, every run, until 6 Oct 01:35 UTC - logged only as notify.failed.
KINDS = ("shadow_pick", "pick_settled", "first_capture", "capture_failed", "worker_down", "run_recovered",
         "job_failing", "ai_budget",
         # The readers' side (plan UX, A5; revision 0096), drafted by the messenger with the API's role - counts and a
         # link to the console, never a reader's address, alias or words - and sent by this notifier like the others.
         "outbox_failing", "membership_due", "ticket_new", "privacy_due", "synthetic_failed", "ai_user_budget",
         # The customers' morning count (plan UX, B11; revision 0106): counts and a link, never names.
         "lifecycle_daily",
         # A reader's «ya pagué» waiting for the owner (revision 0125; UX-090): a count and a link, never a name.
         "payment_request_new")


@dataclass(frozen=True, slots=True)
class Draft:
    kind: str
    dedup_key: str
    title: str
    body: str
    payload: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"notification kind {self.kind!r} is not in KINDS (and not in the database CHECK)")


class Channel(Protocol):
    name: str

    def send(self, title: str, body: str) -> None:
        """Deliver or raise ChannelError."""


class ChannelError(RuntimeError):
    """Delivery failed. The message says why without any credential in it. ``again``: the same message may go through
    later, because the channel did not answer or said it cannot now (if it was the answer that got lost, the owner reads
    the notice twice: better than never). Any other refusal is about the message or the credentials, and would be the
    same the next time."""

    def __init__(self, why: str, *, again: bool = False) -> None:
        super().__init__(why)
        self.again = again


class TelegramChannel:
    name = "telegram"

    def __init__(self, token: str, chat_id: str, *, transport: httpx.BaseTransport | None = None) -> None:
        self._token = token
        self._chat_id = chat_id
        # A connection that is not made is tried twice more at once. Nothing has been sent by then, so no message can
        # arrive twice; it also covers the messages that have no queue behind them (the weekly reports, a communiqué).
        self._http = httpx.Client(base_url="https://api.telegram.org", timeout=15.0,
                                  transport=transport or httpx.HTTPTransport(retries=2))

    def send(self, title: str, body: str) -> None:
        try:
            r = self._http.post(f"/bot{self._token}/sendMessage", json={
                "chat_id": self._chat_id, "text": f"{title}\n\n{body}"[:4000], "disable_web_page_preview": True})
        except httpx.HTTPError as exc:
            # The URL carries the token: report the error class only.
            raise ChannelError(f"telegram unreachable ({type(exc).__name__})", again=True) from None
        if r.status_code != 200:
            raise ChannelError(f"telegram answered HTTP {r.status_code}", again=r.status_code == 429 or r.status_code >= 500)

    def close(self) -> None:
        self._http.close()


def channel_from_env(transport: httpx.BaseTransport | None = None) -> TelegramChannel | None:
    token, chat = os.environ.get("FBI_TELEGRAM_BOT_TOKEN"), os.environ.get("FBI_TELEGRAM_CHAT_ID")
    if token and chat:
        return TelegramChannel(token, chat, transport=transport)
    return None


def _fmt_pct(x: Any) -> str:
    return f"{float(x) * 100:.1f}%" if x is not None else "—"


QUEUE_SQL = """
SELECT id, title, body, created_at FROM audit.notifications WHERE status = 'queued'
 ORDER BY (kind IN ('shadow_pick', 'pick_settled')), attempts, id LIMIT %s
"""
"""What goes out next: the operational messages (budget, worker, failures) before the shadow picks' news. With ten
thousand shadow picks a day the queue held 132,082 of them on 13 Oct 2026, and a budget alert queued behind them would
have waited weeks for its turn. Within each group, the ones tried least go first: a message the channel never takes does
not hold back the others."""
QUEUE_WITHOUT_PICKS_SQL = """
SELECT id, title, body, created_at FROM audit.notifications
 WHERE status = 'queued' AND kind NOT IN ('shadow_pick', 'pick_settled') ORDER BY attempts, id LIMIT %s
"""
"""With the picks' notices off (FBI_NOTIFY_PICKS): what is already queued about picks stays queued, untouched - nothing
recorded is changed or deleted - and the operational messages go out alone."""

REPEATED_FAILURES_SQL = """
SELECT job_type, max(started_at) AS last_at, (array_agg(last_error ORDER BY started_at DESC))[1] AS last_error,
       bool_and(status = 'interrupted') AS cut
  FROM (SELECT job_type, status, started_at, last_error,
               row_number() OVER (PARTITION BY job_type ORDER BY started_at DESC) AS rn
          FROM raw.ingestion_runs WHERE started_at > %s - interval '2 days' AND status <> 'running') x
 WHERE rn <= 3
 GROUP BY job_type HAVING count(*) = 3 AND bool_and(status IN ('failed', 'interrupted'))
"""
"""A job whose last three runs all failed or were cut: one is noise - a restart cuts whatever is running, and it runs again at its hour -,
three in a row is a broken job."""


BUDGET_SCOPES = {"production": "Claude de producción", "lab": "Claude del LAB", "exa": "Exa"}


def budget_draft(r: dict[str, Any]) -> Draft:
    """The notification of one budget alert (``ai.budget_alerts_all``). An alert of production's month is worded and keyed as it
    always was; the LAB's, Exa's and the projections (Plan Maestro IA, phase 0) say which envelope they are about. An alert
    warns: nothing is cut by it."""
    scope, kind, threshold = str(r["scope"]), str(r["kind"]), int(r["threshold"])
    month = r["month"]
    spent, budget = float(r["spent_usd"]), float(r["budget_usd"])
    if (scope, kind) == ("production", "month"):
        return Draft(
            "ai_budget", f"ai_budget:{month:%Y-%m}:{threshold}", f"Presupuesto de IA: {threshold} % del mes",
            f"Gastado US${spent:.2f} de US${budget:.2f} en {month:%Y-%m}. "
            + ("La IA se detiene hasta el próximo mes; las reglas siguen." if threshold >= 100 else
               "El presupuesto diario se adapta para no pasar el tope del mes."),
            {"threshold": threshold})
    what = BUDGET_SCOPES.get(scope, scope)
    key = f"ai_budget:{month:%Y-%m}:{scope}:{kind}:{threshold}"
    if kind == "projection":
        return Draft("ai_budget", key, f"Presupuesto de IA · {what}: la proyección llega al {threshold} %",
                     f"El gasto previsto de {what} en {month:%Y-%m} es US${spent:.2f}, el {threshold} % de su sobre de "
                     f"US${budget:.2f}. Es un aviso: no se recorta nada por él.", {"threshold": threshold, "scope": scope})
    return Draft("ai_budget", key, f"Presupuesto de IA · {what}: {threshold} % del mes",
                 f"Gastado US${spent:.2f} de US${budget:.2f} en {month:%Y-%m} ({what}). "
                 + ("Cuando se agota, lo que depende de ese sobre espera al próximo mes; producción sigue con el suyo."
                    if threshold >= 100 else "Es un aviso: no se recorta nada por él."),
                 {"threshold": threshold, "scope": scope})


TASK_NAMES: Final[dict[str, str]] = cast("dict[str, str]", json.loads(
    (Path(__file__).resolve().parent / "tasks_es.json").read_text(encoding="utf-8")))
"""Each job type as the console's «Estado del sistema» calls it (web/src/locales/es/admin.json, ``jobs``; a test holds the two equal)."""


def task_name(job_type: str) -> str:
    """«Cuotas en vivo», never ``live_odds_capture``; a job without a name yet is said by its code in words."""
    return TASK_NAMES.get(job_type, job_type.replace("_", " "))


OWNER_ZONE: Final = ZoneInfo("America/Bogota")
_MONTHS: Final = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic")


def owner_time(at: datetime) -> str:
    """«26 dic, 9:40 a. m.»: the hour the owner lives in. The messages gave UTC, five hours ahead of his clock. Its last point ends a
    sentence too: none is written after it."""
    d = at.astimezone(OWNER_ZONE)
    return f"{d.day} {_MONTHS[d.month - 1]}, {d.hour % 12 or 12}:{d:%M}\u00a0{'a.' if d.hour < 12 else 'p.'}\u00a0m."


def technical(error: str | None) -> str:
    """The machine's own words, apart and last: what the owner forwards, not what he has to read."""
    return f"\nDetalle técnico: {error[:300]}" if error else ""


def recovered_draft(r: dict[str, Any]) -> Draft:
    """A run that never ended, closed by the watchdog. One that a restart cut is not told one by one (37 of the owner's last 50 messages were
    of those, and he had nothing to do about them): it goes on by itself, and if it does not, ``failing_draft`` says so. The watchdog's
    sentence, with its process and its heartbeat, stays in the ledger and in the console."""
    return Draft("run_recovered", f"run:{r['id']}:{r['status']}", f"Una tarea no terminó: {task_name(str(r['job_type']))}",
                 f"Se pasó de su tiempo y se cerró. Vuelve a correr a su hora; si se repite, avísale a PM.\n{WEB_BASE}/admin/system",
                 {"run_id": r["id"], "job_type": r["job_type"]})


def failing_draft(r: dict[str, Any]) -> Draft:
    """A task whose last three runs failed, or were cut every time (``REPEATED_FAILURES_SQL``)."""
    job, name, at = str(r["job_type"]), task_name(str(r["job_type"])), owner_time(r["last_at"])
    title, what = (f"Una tarea se corta cada vez: {name}", "Se cortó") if r["cut"] else (f"Una tarea falla: {name}", "Falló")
    return Draft("job_failing", f"job_failing:{job}:{r['last_at']:%Y%m%d%H}", title,
                 f"{what} las últimas 3 veces; la última, el {at} Avísale a PM.{technical(r['last_error'])}\n{WEB_BASE}/admin/system",
                 {"job_type": job})


def collect(conn: psycopg.Connection, *, at: datetime) -> list[Draft]:
    drafts: list[Draft] = []
    with conn.cursor(row_factory=dict_row) as cur:
        if picks_notices_on():
            # Only the picks whose message is not recorded yet: re-drafting every shadow pick of the week on every run
            # (137,974 drafts every ten minutes on 13 Oct 2026, one savepoint each) kept this transaction open 7-9 minutes
            # of every 10, and a migration's lock waited behind it.
            cur.execute(
                """
                SELECT p.id, th.name || ' v ' || ta.name AS fixture, f.kickoff_at, p.market_key, p.selection, p.line,
                       p.market_odds, b.name AS bookmaker, p.p_calibrated, p.p_market_fair, p.ev, p.status,
                       p.qualification, m.name AS model, pr.result_status, pr.profit_units, p.fixture_id
                FROM picks.picks p
                JOIN core.fixtures f ON f.id = p.fixture_id
                JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
                JOIN market.bookmakers b ON b.id = p.bookmaker_id
                JOIN models.model_versions v ON v.id = p.model_version_id JOIN models.model_registry m ON m.id = v.model_id
                LEFT JOIN picks.pick_results pr ON pr.pick_id = p.id
                WHERE p.created_at > %s - interval '7 days'
                  AND (NOT EXISTS (SELECT 1 FROM audit.notifications n WHERE n.dedup_key = 'pick:' || p.id || ':created')
                       OR (p.status = 'settled' AND NOT EXISTS (
                           SELECT 1 FROM audit.notifications n WHERE n.dedup_key = 'pick:' || p.id || ':settled')))
                """,
                (at,),
            )
            for p in cur.fetchall():
                sel = f"{p['market_key']} {p['selection']}" + (f" {p['line']}" if Decimal(p["line"]) != 0 else "")
                reasons = "; ".join((p["qualification"] or {}).get("reasons", [])) or "qualified"
                link = f"{WEB_BASE}/matches/{p['fixture_id']}"
                drafts.append(Draft(
                    "shadow_pick", f"pick:{p['id']}:created", f"SHADOW pick #{p['id']} — research only, not a bet",
                    f"{p['fixture']} ({p['kickoff_at']:%d %b %H:%M} UTC)\n{sel} at {p['market_odds']} ({p['bookmaker']})\n"
                    f"{p['model']}: {_fmt_pct(p['p_calibrated'])} vs market {_fmt_pct(p['p_market_fair'])}; "
                    f"EV {_fmt_pct(p['ev'])}\nNot qualified: {reasons}\n{link}",
                    {"pick_id": p["id"]}))
                if p["status"] == "settled" and p["result_status"] not in (None, "pending"):
                    drafts.append(Draft(
                        "pick_settled", f"pick:{p['id']}:settled", f"Shadow pick #{p['id']} settled: {p['result_status']}",
                        f"{p['fixture']} · {sel} at {p['market_odds']}\nResult on the 90-minute score: "
                        f"{p['result_status']} ({p['profit_units']} u, hypothetical)\n{link}", {"pick_id": p["id"]}))
        cur.execute("SELECT min(captured_at) AS first, count(*) AS n FROM market.odds_snapshots")
        first = cur.fetchone()
        if first and first["n"]:
            drafts.append(Draft("first_capture", "first_capture", "Primeras cuotas guardadas",
                                f"Van {first['n']}; la primera, el {owner_time(first['first'])}\n{WEB_BASE}/odds", {}))
        cur.execute("SELECT id, started_at, last_error FROM raw.ingestion_runs WHERE job_type = 'odds_capture' "
                    "AND status = 'failed' AND started_at > %s - interval '2 days'", (at,))
        for r in cur.fetchall():
            drafts.append(Draft("capture_failed", f"run:{r['id']}:failed", "No se pudieron leer las cuotas",
                                f"El {owner_time(r['started_at'])} Se intenta otra vez en unos minutos."
                                f"{technical(r['last_error'])}", {"run_id": r["id"]}))
        cur.execute("SELECT id, job_type, status, last_error, finished_at FROM raw.ingestion_runs "
                    "WHERE status = 'stale' AND finished_at > %s - interval '2 days' "
                    "AND last_error LIKE '%%run watchdog%%'", (at,))
        for r in cur.fetchall():
            drafts.append(recovered_draft(r))
        cur.execute(REPEATED_FAILURES_SQL, (at,))
        drafts += [failing_draft(r) for r in cur.fetchall()]
        # ai.budget_alerts_all (migration 0110) reads the old table - production's month - and the envelopes' alerts; before 0110
        # only the old table exists, and every row of it is production's month.
        cur.execute("SELECT to_regclass('ai.budget_alerts_all') IS NOT NULL AS wide, "
                    "to_regclass('ai.budget_alerts') IS NOT NULL AS plain")
        present = cur.fetchone()
        if present and present["wide"]:
            cur.execute("SELECT month, threshold, spent_usd, budget_usd, created_at, scope, kind FROM ai.budget_alerts_all "
                        "WHERE created_at > %s - interval '40 days'", (at,))
            for r in cur.fetchall():
                drafts.append(budget_draft(r))
        elif present and present["plain"]:
            cur.execute("SELECT month, threshold, spent_usd, budget_usd, created_at, 'production' AS scope, 'month' AS kind "
                        "FROM ai.budget_alerts WHERE created_at > %s - interval '40 days'", (at,))
            for r in cur.fetchall():
                drafts.append(budget_draft(r))
        cur.execute("SELECT worker_id, last_beat_at, tick_interval_s FROM raw.worker_heartbeats "
                    "ORDER BY last_beat_at DESC LIMIT 1")
        hb = cur.fetchone()
        if hb and hb["last_beat_at"] < at - timedelta(seconds=2 * int(hb["tick_interval_s"]) + 300):
            drafts.append(Draft("worker_down", f"worker_down:{hb['last_beat_at']:%Y%m%d%H}",
                                "El motor de tareas está detenido",
                                f"Sin señal desde el {owner_time(hb['last_beat_at'])}: no se recogen datos nuevos. "
                                f"Avísale a PM.\n{WEB_BASE}/admin/system", {}))
    return drafts


@dataclass
class NotifyReport:
    drafted: int = 0
    new: int = 0
    refused: int = 0
    sent: int = 0
    skipped: int = 0
    waiting: int = 0
    failed: int = 0


def run_notifier(conn: psycopg.Connection, channel: Channel | None, *, at: datetime | None = None) -> NotifyReport:
    at = at or now()
    report = NotifyReport()
    drafts = collect(conn, at=at)
    report.drafted = len(drafts)
    with conn.cursor() as cur:
        for d in drafts:
            try:
                # A savepoint per message: one the database refuses is reported, and does not take the rest of
                # the run's messages with it.
                with conn.transaction():
                    cur.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) "
                                "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (dedup_key) DO NOTHING",
                                (d.kind, d.dedup_key, d.title, d.body, json.dumps(d.payload)))
            except psycopg.Error as exc:
                report.refused += 1
                log.error("notify.draft_refused", kind=d.kind, dedup_key=d.dedup_key, error=type(exc).__name__,
                          detail=str(exc).splitlines()[0][:200])
                continue
            report.new += max(cur.rowcount, 0)
        cur.execute(QUEUE_SQL if picks_notices_on() else QUEUE_WITHOUT_PICKS_SQL, (SEND_BATCH,))
        queued = cur.fetchall()
        for nid, title, body, created_at in queued:
            if channel is None:
                cur.execute("UPDATE audit.notifications SET status = 'skipped', last_error = %s WHERE id = %s",
                            ("no channel configured (FBI_TELEGRAM_BOT_TOKEN / FBI_TELEGRAM_CHAT_ID unset)", nid))
                report.skipped += 1
                continue
            try:
                channel.send(title, body)
            except ChannelError as exc:
                keep = exc.again and created_at > at - KEEP_TRYING
                cur.execute("UPDATE audit.notifications SET status = %s, attempts = attempts + 1, last_error = %s, "
                            "channel = %s WHERE id = %s",
                            ("queued" if keep else "failed", str(exc), channel.name, nid))
                report.waiting += keep
                report.failed += not keep
                if exc.again:
                    break  # the rest would wait 15 seconds each for the same silence, with this transaction open
                continue
            cur.execute("UPDATE audit.notifications SET status = 'sent', attempts = attempts + 1, sent_at = now(), "
                        "channel = %s, last_error = NULL WHERE id = %s", (channel.name, nid))
            report.sent += 1
    conn.commit()
    log.info("notify.done", drafted=report.drafted, new=report.new, refused=report.refused, sent=report.sent,
             skipped=report.skipped, waiting=report.waiting, failed=report.failed)
    return report
