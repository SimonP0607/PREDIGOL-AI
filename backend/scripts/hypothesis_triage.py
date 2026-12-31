"""The hypotheses that wait, and the rule that classifies them by itself every night (IA-670, ``triage-v2``).

    python -m scripts.hypothesis_triage look            # reading only: what the rule would do now with what waits, by group
    python -m scripts.hypothesis_triage look --all      # also one line per hypothesis, with its reason
    python -m scripts.hypothesis_triage run             # what the nightly step does, now
    python -m scripts.hypothesis_triage status          # how many wait without a classification (the plan's limit is 20)
    python -m scripts.hypothesis_triage reopen --id 614 --user-id <owner id> --note "por qué"   # the owner takes one out of the archive

The owner approved the RULE once, on 31 December 2026, and not each hypothesis (``fbi.research.triage`` says it whole). ``look`` and ``status`` read through a connection that
cannot write. What the owner reopens is his: the rule never moves it again. 0 requests to the provider, 0 AI; nothing here reaches a model, a forecast, a pick or a threshold.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

import psycopg

from fbi.core.clock import now as clock_now
from fbi.core.config import settings
from fbi.research import cycle_state, triage

READ_ONLY = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=60000"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="hypothesis_triage", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("command", choices=("look", "run", "status", "reopen"))
    ap.add_argument("--all", action="store_true", dest="every_one", help="one line per hypothesis (look)")
    ap.add_argument("--id", type=int, help="the hypothesis the owner takes out of the archive (reopen)")
    ap.add_argument("--user-id", type=int, help="the owner's user id (reopen)")
    ap.add_argument("--note", default="", help="why (reopen)")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    at = clock_now()
    if args.command in ("look", "status"):
        with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
            if args.command == "status":
                n = triage.untriaged(conn)
                sys.stdout.write(f"Hipótesis en espera sin clasificar: {n} (límite permanente: {triage.UNTRIAGED_LIMIT}){' — SUPERADO' if n > triage.UNTRIAGED_LIMIT else ''}\n")
                return 0
            items = triage.read(conn)
        sys.stdout.write("\n".join(triage.lines(triage.propose(items, at=at), {i.id: i for i in items} if args.every_one else None)) + "\n")
        return 0
    if args.command == "reopen" and not (args.id and args.user_id and args.note.strip()):
        sys.stderr.write("reopen needs --id, --user-id and --note\n")
        return 2
    with psycopg.connect(settings.database.psycopg_url) as conn:
        if args.command == "run":
            done = triage.run(conn, at=at)
            conn.commit()
            sys.stdout.write(json.dumps(done, ensure_ascii=False) + "\n")
            return 0
        try:
            triage.reopen(conn, args.id, user_id=args.user_id, note=args.note.strip(), at=at)
        except cycle_state.TransitionRefusedError as exc:
            conn.rollback()
            sys.stderr.write(f"refused: {exc}\n")
            return 3
        conn.commit()
    sys.stdout.write(f"La hipótesis {args.id} vuelve a esperar; la regla ya no la mueve\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
