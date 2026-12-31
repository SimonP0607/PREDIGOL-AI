"""The daily jobs whose hour came while no worker was running, done when one starts (BE-158; UX saw it on 28 Dec 2026: the day's review of the players never ran).

The scheduler keeps in memory when each job runs next. A release takes the worker away for two to four minutes, up to ten times a day, and a job whose hour falls in them is
planned by the worker that starts for the day after. A job that runs every so many minutes begins again with each start; one with an hour of its own - the reviews of
everything, the reports to the owner - lost its day.

Every tick writes down when each job runs next (``raw.worker_heartbeats.jobs``), and a worker that stops does it once more. The one that starts reads what the last one left: a
job of ``JOBS`` that was due before now, and that has just been planned for later, is owed. It runs after the first passes of a start, one at a time, if the hour it was due at is
within the lateness its own clock allows (``misfire_grace_time``). A run cut half way is owed too: while it runs, or waits to be made up, what is written down is the hour it was due at.

``JOBS`` are the ones that are right at any hour of the same day. ``ai_day_close`` is not (it closes the day it runs in, and ``ai_day_follow`` writes yesterday's when it is
missing); the others with an hour have a way of their own: a catch-up at the start, more attempts in the day, a pass every hour or three.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.ops.job_book import job_type_of

JOBS: Final = frozenset({
    "competition_structure_sweep", "referee_identity_sweep", "player_history_sweep", "match_knowledge_sweep", "club_sheets",  # everything, once a day; again is harmless
    "outcome_cal_fit", "ai_day_start", "ai_learn", "research_monitor", "intel_nightly", "intel_weekly",
    "coverage_check", "exa_day_report", "learning_report", "owner_parlays_weekly", "owner_stakes_weekly",  # of the day or the week before, to the owner
})
FIRST: Final = timedelta(minutes=20)
"""After the first passes of a start, which are the heaviest minutes of the worker."""
APART: Final = timedelta(minutes=4)


@dataclass(frozen=True, slots=True)
class Owed:
    job_id: str
    due: datetime


def _moment(said: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(said) if isinstance(said, str) else None
    except ValueError:
        return None
    return moment if moment is not None and moment.tzinfo is not None else None


def owed(left: Mapping[str, Any], clocked: Mapping[str, timedelta], *, at: datetime) -> list[Owed]:
    """What is owed, the oldest first. ``left``: when each job was to run next, as the last worker wrote it; ``clocked``: the jobs this one has, and how late each may run. A job
    with a catch-up of its own among them is left to it. Pure."""
    found = []
    for job_id in JOBS.intersection(clocked):
        due = _moment(left.get(job_id))
        if due is not None and timedelta(0) <= at - due <= clocked[job_id] and f"{job_id}_catch_up" not in clocked:
            found.append(Owed(job_id, due))
    return sorted(found, key=lambda o: (o.due, o.job_id))


def when(turn: int, *, at: datetime) -> datetime:
    """When the ``turn``-th one owed runs, the first being 0."""
    return at + FIRST + turn * APART


RAN_SQL: Final = "SELECT 1 FROM raw.ingestion_runs WHERE job_type = %s AND started_at >= %s AND status NOT IN ('running', 'interrupted', 'stale') LIMIT 1"


def ran(conn: psycopg.Connection[Any], what: Owed) -> bool:
    """Whether the book says that it ran after all: a worker that dies without a word leaves the plan of up to one tick before, and the owner is not told a thing twice. A review of
    everything writes under the name of its passes, or nothing when all was well: it is done again."""
    return job_type_of(what.job_id) == what.job_id and conn.execute(RAN_SQL, (what.job_id, what.due)).fetchone() is not None
