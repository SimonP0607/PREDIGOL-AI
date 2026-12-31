"""A pass that makes the account of the matches that are over (IA-672, ``fbi.chronicle.account_job``), in a process of its own.

    python -m scripts.match_account run [--max-memory-mib N]
    python -m scripts.match_account look --fixture ID         # what its account would say now; writes nothing
    python -m scripts.match_account coverage [--days N]       # of the matches that are over, how many have each account and how long after; writes nothing
    python -m scripts.match_account week [--days N]           # the unexpected matches, and the eight questions counted among them and among the others; writes nothing

The worker's scheduler starts ``run`` every five minutes (``apps.worker.scheduler._match_account_now``), only when a match asks for its account, while ``FBI_MATCH_ACCOUNT`` is
not off and the container has the room it needs. It runs here and not inside the worker: PM-13-05 asks that no new job of the plan run there.

It writes ``intel.match_accounts`` and ``intel.match_account_looks`` and nothing else (migration 0219), each match in a transaction of its own and in one snapshot; it asks no
provider and calls no language model. The process caps its address space (``--max-memory-mib``), asks the kernel to end it first and lowers its priority, like the others the worker
starts. ``run`` prints one line: the report of the pass and the peak of its memory.

Exit 0 when the pass ran, 1 when it failed or some match did, 2 when the switch is off.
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
WITH m AS (SELECT f.id, f.kickoff_at, r.settled_at, EXISTS (SELECT 1 FROM intel.match_seals s WHERE s.fixture_id = f.id AND s.kickoff_at = f.kickoff_at) AS sealed,
                  (SELECT min(a.made_at) FROM intel.match_accounts a WHERE a.fixture_id = f.id AND a.kickoff_at = f.kickoff_at) AS first_at,
                  (SELECT min(a.made_at) FROM intel.match_accounts a WHERE a.fixture_id = f.id AND a.kickoff_at = f.kickoff_at AND a.stage = 'firme') AS firm_at,
                  (SELECT l.error FROM intel.match_account_looks l WHERE l.fixture_id = f.id) AS error
             FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
            WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at >= (SELECT min(x.kickoff_at) FROM intel.match_seals x)
              AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id))
SELECT (kickoff_at AT TIME ZONE 'America/Bogota')::date AS day, count(*) AS matches, count(*) FILTER (WHERE sealed) AS sealed,
       count(*) FILTER (WHERE settled_at <= %(at)s - interval '2 hours' OR first_at <= settled_at + interval '2 hours') AS asked_first, count(*) FILTER (WHERE first_at <= settled_at + interval '2 hours') AS in_time,
       count(*) FILTER (WHERE kickoff_at <= %(at)s - interval '30 hours' OR firm_at <= kickoff_at + interval '30 hours') AS asked_firm, count(*) FILTER (WHERE firm_at <= kickoff_at + interval '30 hours') AS firm_in_time,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM first_at - settled_at) / 60)::numeric) AS minutes,
       array_agg(id ORDER BY id) FILTER (WHERE error IS NOT NULL) AS failing
  FROM m GROUP BY 1 ORDER BY 1
"""
"""The owner's second criterion: the provisional account within two hours of the end and the firm one within thirty of the kick-off, in 95 of every 100. A match is asked about when its time is up, or
when it already has its account."""
WEEK_SQL: Final = """
SELECT DISTINCT ON (a.fixture_id) a.fixture_id, a.kickoff_at, a.content->'surprise' AS surprise, a.content->'happened'->'result' AS result, h.name AS home, t.name AS away
  FROM intel.match_accounts a JOIN core.fixtures f ON f.id = a.fixture_id JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams t ON t.id = f.away_team_id
 WHERE a.kickoff_at >= %(since)s AND a.version = %(version)s ORDER BY a.fixture_id, a.made_at DESC, a.id DESC
"""


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def run_once() -> int:
    from fbi.chronicle import account_job
    from fbi.core.version import code_version
    from scripts.capture_odds import _connect

    if account_job.mode() == "off":
        _print({"error": f"{account_job.SWITCH} is off"})
        return 2
    started = time.monotonic()
    try:
        with _connect() as conn:
            conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ  # an account is one moment: its blocks do not see two
            done = account_job.run_pass(conn, code_version=code_version())
    except Exception as exc:
        _print({"error": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({**done.as_log(), "rows": done.rows, "seconds": round(time.monotonic() - started, 1), "memory_peak_mib": peak_mib()})
    return 1 if done.failed else 0


def look(fixture_id: int) -> int:
    from fbi.chronicle import account_job
    from fbi.core.config import settings

    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        row = conn.execute("SELECT s.id FROM intel.match_seals s JOIN core.fixtures f ON f.id = s.fixture_id AND f.kickoff_at = s.kickoff_at WHERE f.id = %s", (fixture_id,)).fetchone()
        taken = account_job.look(conn, fixture_id, seal_id=None if row is None else int(row[0]))
    _print({"data_at": taken.data_at, "seal": taken.seal_id, "content": taken.content})
    return 0


def coverage(days: int) -> int:
    from fbi.core.clock import now
    from fbi.core.config import settings

    at = now()
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        rows = conn.execute(COVERAGE_SQL, {"since": at - timedelta(days=days), "at": at}).fetchall()
    if not rows:
        print("Todavía no ha terminado ningún partido desde que hay sellos.")
        return 0
    for day, matches, sealed, asked_first, in_time, asked_firm, firm_in_time, minutes, failing in rows:
        print(f"{day}  terminados {matches}  con sello {sealed}  provisional a tiempo {in_time} de {asked_first}  firme a tiempo {firm_in_time} de {asked_firm}  "
              f"mediana {minutes} min tras el resultado" + (f"  CON ERROR {failing[:10]}" if failing else ""))
    first, firm = (sum(r[4] for r in rows), sum(r[3] for r in rows)), (sum(r[6] for r in rows), sum(r[5] for r in rows))
    for name, (so, of) in (("Provisional", first), ("Firme", firm)):
        print(f"{name}: {so} de {of}" + (f" ({100 * so / of:.1f} de cada 100)" if of else ""))
    return 0 if all(so >= 0.95 * of for so, of in (first, firm)) else 1


def week(days: int) -> int:
    from psycopg.rows import dict_row

    from fbi.api.services.aftermath import account, surprise
    from fbi.core.clock import now
    from fbi.core.config import settings

    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY, row_factory=dict_row) as conn:
        rows = conn.execute(WEEK_SQL, {"since": now() - timedelta(days=days), "version": account.VERSION}).fetchall()
    blocks = [r["surprise"] for r in rows if r["surprise"] is not None]
    for r in sorted(rows, key=lambda r: r["kickoff_at"]):
        if r["surprise"] is not None and r["surprise"]["unexpected"]:
            least = r["surprise"]["least"]
            print(f"{r['kickoff_at']:%Y-%m-%d}  {r['fixture_id']}  {r['home']} {r['result']['home']}-{r['result']['away']} {r['away']}  "
                  f"{least['market']} {least['selection']}: {100 * least['p']:.0f} %")
    found = surprise.count(blocks)
    print(f"Inesperados: {found['unexpected']}. Los demás: {found['others']}.")
    for key, answers in found["answers"].items():
        print(f"  {key}: inesperados {answers['unexpected']}  los demás {answers['others']}")
    print(f"  anotado: {found['noted']}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="one pass: the matches that ask for their account")
    run.add_argument("--max-memory-mib", type=int, help="cap of the address space of this process, and a lower priority (the worker's)")
    sub.add_parser("look", help="what the account of a match would say now").add_argument("--fixture", type=int, required=True)
    sub.add_parser("coverage", help="of the matches that are over, how many have their accounts in time").add_argument("--days", type=int, default=7)
    sub.add_parser("week", help="the unexpected matches and the eight questions on both sides").add_argument("--days", type=int, default=7)
    args = parser.parse_args(argv)
    if args.cmd == "look":
        return look(args.fixture)
    if args.cmd in ("coverage", "week"):
        return (coverage if args.cmd == "coverage" else week)(args.days)
    if args.max_memory_mib:
        cap_memory(args.max_memory_mib)
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
