"""A pass of the picks that are born from the reading of their match (IA-635, ``fbi.picks.ideas.job``), in a process of its own.

    python -m scripts.pick_ideas run [--max-memory-mib N]

The worker's scheduler starts ``run`` every fifteen minutes (``apps.worker.scheduler._pick_ideas_now``), only while ``FBI_PICK_IDEAS`` is not off and the container has the
room it needs. It runs here and not inside the worker: PM-13-05 asks that no new job of the plan run there, and reading a match is work of the processor - inside the
worker it would be taken from the matches in play, as the scenarios engine took it (IA-639).

It writes only the tables of the picks (migration 0215), each match in a transaction of its own; it asks no provider and calls no language model. The process caps its
address space (``--max-memory-mib``), asks the kernel to end it first and lowers its priority, like the others the worker starts. It prints one line: the report of the
pass and the peak of its memory. To look without writing: ``scripts.ia_pick_ideas``.

Exit 0 when the pass ran, 1 when it failed or some match did, 2 when the switch is off.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from typing import Any

from scripts.period_backfill import cap_memory, peak_mib


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def run_once() -> int:
    from fbi.core.clock import now
    from fbi.core.version import code_version
    from fbi.picks.ideas import job
    from scripts.capture_odds import _connect

    if job.mode() == "off":
        _print({"error": f"{job.SWITCH} is off"})
        return 2
    started = time.monotonic()
    try:
        with _connect() as conn:
            done = job.run_pass(conn, at=now(), code_version=code_version())
    except Exception as exc:
        _print({"error": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({**done.as_log(), "rows": done.rows, "seconds": round(time.monotonic() - started, 1), "memory_peak_mib": peak_mib()})
    return 1 if done.failed or done.unbacked else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="one pass: the matches whose turn it is, and the picks whose match is over")
    run.add_argument("--max-memory-mib", type=int, help="cap of the address space of this process, and a lower priority (the worker's)")
    args = parser.parse_args(argv)
    if args.max_memory_mib:
        cap_memory(args.max_memory_mib)
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
