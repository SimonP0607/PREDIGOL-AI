"""The permanent parlay laboratory, IN SHADOW (IA-257): ``parlay-lab-job-v1``. Born OFF.

SWITCH ``FBI_PARLAY_LAB``: ``off`` (default, and any other word) - nothing is read and nothing is written; ``shadow`` - every ``FBI_PARLAY_LAB_MINUTES``
(30 by default, 10 at least) one pass: it generates the wave of the current slot of the product day if it has not been generated (slots at 0, 6, 12
and 18 hours Bogota time; at most ``Budget.max_combos`` combinations from at most ``Budget.max_pool`` selections in at most ``Budget.max_seconds`` seconds
of one thread) and settles the combinations whose matches are over and whose every leg has a final result.

WHAT IS WRITTEN: ``ai.parlay_lab_*`` only, append-only. Nothing of PrediGol Intelligence, no pick, no probability, no price, no parlay of the product.
NO MODEL IS CALLED AND NOTHING IS SPENT. Nothing here is published, advised or shown to a reader; no money is involved and the return it computes is
per nominal unit and hypothetical. A combination is never altered after it is drawn.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
import structlog

from fbi.parlaylab import generator as g
from fbi.parlaylab import store
from fbi.picks.daily import DAY_TZ, product_day

log = structlog.get_logger(__name__)

VERSION: Final = "parlay-lab-job-v1"
JOB: Final = "parlay_lab"
SWITCH: Final = "FBI_PARLAY_LAB"
MINUTES_SWITCH: Final = "FBI_PARLAY_LAB_MINUTES"
EVERY_MINUTES: Final = 30
MIN_MINUTES: Final = 10
SLOT_HOURS: Final = 6
WINDOW: Final = timedelta(hours=48)
SETTLE_AFTER: Final = timedelta(hours=3)
"""A combination is looked at for settlement once its last match started this long ago."""

Mode = Literal["off", "shadow"]


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "shadow" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() == "shadow" else "off"


def every_minutes(env: Mapping[str, str] | None = None) -> int:
    try:
        return max(MIN_MINUTES, int((os.environ if env is None else env).get(MINUTES_SWITCH, EVERY_MINUTES)))
    except ValueError:
        return EVERY_MINUTES


def slot_of(at: datetime) -> int:
    return (at.astimezone(DAY_TZ).hour // SLOT_HOURS) * SLOT_HOURS


@dataclass(frozen=True)
class RunReport:
    mode: str
    wave: str | None = None
    pool: int = 0
    combos: int = 0
    eligible: int = 0
    seconds: float = 0.0
    stopped_by: str | None = None
    settled: int = 0
    waiting: int = 0

    def as_json(self) -> dict[str, Any]:
        return {"mode": self.mode, "wave": self.wave, "pool": self.pool, "combos": self.combos, "eligible": self.eligible, "seconds": self.seconds,
                "stopped_by": self.stopped_by, "settled": self.settled, "waiting": self.waiting}


def run(conn: psycopg.Connection[Any], *, at: datetime, mode_word: Mode | None = None, budget: g.Budget | None = None,
        code_version: str | None = None) -> RunReport:
    """One pass. With the switch off nothing is read and nothing is written."""
    word = mode() if mode_word is None else mode_word
    if word != "shadow":
        return RunReport(word)
    budget = budget or g.Budget()
    day, slot = product_day(at), slot_of(at)
    wave = f"{day.isoformat()}#{slot}"
    made: tuple[int, int] | None = None
    report = g.WaveReport()
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM ai.parlay_lab_waves WHERE rule_version = %s AND day = %s AND slot = %s", (g.VERSION, day, slot))
        exists = cur.fetchone() is not None
    if not exists:
        window = (at + timedelta(minutes=store.MIN_MINUTES_TO_KICKOFF), at + WINDOW)
        pool = store.load_pool(conn, at=at, until=window[1])
        combos, report = g.generate(pool, wave=wave, budget=budget)
        with conn.transaction():
            made = store.write_wave(conn, day=day, slot=slot, at=at, window=window, combos=combos, report=report, budget=budget, code_version=code_version)
    counts = store.settle(conn, at=at, before=at - SETTLE_AFTER)
    return RunReport(word, wave if made is not None else None, report.pool_size, 0 if made is None else made[0], 0 if made is None else made[1],
                     report.seconds, report.stopped_by if made is not None else None, counts["settled"], counts["waiting"])


def run_job(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None = None) -> RunReport:
    r = run(conn, at=at, code_version=code_version)
    conn.commit()
    return r


__all__ = ["EVERY_MINUTES", "JOB", "SWITCH", "VERSION", "RunReport", "every_minutes", "mode", "run", "run_job", "slot_of"]
