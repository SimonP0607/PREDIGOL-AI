"""The last read of the news of a match, about two hours before its kick-off (IA-608; the owner's fifth axis: «noticias de última hora»). Born OFF.

WHY THIS EXISTS. The second pass of a match reads the web from six hours before its kick-off, and the final one, with the line-ups, reads none
(``fbi.ai.day``, ``fbi.ai.cycle``): measured on 24-dic-2026, the last search of a match was 5.7 hours old when it began. What a club says the
afternoon of the match reached nobody.

WHAT IT BRINGS (LAB of 27-dic-2026, 25 matches of the day). One search more, of the last day only, read by the two readers of production and scored
against the official sheet of the match, where there was one (20). At 135 minutes from the kick-off, 18 matches: five absences nobody had told, all of
men who were not on the sheet, and seven men back, five of them on it. An hour from it, 24 matches: eighteen absences, all right as well - eleven of
them of one match -, and nine men back, six of them on it. Something about who plays was new, or had changed, in 9 of the 18 and in 11 of the 24. US$ 0.0084 a match.

WHAT IT DOES. ``FBI_AI_LAST_NEWS``: ``off`` (default, and any other word) - nothing; ``on`` - every ``EVERY_MINUTES`` minutes the matches of level A of
the research order (``fbi.ai.research_order``: the competitions and the clubs most readers look for) that begin between ``UNTIL`` and ``FROM`` from
now, and whose last search is older than ``AFTER``, are searched once (``fbi.ai.collectors.collect_web`` with ``last=True``: the team-news search of
the last day), the nearest kick-off first, at most ``MAX_PER_RUN`` a pass. It ends before the final pass begins, so that pass - its packet, its
brief, the chronicle - already knows what was found; and it is classified here, not when the next cycle begins (IA-566).

LIMITS. Exa's own envelope and its daily share decide, as for every search, and this one leaves untouched the part of the day's cap that the matches
still to be read need (``budget_v3.EXA_RESERVE``): when money is short, the last read is the first thing lost. Nothing here decides a pick or
changes a probability: every row keeps the moment it was read, and what is read after a pick was made is not what the pick knew."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg

from fbi.ai import research_order, source_record
from fbi.ai.calendar import local_day
from fbi.ai.collectors import SearchFn, collect_provider, collect_web, plan_kind
from fbi.ai.config import AiSettings
from fbi.ai.day import FINAL_FROM, DayFixture, universe

VERSION: Final = "last-news-v1"
JOB: Final = "last_news"
SWITCH: Final = "FBI_AI_LAST_NEWS"
EVERY_MINUTES: Final = 10
FROM: Final = timedelta(minutes=150)
UNTIL: Final = FINAL_FROM
"""The final pass may begin a hundred minutes before the kick-off: what is found has to be there by then."""
AFTER: Final = timedelta(minutes=90)
"""A match searched this recently would be given the same pages."""
MAX_PER_RUN: Final = 10
LEVEL: Final = "A"

Mode = Literal["off", "on"]

SEARCHED_SQL: Final = """
SELECT fixture_id, max(at) FROM ai.usage
 WHERE fixture_id = ANY(%(f)s) AND purpose = 'web_search' AND status = 'ok' AND at >= %(since)s AND at <= %(at)s
 GROUP BY fixture_id
"""


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "on" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() in ("on", "1", "true", "yes") else "off"


def near(fixtures: Sequence[DayFixture], *, at: datetime) -> list[DayFixture]:
    """The matches of level A that begin between ``UNTIL`` and ``FROM`` from now, the nearest first (pure)."""
    out = [f for f in fixtures if UNTIL < f.kickoff_at - at <= FROM and research_order.level_of(f) == LEVEL]
    return sorted(out, key=lambda f: (f.kickoff_at, f.fixture_id))


def eligible(fixtures: Sequence[DayFixture], *, at: datetime, searched: Mapping[int, datetime]) -> list[DayFixture]:
    """The ones to read now (pure): searched long enough ago, or never."""
    return [f for f in near(fixtures, at=at) if f.fixture_id not in searched or at - searched[f.fixture_id] >= AFTER][:MAX_PER_RUN]


@dataclass
class RunReport:
    mode: str
    near: int = 0
    candidates: int = 0
    searched: int = 0
    read: int = 0
    found: int = 0
    news: int = 0
    skipped: dict[str, int] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {"version": VERSION, "mode": self.mode, "near": self.near, "candidates": self.candidates, "searched": self.searched, "read": self.read,
                "found": self.found, "news": self.news, "skipped": dict(self.skipped)}


def run(conn: psycopg.Connection[Any], *, at: datetime, settings: AiSettings | None = None, mode_word: Mode | None = None,
        search: SearchFn | None = None, commit: bool = False) -> RunReport:
    """One pass. ``commit``: keep each match's read as soon as it is done (the worker), so a later failure loses nothing paid."""
    word = mode() if mode_word is None else mode_word
    report = RunReport(word)
    if word != "on":
        return report
    settings = settings or AiSettings.from_env()
    fixtures = [f for day in sorted({local_day(at + UNTIL), local_day(at + FROM)}) for f in universe(conn, day=day, at=at)]
    close = near(fixtures, at=at)
    report.near = len(close)
    if not close:
        return report
    with conn.cursor() as cur:
        cur.execute(SEARCHED_SQL, {"f": [f.fixture_id for f in close], "since": at - timedelta(days=2), "at": at})
        searched = {int(r[0]): r[1] for r in cur.fetchall()}
    todo = eligible(close, at=at, searched=searched)
    report.candidates = len(todo)
    failing = source_record.failing(conn, at=at) if todo else None
    for f in todo:
        got = collect_web(conn, settings, f.fixture_id, at=at, search=search, levels=1, plan=plan_kind(LEVEL, "last"), last=True)
        if got.created or got.news.get("news_new"):
            collect_provider(conn, f.fixture_id, at=at, failing=failing)
        if commit:
            conn.commit()
        if got.skipped:
            report.skipped[got.skipped] = report.skipped.get(got.skipped, 0) + 1
            if got.skipped.startswith("budget"):
                break  # the day's share is spent: the matches still to be read keep what is left
            continue
        report.searched += 1
        report.read += got.read
        report.found += got.created
        report.news += int(got.news.get("news_new", 0))
    return report


def run_job(conn: psycopg.Connection[Any], *, at: datetime) -> RunReport:
    r = run(conn, at=at, commit=True)
    conn.commit()
    return r


__all__ = ["AFTER", "EVERY_MINUTES", "FROM", "JOB", "LEVEL", "MAX_PER_RUN", "SWITCH", "UNTIL", "VERSION", "RunReport", "eligible", "mode", "near", "run",
           "run_job"]
