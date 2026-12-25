"""The images of the site, brought from the provider beforehand (SEG-039), in a process of its own.

    python -m scripts.image_mirror run                      # one pass: what is new and what is due, two a second, 27 minutes at most
    python -m scripts.image_mirror run --per-second 4       # the same, faster: for a first load, by hand and looking at it (five at most)
    python -m scripts.image_mirror status                   # how many there are of each kind, how many are left, and why some were not let in

The worker starts ``run`` every half hour (``apps.worker.scheduler._image_mirror_now``) while ``FBI_IMAGE_MIRROR`` is on. It runs here and not inside the worker (PM-13-05), with a cap
on its memory, the first to be killed and the last in line for the processor. One at a time: a second one says so and leaves. What it did is one row of the ledger
(``raw.ingestion_runs``, job ``image_mirror``), written when it ends and only when it asked for something or something went wrong: the pass that a release cuts leaves none, and
the next one goes on from the last image. Nothing else is written in the database.

``left_shown`` is what is left of the images that a reader meets without looking for them; ``left``, of all. To begin again from nothing, empty the folder.

Exit 0 when the pass ran (``resting``: the provider asked for a rest and it is not over), 1 when it failed or had to stop, 2 when the switch is off or there is no folder."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

from scripts.period_backfill import cap_memory, peak_mib

DEFAULT_CAP_MIB = 384


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, default=str))


def run_once(*, max_seconds: float | None = None, per_second: float | None = None) -> int:
    from fbi.core.clock import now
    from fbi.images import mirror
    from fbi.ingestion.ledger import RunCounters, RunLedger
    from scripts.capture_odds import _connect

    root = mirror.folder()
    if not mirror.on() or root is None:
        _print({"skipped": "interruptor_apagado" if root else "sin_carpeta", "switch": mirror.SWITCH})
        return 2
    with mirror.alone(root) as mine:
        if not mine:
            _print({"skipped": "ya_hay_una_pasada"})
            return 0
        started, report = now(), mirror.Report()
        try:
            report = mirror.run(root, mirror.wanted(_connect), max_seconds=mirror.MAX_SECONDS if max_seconds is None else max_seconds,
                                per_second=mirror.PER_SECOND if per_second is None else min(per_second, mirror.MOST_PER_SECOND))
        except Exception as exc:
            report.error = f"{type(exc).__name__}: {exc}"[:300]
        done = {**report.as_json(), "memory_peak_mib": peak_mib()}
        try:
            if report.asked or report.error:
                with _connect() as conn:
                    ledger = RunLedger(conn)
                    ledger.close(ledger.open(mirror.JOB, scheduled_for=started, params=done), RunCounters(rows_inserted=report.saved, errors=[report.error] if report.error else []))
        finally:
            _print(done)  # the last line, which is the one the worker keeps
    return 1 if report.error else 0


def status() -> int:
    from fbi.images import mirror
    from fbi.images.book import Book

    root = mirror.folder()
    if root is None or not (root / "book.sqlite").exists():
        _print({"skipped": "sin_carpeta"})
        return 2
    book = Book(root / "book.sqlite")
    try:
        _print({"on": mirror.on(), "left_shown": book.waiting(mirror.SHOWN), "left": book.waiting(), "kinds": book.summary(), "words": book.words()})
    finally:
        book.close()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="one pass")
    run.add_argument("--max-memory-mib", type=int, default=DEFAULT_CAP_MIB, help="cap of the address space of this process")
    run.add_argument("--max-seconds", type=float, default=None, help="how long it goes on asking")
    run.add_argument("--per-second", type=float, default=None, help="how many images a second")
    sub.add_parser("status", help="what there is and what is left")
    args = parser.parse_args(argv)
    if args.cmd == "status":
        return status()
    cap_memory(args.max_memory_mib)
    return run_once(max_seconds=args.max_seconds, per_second=args.per_second)


if __name__ == "__main__":
    sys.exit(main())
