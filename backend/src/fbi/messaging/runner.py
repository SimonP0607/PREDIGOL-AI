"""The messenger process (plan UX, A5): sends the queue, drafts the owner's notices about the readers' side, and
nothing else - no model, no decision, no data of PrediGol Intelligence (it runs with its own database user, SEG-020:
a step that needs one more thing of the database needs its line in db/grants.sql).

One messenger per database (a PostgreSQL advisory lock on a connection of its own; a second one waits). Work is
organised in cycles of five minutes, each one row of the job ledger (``raw.ingestion_runs``, job
``messenger_cycle``): at the start of a cycle the owner's notices, the legal-change messages, the product
analytics' daily aggregate and retention (A6: the purge only with FBI_EVENTS_PURGE=on), the weekly summaries by e-mail
(B8: only with FBI_DIGEST, the e-mail on and their own sender), the one reminder to an invitation nobody used (closing
plan 4.1: 72 hours after it left), the retention of the accounts' one-use links (A7: 30
days, deleted only with FBI_LINKS_PURGE=on) and the addresses of a change of address that expired (UX-544, always); then a tick every
15 seconds sends what is due (only while FBI_EMAIL_SEND is on and the provider is configured), with a heartbeat on
the run. A cycle that dies is closed as stale by the worker's run watchdog (``fbi.ops.run_watchdog``: the
messenger's job is registered there) and three failed cycles in a row are a ``job_failing`` notice. The container's
health check reads ``ALIVE_FILE``, touched on every tick. The notices on the readers' devices (plan UX, B7) have their own
jobs at the start of a cycle and their own dispatch on every tick (``fbi.messaging.push_jobs``; what happens in the matches in play is
looked for on every tick too, UX-594), whatever the e-mail's switch says - while FBI_PUSH is on and PrediGol's VAPID key is set. With the readers' bot's key it also tells Telegram where the bot answers (UX-537)
and looks after PrediGol's group there: its door at the start of a cycle, what it writes on a tick (UX-538, ``fbi.messaging.community``).
"""

from __future__ import annotations

import contextlib
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

import psycopg
import structlog

from fbi.auth import signup, tokens
from fbi.core.clock import now
from fbi.core.logging import error_summary
from fbi.customer import events, feedback, membership
from fbi.customer import lifecycle as lifecycle_rules
from fbi.customer import push as push_rules
from fbi.ingestion.ledger import RunCounters, RunLedger
from fbi.messaging import community, digest, notices, push_jobs, reminders, telegram
from fbi.messaging.email import client_from_env
from fbi.messaging.legal_change import enqueue_legal_changes
from fbi.messaging.outbox import DispatchReport, dispatch, sending_enabled
from fbi.messaging.provider import Provider

log = structlog.get_logger(__name__)

JOB_TYPE = "messenger_cycle"
LOCK_KEY = 0x4642_494D
"""'FBIM': one messenger per database."""
TICK_S = 15.0
CYCLE_S = 300.0
ALIVE_FILE = Path(os.environ.get("FBI_MESSENGER_ALIVE_FILE", "/tmp/predigol-messenger.alive"))
ALIVE_WITHIN_S = 120.0


def try_lock(dsn: str) -> psycopg.Connection[Any] | None:
    conn = psycopg.connect(dsn, connect_timeout=5, autocommit=True, application_name="fbi-messenger")
    row = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_KEY,)).fetchone()
    if row is not None and row[0]:
        return conn
    conn.close()
    return None


def close_what_was_left(lock: psycopg.Connection[Any]) -> int:
    """The cycles an earlier messenger left open, closed (OPS-050): this one holds the lock, so nobody is in them. Told to stop in the middle of a long start of a cycle, a
    messenger can be cut before it writes its end; the row stayed open until the watchdog's deadline, a quarter of an hour later, and on 30 Dec 2026 the owner read
    that something was wrong inside when all there had been was a deploy."""
    return lock.execute("UPDATE raw.ingestion_runs SET status = 'interrupted', finished_at = %s, last_error = concat_ws(' | ', last_error, %s::text) "
                        "WHERE job_type = %s AND status = 'running'",
                        (now(), "interrupted: its messenger is gone; closed by the next one, which holds the lock", JOB_TYPE)).rowcount


def touch_alive(path: Path = ALIVE_FILE) -> None:
    with contextlib.suppress(OSError):
        path.touch()


def alive(path: Path = ALIVE_FILE, *, within_s: float = ALIVE_WITHIN_S) -> bool:
    """The health check: a tick touched the file recently."""
    try:
        return time.time() - path.stat().st_mtime < within_s
    except OSError:
        return False


@dataclass
class CycleTotals:
    notices: int = 0
    legal: int = 0
    sent: int = 0
    retried: int = 0
    failed: int = 0
    suppressed: int = 0
    deferred: int = 0
    rollup: int = 0
    purge: events.PurgeReport | None = None
    links_purge: tuple[str, int] | None = None
    signup_purge: tuple[str, int] | None = None
    """The accounts' one-use links past their 30 days (plan UX, A7): the mode and how many."""
    addresses: int = 0
    """The rows of a change of address deleted because they held one nobody needs any more (UX-544)."""
    feedback_purge: feedback.PurgeReport | None = None
    """The readers' answers past their 24 months (plan UX, B6), under the analytics' purge switch."""
    membership: int = 0
    """The notices of a membership's end recorded this cycle (plan UX, A8)."""
    push_queued: int = 0
    """The notices on devices the jobs wrote this cycle (plan UX, B7)."""
    push_sent: int = 0
    push_devices: int = 0
    push_dropped: int = 0
    push_gone: int = 0
    push_purge: push_rules.PurgeReport | None = None
    digest: int = 0
    """The weekly summaries queued this cycle (plan UX, B8)."""
    reminders: int = 0
    """The activation reminders queued this cycle (closing plan 4.1)."""
    lifecycle: int = 0
    """The readers' states of the day written this cycle (plan UX, B11)."""
    lifecycle_purge: lifecycle_rules.PurgeReport | None = None
    group_written: int = 0
    """What was written in PrediGol's group in Telegram, and who came in or went out by their membership (UX-538)."""
    group_moved: int = 0
    errors: list[str] = field(default_factory=list)

    def add(self, report: DispatchReport) -> None:
        self.sent += report.sent
        self.retried += report.retried
        self.failed += report.failed
        self.suppressed += report.suppressed
        self.deferred += report.deferred

    def counters(self, *, interrupted: bool) -> RunCounters:
        provider_calls = self.sent + self.retried + self.deferred
        c = RunCounters(api_calls=provider_calls + self.push_devices,
                        rows_inserted=(self.notices + self.legal + self.rollup + self.membership + self.push_queued
                                       + self.digest + self.lifecycle + self.reminders),
                        rows_updated=self.sent + self.retried + self.failed + self.suppressed + self.deferred,
                        errors=list(self.errors))
        if interrupted:
            c.stopped_early = "interrupted: the messenger was stopped"
        return c

    def notes(self, *, sending: bool, provider: bool) -> str:
        purge = (f"; events purge {self.purge.mode}: raw {self.purge.raw}, daily {self.purge.daily}"
                 if self.purge is not None else "")
        if self.links_purge is not None:
            purge += f"; links purge {self.links_purge[0]}: {self.links_purge[1]}"
        if self.addresses:
            purge += f"; addresses forgotten {self.addresses}"
        if self.signup_purge is not None:
            purge += f"; unconfirmed accounts {self.signup_purge[0]}: {self.signup_purge[1]}"
        if self.feedback_purge is not None:
            purge += f"; feedback purge {self.feedback_purge.mode}: {self.feedback_purge.rows}"
        if self.lifecycle_purge is not None:
            purge += f"; lifecycle purge {self.lifecycle_purge.mode}: {self.lifecycle_purge.rows}"
        if self.push_purge is not None:
            purge += f"; push purge {self.push_purge.mode}: {self.push_purge.notices} notices, {self.push_purge.devices} devices"
        push = (f"; push queued {self.push_queued}, sent {self.push_sent} to {self.push_devices} devices, "
                f"dropped {self.push_dropped}, gone {self.push_gone}") if (self.push_queued or self.push_sent
                                                                            or self.push_dropped or self.push_gone) else ""
        group = f"; group written {self.group_written}, moved {self.group_moved}" if self.group_written or self.group_moved else ""
        return (f"sending {'on' if sending else 'off'}{'' if provider or not sending else ' (no provider)'}; "
                f"sent {self.sent}, retried {self.retried}, failed {self.failed}, suppressed {self.suppressed}, "
                f"deferred {self.deferred}; notices {self.notices}, legal {self.legal}, membership {self.membership}, "
                f"weekly summaries {self.digest}, activation reminders {self.reminders}, lifecycle {self.lifecycle}; "
                f"activity rows {self.rollup}{purge}{push}{group}")


def start_of_cycle(conn: psycopg.Connection[Any], totals: CycleTotals, *, sending: bool, provider: bool) -> None:
    """The legal-change messages, the owner's notices, the product analytics' daily aggregate and retention (A6) with the
    readers' feedback's (B6), the notices of a membership's end (A8), the reminder to an invitation nobody used (closing
    plan 4.1), the old links' purge (A7) and the addresses of a change that expired (UX-544); each step's failure is recorded and the cycle goes on."""
    try:
        totals.legal += enqueue_legal_changes(conn)
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"legal_change: {error_summary(exc)}"[:300])
        log.error("messenger.legal_change_failed", error=error_summary(exc))
    try:
        totals.notices += notices.write(conn, notices.collect(conn, at=now(), sending=sending, provider=provider))
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"notices: {error_summary(exc)}"[:300])
        log.error("messenger.notices_failed", error=error_summary(exc))
    try:
        notices.keep_side(conn, at=now())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"owner_side: {error_summary(exc)}"[:300])
        log.error("messenger.owner_side_failed", error=error_summary(exc))
    try:
        moment = now()
        today = events.bogota_day(moment)
        totals.rollup += events.rollup(conn, [today - timedelta(days=1), today])
        totals.purge = events.purge(conn, at=moment)
        totals.feedback_purge = feedback.purge(conn, at=moment, mode=events.purge_mode())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"activity: {error_summary(exc)}"[:300])
        log.error("messenger.activity_failed", error=error_summary(exc))
    try:
        # each reader's state of the day (plan UX, B11): only with FBI_LIFECYCLE; its retention under the analytics' switch
        if lifecycle_rules.enabled():
            totals.lifecycle += lifecycle_rules.compute_day(conn, at=now())
            totals.lifecycle_purge = lifecycle_rules.purge(conn, at=now(), mode=events.purge_mode())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"lifecycle: {error_summary(exc)}"[:300])
        log.error("messenger.lifecycle_failed", error=error_summary(exc))
    try:
        totals.membership += membership.remind(conn, at=now())
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"membership: {error_summary(exc)}"[:300])
        log.error("messenger.membership_failed", error=error_summary(exc))
    try:
        # the only reminder to an invitation nobody used, 72 hours after it left (closing plan 4.1)
        totals.reminders += reminders.queue(conn, at=now())
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"reminders: {error_summary(exc)}"[:300])
        log.error("messenger.reminders_failed", error=error_summary(exc))
    try:
        # the weekly summary by e-mail (plan UX, B8): only with FBI_DIGEST, the e-mail on and its own sender
        totals.digest += digest.queue(conn, at=now()).queued
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"digest: {error_summary(exc)}"[:300])
        log.error("messenger.digest_failed", error=error_summary(exc))
    try:
        totals.links_purge = tokens.purge(conn, at=now())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"links: {error_summary(exc)}"[:300])
        log.error("messenger.links_purge_failed", error=error_summary(exc))
    try:
        # the address of a change nobody confirmed in its 24 hours, and a former one already told (UX-544): never under a switch
        totals.addresses += tokens.expire_addresses(conn, at=now())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"addresses: {error_summary(exc)}"[:300])
        log.error("messenger.addresses_failed", error=error_summary(exc))
    try:
        totals.signup_purge = signup.purge_unconfirmed(conn, at=now())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"signup: {error_summary(exc)}"[:300])
        log.error("messenger.signup_purge_failed", error=error_summary(exc))
    try:
        # the readers' bot (UX-537): Telegram is told where it answers, once for each start and only with its key on the server
        telegram.keep_registered(conn, at=now())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"telegram: {error_summary(exc)}"[:300])
        log.error("messenger.telegram_failed", error=error_summary(exc))
    try:
        # PrediGol's group in Telegram (UX-538): who may be in it, by their membership of now
        door = community.cycle(conn, at=now())
        totals.group_moved += door.came + door.went
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"group: {error_summary(exc)}"[:300])
        log.error("messenger.group_failed", error=error_summary(exc))
    # the notices on devices (plan UX, B7): the jobs write what is owed; the ticks send it
    jobs = push_jobs.collect(conn, at=now())
    totals.push_queued += jobs.total
    totals.errors.extend(jobs.errors)
    try:
        totals.push_purge = push_rules.purge(conn, at=now(), mode=events.purge_mode())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"push purge: {error_summary(exc)}"[:300])
        log.error("messenger.push_purge_failed", error=error_summary(exc))


def tick(conn: psycopg.Connection[Any], provider: Provider | None, totals: CycleTotals) -> None:
    if sending_enabled() and provider is not None:
        try:
            totals.add(dispatch(conn, provider, at=now()))
        except Exception as exc:
            conn.rollback()
            totals.errors.append(f"dispatch: {error_summary(exc)}"[:300])
            log.error("messenger.dispatch_failed", error=error_summary(exc))
    # a goal is news for a minute, so it does not wait for the next cycle (UX-594)
    try:
        totals.push_queued += push_jobs.live_now(conn, at=now())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"goals: {error_summary(exc)}"[:300])
        log.error("messenger.goals_failed", error=error_summary(exc))
    # the notices on devices (plan UX, B7): their own channel, whatever the e-mail's switch says
    try:
        pushed = push_jobs.dispatch(conn, at=now())
        totals.push_sent += pushed.sent
        totals.push_devices += pushed.devices
        totals.push_dropped += sum(pushed.dropped.values())
        totals.push_gone += pushed.gone
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"push dispatch: {error_summary(exc)}"[:300])
        log.error("messenger.push_dispatch_failed", error=error_summary(exc))
    # PrediGol's group in Telegram (UX-538): prepared when it is new, and what is written in it each day
    try:
        totals.group_written += community.tick(conn, at=now())
        conn.commit()
    except Exception as exc:
        conn.rollback()
        totals.errors.append(f"group: {error_summary(exc)}"[:300])
        log.error("messenger.group_failed", error=error_summary(exc))


def run_cycle(dsn: str, provider: Provider | None, stop: threading.Event, *, tick_s: float = TICK_S,
              cycle_s: float = CYCLE_S, alive_file: Path = ALIVE_FILE) -> CycleTotals:
    """One cycle with its ledger row. Returns early when ``stop`` is set (the run is closed as interrupted)."""
    sending = sending_enabled()
    totals = CycleTotals()
    with psycopg.connect(dsn, connect_timeout=5, options="-c statement_timeout=30000 -c TimeZone=UTC") as conn:
        ledger = RunLedger(conn)
        run_id = ledger.open(JOB_TYPE, params={"sending": sending, "provider": provider is not None})
        try:
            start_of_cycle(conn, totals, sending=sending, provider=provider is not None)
            ends = time.monotonic() + cycle_s
            while not stop.is_set():
                touch_alive(alive_file)
                tick(conn, provider, totals)
                ledger.beat(run_id)
                remaining = ends - time.monotonic()
                if remaining <= 0:
                    break
                stop.wait(min(tick_s, remaining))
        finally:
            ledger.close(run_id, totals.counters(interrupted=stop.is_set()),
                         notes=totals.notes(sending=sending, provider=provider is not None))
    return totals


def run(stop: threading.Event, *, dsn: str, provider_factory: Callable[[], Provider | None] = client_from_env,
        tick_s: float = TICK_S, cycle_s: float = CYCLE_S, alive_file: Path = ALIVE_FILE) -> None:
    """Until ``stop``: take the lock (or wait for it), then one cycle after another."""
    lock: psycopg.Connection[Any] | None = None
    waited = False
    while not stop.is_set() and lock is None:
        try:
            lock = try_lock(dsn)
            if lock is None and not waited:
                log.error("messenger.already_running", action="waiting: another messenger holds the lock")
                waited = True
        except psycopg.OperationalError as exc:
            log.error("messenger.database_unreachable", error=type(exc).__name__)
        if lock is None:
            stop.wait(60)
    if lock is None:
        return
    try:
        if left := close_what_was_left(lock):
            log.warning("messenger.cycles_left_open", closed=left)
    except psycopg.Error as exc:  # the watchdog closes them at their deadline, as always
        log.error("messenger.cycles_not_closed", error=type(exc).__name__)
    provider = provider_factory()
    log.info("messenger.started", sending=sending_enabled(), provider=provider is not None)
    try:
        while not stop.is_set():
            try:
                run_cycle(dsn, provider, stop, tick_s=tick_s, cycle_s=cycle_s, alive_file=alive_file)
            except psycopg.OperationalError as exc:  # the database restarted: try again shortly
                log.error("messenger.cycle_failed", error=type(exc).__name__)
                stop.wait(30)
            try:
                lock.execute("SELECT 1")
            except psycopg.Error:
                log.error("messenger.lock_lost", action="leaving: the container restarts and takes it again")
                return
    finally:
        with contextlib.suppress(psycopg.Error):
            lock.close()
        close = getattr(provider, "close", None)
        if callable(close):
            close()
        log.info("messenger.stopped")
