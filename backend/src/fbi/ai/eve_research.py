"""The press search the eve of the match for the owner's first group (IA-265, owner's decision of 3 Dec 2026). Born OFF.

WHY THIS EXISTS. PrediGol Intelligence reads the press of a match only on its day, from 00:05 Bogotá time (``fbi.ai.day``). The previews of
the big matches - the club's own, Opta's, the serious outlets' - are published the day before: on 2 Dec, Tottenham-Fulham (Premier League,
3 Dec 20:00 UTC) had a dozen of them and PrediGol had searched nothing, because its day had not opened. The owner chose (3 Dec) to search
the press the eve of the match for the competitions of priority group 1 (``fbi.intel.day_priority``: the Champions League and the six top
European leagues), at about 0.5 US$ a day, and to keep the rest as it is.

WHAT IT DOES. ``FBI_AI_EVE_RESEARCH``: ``off`` (default, and any other word) - nothing; ``on`` - every ``EVERY_MINUTES`` minutes, between
``WINDOW_FROM`` and ``WINDOW_UNTIL`` Bogotá time, the matches of TOMORROW's Bogotá day of a group-1 competition that already have a market
are searched once each (``fbi.ai.collectors.collect_web`` with ``priority=True``: the team-news search and the press-conference one, two
searches at most), at most ``MAX_PER_RUN`` per pass, the nearest kick-off first. A match already searched today (Bogotá) is not searched
again. What is found is kept exactly as a match-day search keeps it (quarantine, statuses, sources, translations) and the reader's news,
the chronicle and the owner's diagnosis read it the same way.

LIMITS. Exa's own envelope (``FBI_AI_EXA_MONTHLY_BUDGET_USD``) and its daily share decide, as for every search: a spent envelope means no
search and the match waits for its day. No model of Intelligence's analysis is called here (``collect_web`` reads the pages it found with
the bulk tier, as on match day). Nothing here decides a pick, changes a probability or is published by itself: a news item reaches a reader
through the news switches that already exist.

COLOMBIA (IA-388). With the research order on (``FBI_AI_RESEARCH_ORDER``, the owner's D1), the competitions the owner added to level A
(``research_order.EXTRA_A``: the Primera A of Colombia, D2 - «researched 48 h before, 24 h before and the day of the match») are searched the
eve too, as group 1 is. With the order off, the choice is exactly the one it was. A Colombian match is about one a day in season: a few cents
of the envelope a month.

WITHOUT A PRICE (IA-400). With the research order on, a match of those competitions is searched the eve even before the provider prices it: the
Primera A final of 16-dec-2026 (Bucaramanga - Santa Fe) had no odds 24 hours before its kick-off, and level A «does not wait for a price»
(``research_order.level_of``). In the 14 days before, 1 match of level A opened its day without a market.
"""

from __future__ import annotations

import os
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any, Final, Literal

import psycopg

from fbi.ai import research_order
from fbi.ai.calendar import DAY_TZ, day_bounds, local_day
from fbi.ai.collectors import SearchFn, collect_web, plan_kind
from fbi.ai.config import AiSettings
from fbi.ai.day import DayFixture, universe
from fbi.intel.day_priority import group_of

VERSION: Final = "eve-research-v1"
JOB: Final = "eve_research"
SWITCH: Final = "FBI_AI_EVE_RESEARCH"
EVERY_MINUTES: Final = 30
WINDOW_FROM: Final = time(12, 0)
WINDOW_UNTIL: Final = time(23, 30)
"""Bogotá time, the eve of the match: after the morning previews are out, and before the match's own day opens at 00:05."""
MAX_PER_RUN: Final = 8
GROUPS: Final = frozenset({1})
EXTRA: Final = frozenset(research_order.EXTRA_A)
"""IA-388: the leagues (provider ids) searched the eve besides group 1 when the research order is on: the owner's additions to level A."""

Mode = Literal["off", "on"]

SEARCHED_SQL: Final = """
SELECT DISTINCT fixture_id FROM ai.usage
 WHERE fixture_id = ANY(%(f)s) AND purpose = 'web_search' AND status = 'ok' AND at >= %(since)s
"""


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "on" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() in ("on", "1", "true", "yes") else "off"


def in_window(at: datetime) -> bool:
    local = at.astimezone(DAY_TZ).time()
    return WINDOW_FROM <= local <= WINDOW_UNTIL


def eligible(fixtures: Sequence[DayFixture], *, searched: set[int], extra: Collection[int] = frozenset(),
             need_market: bool = True) -> list[DayFixture]:
    """Tomorrow's matches to search now (pure): a group-1 competition - or a league of ``extra`` (IA-388: ``EXTRA`` with the research order
    on) -, a market (IA-400: not needed with the research order on, ``need_market=False``: the research of a priority match does not wait for a
    price), not searched today; nearest kick-off first."""
    out = [f for f in fixtures if (f.has_market or not need_market)
           and (group_of(f.provider_league_id) in GROUPS or f.provider_league_id in extra) and f.fixture_id not in searched]
    return sorted(out, key=lambda f: (f.kickoff_at, f.fixture_id))[:MAX_PER_RUN]


@dataclass
class RunReport:
    mode: str
    window: bool = False
    tomorrow: int = 0
    candidates: int = 0
    searched: int = 0
    found: int = 0
    skipped: dict[str, int] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {"version": VERSION, "mode": self.mode, "window": self.window, "tomorrow": self.tomorrow, "candidates": self.candidates,
                "searched": self.searched, "found": self.found, "skipped": dict(self.skipped)}


def run(conn: psycopg.Connection[Any], *, at: datetime, settings: AiSettings | None = None, mode_word: Mode | None = None,
        search: SearchFn | None = None, commit: bool = False) -> RunReport:
    """One pass. ``commit``: keep each match's search as soon as it is done (the worker), so a later failure loses nothing paid."""
    word = mode() if mode_word is None else mode_word
    report = RunReport(word)
    if word != "on":
        return report
    report.window = in_window(at)
    if not report.window:
        return report
    settings = settings or AiSettings.from_env()
    tomorrow = local_day(at) + timedelta(days=1)
    fixtures = universe(conn, day=tomorrow, at=at)
    report.tomorrow = len(fixtures)
    ids = [f.fixture_id for f in fixtures]
    with conn.cursor() as cur:
        cur.execute(SEARCHED_SQL, {"f": ids, "since": day_bounds(local_day(at))[0]})
        searched = {int(r[0]) for r in cur.fetchall()}
    todo = eligible(fixtures, searched=searched, extra=EXTRA if settings.research_order else frozenset(), need_market=not settings.research_order)
    report.candidates = len(todo)
    for f in todo:
        got = collect_web(conn, settings, f.fixture_id, at=at, search=search, levels=1, priority=True, plan=plan_kind("A", "eve"))
        if commit:
            conn.commit()
        if got.skipped:
            report.skipped[got.skipped] = report.skipped.get(got.skipped, 0) + 1
            if got.skipped.startswith("budget"):
                break  # the envelope is spent for today: the rest waits for its own day
            continue
        report.searched += 1
        report.found += got.created
    return report


def run_job(conn: psycopg.Connection[Any], *, at: datetime) -> RunReport:
    r = run(conn, at=at, commit=True)
    conn.commit()
    return r


__all__ = ["EVERY_MINUTES", "EXTRA", "GROUPS", "JOB", "MAX_PER_RUN", "SWITCH", "VERSION", "WINDOW_FROM", "WINDOW_UNTIL", "RunReport",
           "eligible", "in_window", "mode", "run", "run_job"]
