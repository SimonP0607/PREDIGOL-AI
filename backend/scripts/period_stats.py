"""PM-05-01 and PM-13-05 (BE-119): the closing pass of the statistics by half, in a process of its own.

    python -m scripts.period_stats run       # one pass: the eligible finished matches of the last week, at most 40 requests (400 a day)

The worker's scheduler starts ``run`` at :17 and :47 of every hour (``apps.worker.scheduler._period_stats_now``), only while
``FBI_STATS_BY_PERIOD`` is on and the container has the room the process needs. Until BE-119 the pass ran inside the worker's own
process, and PM-13-05 asks that no new job of the plan run there (its acceptance: «ningún trabajo nuevo del plan corre dentro del
worker»); the availability matrix (``scripts.availability_refresh``) and the night's fill (``scripts.period_backfill``) already run in
processes of their own. The pass
itself is the same function with the same caps (``fbi.ingestion.period_stats.refresh_period_stats``): it opens and closes its own row
of the ledger (``raw.ingestion_runs``, job ``period_stats``) and counts its requests in the lane ``estadisticas_contexto``.

The process caps its address space (``--max-memory-mib``, 384 by default), asks the kernel to kill it first and lowers its priority:
the same limits as the night's fill, which runs the same client and the same database work (its measured resident
peak: 61.7 MiB). It prints one JSON line: the pass's report and the peak of its memory (``memory_peak_mib``).

Exit 0 when the pass ran (also with nothing to ask), 1 when it failed, 2 when the switch is off.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from typing import Any

from scripts.period_backfill import cap_memory, peak_mib

DEFAULT_CAP_MIB = 384
"""The night's fill's cap (``scripts.period_backfill.DEFAULT_CAP_MIB``). It counts address space, not resident memory; the fill runs
under it every night with the same libraries (measured resident peak: 61.7 MiB) and a pass asks at most 40 requests."""


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


async def run_pass() -> int:
    """One pass, exactly as the worker ran it before BE-119 (``apps.worker.scheduler._period_stats``)."""
    from scripts.capture_odds import _client, _connect

    from fbi.ingestion import period_stats
    from fbi.providers.api_football import ApiFootballProvider

    if period_stats.mode() != "on":
        _print({"skipped": "interruptor_apagado", "switch": period_stats.SWITCH})
        return 2
    try:
        with _connect() as conn:
            provider = ApiFootballProvider(_client(max_requests=period_stats.PASS_MAX))
            try:
                report = await period_stats.refresh_period_stats(conn, provider)
            finally:
                await provider.aclose()
    except Exception as exc:
        _print({"failed": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({**report.as_json(), "memory_peak_mib": peak_mib()})
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="one pass of the closing statistics by half")
    run.add_argument("--max-memory-mib", type=int, default=DEFAULT_CAP_MIB, help="cap of the address space of this process")
    args = parser.parse_args(argv)
    cap_memory(args.max_memory_mib)
    return asyncio.run(run_pass())


if __name__ == "__main__":
    sys.exit(main())
