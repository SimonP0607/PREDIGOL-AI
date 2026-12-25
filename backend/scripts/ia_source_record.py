"""The measured record of each source on who plays (IA-554, ``fbi.ai.source_record``): what the statuses of the news are decided with.

    python -m scripts.ia_source_record show [--top N] [--source HOST]   the record of every source as of now, the ones that fail first
    python -m scripts.ia_source_record seed --out FILE                  the seed of the facts stored before IA-553, judged by the names

READ ONLY: no provider, no model, nothing written to the database. ``seed`` writes only FILE - the document that goes into the code as
``src/fbi/ai/source_record_seed.json``, so that a source that fails today is seen failing from the first day and not when the facts that
carry their player have added up (``fbi.ai.source_record``, THE SEED). Run it inside the worker's image.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import psycopg

from fbi.ai import source_record
from fbi.core.config import settings

READ_ONLY = "-c default_transaction_read_only=on -c statement_timeout=170000 -c TimeZone=UTC"


def lines(record: source_record.Record, *, top: int, only: str | None) -> list[str]:
    rows = sorted(((d, n, h) for d, (n, h) in record.items() if only is None or d == only),
                  key=lambda x: (not source_record.fails(x[1], x[2]), -x[1], x[0]))
    poor = [x for x in rows if source_record.fails(x[1], x[2])]
    with_record = [x for x in rows if x[1] >= source_record.MIN_JUDGED]
    out = [f"{source_record.VERSION}: {len(rows)} fuentes con algo comprobado en 30 días · {len(with_record)} con historial "
           f"({source_record.MIN_JUDGED} o más) · {len(poor)} que fallan (menos del 80 % cumplido)"]
    for d, n, h in rows[:top]:
        word = "FALLA" if source_record.fails(n, h) else "bien" if n >= source_record.MIN_JUDGED else "sin historial"
        out.append(f"  {d:<40} {h:>4}/{n:<4} {100 * h / n:5.1f} %  {word}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ia_source_record", description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("command", choices=("show", "seed"))
    parser.add_argument("--top", type=int, default=40)
    parser.add_argument("--source")
    parser.add_argument("--out")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    now = datetime.now(UTC)
    # autocommit: telling the players of a month of facts by their names takes minutes between two statements, and a session left idle
    # inside a transaction that long is closed by the server
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn:
        if args.command == "show":
            record = source_record.record(conn, at=now)
            print(json.dumps({d: list(v) for d, v in sorted(record.items())}, ensure_ascii=False) if args.json
                  else "\n".join(lines(record, top=args.top, only=args.source)))
            return 0
        if not args.out:
            parser.error("seed needs --out FILE")
        cut = now - source_record.SETTLED
        judged, left = source_record.judged_by_names(conn, since=now - source_record.WINDOW, cut=cut)
    document = source_record.seed_document(judged, cut=cut)
    Path(args.out).write_text(json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    record = source_record.seeded(source_record.parse_seed(document), at=now)
    print(json.dumps({"cut": document["cut"], "days": len(document["days"]), "judged": len(judged), "held": sum(1 for x in judged if x[2]),
                      "left out": left, "sources": len(record), "failing": sorted(d for d, (n, h) in record.items() if source_record.fails(n, h))},
                     ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
