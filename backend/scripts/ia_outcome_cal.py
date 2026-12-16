"""AD-B11 (IA-407): a calibrator fitted on every outcome, judged on the figures with no price and on the goals by half. Reading only.

    python -m scripts.ia_outcome_cal                        # the measurement now, as JSON (verdict per market and line); writes nothing
    python -m scripts.ia_outcome_cal --out /tmp/b11.json    # the same, also saved to a file
    python -m scripts.ia_outcome_cal --identity             # AD-B12: the raw figure on the matches after its registration
    python -m scripts.ia_outcome_cal --btts                 # AD-B13: both teams to score with a price older than six hours
    python -m scripts.ia_outcome_cal --counts               # AD-B14: the corners and yellow cards of family-v1 with no calibrator

The protocols are ``fbi.research.protocol.B11``, ``B12`` (``--identity``), ``B13`` (``--btts``) and ``B14`` (``--counts``), and the
measurement ``fbi.research.outcome_cal`` (with ``--counts``, ``fbi.countcal.outcomes``, which reads the counts through the families'
door). The connection is read-only. A verdict turns nothing on: PASA lets the owner sign (AD-K07) that
the market and line use ``outcome-cal-v1`` (or, with AD-B14's «sin ajuste», that the model's figure counts as calibrated as it is).

Exit status: 0 measured, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import psycopg

from fbi.core.config import settings
from fbi.countcal import outcomes as count_outcomes
from fbi.intel import day_priority
from fbi.research import outcome_cal

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=900000"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_outcome_cal", description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--out", help="also write the report here")
    ap.add_argument("--identity", action="store_true", help="AD-B12 instead of AD-B11")
    ap.add_argument("--btts", action="store_true", help="AD-B13 instead of AD-B11")
    ap.add_argument("--counts", action="store_true", help="AD-B14 instead of AD-B11")
    args = ap.parse_args(argv)
    if sum((args.identity, args.btts, args.counts)) > 1:
        ap.error("one protocol at a time: --identity, --btts or --counts")
    at = datetime.now(UTC).replace(microsecond=0)
    priority = {league for group in (1, 2, 3) for league in day_priority.GROUPS[group]}
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY) as conn:
        if args.identity:
            out = outcome_cal.measure_identity(conn, until=at, priority=priority)
        elif args.btts:
            out = outcome_cal.measure_market(conn, until=at, priority=priority)
        elif args.counts:
            out = count_outcomes.measure(conn, until=at, priority=priority)
        else:
            out = outcome_cal.measure(conn, until=at, priority=priority)
    text = json.dumps(out, ensure_ascii=False, indent=1, default=str)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    sys.stdout.write(json.dumps(out["verdicts"], ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
