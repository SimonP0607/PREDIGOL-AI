"""The keeper of the heavy admin reads (plan de correcciones UX, AP-A06 «Consola rápida»).

Why: Analytics > Competitions, Analytics > Coverage and Performance read the whole history (nine data flags for each of the
249k stored fixtures; every settled pick). Measured in production on 23-nov-2026 they took 17.3 s, 25.1 s and 12.4 s
the first time and the API keeps their answers (``fbi.api.cache``) - so each person who opened the console after a deploy
or after the answer expired waited that long.
The same goes for the totals of Overview (every page of the console asks for it), Picks and Models: measured on 22-dic-2026,
with the backup running, 6 to 12 s, 18 to 23 s (one answer 500) and 13 s. Only their totals are kept; what those pages list is
read each time. And for Odds > Historical, 11 s on a quiet hour of the same day (UX-378), and for the list of Players, 4 to 10 s (UX-405).
And for «Cómo le va a PrediGol», which readers open since 18-dec-2026: 4 to 20 s for whoever came first (BE-150).
The rules of the competitions are some 150 files that each process reads once and keeps: the first reader of a table after a deploy
waited for them too (that table took 3.8 s on 22-dic-2026, and 0.2 s the next time). They are read as soon as the process starts (UX-361).
So are the names of the competitions' sheets, before them: the first search after a deploy waited nine seconds for them that day (IA-514).
The hidden player of the next days (UX-526) is chosen here too: he is looked for among thousands, and each day begins during the backup.
And what «La polla» does with nobody asking (UX-563): PrediGol's own group, PrediGol's score of each match that starts, the end of a group.
The rivalries, the words of the rounds and the names of the outlets are three more files of the same kind: the first match and the first news
opened after a deploy waited a second and a half for them (IA-599).

And the boards of Inicio and the list of competitions, which are given at once while another is made (``shared(stale=…)``, UX-609): after a
deploy, or after a quarter of an hour with nobody here, there was none to give, and whoever came first waited one to three seconds for each.
And the matches of today in Colombia, the first thing «Partidos» asks for (BE-162, asked for by UX): a second for one visit in ten, and thirty on
31-dic-2026 for whoever came in while a deploy was starting the API again.

What: while the API's cache is on (the server's API turns it on; the worker, the scripts and the tests never do), one
thread per API process computes those answers a minute after start and again before each one expires, so a reader finds
them ready. Each answer keeps the time it was computed in its own envelope (``meta.generated_at``): the screen shows it.
It uses its own read-only connection, one answer at a time, and a failure is logged and tried again later; it never
touches a request. ``FBI_API_WARM=0`` turns it off without a deploy of code.
"""

from __future__ import annotations

import contextlib
import os
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from datetime import time as clock
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg
import structlog

from fbi.ai import outlet_sources
from fbi.api import cache
from fbi.api.contracts.matches import MatchSummary
from fbi.api.deps import read_only_connection
from fbi.api.envelope import Envelope
from fbi.api.repositories.fixtures import FixtureFilter
from fbi.api.services import (
    analytics,
    catalog,
    center,
    challenge_choice,
    explorer,
    match_list,
    odds,
    ops,
    pool_keeper,
    product,
    search_v2,
    streaks,
    today,
    transparency,
)
from fbi.competitions import rivalries, round_words, rules
from fbi.core.clock import now as now_utc

log = structlog.get_logger(__name__)

BOGOTA: Final = ZoneInfo("America/Bogota")

START_DELAY_S = 60.0
RETRY_S = 600.0
POLL_S = 30.0


@dataclass(frozen=True)
class Job:
    name: str
    read: Callable[..., Any]
    every_s: float  # always shorter than the answer's own lifetime in its service, with what it is still given for afterwards
    asked: Mapping[str, Any] = field(default_factory=dict)
    """The arguments its route asks with: another set is another answer."""


def day_of(moment: datetime) -> FixtureFilter:
    """The matches of a day in Colombia, by the instants it begins and ends at: what «Partidos» asks for."""
    begins = datetime.combine(moment.astimezone(BOGOTA).date(), clock(), BOGOTA)
    return FixtureFilter(kickoff_after=begins.astimezone(UTC), kickoff_before=(begins + timedelta(days=1)).astimezone(UTC))


def todays_matches(conn: psycopg.Connection[Any]) -> Envelope[list[MatchSummary]]:
    """The first page of today's matches, asked for word for word as the web does (web/src/lib/earlyScript.ts): another order or another size is another answer."""
    return cache.recompute(match_list.list_matches, conn, day_of(now_utc()), limit=200, offset=0, order="asc")


# The lifetimes (`@shared(...)`) are in the services; every_s is a third shorter so the entry is replaced before it expires.
# The first three live a minute, half a minute and five minutes, and are given for longer while they are made again: ten minutes keeps one at hand.
# The day's matches live fifteen seconds and are given for five minutes more: four keep one at hand.
JOBS: tuple[Job, ...] = (
    Job("home.today", today.today, every_s=600.0),
    Job("home.board", product.home, every_s=600.0, asked={"include_shadow": False}),
    Job("competitions", catalog.every_competition, every_s=600.0, asked={"tracked": None, "q": None}),
    Job("matches.today", todays_matches, every_s=240.0),
    Job("overview.history", ops.history, every_s=ops.HISTORY_SECONDS * 2 / 3),
    Job("picks.totals", analytics.pick_totals, every_s=analytics.TOTALS_SECONDS * 2 / 3),
    Job("models.consensus", analytics.live_consensus, every_s=analytics.TOTALS_SECONDS * 2 / 3),
    Job("odds.intelligence", odds.intelligence, every_s=odds.INTELLIGENCE_SECONDS * 2 / 3),
    Job("players.active", center.most_active, every_s=center.ACTIVE_SECONDS * 2 / 3),
    Job("streaks", streaks.everything, every_s=streaks.KEPT_SECONDS * 2 / 3),
    Job("challenge", challenge_choice.ready, every_s=challenge_choice.KEPT_SECONDS * 2 / 3),
    Job("pools", pool_keeper.ready, every_s=pool_keeper.KEPT_SECONDS * 2 / 3),
    Job("transparency.common", transparency.common_now, every_s=transparency.COMMON_SECONDS * 2 / 3),
    Job("analytics.competitions", explorer.competitions, every_s=explorer.CACHE_SECONDS * 2 / 3),
    Job("analytics.coverage", explorer.coverage, every_s=explorer.CACHE_SECONDS * 2 / 3),
    Job("performance", analytics.performance, every_s=analytics.PERFORMANCE_CACHE_SECONDS * 2 / 3),
)


def enabled() -> bool:
    """On when the API's cache is on, unless FBI_API_WARM says no (0, off, false, no)."""
    if not cache.enabled():
        return False
    return os.environ.get("FBI_API_WARM", "1").strip().lower() not in {"0", "off", "false", "no"}


def run_one(job: Job) -> None:
    """Computes one answer on its own connection and keeps it."""
    conn = read_only_connection()
    try:
        cache.recompute(job.read, conn, **job.asked)
    finally:
        with contextlib.suppress(psycopg.Error):
            conn.rollback()
        conn.close()


def _read_once(job: str, read: Callable[[], object]) -> None:
    """Something of the process's own files, kept by it from here on."""
    started = time.monotonic()
    try:
        read()
    except Exception as exc:  # the request that needs it says what is wrong with it
        log.warning("api_warm_failed", job=job, error=exc.__class__.__name__)
    else:
        log.info("api_warm_done", job=job, seconds=round(time.monotonic() - started, 1))


def read_names() -> None:
    """The names the search finds a competition by."""
    _read_once("competitions.names", search_v2.sheet_names)


def read_rules() -> None:
    """The competitions' rules."""
    _read_once("competitions.rules", rules.library)


def read_words() -> None:
    """What the page of a match says with files of its own: which match is a classic, what each round is called and the name of each outlet."""
    _read_once("competitions.rivalries", rivalries.rivalries_file)
    _read_once("competitions.round_words", round_words.words_file)
    _read_once("news.outlet_names", lambda: outlet_sources.name_of("predigolai.com"))


def _loop(stop: threading.Event, jobs: tuple[Job, ...]) -> None:
    read_names()
    read_rules()
    read_words()
    if stop.wait(START_DELAY_S):
        return
    due = {job.name: 0.0 for job in jobs}
    while not stop.is_set():
        now = time.monotonic()
        for job in jobs:
            if stop.is_set() or due[job.name] > now:
                continue
            started = time.monotonic()
            try:
                run_one(job)
            except Exception as exc:  # a keeper never takes the API down: the reader simply computes it, as before
                due[job.name] = time.monotonic() + RETRY_S
                log.warning("api_warm_failed", job=job.name, error=exc.__class__.__name__)
            else:
                due[job.name] = time.monotonic() + job.every_s
                log.info("api_warm_done", job=job.name, seconds=round(time.monotonic() - started, 1))
        stop.wait(POLL_S)


def start(jobs: tuple[Job, ...] = JOBS) -> threading.Event | None:
    """Starts the keeper when it is on; returns the event that stops it (None when it is off)."""
    if not enabled():
        return None
    stop = threading.Event()
    threading.Thread(target=_loop, args=(stop, jobs), name="api-warm", daemon=True).start()
    return stop
