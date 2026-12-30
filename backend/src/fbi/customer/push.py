"""What a reader keeps of their notices on their devices, and the rules every notice obeys (plan UX, B7; section 34).

    devices      the browsers the reader allowed: subscribed with a known push service only (no request to an address a
                 client chose), listed, revoked by the reader; at most MAX_DEVICES live at once
    how much     «Lo importante» (IMPORTANT), «Todo» or «Elijo yo» (UX-594): what matters until the reader says otherwise. A team may be told
                 apart - more of one, less or nothing of another - and a match too: the closest one wins (``Choices``, ``team_topics``)
    bells        of a match: «avísame N minutos antes» (15, 30 or 60), each of its goals and its end, its start and its half-time - or
                 nothing at all of it. One that starts within 7 days or is being played; at most MAX_ALERTS at once
    queue        ``queue`` writes a notice once per reader and key, with its quiet hours and its expiry; the messenger
                 sends it (``fbi.messaging.push_jobs.dispatch``)
    rules        quiet hours, 22:00-07:00 in the reader's zone or the ones they chose: what falls inside waits for their end and is
                 dropped if it is no longer useful by then - a reminder the reader asked for goes anyway, and so does what happens in a
                 match that began outside them (``fbi.messaging.push_jobs.live_notices`` decides it). Of a match, the last notice takes
                 the place of the one before, and what ends together is told together: none is lost for being the fourth of its day, as
                 they were until UX-594. SAFETY_CAP is only a net under a mistake

Not in Telegram: the bot is for asking (the owner, 30 Dec 2026).

Nothing is offered or sent unless FBI_PUSH is on (on while the line is absent: the owner approved the plan; =0 stops
everything without a deploy) AND the owner has set PrediGol's VAPID key (P12). Nothing of PrediGol Intelligence reads
any of this; the words of a notice come from what the reader saved or follows and the match's public facts.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Final, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.core.env import environment
from fbi.customer import wellbeing
from fbi.customer.db import CustomerError, write_connection
from fbi.messaging import push as protocol
from fbi.messaging import push_texts as texts
from fbi.messaging.clock import Locale
from fbi.messaging.templates import BROWSERS as BROWSER_WORDS
from fbi.messaging.templates import SYSTEMS as SYSTEM_WORDS

log = structlog.get_logger("customer.push")

SWITCH: Final = "FBI_PUSH"
OF_A_TEAM: Final = ("lineup", "start", "goals", "reds", "half", "end", "story")
"""What a team tells: its line-ups and a change of the hour, that it begins, each goal, a man sent off, the half-time, how it ended and the chronicle."""
CATEGORIES: Final = (*OF_A_TEAM, "saved_goals", "result", "picks", "pools", "challenge", "digest", "account")
"""What a reader can switch on and off. ``change`` goes with ``lineup`` (``topic_of``); ``reminder`` exists only when they ring a bell, ``test`` is
their own and ``security`` is always told."""
IMPORTANT: Final = frozenset({"lineup", "goals", "reds", "end", "saved_goals", "result", "picks", "pools", "account"})
"""«Lo importante», what a new reader starts with."""
LEVELS: Final = ("important", "all", "mine")
IN_PLAY: Final = ("start", "goals", "reds", "half", "end", "saved_goals")
ANY_HOUR: Final = ("reminder", "test", *IN_PLAY)
"""What the quiet hours do not hold: what the reader asked for, and what happens in a match, that the job decides match by match."""
SAFETY_CAP: Final = 80
"""A net, not a rule: no reader is told more than this in a day, whatever goes wrong."""
UNCOUNTED: Final = ("reminder", "test", "security", "account")
ALERT_MINUTES: Final = (15, 30, 60)
ALERT_AHEAD: Final = timedelta(days=7)
MAX_ALERTS: Final = 30
STARTED_LATE: Final = timedelta(minutes=30)
"""A match past its hour that nobody has said is in play yet: its goals can be asked for."""
MAX_DEVICES: Final = 10
TESTS_PER_DAY: Final = 3
RETENTION: Final = timedelta(days=90)
"""Sent and dropped notices, then deleted (with the product events' retention switch, FBI_EVENTS_PURGE)."""
REVOKED_RETENTION: Final = timedelta(days=30)
FAMILIES: Final = ("chrome", "firefox", "safari", "edge", "other")
SYSTEMS: Final = ("android", "ios", "windows", "macos", "linux", "other")
_ON: Final = frozenset({"1", "on", "true", "yes"})

Category = Literal["lineup", "start", "goals", "reds", "half", "end", "story", "saved_goals", "result", "picks", "pools", "challenge", "digest",
                   "account", "change", "security", "reminder", "test"]
Level = Literal["important", "all", "mine"]
Mode = Literal["profile", "own", "none"]
"""What a reader hears of one team: as in their profile, what they chose for it, or nothing."""
PAGE: Final = re.compile(r"^/([A-Za-z0-9_?=&#.-][A-Za-z0-9/_?=&#.-]{0,198})?$")
"""The page of PrediGol a notice opens: a path, never another site (not even ``//host``) - customer.push_notices.url."""


def enabled() -> bool:
    """``FBI_PUSH``: on while absent or empty, off for =0 (or a value it cannot read)."""
    raw = environment().get(SWITCH)
    if raw is None or not raw.strip():
        return True
    return raw.strip().lower() in _ON


INBOX_SWITCH: Final = "FBI_INBOX"


def inbox_on() -> bool:
    """``FBI_INBOX`` (off by default): the reader's «Avisos» (plan maestro UX/UI 2026, decision 1). On, a notice is decided
    for every reader with its category on - with or without a device - and the reader can read the last 30 days of them."""
    return (environment().get(INBOX_SWITCH) or "").strip().lower() in _ON


def available() -> bool:
    """Whether notices can be offered and sent: the switch on and PrediGol's VAPID key set (P12)."""
    if not enabled():
        return False
    try:
        return protocol.vapid_from_env() is not None
    except protocol.PushError:
        log.error("push.bad_vapid_key")
        return False


def zone_of(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "America/Bogota")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("America/Bogota")


@dataclass(frozen=True, slots=True)
class Quiet:
    """The hours of a reader in which nothing arrives. From an hour to the same one: they want none."""

    start: time = time(22, 0)
    end: time = time(7, 0)


NIGHT: Final = Quiet()


def quiet_until(at: datetime, zone: str | None, quiet: Quiet = NIGHT) -> datetime | None:
    """The end of the quiet hours ``at`` falls in, in the reader's zone, or None outside them."""
    tz = zone_of(zone)
    local = at.astimezone(tz)
    said, day = local.time(), local.date()
    if quiet.start <= quiet.end:
        inside = quiet.start <= said < quiet.end
    else:
        inside = said >= quiet.start or said < quiet.end
        day += timedelta(days=said >= quiet.start)
    return datetime.combine(day, quiet.end, tzinfo=tz).astimezone(UTC) if inside else None


# ── how much a reader is told ─────────────────────────────────────────────────────────

def topic_of(category: str) -> str:
    """The switch a notice obeys: a match that changed its hour goes with the line-ups («Antes del partido»)."""
    return "lineup" if category == "change" else category


@dataclass(frozen=True, slots=True)
class Choices:
    """What a reader chose for all their notices. A reader without a row in ``customer.preferences`` has these."""

    level: Level = "important"
    off: frozenset[str] = frozenset()
    quiet: Quiet = NIGHT

    def wants(self, topic: str) -> bool:
        if topic not in CATEGORIES:
            return True
        return topic in IMPORTANT if self.level == "important" else self.level == "all" or topic not in self.off

    def shown(self) -> dict[str, bool]:
        return {c: self.wants(c) for c in CATEGORIES}


CHOICES: Final = "p.notice_level, p.push_off, p.quiet_from, p.quiet_to"
"""What ``choices_of`` reads, of ``customer.preferences p``: every job asks for the same."""


def choices_of(row: Mapping[str, Any]) -> Choices:
    if row["notice_level"] is None:
        return Choices()
    quiet = NIGHT if row["quiet_from"] is None else Quiet(time(row["quiet_from"]), time(row["quiet_to"]))
    return Choices(row["notice_level"], frozenset(row["push_off"] or ()), quiet)


def choices(conn: psycopg.Connection[Any], user_id: int) -> Choices:
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(f"SELECT {CHOICES} FROM customer.preferences p WHERE p.user_id = %s", (user_id,)).fetchone()
    return Choices() if row is None else choices_of(row)


def team_topics(mine: Choices, *, notify: bool, notices: Sequence[str] | None) -> frozenset[str]:
    """What a reader wants told of a team they follow: nothing, what they chose for it, or the same as of the others."""
    if not notify:
        return frozenset()
    return frozenset(notices) if notices is not None else frozenset(t for t in OF_A_TEAM if mine.wants(t))


def local_day(at: datetime, zone: str | None) -> date:
    return at.astimezone(zone_of(zone)).date()


def day_bounds(day: date, zone: str | None) -> tuple[datetime, datetime]:
    tz = zone_of(zone)
    start = datetime.combine(day, time(0, 0), tzinfo=tz)
    return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)


# ── the queue ─────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Of:
    """The match a notice is about: its minute and what «Avisos» writes in its line, whether a goal still waits for who scored it."""

    fixture_id: int
    moment: str | None = None
    line: str | None = None
    unnamed: bool = False


def queue(conn: psycopg.Connection[Any], *, user_id: int, category: Category, key: str, title: str, body: str,
          url: str, at: datetime, expires_at: datetime, zone: str | None, not_before: datetime | None = None,
          quiet: Quiet | None = None, match: Of | None = None, silent: bool = False) -> int | None:
    """One notice in the caller's transaction, once per reader and key: its id, or None when it was queued before or
    would arrive too late to be of use. Inside the quiet hours it waits for their end - not a reminder the reader asked
    for, not what happens in a match, not their own test. ``silent``: it arrives without a sound."""
    if not PAGE.fullmatch(url):
        raise ValueError("a notice opens a page of PrediGol")
    start = max(not_before or at, at)
    if category not in ANY_HOUR:
        start = quiet_until(start, zone, quiet or choices(conn, user_id).quiet) or start
    if start >= expires_at:
        return None
    row = conn.execute("""
        INSERT INTO customer.push_notices (user_id, category, dedup_key, title, body, url, created_at, not_before, expires_at, fixture_id, moment, line, silent, unnamed)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (user_id, dedup_key) DO NOTHING RETURNING id
    """, (user_id, category, key, title[:120], body[:300], url, at, start, expires_at, match.fixture_id if match else None, match.moment if match else None,
          match.line[:160] if match and match.line else None, silent, match.unnamed if match else False)).fetchone()
    return int(row[0]) if row else None


def device_name(family: str, system: str, locale: Locale) -> str:
    """«Chrome en Android», «Safari on iPhone»."""
    browser, on = BROWSER_WORDS.get(family, BROWSER_WORDS["other"])[locale], SYSTEM_WORDS.get(system, SYSTEM_WORDS["other"])[locale]
    return f"{browser} en {on}" if locale == "es" else f"{browser} on {on}"


def sign_in_notice(conn: psycopg.Connection[Any], *, user_id: int, language: str | None, zone: str | None,
                   browser: str, system: str, session_id: str, at: datetime) -> bool:
    """A sign-in from a browser and system the account had not used (``fbi.auth.account_mail``), on the reader's devices
    too when they receive notices, whatever they left - in the caller's transaction. The e-mail goes regardless: security
    never depends on push alone."""
    if not available():
        return False
    live = conn.execute("SELECT 1 FROM customer.push_subscriptions WHERE user_id = %s AND revoked_at IS NULL LIMIT 1",
                        (user_id,)).fetchone()
    if live is None:
        return False
    locale = texts.locale_of(language)
    w = texts.new_sign_in(device_name(browser, system, locale), locale)
    return queue(conn, user_id=user_id, category="security", key=f"account:sign_in:{session_id[:24]}", title=w.title,
                 body=w.body, url="/profile#security", at=at, expires_at=at + timedelta(days=1), zone=zone) is not None


def email_change_notice(conn: psycopg.Connection[Any], *, user_id: int, language: str | None, zone: str | None, grant: int, at: datetime) -> None:
    """A change of e-mail was asked for (``fbi.auth.email_change``), told on the reader's devices and in «Avisos» too: the mailbox in use, where the
    e-mail goes, may be one that no longer works (SEG-043). Once for each request."""
    w = texts.email_change_asked(texts.locale_of(language))
    queue(conn, user_id=user_id, category="security", key=f"account:email_change:{grant}", title=w.title, body=w.body, url="/profile#security",
          at=at, expires_at=at + timedelta(days=1), zone=zone)


def account_notice(conn: psycopg.Connection[Any], user_id: int, *, key: str, url: str, at: datetime,
                   says: Callable[[Locale, str | None], texts.Words]) -> int | None:
    """What a person did about the reader's account - their payment confirmed, their question answered -, in the transaction that did it:
    on their devices and in «Avisos», if they want what is of their account (UX-594). The e-mail goes regardless."""
    if not (available() or inbox_on()) or not choices(conn, user_id).wants("account"):
        return None
    row = conn.execute("SELECT language, timezone FROM auth.users WHERE id = %s AND status = 'active'", (user_id,)).fetchone()
    if row is None:
        return None
    w = says(texts.locale_of(row[0]), row[1])
    return queue(conn, user_id=user_id, category="account", key=key, title=w.title, body=w.body, url=url, at=at, expires_at=at + timedelta(days=3), zone=row[1])


# ── what the reader keeps ─────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Device:
    id: int
    family: str
    system: str
    installed: bool
    created_at: datetime
    last_ok_at: datetime | None


@dataclass(frozen=True)
class TeamChoice:
    """What a reader hears of one of their teams. ``topics``: what they get of it, whichever way it was decided."""

    team_id: int
    mode: Mode
    topics: tuple[str, ...]


@dataclass(frozen=True)
class State:
    available: bool
    public_key: str | None
    devices: list[Device]
    choices: Choices
    teams: list[TeamChoice]


DEVICES_SQL = """
SELECT id, family, system, installed, created_at, last_ok_at FROM customer.push_subscriptions
 WHERE user_id = %s AND revoked_at IS NULL ORDER BY created_at DESC, id DESC
"""


def _team(mine: Choices, row: Mapping[str, Any]) -> TeamChoice:
    topics = team_topics(mine, notify=bool(row["notify"]), notices=row["notices"])
    mode: Mode = "none" if not row["notify"] else "own" if row["notices"] is not None else "profile"
    return TeamChoice(int(row["team_id"]), mode, tuple(t for t in OF_A_TEAM if t in topics))


def teams(conn: psycopg.Connection[Any], user_id: int, mine: Choices) -> list[TeamChoice]:
    """Every team a reader follows, in their order, and what they hear of each."""
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute("SELECT team_id, notify, notices FROM customer.favorites WHERE user_id = %s AND kind = 'team' ORDER BY created_at, ref_id", (user_id,)).fetchall()
    return [_team(mine, r) for r in rows]


def state(conn: psycopg.Connection[Any], user_id: int) -> State:
    """The reader's devices, how much they are told and of which team, and whether push can be offered at all (with the key
    the browser subscribes with)."""
    on = available()
    vapid = protocol.vapid_from_env() if on else None
    with conn.cursor(row_factory=dict_row) as cur:
        devices = [Device(**r) for r in cur.execute(DEVICES_SQL, (user_id,)).fetchall()]
    mine = choices(conn, user_id)
    return State(available=on, public_key=vapid.public if vapid else None, devices=devices, choices=mine, teams=teams(conn, user_id, mine))


def _off() -> CustomerError:
    return CustomerError(404, "push_off", "notices on devices are not available")


def subscribe(user_id: int, *, endpoint: str, device_key: str, auth_secret: str, family: str, system: str,
              installed: bool, at: datetime) -> Device:
    """A browser allowed by the reader. The same browser again keeps its row; a browser another account had (a shared
    device) is that account's no longer (``replaced``). 422 ``unknown_push_service`` for an address that is not a known
    push service, ``bad_key`` for keys that cannot encrypt; 404 ``push_off``."""
    if not available():
        raise _off()
    if not protocol.allowed_endpoint(endpoint):
        raise CustomerError(422, "unknown_push_service", "not the address of a known push service")
    try:
        protocol.public_key_from(device_key)
        if len(protocol.b64url_decode(auth_secret)) != 16:
            raise protocol.PushError("auth")
    except (protocol.PushError, ValueError) as exc:
        raise CustomerError(422, "bad_key", "the browser's keys cannot be used") from exc
    device_key, auth_secret = device_key.rstrip("="), auth_secret.rstrip("=")
    family = family if family in FAMILIES else "other"
    system = system if system in SYSTEMS else "other"
    with write_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('customer.push_subscriptions'), %s)", (user_id % 2**31,))
        live = cur.execute("SELECT id, user_id FROM customer.push_subscriptions WHERE endpoint = %s AND revoked_at IS NULL",
                           (endpoint,)).fetchone()
        if live and int(live["user_id"]) == user_id:
            cur.execute("UPDATE customer.push_subscriptions SET installed = installed OR %s, family = %s, system = %s "
                        "WHERE id = %s RETURNING id, family, system, installed, created_at, last_ok_at",
                        (installed, family, system, live["id"]))
            row = cur.fetchone()
            assert row is not None
            return Device(**row)
        if live:
            conn.execute("UPDATE customer.push_subscriptions SET revoked_at = %s, revoked_reason = 'replaced' WHERE id = %s",
                         (at, live["id"]))
        # past the ceiling, the oldest of the reader's own browsers gives way
        conn.execute("""
            UPDATE customer.push_subscriptions SET revoked_at = %s, revoked_reason = 'replaced'
             WHERE id IN (SELECT id FROM customer.push_subscriptions WHERE user_id = %s AND revoked_at IS NULL
                           ORDER BY created_at DESC, id DESC OFFSET %s)
        """, (at, user_id, MAX_DEVICES - 1))
        cur.execute("""
            INSERT INTO customer.push_subscriptions (user_id, endpoint, p256dh, auth, family, system, installed,
                                                     created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id, family, system, installed, created_at, last_ok_at
        """, (user_id, endpoint, device_key, auth_secret, family, system, installed, at))
        row = cur.fetchone()
        assert row is not None
    log.info("push.subscribed", user_id=user_id, family=family, system=system, installed=installed)
    return Device(**row)


def unsubscribe(user_id: int, *, at: datetime, endpoint: str | None = None, device_id: int | None = None) -> bool:
    """A browser the reader stops (its address, from that browser; or its id, from the list of another). Only the
    reader's own; idempotent. True when one was live."""
    if endpoint is None and device_id is None:
        raise CustomerError(422, "no_device", "which device")
    with write_connection() as conn:
        n = conn.execute("""
            UPDATE customer.push_subscriptions SET revoked_at = %s, revoked_reason = 'unsubscribed'
             WHERE user_id = %s AND revoked_at IS NULL AND (endpoint = %s OR id = %s)
        """, (at, user_id, endpoint, device_id)).rowcount
    return n > 0


def set_categories(user_id: int, values: Mapping[str, bool]) -> dict[str, bool]:
    """Switch categories on or off (only those named; the rest stay as the reader had them): from then on, «Elijo yo». 422
    ``unknown_category``."""
    unknown = sorted(set(values) - set(CATEGORIES))
    if unknown:
        raise CustomerError(422, "unknown_category", f"no category {unknown[0]!r}")
    with write_connection() as conn:
        now_on = {**choices(conn, user_id).shown(), **values}
        conn.execute("""
            INSERT INTO customer.preferences (user_id, notice_level, push_off) VALUES (%s, 'mine', %s)
            ON CONFLICT (user_id) DO UPDATE SET notice_level = 'mine', push_off = EXCLUDED.push_off, updated_at = now()
        """, (user_id, sorted(c for c, on in now_on.items() if not on)))
    return now_on


def set_level(user_id: int, level: Level) -> Choices:
    """«Lo importante», «Todo» or «Elijo yo»: the last one starts from what the reader had. 422 ``unknown_level``."""
    if level not in LEVELS:
        raise CustomerError(422, "unknown_level", f"no level {level!r}")
    if level == "mine":
        set_categories(user_id, {})
    with write_connection() as conn:
        if level != "mine":
            conn.execute("INSERT INTO customer.preferences (user_id, notice_level) VALUES (%s, %s) "
                         "ON CONFLICT (user_id) DO UPDATE SET notice_level = EXCLUDED.notice_level, updated_at = now()", (user_id, level))
        return choices(conn, user_id)


def set_quiet(user_id: int, start: int, end: int) -> Quiet:
    """The hours in which nothing arrives, from one o'clock to another; from one to the same, none. 422 ``bad_hours``."""
    if not (0 <= start <= 23 and 0 <= end <= 23):
        raise CustomerError(422, "bad_hours", "an hour goes from 0 to 23")
    with write_connection() as conn:
        conn.execute("INSERT INTO customer.preferences (user_id, quiet_from, quiet_to) VALUES (%s, %s, %s) "
                     "ON CONFLICT (user_id) DO UPDATE SET quiet_from = EXCLUDED.quiet_from, quiet_to = EXCLUDED.quiet_to, updated_at = now()", (user_id, start, end))
        # what was waiting for the end of the old hours waits for the end of the new ones, or for nothing
        conn.execute("UPDATE customer.push_notices SET not_before = LEAST(not_before, now()) WHERE user_id = %s AND status = 'queued' AND category <> ALL(%s)",
                     (user_id, list(ANY_HOUR)))
    return Quiet(time(start), time(end))


def set_team(user_id: int, team_id: int, mode: Mode, topics: Sequence[str] = ()) -> TeamChoice:
    """What a reader hears of one of their teams. 404 ``not_followed``, 422 ``unknown_category``."""
    unknown = sorted(set(topics) - set(OF_A_TEAM))
    if unknown:
        raise CustomerError(422, "unknown_category", f"a team tells no {unknown[0]!r}")
    own = [t for t in OF_A_TEAM if t in topics] if mode == "own" else None
    with write_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute("UPDATE customer.favorites SET notify = %s, notices = %s WHERE user_id = %s AND kind = 'team' AND ref_id = %s RETURNING team_id, notify, notices",
                          (mode != "none" and own != [], own or None, user_id, team_id)).fetchone()
        if row is None:
            raise CustomerError(404, "not_followed", "the reader does not follow that team")
        return _team(choices(conn, user_id), row)


@dataclass(frozen=True)
class Last:
    title: str
    at: datetime
    arrived: bool


def last_notice(conn: psycopg.Connection[Any], user_id: int) -> Last | None:
    """The last notice that left for a device of the reader, or that could not reach any: what «¿No te llegan los avisos?» looks at first."""
    row = conn.execute("SELECT title, coalesce(sent_at, not_before), status = 'sent' FROM customer.push_notices WHERE user_id = %s "
                       "AND (status = 'sent' OR dropped = 'failed') ORDER BY coalesce(sent_at, not_before) DESC, id DESC LIMIT 1", (user_id,)).fetchone()
    return None if row is None else Last(str(row[0]), row[1], bool(row[2]))


def send_test(user_id: int, *, title: str, body: str, at: datetime) -> int:
    """The reader's own test, now (no quiet hours, not counted): 409 ``no_device`` without a live device, 429
    ``too_many_tests`` past TESTS_PER_DAY in a day, 404 ``push_off``."""
    if not available():
        raise _off()
    with write_connection() as conn:
        live = conn.execute("SELECT count(*) FROM customer.push_subscriptions WHERE user_id = %s AND revoked_at IS NULL",
                            (user_id,)).fetchone()
        if not live or not int(live[0]):
            raise CustomerError(409, "no_device", "no device receives notices")
        tests = conn.execute("SELECT count(*) FROM customer.push_notices WHERE user_id = %s AND category = 'test' "
                             "AND created_at > %s", (user_id, at - timedelta(days=1))).fetchone()
        if tests and int(tests[0]) >= TESTS_PER_DAY:
            raise CustomerError(429, "too_many_tests", "enough tests for today")
        notice = queue(conn, user_id=user_id, category="test", key=f"test:{int(at.timestamp() * 1000)}", title=title,
                       body=body, url="/profile#notifications", at=at, expires_at=at + timedelta(minutes=10), zone=None)
    assert notice is not None
    return notice


# ── the bell of a match ───────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Alert:
    fixture_id: int
    on: bool
    minutes_before: int | None
    kickoff_at: datetime | None
    goals: bool = False
    more: bool = False
    """Also when it starts and its half-time."""
    muted: bool = False
    """Nothing of this match: the reader will watch it later, or does not want to know."""


def alert(conn: psycopg.Connection[Any], user_id: int, fixture_id: int) -> Alert:
    row = conn.execute("""
        SELECT f.kickoff_at, a.minutes_before, a.goals, a.more, a.muted FROM core.fixtures f
          LEFT JOIN customer.match_alerts a ON a.fixture_id = f.id AND a.user_id = %s
         WHERE f.id = %s
    """, (user_id, fixture_id)).fetchone()
    if row is None:
        raise CustomerError(404, "not_found", "no such match")
    return Alert(fixture_id=fixture_id, on=row[2] is not None and not row[4], minutes_before=row[1], kickoff_at=row[0], goals=bool(row[2]), more=bool(row[3]), muted=bool(row[4]))


BELLS_SQL = """
SELECT a.fixture_id, f.kickoff_at, a.minutes_before, a.goals FROM customer.match_alerts a
  JOIN core.fixtures f ON f.id = a.fixture_id
 WHERE a.user_id = %s AND a.minutes_before IS NOT NULL AND f.kickoff_at > %s AND f.status_group = 'scheduled'
 ORDER BY f.kickoff_at, a.fixture_id
"""


def bells(conn: psycopg.Connection[Any], user_id: int, at: datetime) -> list[Alert]:
    """The bells the reader rang for matches still to be played, soonest first (Home's «Tus avisos»)."""
    return [Alert(fixture_id=int(r[0]), on=True, minutes_before=int(r[2]), kickoff_at=r[1], goals=bool(r[3]))
            for r in conn.execute(BELLS_SQL, (user_id, at)).fetchall()]


def set_alert(user_id: int, fixture_id: int, *, minutes_before: int | None, at: datetime, goals: bool = False, more: bool = False, muted: bool = False) -> Alert:
    """Ring a match's bell (or change it): so many minutes before it starts, each of its goals and its end, its start and half-time; or ``muted``,
    nothing of it. In play, the minutes no longer mean anything. 404 ``not_found``; 422 ``bad_minutes``, ``match_started`` once it has
    started (over, for the rest), ``too_far`` more than 7 days ahead, ``too_many_alerts`` past MAX_ALERTS bells to come; 404 ``push_off``."""
    if not available():
        raise _off()
    if muted:
        minutes_before, goals, more = None, False, False
    if minutes_before not in ((*ALERT_MINUTES, None) if goals or more or muted else ALERT_MINUTES):
        raise CustomerError(422, "bad_minutes", f"{', '.join(map(str, ALERT_MINUTES))} minutes before")
    with write_connection() as conn:
        row = conn.execute("SELECT kickoff_at, status_group FROM core.fixtures WHERE id = %s", (fixture_id,)).fetchone()
        if row is None:
            raise CustomerError(404, "not_found", "no such match")
        kickoff, group = row
        to_come = group == "scheduled" and kickoff > at
        if not to_come and not (minutes_before is None and (group == "live" or (group == "scheduled" and at - kickoff < STARTED_LATE))):
            raise CustomerError(422, "match_started", "the match has started")
        if kickoff - at > ALERT_AHEAD:
            raise CustomerError(422, "too_far", "a bell is rung within the 7 days before the match")
        n = conn.execute("""
            SELECT count(*) FROM customer.match_alerts a JOIN core.fixtures f ON f.id = a.fixture_id
             WHERE a.user_id = %s AND f.kickoff_at > %s AND a.fixture_id <> %s AND NOT a.muted
        """, (user_id, at, fixture_id)).fetchone()
        if n and int(n[0]) >= MAX_ALERTS and not muted:
            raise CustomerError(422, "too_many_alerts", f"at most {MAX_ALERTS} bells at once")
        conn.execute("""
            INSERT INTO customer.match_alerts (user_id, fixture_id, minutes_before, goals, more, muted, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id, fixture_id) DO UPDATE SET minutes_before = EXCLUDED.minutes_before, goals = EXCLUDED.goals, more = EXCLUDED.more, muted = EXCLUDED.muted
        """, (user_id, fixture_id, minutes_before, goals, more, muted, at))
        # a reminder already queued for other minutes gives way to the new one; of a match the reader silenced, nothing that waits goes out
        conn.execute("DELETE FROM customer.push_notices WHERE user_id = %s AND status = 'queued' AND (category = 'reminder' AND dedup_key LIKE %s OR %s AND fixture_id = %s)",
                     (user_id, f"reminder:{fixture_id}:%", muted, fixture_id))
    return Alert(fixture_id=fixture_id, on=not muted, minutes_before=minutes_before, kickoff_at=kickoff, goals=goals, more=more, muted=muted)


def clear_alert(user_id: int, fixture_id: int) -> None:
    """The bell off (and its reminder, while it waits). Idempotent."""
    with write_connection() as conn:
        conn.execute("DELETE FROM customer.match_alerts WHERE user_id = %s AND fixture_id = %s", (user_id, fixture_id))
        conn.execute("DELETE FROM customer.push_notices WHERE user_id = %s AND category = 'reminder' AND status = 'queued' "
                     "AND dedup_key LIKE %s", (user_id, f"reminder:{fixture_id}:%"))


# ── the reader's own copy, the anonymised account, retention ──────────────────────────

def export_rows(conn: psycopg.Connection[Any], user_id: int) -> dict[str, list[dict[str, Any]]]:
    """The reader's devices (never the push service's address or the keys: they would let anyone send to that browser),
    their bells and their notices, for the copy of their data (A4)."""
    with conn.cursor(row_factory=dict_row) as cur:
        devices = cur.execute("""
            SELECT family, system, installed, created_at, last_ok_at, revoked_at, revoked_reason
              FROM customer.push_subscriptions WHERE user_id = %s ORDER BY created_at DESC, id DESC
        """, (user_id,)).fetchall()
        bells = cur.execute("SELECT fixture_id, minutes_before, goals, more, muted, created_at FROM customer.match_alerts WHERE user_id = %s "
                            "ORDER BY created_at DESC", (user_id,)).fetchall()
        notices = cur.execute("""
            SELECT category, title, body, url, created_at, status, sent_at, devices, dropped, read_at
              FROM customer.push_notices WHERE user_id = %s ORDER BY created_at DESC, id DESC
        """, (user_id,)).fetchall()
    return {"push_devices": list(devices), "match_alerts": list(bells), "push_notices": list(notices)}


def forget(conn: psycopg.Connection[Any], user_id: int) -> None:
    """The account anonymised (A7): its devices, bells and notices go."""
    conn.execute("DELETE FROM customer.push_notices WHERE user_id = %s", (user_id,))
    conn.execute("DELETE FROM customer.match_alerts WHERE user_id = %s", (user_id,))
    conn.execute("DELETE FROM customer.push_subscriptions WHERE user_id = %s", (user_id,))


@dataclass(frozen=True)
class PurgeReport:
    mode: Literal["off", "dry", "on"]
    notices: int
    devices: int


def purge(conn: psycopg.Connection[Any], *, at: datetime, mode: Literal["off", "dry", "on"]) -> PurgeReport:
    """Notices sent or dropped more than 90 days ago and browsers revoked more than 30 days ago: counted (``dry``) or
    deleted (``on``), with the product events' retention switch (FBI_EVENTS_PURGE). The caller commits."""
    if mode == "off":
        return PurgeReport("off", 0, 0)
    notices_sql = "FROM customer.push_notices WHERE status <> 'queued' AND created_at < %s"
    devices_sql = "FROM customer.push_subscriptions WHERE revoked_at IS NOT NULL AND revoked_at < %s"
    if mode == "dry":
        n = conn.execute(f"SELECT count(*) {notices_sql}", (at - RETENTION,)).fetchone()
        d = conn.execute(f"SELECT count(*) {devices_sql}", (at - REVOKED_RETENTION,)).fetchone()
        return PurgeReport("dry", int(n[0]) if n else 0, int(d[0]) if d else 0)
    n_del = conn.execute(f"DELETE {notices_sql}", (at - RETENTION,)).rowcount
    d_del = conn.execute(f"DELETE {devices_sql}", (at - REVOKED_RETENTION,)).rowcount
    return PurgeReport("on", max(n_del, 0), max(d_del, 0))


# ── the reader's «Avisos»: the notices already decided, read back (plan maestro UX/UI 2026, decision 1) ──────────────

INBOX_DAYS: Final = 30
INBOX_FILTERS: Final[dict[str, tuple[str, ...]]] = {
    "all": (*CATEGORIES, "change", "reminder", "security"),
    "picks": ("result", "picks", "digest"),
    "matches": (*OF_A_TEAM, "saved_goals", "change", "reminder", "pools", "challenge"),
    "account": ("account", "security"),
}
"""What each filter of the page lists. A reader's own test is never one of them."""

_INBOX_WHERE = """
 WHERE user_id = %(u)s AND category = ANY(%(categories)s) AND not_before <= %(at)s AND created_at > %(since)s
   AND (status = 'sent' OR (status = 'dropped' AND dropped <> 'category_off'))
"""
"""A notice is in the inbox once its moment came (never a reminder still to ring), if it was sent or could not be (no device, expired, a
failure) - never one whose category the reader had switched off."""
OF_ONE_THING: Final = "coalesce('m' || fixture_id, 'n' || id)"
"""What the page shows as one card: everything of a match, together (UX-594). The bell counts cards, not lines."""


def _inbox_kinds(conn: psycopg.Connection[Any], user_id: int, kind: str, at: datetime) -> list[str]:
    """What a filter lists to this reader. In «solo fútbol» or a pause (PM-14-07) not the results of their picks and parlays nor the day's
    picks: no new one is made (``wellbeing.hidden_prices``), and one made before is not listed while it lasts. The day's summary is football
    and stays."""
    hide = wellbeing.enabled() and wellbeing.read(conn, user_id).active(at)
    return [c for c in INBOX_FILTERS[kind] if not (hide and c in ("result", "picks"))]


def inbox(conn: psycopg.Connection[Any], user_id: int, *, at: datetime, kind: str = "all", limit: int = 30,
          offset: int = 0) -> dict[str, Any]:
    """The reader's notices of the last 30 days, newest first: a page of them, how many the filter leaves and how many cards are
    unread in all. Category, title, body, link, dates and, of a match, which one, its minute and its line - nothing else is kept of a notice."""
    params = {"u": user_id, "categories": _inbox_kinds(conn, user_id, kind, at), "at": at, "since": at - timedelta(days=INBOX_DAYS)}
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(f"""
            SELECT id, category, title, body, url, not_before AS at, read_at, fixture_id, moment, line
              FROM customer.push_notices {_INBOX_WHERE}
             ORDER BY not_before DESC, id DESC LIMIT %(limit)s OFFSET %(offset)s
        """, {**params, "limit": limit, "offset": offset}).fetchall()
        total = cur.execute(f"SELECT count(*) AS n FROM customer.push_notices {_INBOX_WHERE}", params).fetchone()
    return {"items": list(rows), "total": int(total["n"]) if total else 0, "unread": inbox_unread(conn, user_id, at=at)}


def inbox_unread(conn: psycopg.Connection[Any], user_id: int, *, at: datetime) -> int:
    params = {"u": user_id, "categories": _inbox_kinds(conn, user_id, "all", at), "at": at, "since": at - timedelta(days=INBOX_DAYS)}
    row = conn.execute(f"SELECT count(DISTINCT {OF_ONE_THING}) FROM customer.push_notices {_INBOX_WHERE} AND read_at IS NULL",
                       params).fetchone()
    return int(row[0]) if row else 0


def inbox_read(user_id: int, *, at: datetime, ids: Sequence[int] | None = None) -> int:
    """Mark the reader's notices read - these ones, or all of them: how many changed. Only their own, only once."""
    with write_connection() as conn:
        done = conn.execute(
            "UPDATE customer.push_notices SET read_at = %s WHERE user_id = %s AND read_at IS NULL AND not_before <= %s "
            "AND (%s::bigint[] IS NULL OR id = ANY(%s::bigint[]))",
            (at, user_id, at, list(ids) if ids is not None else None, list(ids) if ids is not None else None))
        return max(done.rowcount, 0)
