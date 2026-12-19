"""Fase 0 del módulo Jugadores (BE-128): the short pass of the statistics documents when matches end, in a process of its own.

    python -m scripts.stats_recalc run       # the competition seasons with a match that ended since the last pass

The worker's scheduler starts ``run`` at :10 and :40 of every hour (``apps.worker.scheduler._stats_recalc_now``), only while
``FBI_STATS_AGG`` and ``FBI_STATS_RECALC`` are on, outside the nightly pass's window and with the room the process needs. It runs
here and not inside the worker: PM-13-05 asks that no new job of the plan run there (its acceptance: «ningún trabajo nuevo del plan
corre dentro del worker»), and the nightly pass, which does the same work for every season, grows the worker by hundreds of MiB.

The pass is the nightly pass's own function (``fbi.stats.job.run_pass``) with ``only`` = the seasons of ``fbi.stats.recalc``: the same
documents, the same lock, the same row in ``analytics.stat_runs`` (its ``code_version`` ends in ``+recalc``). The process opens and
closes its own row of the ledger (``raw.ingestion_runs``, job ``stats_recalc``) when there is something to compute.

The process caps its address space (``--max-memory-mib``), asks the kernel to kill it first and lowers its priority, like the other
processes the worker starts. It prints one JSON line: the pass's report and the peak of its memory (``memory_peak_mib``).

Exit 0 when the pass ran or had nothing to compute, 1 when it failed, 2 when a switch is off.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from scripts.period_backfill import cap_memory, peak_mib

DEFAULT_CAP_MIB = 768
"""Address space, not resident memory (``RLIMIT_AS``). Measured in production on 18-dic-2026 (read only, lean environment): the biggest
season a short pass computes (``fbi.stats.recalc.MAX_MATCHES``; today «Friendlies», 892 matches) peaked at 360 MiB of address space and
227 MiB resident. Twice that, and a season that does not fit fails alone (``run_pass`` goes on with the next)."""


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def run_once(now: datetime | None = None) -> int:
    """One short pass: the seasons with a match that ended since the last pass, through ``fbi.stats.job.run_pass``."""
    from fbi.core.clock import now as clock_now
    from fbi.core.version import code_version
    from fbi.ingestion.ledger import RunCounters, RunLedger
    from fbi.stats import job as stats_job
    from fbi.stats import recalc
    from scripts.capture_odds import _connect

    if stats_job.mode() != "on" or not recalc.on():
        _print({"skipped": "interruptor_apagado", "switches": [stats_job.SWITCH, recalc.SWITCH]})
        return 2
    at = clock_now() if now is None else now
    if recalc.quiet(at):
        _print({"skipped": "pasada_nocturna"})
        return 0
    try:
        with _connect() as conn:
            since = recalc.last_pass_start(conn)
            if since is None:
                _print({"skipped": "sin_pasada_previa"})
                return 0
            seasons, large = recalc.split_large(conn, recalc.seasons_since(conn, since, at))
            conn.commit()
            if not seasons:
                _print({"seasons": 0, "since": since, "left_for_the_night": sorted(large), "memory_peak_mib": peak_mib()})
                return 0
            ledger = RunLedger(conn)
            run_id = ledger.open(recalc.JOB, params={"since": since.isoformat(), "seasons": sorted(seasons),
                                                     "left_for_the_night": sorted(large)})
            counters = RunCounters()
            try:
                report = stats_job.run_pass(conn, now=at, code_version=code_version() + recalc.MARK, only=seasons,
                                            max_seconds=recalc.MAX_SECONDS)
                counters.rows_updated = report.documents
                counters.errors = list(report.errors[:5])
                counters.stopped_early = report.stopped
            finally:
                ledger.close(run_id, counters)
    except Exception as exc:
        _print({"failed": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({**report.as_json(), "since": since, "wanted": len(seasons), "left_for_the_night": sorted(large), "memory_peak_mib": peak_mib()})
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="one short pass of the statistics documents")
    run.add_argument("--max-memory-mib", type=int, default=DEFAULT_CAP_MIB, help="cap of the address space of this process")
    args = parser.parse_args(argv)
    cap_memory(args.max_memory_mib)
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
