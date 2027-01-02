"""A pass of the picks that are born from the reading of their match (IA-635, ``fbi.picks.ideas.job``), in a process of its own.

    python -m scripts.pick_ideas run [--max-memory-mib N]

The worker's scheduler starts ``run`` every fifteen minutes (``apps.worker.scheduler._pick_ideas_now``), only while ``FBI_PICK_IDEAS`` is not off and the container has the
room it needs. It runs here and not inside the worker: PM-13-05 asks that no new job of the plan run there, and reading a match is work of the processor - inside the
worker it would be taken from the matches in play, as the scenarios engine took it (IA-639).

Ahead of the pass, the packets of the matches about to start are brought up to who plays them (IA-653, ``fbi.ai.last_minute``): the pass reads the official line-ups from
there, and until 30 Dec 2026 a packet built 23 seconds before them left the two picks of Crystal Palace - Bournemouth «a la espera de la alineación» until the match began.

Behind the pass goes «un solo relato» (IA-650, ``fbi.api.audits.one_account``), one of every two times: every part of the page of the matches about to be played is asked the
same questions and what they do not say alike is kept (``intel.audit_checks``). It has nothing of the pass to undo, nor the pass of it.

Between the two go the parlays of the readings (IA-726, ``fbi.picks.parlays.job``), by a switch of their own (``FBI_PARLAY_IDEAS``): how the ones given went, and once a day, in the
morning of Bogotá, the ones of the day. What each match can put in one is kept by the pass itself, from the same look.

It writes only the tables of the picks (migration 0215) and of their parlays (0222), each match in a transaction of its own; it asks no provider and calls no language model. The process caps its
address space (``--max-memory-mib``), asks the kernel to end it first and lowers its priority, like the others the worker starts. It prints one line: the report of the
pass and the peak of its memory. To look without writing: ``scripts.ia_pick_ideas``.

Exit 0 when the pass ran, 1 when it failed or some match did - or the review of the pages did -, 2 when the switch is off.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
from collections.abc import Sequence
from typing import Any

import psycopg

from scripts.period_backfill import cap_memory, peak_mib


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def run_once() -> int:
    from fbi.ai import last_minute
    from fbi.ai.config import AiSettings
    from fbi.core.clock import now
    from fbi.core.version import code_version
    from fbi.picks.ideas import job
    from fbi.picks.parlays import job as parlays
    from scripts.capture_odds import _connect

    if job.mode() == "off":
        _print({"error": f"{job.SWITCH} is off"})
        return 2
    started = time.monotonic()
    try:
        with _connect() as conn:
            packets = last_minute.follow(conn, AiSettings.from_env(), at=now())  # it never raises: what it leaves behind is told, and read as it was
            done = job.run_pass(conn, at=now(), code_version=code_version())
            made = None if done.skipped or parlays.mode() == "off" else parlays.run(conn, at=now(), code_version=code_version())
            pages = None if done.skipped else review(conn)
    except Exception as exc:
        _print({"error": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({**done.as_log(), "rows": done.rows, **dict(packets), **({} if made is None else {"parlays": made}), **({} if pages is None else {"pages": pages}), "seconds": round(time.monotonic() - started, 1), "memory_peak_mib": peak_mib()})
    return 1 if done.failed or done.unbacked or "error" in (pages or {}) or any(k.endswith("_error") for k in made or {}) else 0


def review(conn: Any) -> dict[str, Any] | None:
    """What the parts of the page do not say alike (IA-650); None when the last look is of a moment ago. A look that fails takes nothing of the pass with it, and is told."""
    from fbi.api.audits import one_account
    from fbi.core.clock import now

    try:
        return one_account.run(conn, at=now(), clock=time.monotonic)
    except Exception as exc:
        with contextlib.suppress(psycopg.Error):  # the connection is what broke: there is nothing left to undo
            conn.rollback()
        return {"error": f"{type(exc).__name__}: {exc}"[:300]}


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
