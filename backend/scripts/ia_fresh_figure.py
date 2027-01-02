"""The page's figure with the prices of now, in shadow (IA-715): how many matches have both figures, and the verdict of its protocol on its day. Reading only.

    python -m scripts.ia_fresh_figure progress                  # how many matches and days there are, and nothing of how they go
    python -m scripts.ia_fresh_figure judge                     # the verdict of SA-IA715-HORA, once its sample is there
    python -m scripts.ia_fresh_figure judge --widened           # after the one widening

It publishes nothing: whether the page renews its figure up to the last hour is the owner's word. Exit status: 0."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Final

import psycopg

from fbi.core.config import settings
from fbi.research import fresh_figure

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=600000"
SINCE: Final = "2027-01-01"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_fresh_figure", description=(__doc__ or "").split("\n")[0])
    ap.add_argument("what", choices=("progress", "judge"))
    ap.add_argument("--since", default=SINCE, help="the first day of matches read (the shadow has nothing of before it was switched on)")
    ap.add_argument("--widened", action="store_true", help="the one widening of the protocol")
    args = ap.parse_args(argv)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        found = fresh_figure.read(conn, since=datetime.fromisoformat(args.since).replace(tzinfo=UTC), until=datetime.now(UTC))
    out = fresh_figure.progress(found) if args.what == "progress" else fresh_figure.judge(found, widened=args.widened)
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
