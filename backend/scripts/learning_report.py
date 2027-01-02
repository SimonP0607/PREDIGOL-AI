"""The learning report of each Monday (IA-674, ``fbi.chronicle.learning_job``), in a process of its own.

    python -m scripts.learning_report run [--max-memory-mib N]     # makes the report of this Monday, keeps it and sends it to the owner; once a week, whatever it is run again
    python -m scripts.learning_report look [--at 2027-01-18T12:15:00Z]   # what the report of that Monday says, or would say now; writes and sends nothing

The worker's scheduler starts ``run`` on Mondays at 12:15 UTC (``apps.worker.scheduler._learning_report_now``), while ``FBI_LEARNING_REPORT`` is not off and the container has the room it
needs. It runs here and not inside the worker: PM-13-05 asks that no new job of the plan run there.

It writes ``intel.learning_reports`` and nothing else (migration 0219), and sends one message to the owner's own chat. It asks no provider and calls no language model. The process caps its
address space (``--max-memory-mib``), asks the kernel to end it first and lowers its priority, like the others the worker starts. ``run`` prints one line: what it did and the peak of
its memory.

Before the report it asks the matches themselves (IA-724), with a connection of its own that can only read: where each test that waits for a sample stands (``scripts.forward_tests``) and,
in the first report of a month, the risks of a pick (``fbi.research.pick_risks``). And of the parlay laboratory, where its questions stand (``scripts.lab_answers``, IA-727). What cannot be read is left for the next Monday and named in that line (``not_asked``): the report is made
and sent all the same.

Exit 0 when the report is made and sent (or was already), 1 when something failed, 2 when the switch is off.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final

import psycopg

from scripts.period_backfill import cap_memory, peak_mib

if TYPE_CHECKING:
    from fbi.chronicle.learning_job import Measured

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=95000"


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def send(content: dict[str, Any]) -> str:
    """To the owner's own chat. Returns what came of it; the report is kept whatever happens here."""
    from fbi.api.services.aftermath import learning_say
    from fbi.notify.service import ChannelError, channel_from_env

    channel = channel_from_env()
    if channel is None:
        return "no_channel"
    try:
        channel.send(*learning_say.message(content))
    except ChannelError as exc:
        return f"failed: {exc}"[:200]
    finally:
        channel.close()
    return "sent"


def asked(at: datetime) -> tuple[Measured, list[str]]:
    """(what the matches themselves answer the Monday of ``at``, what could not be asked). Nothing when its report was made already. With a connection of its own that can only read: it takes
    minutes, and the one that writes does not wait with a transaction open."""
    from psycopg.rows import dict_row

    from fbi.chronicle import learning_job
    from fbi.core.calendar import day_start
    from fbi.core.clock import now
    from fbi.core.config import settings
    from fbi.research import pick_risks
    from scripts import forward_tests, lab_answers

    week, risks, lab = learning_job.week_of(at), None, None
    until = learning_job.ends(week)
    tests: list[dict[str, Any]] = []
    failed: list[str] = []
    try:
        with psycopg.connect(settings.database.psycopg_url, options=forward_tests.READ_ONLY, row_factory=dict_row, autocommit=True) as conn:
            if learning_job.kept(conn, week) is not None:
                return learning_job.Measured(), []
            earlier = learning_job.earlier(conn, week)
            tests, failed = forward_tests.asked(conn, min(now(), day_start(week)), earlier)
            number = pick_risks.due(week, earlier)
            if number is not None and until <= now():  # never with a part of its matches: that would be a look nobody registered
                try:
                    risks = pick_risks.look(pick_risks.read(conn, until=until), number=number, until=until, earlier=earlier)
                except Exception as exc:
                    failed.append(f"{pick_risks.PROTOCOL}: {type(exc).__name__}")
            try:
                lab = lab_answers.asked(conn, min(now(), until), earlier)
            except Exception as exc:
                failed.append(f"LABORATORIO: {type(exc).__name__}")
    except psycopg.Error as exc:
        failed.append(f"nothing could be asked: {type(exc).__name__}")
    return learning_job.Measured(tests, risks, lab), failed


def run_once() -> int:
    from fbi.chronicle import learning_job
    from fbi.core.clock import now
    from fbi.core.version import code_version
    from scripts.capture_odds import _connect

    if learning_job.mode() == "off":
        _print({"error": f"{learning_job.SWITCH} is off"})
        return 2
    started, at = time.monotonic(), now()
    try:
        measured, not_asked = asked(at)
        with _connect() as conn:
            made = learning_job.make(conn, at=at, code_version=code_version(), measured=measured)
            conn.commit()
        message = send(made.content) if made.kept else "already"
    except Exception as exc:
        _print({"error": f"{type(exc).__name__}: {exc}"[:300], "memory_peak_mib": peak_mib()})
        return 1
    _print({"week": made.week, "conclusions": len(made.content["conclusions"]), "message": message, "rows": made.rows, "not_asked": not_asked, "seconds": round(time.monotonic() - started, 1),
            "memory_peak_mib": peak_mib()})
    return 0 if message in ("sent", "already") else 1


def look(at: str | None) -> int:
    from fbi.api.services.aftermath import learning_say
    from fbi.chronicle import learning_job
    from fbi.core.clock import now
    from fbi.core.config import settings

    moment = now() if at is None else datetime.fromisoformat(at)
    measured, not_asked = asked(moment)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        made = learning_job.make(conn, at=moment, code_version="look", keep=False, measured=measured)
    print("\n\n".join(learning_say.message(made.content)))
    for t in made.content.get("tests") or ():
        print(f"{t['protocol']}: {t['have']} de {t['asked']} ({t['state']})")
    if not_asked:
        print("sin leer:", *not_asked, file=sys.stderr)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="the report of this Monday: made, kept and sent once")
    run.add_argument("--max-memory-mib", type=int, help="cap of the address space of this process, and a lower priority (the worker's)")
    sub.add_parser("look", help="what a Monday's report says, or would say").add_argument("--at", help="a moment of that week, with its time zone")
    args = parser.parse_args(argv)
    if args.cmd == "look":
        return look(args.at)
    if args.max_memory_mib:
        cap_memory(args.max_memory_mib)
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
