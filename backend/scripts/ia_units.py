"""What the units of the picks rest on, asked of matches nobody had seen (IA-722): how many there are, and the three verdicts on their day. Reading only.

    python -m scripts.ia_units progress                         # how many selections and picks there are, and nothing of how they go
    python -m scripts.ia_units judge prices|reasons|shares      # the verdict of its protocol, once its sample is there
    python -m scripts.ia_units judge prices --widened           # after the one widening

It publishes nothing: units for a reader are the owner's word (D8). Exit status: 0."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.core.calendar import day_start
from fbi.core.config import settings
from fbi.picks.ideas.units import RULE
from fbi.research import units_forward as forward

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=600000"
SINCE: Final = "2027-01-02"
"""The first day, of Bogotá, after the rule was written: the matches it was found in end on 1 January 2027."""
WEEK: Final = timedelta(days=7)


def prices(conn: psycopg.Connection[Any], since: datetime, until: datetime) -> list[forward.Priced]:
    """A week at a time: the figures of two months are too many for one statement."""
    out: list[forward.Priced] = []
    at = since
    while at < until:
        out += forward.read_prices(conn, since=at, until=min(at + WEEK, until))
        at += WEEK
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_units", description=(__doc__ or "").split("\n")[0])
    ap.add_argument("what", choices=("progress", "judge"))
    ap.add_argument("of", nargs="?", choices=("prices", "reasons", "shares"))
    ap.add_argument("--since", default=SINCE, help="the first day of matches read for the prices")
    ap.add_argument("--widened", action="store_true", help="the one widening of the protocol")
    args = ap.parse_args(argv)
    if args.what == "judge" and args.of is None:
        ap.error("judge what: prices, reasons or shares")
    since, until = day_start(date.fromisoformat(args.since)), datetime.now(UTC)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        asked = prices(conn, since, until) if args.of in (None, "prices") else []
        picks = forward.read_picks(conn, rule=RULE) if args.of != "prices" else []
    out: dict[str, Any] = (forward.progress(asked, picks) if args.what == "progress" else forward.judge_prices(asked, widened=args.widened) if args.of == "prices"
                           else forward.judge_reasons(picks, widened=args.widened) if args.of == "reasons" else forward.judge_shares(picks, widened=args.widened))
    sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
