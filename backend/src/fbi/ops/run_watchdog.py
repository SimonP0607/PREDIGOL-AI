"""No ledger run stays 'running' for ever.

A run is 'running' from ``RunLedger.open`` until ``RunLedger.close``. A process that dies in between - a worker
restarted for a deploy, a crash, a CLI script killed by hand - leaves the row open. On 5 Oct 2026 three did (two
odds captures open across worker restarts, one RAW replay killed by hand), and the System page showed DEGRADED
for hours. The boot-time rule (``fbi.ops.reaper``) only closes runs older than the machine's boot.

Every run now records its owner (host, pid, the process's start time), a heartbeat and a deadline (migration
0062). ``recover_runs`` - at worker start and every five minutes - decides on evidence only:

* the owner process on this host is gone (no such pid, or the pid now belongs to a process that started at
  another time) ................................................................ 'interrupted';
* a worker job's run that started before the current worker process (the worker lock guarantees a single
  worker: the previous one is gone) ............................................ 'interrupted';
* started before this machine booted ........................................... 'interrupted';
* past its deadline ............................................................ 'stale';
* no owner recorded (a run opened before 0062) and open for over LEGACY_MAX_AGE  'stale'.

A 'stale' run whose job later closes gets its real outcome from the close (the ledger keeps a note). Nothing
a run wrote is touched: only status, finished_at and a reason appended to last_error.
"""

from __future__ import annotations

import os
import socket
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import structlog

log = structlog.get_logger(__name__)

PROC = Path("/proc")
LEGACY_MAX_AGE = timedelta(hours=12)
DEFAULT_TIMEOUT = timedelta(hours=6)

JOB_TIMEOUTS: dict[str, timedelta] = {
    # the channel's morning message (BE-140): one reading of two days of matches and one message; the next pass comes ten minutes later.
    "channel_daily": timedelta(minutes=5),
    # the statistics by half (PM-05-01, BE-098): the closing pass asks at most 40 matches; the night's fill (PM-05-02) runs from 22:30 to 03:25.
    "period_stats": timedelta(minutes=30),
    "period_backfill": timedelta(hours=6),
    "lifecycle_shadow": timedelta(minutes=15),
    # decision-v2's kept shadow (IA-093): no provider, no model; at most 24 moments and 60 matches a pass.
    "decision_v2_shadow": timedelta(minutes=10),
    # the estimated starters (IA-094): no provider, no model; a walk of the teams' last 180 days per match due.
    "lineup_estimate_shadow": timedelta(minutes=20),
    "ladder_shadow": timedelta(minutes=45),
    # the calculated context facts (IA-228): database only; three modules over the matches of the next three days.
    "context_facts": timedelta(minutes=45),
    # player-engine-v2 (IA-129): the same walk with the dispersions, and the forecasts of every player market; at most 8 matches a pass.
    "player_forecast_shadow": timedelta(minutes=20),
    # the statistics documents of plan EA (EA-003 to EA-006): database only, one pass a night; acceptance is under 35 minutes.
    "stats_documents": timedelta(minutes=45),
    # their short pass when matches end (BE-128): its own process, the seasons with a new finished match, 10 minutes of budget.
    "stats_recalc": timedelta(minutes=20),
    # the images of the site (SEG-039): its own process, 27 minutes of budget; it writes its row when it has ended.
    "image_mirror": timedelta(minutes=30),
    # the recalculation of the availability matrix (PM-02-03): its own process, 15 minutes of budget, opened by that process.
    "availability_refresh": timedelta(minutes=25),
    # its shadow comparison (PM-02-06): a process of its own (BE-094); 500 matches read with C-14's own function, 25 minutes of budget.
    "availability_shadow": timedelta(minutes=35),
    # the market's margin and dispersion by competition and day (PM-05-07): the same process, last; 4 minutes of budget, opened by it.
    "market_league_stats": timedelta(minutes=10),
    # the single chronicle in shadow (IA-103/IA-104): at most ten calls of the small model a pass, or a batch sent.
    "chronicle_v4": timedelta(minutes=20),
    # the full analysis in shadow (IA-249): at most six matches a pass, up to three calls of the small model each.
    "analysis_v1": timedelta(minutes=25),
    # the explanation of a pick kept before kick-off (IA-254): no model, at most 40 picks a pass, a few indexed reads each.
    "pick_explanations": timedelta(minutes=10),
    "eve_research": timedelta(minutes=20),
    "last_news": timedelta(minutes=15),
    "parlay_explanations": timedelta(minutes=10),
    # the parlay laboratory (IA-257): one wave of at most 15 s of drawing plus its writes and the settlement of what is due; no model.
    "parlay_lab": timedelta(minutes=10),
    # the chronicle after the line-up (IA-116): no model, at most 50 E3 a pass, a few small reads each.
    "chronicle_update": timedelta(minutes=5),
    # the factual review of the single chronicle (IA-118): no model, at most 200 chronicles a run.
    "chronicle_review_v2": timedelta(minutes=20),
    # the evaluation cycle (IA-105): no provider, no model; at most 12 E1 a pass (the estimated starters), the rest database reads.
    "eval_cycle_shadow": timedelta(minutes=20),
    # its E3 (IA-106): one pass a minute over the line-ups that arrived; it must end well within two minutes.
    "eval_cycle_e3": timedelta(minutes=3),
    # the tracking of loose selections (IA-109) and parlay-v6 (IA-110): database only, a few hundred chains a pass.
    "selection_settle_shadow": timedelta(minutes=10),
    "parlay_v6_shadow": timedelta(minutes=10),
    # the evaluation after the match (IA-112): no provider, no model; seven days of settled selections, read in batches of 100 matches.
    "selection_eval_shadow": timedelta(minutes=15),
    # the reduced Council (IA-124): no provider, no model; at most 60 passes of the shadow deliberated a pass.
    "council_reduced_shadow": timedelta(minutes=15),
    # credibility-v2 (IA-126): no provider, no model; 180 days of availability claims and their matches' line-ups, once a day.
    "source_credibility_shadow": timedelta(minutes=15),
    "live_odds_capture": timedelta(minutes=10),
    "live_match_capture": timedelta(minutes=10),
    "live_score": timedelta(minutes=10),
    "prematch_lineups": timedelta(minutes=10),
    "lineup_watch": timedelta(minutes=10),
    "odds_capture": timedelta(minutes=45),
    "final_prematch": timedelta(minutes=45),
    "context_due": timedelta(minutes=45),
    "results_repair": timedelta(minutes=45),
    "post_match_detail": timedelta(minutes=45),
    "pick_pipeline": timedelta(minutes=45),
    "pick_settlement": timedelta(minutes=15),
    "catalogue_refresh": timedelta(minutes=45),
    "reference_refresh": timedelta(hours=1),
    "results_sync": timedelta(hours=1),
    "fixtures_sync": timedelta(hours=2),
    "context_refresh": timedelta(hours=2),
    "quality_sweep": timedelta(hours=2),
    "elo_refresh": timedelta(hours=2),
    "odds_quotes_extract": timedelta(minutes=20),
    "odds_book_build": timedelta(minutes=20),
    "odds_book_refresh": timedelta(minutes=20),
    "competition_structure": timedelta(minutes=20),
    "referee_identity": timedelta(minutes=30),
    "match_knowledge": timedelta(minutes=20),
    "family_forecasts": timedelta(minutes=30),
    # the counts of the matches whose line-ups have just come in (IA-578): database only, a few matches a pass.
    "family_match": timedelta(minutes=10),
    # the picks born from the reading of a match (IA-635): database only, sixty matches a pass at most, under a second each. Its own process,
    # ten minutes of budget.
    "pick_ideas": timedelta(minutes=12),
    # the seal of the matches about to start (IA-668): database only, a third of a second each and a hundred seconds a pass. Its own process.
    "match_seal": timedelta(minutes=5),
    # the account of the matches that are over (IA-672): database only, some fifty milliseconds each and a hundred and fifty seconds a pass. Its own process.
    "match_account": timedelta(minutes=6),
    # the memory of each club (IA-673): database only, a tenth of a second a competition and fifteen minutes a pass at most. Its own process.
    "club_sheets": timedelta(minutes=25),
    # the report of each Monday (IA-674), with the tests that wait for a sample and the risks of a pick (IA-724): database only, a few minutes, twenty of budget, and one message. Its own
    # process.
    "learning_report": timedelta(minutes=25),
    # the prediction markets of a day (IA-591): eleven calls of fifteen seconds at most.
    "prediction_markets": timedelta(minutes=10),
    # a pass of Kalshi, Polymarket and Smarkets (IA-603): three and a half minutes each, plus what each needs to say its matches.
    "exchange_prices": timedelta(minutes=20),
    # The scenarios engine in shadow (IA-082): no provider, no model call; a fit and 4,000 simulated seasons (IA-696) per coded competition.
    # Its own process, 25 minutes of budget (IA-639).
    "scenarios_shadow": timedelta(minutes=30),
    # The ingestion of signals in shadow (IA-085): at most 40 requests of ten seconds a pass, no model.
    "signals_ingest": timedelta(minutes=20),
    "news_stories": timedelta(minutes=25),
    "player_history": timedelta(hours=3),
    "historical_validation": timedelta(hours=2),
    "historical_backfill": timedelta(hours=3),
    "player_careers": timedelta(hours=3),
    "research_monitor": timedelta(hours=3),
    "synthetic_journey": timedelta(minutes=5),
    # The readers' narrative (plan UX, A11): at most twelve matches a run, no new one after eight minutes, a call 90 s at most.
    "user_narrative": timedelta(minutes=30),
    # The post-match review of the chronicle (IA-022): no model, at most `LIMIT` matches a run, every row one small query set.
    "chronicle_review": timedelta(minutes=20),
    # The messenger (plan UX, A5): a cycle of five minutes with a heartbeat every 15 seconds.
    "messenger_cycle": timedelta(minutes=15),
}
"""How long a run of each job may stay open. Generous: three to ten times the longest run observed in the ledger
(4-5 Oct 2026). Prefix rules below cover the families of CLI jobs."""

PREFIX_TIMEOUTS: tuple[tuple[str, timedelta], ...] = (
    ("truth_", timedelta(hours=4)),
    ("raw_", timedelta(hours=12)),
    ("research", timedelta(hours=8)),
    ("feature", timedelta(hours=8)),
    ("backtest", timedelta(hours=8)),
)


def timeout_for(job_type: str) -> timedelta:
    if job_type in JOB_TIMEOUTS:
        return JOB_TIMEOUTS[job_type]
    for prefix, limit in PREFIX_TIMEOUTS:
        if job_type.startswith(prefix):
            return limit
    return DEFAULT_TIMEOUT


@dataclass(frozen=True, slots=True)
class Owner:
    host: str
    pid: int
    started: int | None
    """Process start time in clock ticks since boot (/proc/<pid>/stat field 22); None where /proc is absent."""


def process_start(pid: int, proc: Path = PROC) -> int | None:
    """The start time of ``pid`` from /proc, or None when the process does not exist (or /proc cannot say)."""
    try:
        text = (proc / str(pid) / "stat").read_text()
    except OSError:
        return None
    # comm (field 2) is in parentheses and may contain spaces: split after the last ')'.
    rest = text.rsplit(")", 1)[-1].split()
    try:
        return int(rest[19])  # field 22 overall: state is field 3 = rest[0]
    except (IndexError, ValueError):
        return None


def process_identity(pid: int | None = None, proc: Path = PROC) -> Owner:
    pid = pid or os.getpid()
    return Owner(host=socket.gethostname(), pid=pid, started=process_start(pid, proc))


def owner_alive(pid: int | None, started: int | None, proc: Path = PROC) -> bool:
    """Is the process that opened a run still the process with that pid on this host?"""
    if pid is None:
        return False
    current = process_start(pid, proc)
    if current is None:
        if not proc.exists():  # no /proc to ask: fall back to "a process with this pid exists"
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return False
            except PermissionError:
                return True
            return True
        return False
    return started is None or current == started


@dataclass(frozen=True, slots=True)
class Recovered:
    run_id: int
    job_type: str
    status: str
    reason: str


OPEN_SQL = """
SELECT id, job_type, started_at, owner_host, owner_pid, owner_started, heartbeat_at, deadline_at
  FROM raw.ingestion_runs WHERE status = 'running' ORDER BY id
"""

CLOSE_SQL = """
UPDATE raw.ingestion_runs
   SET status = %(status)s, finished_at = COALESCE(finished_at, %(at)s),
       last_error = COALESCE(last_error || ' | ', '') || %(reason)s
 WHERE id = %(id)s AND status = 'running'
"""


def _ago(at: datetime, then: datetime | None) -> str:
    if then is None:
        return "never"
    minutes = int((at - then).total_seconds() // 60)
    return f"{minutes} min ago" if minutes < 120 else f"{minutes // 60} h ago"


def judge(row: dict[str, Any], *, at: datetime, host: str, worker_started_at: datetime | None,
          worker_job_types: Iterable[str], booted_at: datetime | None, proc: Path = PROC) -> tuple[str, str] | None:
    """(status, reason) for an open run that cannot be open any more, or None to leave it."""
    started: datetime = row["started_at"]
    beat = row.get("heartbeat_at")
    if booted_at is not None and started < booted_at:
        return "interrupted", (f"interrupted: started before this machine booted ({booted_at:%Y-%m-%d %H:%M} UTC); "
                               "recovered by the run watchdog")
    if row.get("owner_pid") is not None:
        if row.get("owner_host") == host and not owner_alive(row["owner_pid"], row.get("owner_started"), proc):
            return "interrupted", (f"interrupted: its process (pid {row['owner_pid']}) is gone - a restart, a crash or "
                                   f"a kill; last heartbeat {_ago(at, beat)}; recovered by the run watchdog")
    elif worker_started_at is not None and row["job_type"] in set(worker_job_types) and started < worker_started_at:
        # A run opened before 0062 has no owner: a worker job's run older than the current worker cannot be
        # the current worker's, and the worker lock means the previous worker is gone.
        return "interrupted", (f"interrupted: opened by a previous worker process (this one started "
                               f"{worker_started_at:%Y-%m-%d %H:%M} UTC and holds the worker lock); "
                               "recovered by the run watchdog")
    deadline = row.get("deadline_at")
    if deadline is not None and at > deadline:
        return "stale", (f"stale: still open past its deadline ({deadline:%Y-%m-%d %H:%M} UTC, "
                         f"{timeout_for(row['job_type'])} after its start); last heartbeat {_ago(at, beat)}; "
                         "closed by the run watchdog")
    if deadline is None and row.get("owner_pid") is None and at - started > LEGACY_MAX_AGE:
        return "stale", (f"stale: no owner recorded and open for {_ago(at, started).replace(' ago', '')}; "
                         "closed by the run watchdog")
    return None


LINKED_SQL = (
    """UPDATE audit.truth_runs t SET status = 'interrupted', finished_at = COALESCE(t.finished_at, %(at)s)
         FROM raw.ingestion_runs r
        WHERE t.ingestion_run_id = r.id AND t.status = 'running' AND r.status <> 'running' RETURNING t.id""",
    """UPDATE audit.truth_v2_runs t SET status = 'failed', finished_at = COALESCE(t.finished_at, %(at)s)
         FROM raw.ingestion_runs r
        WHERE t.ingestion_run_id = r.id AND t.status = 'running' AND r.status <> 'running' RETURNING t.id""",
)
"""An audit run whose ledger run is closed cannot be running: 5 Oct 2026, a truth audit that crashed while storing
its findings left audit.truth_runs 3 'running' after its ledger run had ended."""


def recover_runs(conn: psycopg.Connection[Any], *, at: datetime, worker_started_at: datetime | None = None,
                 worker_job_types: Iterable[str] = (), booted_at: datetime | None = None,
                 proc: Path = PROC) -> list[Recovered]:
    """Close every open run that cannot be open any more. Idempotent; commits."""
    from psycopg.rows import dict_row

    host = socket.gethostname()
    types = frozenset(worker_job_types)
    out: list[Recovered] = []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(OPEN_SQL)
        rows = cur.fetchall()
    with conn.cursor() as cur:
        for row in rows:
            verdict = judge(row, at=at, host=host, worker_started_at=worker_started_at, worker_job_types=types,
                            booted_at=booted_at, proc=proc)
            if verdict is None:
                continue
            status, reason = verdict
            cur.execute(CLOSE_SQL, {"status": status, "at": at, "reason": reason, "id": row["id"]})
            if cur.rowcount:
                out.append(Recovered(int(row["id"]), str(row["job_type"]), status, reason))
        linked = []
        for sql in LINKED_SQL:
            cur.execute(sql, {"at": at})
            linked += [int(r[0]) for r in cur.fetchall()]
    conn.commit()
    if out:
        log.warning("runs.recovered", runs=[(r.run_id, r.job_type, r.status) for r in out])
    if linked:
        log.warning("runs.recovered_audit_rows", audit_runs=linked)
    return out
