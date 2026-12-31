"""A pass that seals the matches about to start (IA-668, ``fbi.chronicle.seal_job``), in a process of its own.

    python -m scripts.match_seal run [--max-memory-mib N]
    python -m scripts.match_seal look --fixture ID            # what its seal would say now; writes nothing
    python -m scripts.match_seal coverage [--days N]          # of the matches already started, how many had their seal and how long before; writes nothing

The worker's scheduler starts ``run`` every two minutes (``apps.worker.scheduler._match_seal_now``), only when a match asks for its seal, while ``FBI_MATCH_SEAL`` is not off
and the container has the room it needs. It runs here and not inside the worker: PM-13-05 asks that no new job of the plan run there.

It writes ``intel.match_seals`` and nothing else (migration 0219), each match in a transaction of its own and in one snapshot; it asks no provider and calls no language
model. The process caps its address space (``--max-memory-mib``), asks the kernel to end it first and lowers its priority, like the others the worker starts. ``run`` prints
one line: the report of the pass and the peak of its memory.

Exit 0 when the pass ran, 1 when it failed, some match did or some block of a seal could not be read, 2 when the switch is off.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from datetime import timedelta
from typing import Any, Final

import psycopg

from scripts.period_backfill import cap_memory, peak_mib

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000"
COVERAGE_SQL: Final = """
WITH first AS (SELECT min(created_at) AS at FROM intel.match_seals),
     m AS (SELECT f.id, f.kickoff_at, (SELECT s.sealed_at FROM intel.match_seals s WHERE s.fixture_id = f.id AND s.kickoff_at = f.kickoff_at) AS sealed_at,
                  (SELECT s.complete FROM intel.match_seals s WHERE s.fixture_id = f.id AND s.kickoff_at = f.kickoff_at) AS complete
             FROM core.fixtures f, first
            WHERE f.kickoff_at > greatest(%(since)s, first.at + interval '1 hour') AND f.kickoff_at <= %(at)s AND f.status_group IN ('finished', 'live')
              AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id AND p.as_of < f.kickoff_at))
SELECT (kickoff_at AT TIME ZONE 'America/Bogota')::date AS day, count(*) AS matches, count(sealed_at) AS sealed, count(*) FILTER (WHERE complete) AS complete,
       count(*) FILTER (WHERE kickoff_at - sealed_at <= interval '10 minutes') AS near,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM kickoff_at - sealed_at) / 60)::numeric, 1) AS minutes,
       array_agg(id ORDER BY id) FILTER (WHERE sealed_at IS NULL) AS without
  FROM m GROUP BY 1 ORDER BY 1
"""
"""The matches that started since the first seal was written, with data (a packet of before the kick-off): the owner's first criterion is 100 of every 100."""


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def run_once() -> int:
    from fbi.chronicle import seal_job
    from fbi.core.version import code_version
    from scripts.capture_odds import _connect

    if seal_job.mode() == "off":
        _print({"error": f"{seal_job.SWITCH} is off"})
        return 2
    started = time.monotonic()
    try:
        with _connect() as conn:
            conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ  # a seal is one moment: its blocks do not see two
            done = seal_job.run_pass(conn, code_version=code_version())
    except Exception as exc:
        _print({"error": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({**done.as_log(), "rows": done.rows, "seconds": round(time.monotonic() - started, 1), "memory_peak_mib": peak_mib()})
    return 1 if done.failed or done.holes else 0


def look(fixture_id: int) -> int:
    from fbi.chronicle import seal_job
    from fbi.core.clock import now
    from fbi.core.config import settings
    from fbi.core.version import code_version

    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        taken = seal_job.look(conn, fixture_id, at=now(), code_version=code_version())
    _print({"complete": taken.complete, "errors": taken.errors, "content": taken.content})
    return 0 if taken.complete else 1


def coverage(days: int) -> int:
    from fbi.core.clock import now
    from fbi.core.config import settings

    at = now()
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        rows = conn.execute(COVERAGE_SQL, {"since": at - timedelta(days=days), "at": at}).fetchall()
    if not rows:
        print("Todavía no ha empezado ningún partido desde que hay sellos.")
        return 0
    for day, matches, sealed, complete, near, minutes, without in rows:
        print(f"{day}  partidos {matches}  con sello {sealed}  completos {complete}  en los últimos 10 min {near}  mediana {minutes} min antes" + (f"  SIN SELLO {without[:10]}" if without else ""))
    total, held = sum(r[1] for r in rows), sum(r[2] for r in rows)
    print(f"Con sello: {held} de {total} ({100 * held / total:.1f} de cada 100)")
    return 0 if held == total else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="one pass: the matches that ask for their seal")
    run.add_argument("--max-memory-mib", type=int, help="cap of the address space of this process, and a lower priority (the worker's)")
    sub.add_parser("look", help="what the seal of a match would say now").add_argument("--fixture", type=int, required=True)
    sub.add_parser("coverage", help="of the matches already started, how many had their seal").add_argument("--days", type=int, default=7)
    args = parser.parse_args(argv)
    if args.cmd == "look":
        return look(args.fixture)
    if args.cmd == "coverage":
        return coverage(args.days)
    if args.max_memory_mib:
        cap_memory(args.max_memory_mib)
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
