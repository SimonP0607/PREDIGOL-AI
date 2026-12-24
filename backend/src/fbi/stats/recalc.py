"""The short pass of the statistics documents when matches end (fase 0 del módulo Jugadores, decisión del dueño del 18-dic-2026; BE-128,
con el acuerdo de Intelligence del mismo día): ``FBI_STATS_RECALC``.

WHY
---
The nightly pass (``fbi.stats.job``, 07:20 UTC) recomputes every current competition season in 19 to 27 minutes (``analytics.stat_runs``
109 to 111): a match that ends at 21:00 reaches the players' and teams' figures (C-13) the next morning. The owner asked that they move
when each match ends.

WHAT
----
Every half hour (``MINUTES``) the worker starts ``python -m scripts.stats_recalc run`` in a process of its own (PM-13-05: no new job of
the plan runs inside the worker). The process recomputes, with the nightly pass's own function (``fbi.stats.job.run_pass`` and its
``only``), only the competition seasons with a finished match whose result or statistics (team or player) were stored after the start
of the last pass, nightly or short, or whose lists were found to be the other way round after it (``SEASONS_SQL``). The documents are the
nightly pass's, written the same way.

Intelligence's four conditions (18-dic):

1. only seasons with a new finished match (``SEASONS_SQL``; none, and nothing is computed); one with more than ``MAX_MATCHES`` finished
   matches (today only «Friendlies Clubs») waits for the nightly pass;
2. the same lock (``fbi.stats.job.LOCK``, taken by ``run_pass``: a pass that finds it taken does nothing);
3. never while the nightly pass may run: no short pass from 07:05 to 08:20 UTC (``quiet``), none in the first ``AFTER_START`` minutes
   of a worker (its catch-up pass, OPS-026, starts at 12), and each one stops at ``MAX_SECONDS``;
4. a week measuring the worker's memory, with the switch as the way back: off (the default), nothing starts.

A short pass leaves its row in ``analytics.stat_runs`` with ``code_version`` ending in ``MARK``: the worker's catch-up after a restart
counts only whole passes (``apps.worker.scheduler._stats_pass_needed``).

Reads stored data only: no provider, no model of language, no forecast, no pick.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import UTC, datetime, time, timedelta
from typing import Any, Final

import psycopg

SWITCH: Final = "FBI_STATS_RECALC"
JOB: Final = "stats_recalc"
MARK: Final = "+recalc"
"""What ends the ``code_version`` of a short pass's row in ``analytics.stat_runs``."""
MINUTES: Final = (10, 40)
"""When the worker starts the process: twice an hour, away from the :17 and :47 of ``period_stats``."""
MAX_SECONDS: Final = 10 * 60
"""A short pass stops here (``fbi.stats.job.run_pass``'s ``tiempo_maximo``); the next one takes what is left."""
QUIET_FROM: Final = time(7, 5)
QUIET_TO: Final = time(8, 20)
"""No short pass starts in this window (UTC): the nightly pass starts at 07:20 and takes up to 35 minutes."""
AFTER_START: Final = 50
"""Minutes after a worker starts before its first short pass: its catch-up pass (OPS-026) starts at 12 and takes up to 35."""
LOOKBACK: Final = timedelta(days=3)
"""How far back a finished match is looked for: a match whose data arrived after the last pass kicked off in these days."""
MAX_MATCHES: Final = 1000
"""A competition season with more finished matches waits for the nightly pass. Measured in production on 18-dic-2026 (read only, with
the processes' lean environment): «Friendlies Clubs», 7,724 matches, took 118 s and 847 MiB resident (980 MiB of address space); the
next biggest, «Friendlies» (892), 23 s and 227 MiB (360); a league of 537 to 669 matches, 10 to 18 s; the median season has 126."""

LAST_PASS_SQL: Final = "SELECT max(started_at) FROM analytics.stat_runs WHERE finished_at IS NOT NULL"
"""The start of the last pass that finished, nightly or short: what arrived after it may not be in any document."""

SEASONS_SQL: Final = """
SELECT DISTINCT f.competition_season_id AS id
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.kickoff_at > %(since)s - %(lookback)s AND f.kickoff_at <= %(now)s
   AND (r.settled_at > %(since)s
        OR EXISTS (SELECT 1 FROM core.fixture_player_stats ps WHERE ps.fixture_id = f.id AND ps.fetched_at > %(since)s)
        OR EXISTS (SELECT 1 FROM core.fixture_team_stats ts WHERE ts.fixture_id = f.id AND ts.fetched_at > %(since)s)
        OR EXISTS (SELECT 1 FROM core.side_corrections c WHERE c.fixture_id = f.id AND c.built_at > %(since)s))
"""
"""The competition seasons of the finished matches (a result stored) whose result or statistics arrived after ``since``, or whose lists were found to
be the other way round after it (BE-136)."""


def on(env: Mapping[str, str] | None = None) -> bool:
    """``FBI_STATS_RECALC``: off while the line is absent or not understood (the nightly pass alone, as before)."""
    e = os.environ if env is None else env
    return e.get(SWITCH, "off").strip().lower() in ("1", "on", "true", "yes")


def quiet(at: datetime) -> bool:
    """Whether ``at`` falls in the nightly pass's window (07:05 to 08:20 UTC), when no short pass starts."""
    t = at.astimezone(UTC).time()
    return QUIET_FROM <= t < QUIET_TO


def last_pass_start(conn: psycopg.Connection[Any]) -> datetime | None:
    row = conn.execute(LAST_PASS_SQL).fetchone()
    return row[0] if row and row[0] is not None else None


def seasons_since(conn: psycopg.Connection[Any], since: datetime, now: datetime) -> set[int]:
    """The competition seasons with a finished match whose result, statistics or corrections arrived after ``since``."""
    rows = conn.execute(SEASONS_SQL, {"since": since, "now": now, "lookback": LOOKBACK}).fetchall()
    return {int(r[0]) for r in rows}


SIZES_SQL: Final = """
SELECT f.competition_season_id, count(*)
  FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = ANY(%(ids)s)
 GROUP BY 1
"""


def split_large(conn: psycopg.Connection[Any], seasons: set[int]) -> tuple[set[int], set[int]]:
    """``seasons`` as (the ones a short pass computes, the ones left to the nightly pass: more than ``MAX_MATCHES`` finished matches)."""
    if not seasons:
        return set(), set()
    sizes = {int(cs): int(n) for cs, n in conn.execute(SIZES_SQL, {"ids": sorted(seasons)}).fetchall()}
    large = {cs for cs in seasons if sizes.get(cs, 0) > MAX_MATCHES}
    return seasons - large, large
