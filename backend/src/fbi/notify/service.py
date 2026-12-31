"""The notifier: events in the database -> deduplicated messages -> a channel.

Events are read, never pushed: a shadow pick created, a pick settled, the
first real odds capture, a task that keeps failing, a silent worker. Each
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

What is told at once and what waits (UX-536, UX-603): at once, only what needs
him - a payment, a question, something that is broken - with the button that
opens it. Everything else is one message at seven in the morning
(fbi.notify.morning) and, on Mondays, another with his week (fbi.notify.week).
A problem is ONE message: when it ends, that same message turns green and says
how long it lasted (``of`` in the payload of the one that closes it). The picks
of the day are one too, which fills up as their matches end. He can also ask: a
button or a word in the chat.

Who loads this: the worker, which sends, and also the messenger, the API and the
readers' AI, which only draft. None of these may reach PrediGol Intelligence, so
nothing here does: what needs it is handed by the worker (``Hands``; the package
fbi.ownerbot).
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path
from typing import Any, Final, Protocol, cast

import httpx
import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.core.clock import now
from fbi.notify import side, words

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
         "payment_request_new",
         # The owner's bot in one voice (revision 0217; UX-603): the picks of the day, his week, what is new for the readers and the day the
         # searches ran out of money.
         "picks_day", "week", "release", "exa_cut")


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


Buttons = Sequence[Sequence[Sequence[str]]]
"""The buttons under a message, row by row: what each one says, the page of PrediGol it opens and, on the one that does what the message asks,
``DO`` (``["Confirmar el pago", "/admin/payments", "success"]``). They travel in the notice's payload (``buttons``): whoever drafts it says where
it leads, and the text needs no address."""
DO: Final = "success"
"""Telegram's name for a green button (InlineKeyboardButton.style; the others are «primary», blue, and «danger», red)."""
ASK: Final = "ask:"
"""A button whose page starts like this opens nothing: it asks the bot, which answers in the chat (``["Ver lo analizado", "ask:seen:2027-01-16"]``;
``fbi.ownerbot.menu``). Telegram takes 64 bytes of it at most."""


def button(text: str, page: str, *style: str) -> list[list[list[str]]]:
    """One button, alone in its row."""
    return [[[text, page, *style]]]


class Channel(Protocol):
    name: str

    def send(self, title: str, body: str, *, buttons: Buttons = (), bold: Collection[str] = (), quiet: bool = False) -> int | None:
        """Deliver or raise ChannelError; the number of the message in the chat, if there is one. ``bold``: what goes in bold where a line of the body
        starts with it (a heading, whole); ``quiet``: it arrives without a sound."""

    def edit(self, message: int, title: str, body: str, *, buttons: Buttons = (), bold: Collection[str] = ()) -> None:
        """Write again a message already sent, which makes no sound. ChannelError when it cannot be changed any more."""


class ChannelError(RuntimeError):
    """Delivery failed. The message says why without any credential in it. ``again``: the same message may go through
    later, because the channel did not answer or said it cannot now (if it was the answer that got lost, the owner reads
    the notice twice: better than never). Any other refusal is about the message or the credentials, and would be the
    same the next time."""

    def __init__(self, why: str, *, again: bool = False) -> None:
        super().__init__(why)
        self.again = again


def keyboard(buttons: Buttons) -> list[list[dict[str, str]]]:
    """The buttons as Telegram takes them: each with its whole address, or with what it asks the bot (``ASK``)."""
    return [[{"text": b[0], **({"callback_data": b[1].removeprefix(ASK)} if b[1].startswith(ASK) else {"url": f"{WEB_BASE}{b[1]}"}),
              **({"style": b[2]} if len(b) > 2 else {})} for b in row] for row in buttons]


def _marked(line: str, bold: Collection[str]) -> str:
    """A line as HTML, with what it starts with in bold if it is one of ``bold``."""
    head = max((b for b in bold if b and line.startswith(b)), key=len, default="")
    return (f"<b>{escape(head, quote=False)}</b>" if head else "") + escape(line[len(head):], quote=False)


def _hidden(lines: Sequence[str], bold: Collection[str]) -> str:
    return "\n".join([f"<b>{escape(lines[0], quote=False)}</b>", *(_marked(line, bold) for line in lines[1:])])


class TelegramChannel:
    name = "telegram"

    def __init__(self, token: str, chat_id: str, *, transport: httpx.BaseTransport | None = None) -> None:
        self._token = token
        self._chat_id = chat_id
        # A connection that is not made is tried twice more at once. Nothing has been sent by then, so no message can
        # arrive twice; it also covers the messages that have no queue behind them (the weekly reports, a communiqué).
        self._http = httpx.Client(base_url="https://api.telegram.org", timeout=15.0,
                                  transport=transport or httpx.HTTPTransport(retries=2))

    def _call(self, method: str, message: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        try:
            answer = self._http.post(f"/bot{self._token}/{method}", json={
                "chat_id": self._chat_id, "disable_web_page_preview": True, **message})
        except httpx.HTTPError as exc:
            # The URL carries the token: report the error class only.
            raise ChannelError(f"telegram unreachable ({type(exc).__name__})", again=True) from None
        try:
            said = answer.json()
        except ValueError:
            said = {}
        return answer.status_code, said if isinstance(said, dict) else {}

    def _write(self, method: str, title: str, body: str, buttons: Buttons, bold: Collection[str], extra: dict[str, Any]) -> dict[str, Any]:
        """The title in bold and the buttons under the text. Telegram refuses a message for its format with a 400 and delivers nothing: then it goes
        once more as plain text with its addresses written, because a notice is never lost for how it looks."""
        text, keys = f"{title}\n\n{body}"[:4000], keyboard(buttons)
        flat = [k for row in keys for k in row]
        code: int = 400
        said: dict[str, Any] = {}
        if all(k.get("url", "https://").startswith("https://") for k in flat):  # a button opens nothing else: on a computer of development the address is written
            code, said = self._call(method, {"text": _hidden(text.split("\n"), bold), "parse_mode": "HTML", **extra,
                                             **({"reply_markup": {"inline_keyboard": keys}} if keys else {})})
            if code == 400 and "not modified" in str(said.get("description", "")):
                return said
        if code == 400:
            addresses = "".join(f"\n{k['text']}: {k['url']}" for k in flat if "url" in k)
            code, said = self._call(method, {"text": text[:4000 - len(addresses)] + addresses, **extra})
        if code != 200:
            raise ChannelError(f"telegram answered HTTP {code}", again=code == 429 or code >= 500)
        return said

    def send(self, title: str, body: str, *, buttons: Buttons = (), bold: Collection[str] = (), quiet: bool = False) -> int | None:
        said = self._write("sendMessage", title, body, buttons, bold, {"disable_notification": True} if quiet else {})
        number = (said.get("result") or {}).get("message_id") if isinstance(said.get("result"), dict) else None
        return number if isinstance(number, int) else None

    def edit(self, message: int, title: str, body: str, *, buttons: Buttons = (), bold: Collection[str] = ()) -> None:
        self._write("editMessageText", title, body, buttons, bold, {"message_id": message})

    def close(self) -> None:
        self._http.close()


def channel_from_env(transport: httpx.BaseTransport | None = None) -> TelegramChannel | None:
    token, chat = os.environ.get("FBI_TELEGRAM_BOT_TOKEN"), os.environ.get("FBI_TELEGRAM_CHAT_ID")
    if token and chat:
        return TelegramChannel(token, chat, transport=transport)
    return None


def _fmt_pct(x: Any) -> str:
    return f"{float(x) * 100:.1f}%" if x is not None else "—"


NEXT_SQL = """
SELECT id, title, body, created_at, kind, payload FROM audit.notifications
 WHERE status = 'queued' AND id <> ALL(%(tried)s::bigint[]) AND (%(picks)s OR kind NOT IN ('shadow_pick', 'pick_settled'))
   AND (NOT payload ? 'not_before' OR (payload->>'not_before')::timestamptz <= %(at)s)
 ORDER BY (kind IN ('shadow_pick', 'pick_settled')), attempts, id LIMIT 1 FOR UPDATE SKIP LOCKED
"""
"""What goes out next: the operational messages (budget, worker, failures) before the shadow picks' news. With ten
thousand shadow picks a day the queue held 132,082 of them on 13 Oct 2026, and a budget alert queued behind them would
have waited weeks for its turn. Within each group, the ones tried least go first: a message the channel never takes does
not hold back the others. With the picks' notices off (FBI_NOTIFY_PICKS), what is already queued about picks stays queued,
untouched: nothing recorded is changed or deleted. ``not_before``: the hour a message is for, when it is written a
little earlier. One at a time and held while it is sent (UX-603): the notifier's run and
the bot, which sends as soon as there is something, never take the same one."""

REPEATED_FAILURES_SQL = """
SELECT job_type, count(*) AS runs, min(started_at) AS since, max(started_at) AS last_at, (array_agg(last_error ORDER BY started_at DESC))[1] AS last_error,
       bool_and(status = 'interrupted') AS cut
  FROM (SELECT job_type, status, started_at, last_error,
               max(started_at) FILTER (WHERE status NOT IN ('failed', 'interrupted')) OVER (PARTITION BY job_type) AS good
          FROM raw.ingestion_runs WHERE started_at > %s - interval '2 days' AND status <> 'running') x
 WHERE good IS NULL OR started_at > good
 GROUP BY job_type
HAVING count(*) FILTER (WHERE status = 'failed') >= 3 OR (count(*) >= 3 AND max(started_at) - min(started_at) >= interval '1 hour')
"""
"""A job that has not ended well since at least three runs ago. Three failures say it at once. Cuts have to last an hour as well: a restart cuts
whatever is running, and three deploys within the hour cut three runs of a job that takes five minutes with nothing wrong in it (26 Dec 2026,
9:34 p. m.: «Una tarea se corta cada vez: Correos y avisos a los lectores», and the next run ended well)."""


WORKS_AGAIN_SQL = """
SELECT told.job_type, told.dedup_key, told.since, last.finished_at AS until
  FROM (SELECT DISTINCT ON (payload->>'job_type') payload->>'job_type' AS job_type, dedup_key, payload ? 'again' AS closed, created_at,
               (payload->>'since')::timestamptz AS since
          FROM audit.notifications WHERE kind = 'job_failing' AND created_at > %s - interval '7 days'
         ORDER BY payload->>'job_type', id DESC) told
 CROSS JOIN LATERAL (SELECT r.status FROM raw.ingestion_runs r WHERE r.job_type = told.job_type AND r.status <> 'running'
                      ORDER BY r.started_at DESC LIMIT 1) newest
 CROSS JOIN LATERAL (SELECT min(r.finished_at) AS finished_at FROM raw.ingestion_runs r
                      WHERE r.job_type = told.job_type AND r.status = 'completed' AND r.started_at > coalesce(told.since, told.created_at)) last
 WHERE NOT told.closed AND newest.status = 'completed'
"""
"""The jobs the owner was told are failing whose last run ended well: he was told to write to PM, so he is told he no longer has to, and how long
it lasted, to the end of the first run that went well."""


SPENT_OUT: Final[Mapping[str, tuple[str, str]]] = {
    "exa": ("Se acabó el dinero de las búsquedas del mes", "Los partidos se analizan sin noticias nuevas hasta el {after}."),
    "lab": ("Se acabó el dinero de las pruebas del mes", "Lo que ven tus lectores sigue igual.")}
"""What each envelope is, when nothing is left of it, and what that means."""


SAID_AT: Final[Mapping[str, tuple[int, ...]]] = {"production": (50, 85, 100)}
"""The shares of the month at which he is told, without a sound (UX-603); of the other envelopes, only when nothing is left. In between, what is
spent is a line of the morning's message, with where the month is heading."""
SPEND_BUTTON: Final = button("Ver el gasto", "/admin/operation#tab=costs")


def at_once(r: dict[str, Any]) -> bool:
    """Whether a budget alert is told by itself. A projection is a forecast, and it cuts nothing."""
    return r["kind"] == "month" and int(r["threshold"]) in SAID_AT.get(str(r["scope"]), (100,))


def budget_draft(r: dict[str, Any], *, heading: Decimal | None = None) -> Draft:
    """The message of one budget alert (``ai.budget_alerts_all``): how much of the month's money is gone, where the month is heading (``heading``) and what
    happens when it is over. Keyed as it always was, so that a threshold told before is not told again."""
    scope, threshold, month = str(r["scope"]), int(r["threshold"]), r["month"]
    spent, budget = words.dollars(r["spent_usd"]), words.dollars(r["budget_usd"])
    first = month.replace(day=1)
    after = words.day((first + timedelta(days=32)).replace(day=1))
    left = max(0, (first + timedelta(days=32)).replace(day=1).toordinal() - r["created_at"].astimezone(OWNER_ZONE).date().toordinal() - 1)
    if scope == "production":
        title = "IA: se acabó el dinero del mes" if threshold >= 100 else f"IA: vas en el {threshold} % del mes"
        body = f"{spent} de {budget}" + (f", y faltan {words.n(left, 'día', 'días')}." if threshold < 100 and left else ".")
        if heading is not None and threshold < 100:
            body += f" A este ritmo cerraría en {words.dollars(heading)}."
        body += f"\n\nNo se analiza ningún partido más hasta el {after}." if threshold >= 100 else f"\n\nAl llegar al 100 % se deja de analizar hasta el {after}."
        return Draft("ai_budget", f"ai_budget:{month:%Y-%m}:{threshold}", title, body, {"threshold": threshold, "buttons": SPEND_BUTTON})
    title, what = SPENT_OUT.get(scope, (f"Se acabó el dinero del mes: {scope}", ""))
    return Draft("ai_budget", f"ai_budget:{month:%Y-%m}:{scope}:{r['kind']}:{threshold}", title, f"{spent} de {budget}. {what}".strip().replace("{after}", after),
                 {"threshold": threshold, "scope": scope, "buttons": SPEND_BUTTON})


TASK_NAMES: Final[dict[str, str]] = cast("dict[str, str]", json.loads(
    (Path(__file__).resolve().parent / "tasks_es.json").read_text(encoding="utf-8")))
"""Each job type as the console's «Estado del sistema» calls it (web/src/locales/es/admin.json, ``jobs``; a test holds the two equal)."""


def task_name(job_type: str) -> str:
    """«Cuotas en vivo», never ``live_odds_capture``; a job without a name yet is said by its code in words."""
    return TASK_NAMES.get(job_type, job_type.replace("_", " "))


OWNER_ZONE: Final = words.ZONE
_MONTHS: Final = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic")


def owner_time(at: datetime) -> str:
    """«26 dic, 9:40 a. m.»: the hour the owner lives in. The messages gave UTC, five hours ahead of his clock. Its last point ends a
    sentence too: none is written after it."""
    d = at.astimezone(OWNER_ZONE)
    return f"{d.day} {_MONTHS[d.month - 1]}, {words.clock(at)}"


def technical(error: str | None) -> str:
    """The machine's own words, apart and last: what the owner forwards, not what he has to read."""
    return f"\nDetalle técnico: {error[:300]}" if error else ""


STATE_BUTTON: Final = button("Ver el estado", "/admin/system")
JOURNEY: Final = "synthetic_journey"
"""The visit that does what a reader does: its failure is «PrediGol falla para tus lectores» (``synthetic_failed``), not one more task."""


def failing_draft(r: dict[str, Any], *, at: datetime) -> Draft:
    """A task that keeps failing, or is cut every time (``REPEATED_FAILURES_SQL``): once a day for as long as it lasts. What his readers miss, if they
    miss something (``words.STOPS``); if not, the name of the task. A run that did not end and is alone in it is not told: it runs again at its hour,
    and 37 of the owner's 50 messages of 26 Dec 2026 were of those."""
    job, stop = str(r["job_type"]), words.STOPS.get(str(r["job_type"]))
    since = words.sentence(f"Desde {words.when(r['since'], at)}")
    if stop is not None:
        title, said = stop.stopped, f"{since} {stop.means}"
    else:
        title = f"Una tarea {'se corta cada vez' if r['cut'] else 'falla'}: {task_name(job)}"
        said = f"{since} {'Se cortó' if r['cut'] else 'Falló'} las últimas {r['runs']} veces."
    return Draft("job_failing", f"job_failing:{job}:{r['last_at'].astimezone(OWNER_ZONE):%Y-%m-%d}", title,
                 f"{said}\n\n{words.TELL_PM}{technical(r['last_error'])}",
                 {"job_type": job, "since": r["since"].isoformat(), "readers": stop is not None, "bold": [words.DO_HEAD], "buttons": STATE_BUTTON})


def again_draft(r: dict[str, Any]) -> Draft:
    """The end of ``failing_draft``: the task works again and nobody has to be told. It is written over the message that told it (``of``)."""
    job = str(r["job_type"])
    stop, since, until = words.STOPS.get(job), r.get("since"), r.get("until")
    title = f"Ya funciona otra vez: {task_name(job)}" if stop is None else stop.works
    took = "" if since is None or until is None else (
        words.sentence(f"{'Falló durante' if stop is None else stop.was} {words.lasted(until - since)}, {words.span(since, until)}") + "\n\n")
    return Draft("job_failing", f"{r['dedup_key']}:again", title, f"{took}{words.NOTHING_TO_DO}", {"job_type": job, "again": True, "of": r["dedup_key"]})


MARKS: Final[dict[str, str]] = {"lifecycle_daily": "☀️", "picks_day": "🎯", "week": "📊", "payment_request_new": "👥", "ticket_new": "👥",
                                "worker_down": "🔴", "synthetic_failed": "🔴", "job_failing": "🟠", "outbox_failing": "🟠", "ai_budget": "🟠",
                                "ai_user_budget": "🟠", "exa_cut": "🟠", "release": "🟢"}
"""What the owner sees before reading, one drawing a class of message: his day, the picks, his week, a reader who needs him; red, his readers are left
without something; orange, it has to be looked at; and green (``AGAIN``) when it ended. It goes on the message and not on the record, which the
console shows in its own way."""
AGAIN: Final = "🟢"
STOPPED: Final = "🔴"
WAKES: Final = frozenset({"worker_down", "synthetic_failed"})
"""What sounds at night too: PrediGol does not work and somebody has to be told."""
CALM: Final = frozenset({"release", "ai_budget", "ai_user_budget", "exa_cut"})
"""What never sounds: it is for him to know."""
NIGHT: Final = (22, 7)


def dressed(kind: str, title: str, payload: Mapping[str, Any]) -> str:
    mark = AGAIN if payload.get("again") else STOPPED if payload.get("readers") else MARKS.get(kind)
    return f"{mark} {title}" if mark else title


def quiet(kind: str, payload: Mapping[str, Any], at: datetime, *, until: datetime | None = None) -> bool:
    """Whether a message arrives without a sound: at night or while he asked for none (``until``), unless it cannot wait; what is only for him to know;
    and whenever it says that something works again."""
    hour = at.astimezone(OWNER_ZONE).hour
    hushed = hour >= NIGHT[0] or hour < NIGHT[1] or (until is not None and at < until)
    return bool(payload.get("again")) or kind in CALM or (kind not in WAKES and hushed)


Finish = Callable[[psycopg.Connection, Mapping[str, Any], datetime], tuple[str, dict[str, Any]]]


@dataclass(frozen=True, slots=True)
class Hands:
    """What only the worker may read, handed by it (``fbi.ownerbot.hands``). Without it the notifier says the rest: a message with two halves leaves with the one it has."""

    drafts: Callable[[psycopg.Connection, datetime], list[Draft]] | None = None
    """More messages, beside the ones collected here: the picks of the day."""
    finish: Mapping[str, Finish] = field(default_factory=dict)
    """By the kind of a message, what adds its other half as it is sent: the whole text and what it carries."""
    living: Callable[[psycopg.Connection, Mapping[str, Any], datetime], Draft | None] | None = None
    """The message of the day's picks as it would be written now, from what the one already sent carries."""
    heading: Callable[[psycopg.Connection, datetime], Decimal | None] | None = None
    """What the AI will have cost by the end of the month if it goes on like this."""


EMPTY: Final = Hands()


def collect(conn: psycopg.Connection, *, at: datetime, hands: Hands = EMPTY) -> list[Draft]:
    from fbi.notify import coherence, morning, week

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
        cur.execute(REPEATED_FAILURES_SQL, (at,))
        drafts += [failing_draft(r, at=at) for r in cur.fetchall() if r["job_type"] != JOURNEY]  # the messenger says that one, as what it is
        cur.execute(WORKS_AGAIN_SQL, (at,))
        drafts += [again_draft(r) for r in cur.fetchall()]
        # ai.budget_alerts_all (migration 0110) reads the old table - production's month - and the envelopes' alerts
        cur.execute("SELECT month, threshold, spent_usd, budget_usd, created_at, scope, kind FROM ai.budget_alerts_all "
                    "WHERE created_at > %s - interval '40 days'", (at,))
        alerts = [r for r in cur.fetchall() if at_once(r)]
        new = {str(k) for (k,) in _told_not(conn, [budget_draft(r).dedup_key for r in alerts])}
        going = hands.heading(conn, at) if hands.heading is not None and new else None
        drafts += [budget_draft(r, heading=going) for r in alerts if budget_draft(r).dedup_key in new]
        cur.execute("SELECT worker_id, last_beat_at, tick_interval_s FROM raw.worker_heartbeats "
                    "ORDER BY last_beat_at DESC LIMIT 1")
        hb = cur.fetchone()
        if hb and hb["last_beat_at"] < at - timedelta(seconds=2 * int(hb["tick_interval_s"]) + 300):
            drafts.append(Draft("worker_down", f"worker_down:{hb['last_beat_at']:%Y%m%d%H}",
                                "El motor de tareas está detenido",
                                f"{words.sentence(f'Desde {words.when(hb["last_beat_at"], at)}')} Tus lectores ven los datos de esa hora.\n\n{words.TELL_PM}",
                                {"bold": [words.DO_HEAD], "buttons": STATE_BUTTON}))
    drafts += coherence.drafts(conn, at=at)  # IA-650: a match whose page has said two things for too long
    drafts += morning.missing(conn, at=at)
    drafts += week.missing(conn, at=at)
    drafts += hands.drafts(conn, at) if hands.drafts is not None else []
    return drafts


def _told_not(conn: psycopg.Connection, keys: Sequence[str]) -> list[tuple[str]]:
    """Of these keys, the ones no message has yet."""
    return conn.execute("SELECT k FROM unnest(%s::text[]) AS k WHERE NOT EXISTS (SELECT 1 FROM audit.notifications n WHERE n.dedup_key = k)", (list(keys),)).fetchall()


@dataclass
class NotifyReport:
    drafted: int = 0
    new: int = 0
    refused: int = 0
    sent: int = 0
    edited: int = 0
    skipped: int = 0
    waiting: int = 0
    failed: int = 0


NO_CHANNEL: Final = "no channel configured (FBI_TELEGRAM_BOT_TOKEN / FBI_TELEGRAM_CHAT_ID unset)"
OVER_ALREADY: Final = "it was over before it could be told"


def _bold(kind: str, payload: Mapping[str, Any]) -> tuple[str, ...]:
    from fbi.notify import morning

    return (*(morning.HEADINGS.values() if kind in (morning.KIND, "week") else ()), *payload.get("bold", ()))


def _close(conn: psycopg.Connection, nid: int, *, status: str, channel: str | None = None, error: str | None = None, message: int | None = None) -> None:
    conn.execute("UPDATE audit.notifications SET status = %s, channel = coalesce(%s, channel), last_error = %s, message_id = coalesce(%s, message_id), "
                 "attempts = attempts + (%s <> 'skipped')::int, sent_at = CASE WHEN %s = 'sent' THEN now() ELSE sent_at END WHERE id = %s",
                 (status, channel, error, message, status, status, nid))


SAME_SQL: Final = """
SELECT n.id, n.message_id FROM audit.notifications n JOIN audit.notifications told ON told.id = %s
 WHERE n.id <> told.id AND n.kind = %s AND n.payload->>'since' = %s AND n.payload->>'job_type' IS NOT DISTINCT FROM told.payload->>'job_type'
   AND n.message_id IS NOT NULL AND n.edited_at IS NULL ORDER BY n.id
"""
"""The other messages that told the same problem, one a day while it lasted."""


def _over(conn: psycopg.Connection, channel: Channel, nid: int, title: str, body: str, payload: Mapping[str, Any]) -> int | None:
    """The end of something the owner was told: written over the message that told it. The number of that message; 0 when there was nothing to write over
    because it had not been told yet, and then neither is; None when a message of its own has to say it."""
    told = conn.execute("SELECT id, status, message_id, kind, payload->>'since' FROM audit.notifications WHERE dedup_key = %s FOR UPDATE", (payload["of"],)).fetchone()
    if told is None:
        return None
    if told[1] == "queued":
        _close(conn, told[0], status="skipped", error=OVER_ALREADY)
        return 0
    if told[2] is None:
        return None
    try:
        channel.edit(int(told[2]), dressed("", title, payload), body, bold=tuple(payload.get("bold", ())))
    except ChannelError as exc:
        if exc.again:
            raise
        return None  # too old, or he deleted it
    conn.execute("UPDATE audit.notifications SET edited_at = now() WHERE id = %s", (told[0],))
    for nid_, other in conn.execute(SAME_SQL, (told[0], told[3], told[4])).fetchall():  # it lasted for days, and each of them told it
        try:
            channel.edit(int(other), dressed("", title, payload), body, bold=tuple(payload.get("bold", ())))
        except ChannelError:
            continue
        conn.execute("UPDATE audit.notifications SET edited_at = now() WHERE id = %s", (nid_,))
    return int(told[2])


def send_queued(conn: psycopg.Connection, channel: Channel | None, *, at: datetime, report: NotifyReport, hands: Hands = EMPTY) -> None:
    """What waits, one at a time, each kept as sent before the next is taken."""
    tried: list[int] = []
    until = side.quiet_until(conn, at=at)
    while len(tried) < SEND_BATCH:
        row = conn.execute(NEXT_SQL, {"tried": tried, "picks": picks_notices_on(), "at": at}).fetchone()
        if row is None:
            break
        nid, title, body, created_at, kind, payload = row
        tried.append(nid)
        if kind in hands.finish and "parts" in payload:
            body, payload = hands.finish[kind](conn, payload, at)
        if channel is None:
            conn.execute("UPDATE audit.notifications SET body = %s, payload = %s WHERE id = %s", (body, json.dumps(payload), nid))
            _close(conn, nid, status="skipped", error=NO_CHANNEL)
            report.skipped += 1
            conn.commit()
            continue
        try:
            number = _over(conn, channel, nid, title, body, payload) if payload.get("of") else None
            if number is None:
                number = channel.send(dressed(kind, title, payload), body, buttons=payload.get("buttons", ()), bold=_bold(kind, payload),
                                      quiet=quiet(kind, payload, at, until=until))
            elif number:
                report.edited += 1
        except ChannelError as exc:
            keep = exc.again and created_at > at - KEEP_TRYING
            _close(conn, nid, status="queued" if keep else "failed", channel=channel.name, error=str(exc))
            report.waiting += keep
            report.failed += not keep
            conn.commit()
            if exc.again:
                return  # the rest would wait 15 seconds each for the same silence
            continue
        if number == 0:
            _close(conn, nid, status="skipped", error=OVER_ALREADY)
            report.skipped += 1
        else:
            conn.execute("UPDATE audit.notifications SET body = %s, payload = %s WHERE id = %s", (body, json.dumps(payload), nid))
            _close(conn, nid, status="sent", channel=channel.name, message=number)
            report.sent += 1
        conn.commit()
    conn.commit()


LIVING_SQL = """
SELECT id, title, body, payload, message_id FROM audit.notifications
 WHERE kind = 'picks_day' AND status = 'sent' AND message_id IS NOT NULL AND NOT payload ? 'done' AND created_at > %s - interval '40 hours'
 ORDER BY id FOR UPDATE SKIP LOCKED
"""


def keep_up(conn: psycopg.Connection, channel: Channel, *, at: datetime, report: NotifyReport, hands: Hands) -> None:
    """The message of the day's picks, written again as they end (UX-603): it makes no sound, and only when it would say something else."""
    if hands.living is None:
        return
    for nid, title, body, payload, message in conn.execute(LIVING_SQL, (at,)).fetchall():
        now_ = hands.living(conn, payload, at)
        if now_ is None or (now_.title, now_.body, now_.payload.get("buttons")) == (title, body, payload.get("buttons")):
            continue
        try:
            channel.edit(int(message), dressed("picks_day", now_.title, now_.payload), now_.body, buttons=now_.payload["buttons"], bold=_bold("picks_day", now_.payload))
        except ChannelError as exc:
            log.warning("notify.edit_failed", kind="picks_day", error=str(exc)[:200])
            if exc.again:
                continue
            now_.payload["done"] = True  # it cannot be changed any more
        conn.execute("UPDATE audit.notifications SET title = %s, body = %s, payload = %s, edited_at = now() WHERE id = %s",
                     (now_.title, now_.body, json.dumps(now_.payload), nid))
        report.edited += 1
    conn.commit()


def record(conn: psycopg.Connection, drafts: Sequence[Draft], *, report: NotifyReport) -> None:
    """The drafts that are new, each in a savepoint: one the database refuses is reported, and does not take the rest of the run's messages with it."""
    for d in drafts:
        try:
            with conn.transaction():
                report.new += max(conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) VALUES (%s,%s,%s,%s,%s) "
                                               "ON CONFLICT (dedup_key) DO NOTHING",
                                               (d.kind, d.dedup_key, d.title, d.body, json.dumps(d.payload))).rowcount, 0)
        except psycopg.Error as exc:
            report.refused += 1
            log.error("notify.draft_refused", kind=d.kind, dedup_key=d.dedup_key, error=type(exc).__name__, detail=str(exc).splitlines()[0][:200])


def run_notifier(conn: psycopg.Connection, channel: Channel | None, *, at: datetime | None = None, hands: Hands = EMPTY) -> NotifyReport:
    at = at or now()
    report = NotifyReport()
    drafts = collect(conn, at=at, hands=hands)
    report.drafted = len(drafts)
    record(conn, drafts, report=report)
    conn.commit()
    send_queued(conn, channel, at=at, report=report, hands=hands)
    if channel is not None:
        keep_up(conn, channel, at=at, report=report, hands=hands)
    log.info("notify.done", drafted=report.drafted, new=report.new, refused=report.refused, sent=report.sent, edited=report.edited,
             skipped=report.skipped, waiting=report.waiting, failed=report.failed)
    return report
