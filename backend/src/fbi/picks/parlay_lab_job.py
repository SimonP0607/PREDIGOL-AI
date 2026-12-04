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

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
import structlog

from fbi.parlaylab import generator as g
from fbi.parlaylab.switch import (
    EVERY_MINUTES,
    MINUTES_SWITCH,
    SETTLE_AFTER,
    SWITCH,
    Mode,
    every_minutes,
    legs_mode,
    mode,
)
from fbi.picks import parlay_lab_store as store
from fbi.picks.daily import DAY_TZ, product_day

log = structlog.get_logger(__name__)

VERSION: Final = "parlay-lab-job-v1"
JOB: Final = "parlay_lab"
SLOT_HOURS: Final = 6
WINDOW: Final = timedelta(hours=48)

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
    long = legs_mode() == "shadow"  # IA-272: 1 to 20 legs (parlay-lab-v2), FBI_PARLAY_LAB_LEGS
    version = g.leg_plan(long)[2]
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM ai.parlay_lab_waves WHERE rule_version = %s AND day = %s AND slot = %s", (version, day, slot))
        exists = cur.fetchone() is not None
    if not exists:
        window = (at + timedelta(minutes=store.MIN_MINUTES_TO_KICKOFF), at + WINDOW)
        pool = store.load_pool(conn, at=at, until=window[1])
        combos, report = g.generate(pool, wave=wave, budget=budget, long=long)
        with conn.transaction():
            made = store.write_wave(conn, day=day, slot=slot, at=at, window=window, combos=combos, report=report, budget=budget, code_version=code_version,
                                    version=version)
    counts = store.settle(conn, at=at, before=at - SETTLE_AFTER)
    _report(conn, at=at, code_version=code_version)
    return RunReport(word, wave if made is not None else None, report.pool_size, 0 if made is None else made[0], 0 if made is None else made[1],
                     report.seconds, report.stopped_by if made is not None else None, counts["settled"], counts["waiting"])


def _report(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None) -> None:
    """IA-260: register the pre-registered hypotheses and keep the report of the day that ended. It never stops the wave or the settlement."""
    from fbi.picks import parlay_lab_report

    try:
        with conn.transaction():
            r = parlay_lab_report.run(conn, at=at, code_version=code_version)
        if r["hypotheses_registered"] or r["report_built"]:
            log.info("parlay_lab.report", **r)
    except Exception as exc:  # the report is history, not the lab: a failure is logged and tried again on the next pass
        log.error("parlay_lab.report_failed", error=f"{type(exc).__name__}: {exc}"[:300])


def run_job(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None = None) -> RunReport:
    r = run(conn, at=at, code_version=code_version)
    conn.commit()
    return r


__all__ = ["EVERY_MINUTES", "JOB", "MINUTES_SWITCH", "SWITCH", "VERSION", "RunReport", "every_minutes", "mode", "run", "run_job", "slot_of"]
