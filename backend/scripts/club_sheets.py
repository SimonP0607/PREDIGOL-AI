"""The nightly pass that makes the memory of each club again (IA-673, ``fbi.chronicle.club_sheet_job``), in a process of its own.

    python -m scripts.club_sheets run [--max-memory-mib N] [--days N]   # the competitions that have played in the last N days (3), and the ones without a sheet yet
    python -m scripts.club_sheets look --team ID                        # the sheets of a club as the owner reads them; writes nothing
    python -m scripts.club_sheets coverage [--days N]                   # of the clubs that play in the next N days, how many have a sheet of that competition; writes nothing

The worker's scheduler starts ``run`` once a day (``apps.worker.scheduler._club_sheets_now``), at 11:20 UTC, while ``FBI_CLUB_SHEETS`` is not off and the container has the room it
needs. It runs here and not inside the worker: PM-13-05 asks that no new job of the plan run there.

It writes ``intel.club_sheets`` and nothing else (migration 0219), a competition in a transaction of its own; it asks no provider and calls no language model. The process caps its
address space (``--max-memory-mib``), asks the kernel to end it first and lowers its priority, like the others the worker starts. ``run`` prints one line: the report of the pass and
the peak of its memory.

Exit 0 when the pass ran, 1 when it failed or some competition did, 2 when the switch is off.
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
WITH next AS (SELECT DISTINCT cs.competition_id, cs.season, t.id AS team_id
                FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
                JOIN core.teams t ON t.id IN (f.home_team_id, f.away_team_id)
               WHERE f.kickoff_at >= %(at)s AND f.kickoff_at < %(until)s AND c.is_tracked AND f.status_group = 'scheduled'),
     played AS (SELECT n.*, (SELECT count(*) FROM core.fixtures g JOIN core.competition_seasons x ON x.id = g.competition_season_id
                              WHERE x.competition_id = n.competition_id AND x.season = n.season AND g.status_group = 'finished' AND n.team_id IN (g.home_team_id, g.away_team_id)) AS matches,
                       s.made_at, s.as_of
                  FROM next n LEFT JOIN intel.club_sheets s ON s.team_id = n.team_id AND s.competition_id = n.competition_id AND s.season = n.season AND s.version = %(version)s)
SELECT c.name, c.country, count(*) AS clubs, count(*) FILTER (WHERE p.matches >= %(least)s) AS asked, count(p.made_at) AS made, max(p.as_of) AS as_of
  FROM played p JOIN core.competitions c ON c.id = p.competition_id GROUP BY c.id, c.name, c.country ORDER BY c.country, c.name
"""


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def run_once(days: int | None) -> int:
    from fbi.chronicle import club_sheet_job
    from fbi.core.version import code_version
    from scripts.capture_odds import _connect

    if club_sheet_job.mode() == "off":
        _print({"error": f"{club_sheet_job.SWITCH} is off"})
        return 2
    started = time.monotonic()
    try:
        with _connect() as conn:
            done = club_sheet_job.run_pass(conn, code_version=code_version(), since=club_sheet_job.AGAIN if days is None else timedelta(days=days))
    except Exception as exc:
        _print({"error": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({**done.as_log(), "rows": done.rows, "seconds": round(time.monotonic() - started, 1), "memory_peak_mib": peak_mib()})
    return 1 if done.failed else 0


def look(team_id: int) -> int:
    from psycopg.rows import dict_row

    from fbi.api.services import club_memory
    from fbi.core.config import settings

    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY, row_factory=dict_row) as conn:
        club = club_memory.private_team(conn, team_id).data
    if club is None:
        return 1
    for s in club.sheets.items:
        print(f"{club.team.name}, {s.competition.name} {s.season}: {s.record.es} Hasta {s.as_of:%Y-%m-%d}.")
        for block in s.blocks:
            print(f"  {block.title.es}" + (f" ({block.note.es})" if block.note else ""))
            for line in block.lines.items:
                usual = getattr(line.usual, "es", None)
                print(f"    {line.label.es}: {line.told.es}" + (f" {usual}" if usual else "") + (f" [{line.tag_text.es}]" if line.tag_text else ""))
    return 0 if club.sheets.items else 1


def coverage(days: int) -> int:
    from fbi.core.clock import now
    from fbi.core.config import settings
    from fbi.stats import club_sheet

    at = now()
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        rows = conn.execute(COVERAGE_SQL, {"at": at, "until": at + timedelta(days=days), "version": club_sheet.VERSION, "least": club_sheet.LEAST}).fetchall()
    for name, country, clubs, asked, made, as_of in rows:
        print(f"{country or '—'} · {name}: {clubs} clubes, {asked} con {club_sheet.LEAST} partidos o más, {made} con hoja" + (f", hasta {as_of:%Y-%m-%d}" if as_of else ""))
    print(f"En todas: {sum(r[4] for r in rows)} hojas de {sum(r[3] for r in rows)} clubes con partidos suficientes.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="one pass: the competitions that have played lately, and the ones without a sheet yet")
    run.add_argument("--max-memory-mib", type=int, help="cap of the address space of this process, and a lower priority (the worker's)")
    run.add_argument("--days", type=int, help="the competitions with a match in these last days")
    sub.add_parser("look", help="the sheets of a club, as the owner reads them").add_argument("--team", type=int, required=True)
    sub.add_parser("coverage", help="of the clubs about to play, how many have a sheet").add_argument("--days", type=int, default=3)
    args = parser.parse_args(argv)
    if args.cmd == "look":
        return look(args.team)
    if args.cmd == "coverage":
        return coverage(args.days)
    if args.max_memory_mib:
        cap_memory(args.max_memory_mib)
    return run_once(args.days)


if __name__ == "__main__":
    sys.exit(main())
