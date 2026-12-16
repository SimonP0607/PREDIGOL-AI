"""AD-B11 (IA-407): a calibrator fitted on every outcome, judged on the figures with no price and on the goals by half. Reading only.

    python -m scripts.ia_outcome_cal                        # the measurement now, as JSON (verdict per market and line); writes nothing
    python -m scripts.ia_outcome_cal --out /tmp/b11.json    # the same, also saved to a file
    python -m scripts.ia_outcome_cal --identity             # AD-B12: the raw figure on the matches after its registration
    python -m scripts.ia_outcome_cal --btts                 # AD-B13: both teams to score with a price older than six hours
    python -m scripts.ia_outcome_cal --counts               # AD-B14: the corners and yellow cards of family-v1 with no calibrator

The protocols are ``fbi.research.protocol.B11``, ``B12`` (``--identity``), ``B13`` (``--btts``) and ``B14`` (``--counts``), and the
measurement ``fbi.research.outcome_cal``. With ``--counts`` this script reads the counts that settle the corners and the yellow cards
through the families' door (``read_counts``) and hands them in: ``fbi.research`` does not import ``fbi.families`` and neither does any
package the API imports (both would close the import cycle of ``tests/unit/test_architecture.py``), and a module more in ``fbi.families``
would be a new family version (``fbi.families.versioning`` fingerprints its sources). The connection is read-only. A verdict turns nothing on: PASA lets the owner sign (AD-K07) that
the market and line use ``outcome-cal-v1`` (or, with AD-B14's «sin ajuste», that the model's figure counts as calibrated as it is).

Exit status: 0 measured, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Collection, Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import psycopg

from fbi.core.config import settings
from fbi.families import history
from fbi.intel import day_priority
from fbi.research import outcome_cal

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=900000"


def read_counts(conn: psycopg.Connection[Any], measure: str, *, since: datetime, until: datetime) -> dict[int, outcome_cal.Counts]:
    """AD-B14: the counts of ``measure`` of the finished matches that kicked off from ``since``, as known at ``until``, through the
    families' door (``fbi.families.history.load``: the rule's count, only once the result is known and, for the cards, only when the team
    statistics give a complete count; a match without one is not returned, never as zero). Reading only."""
    return {m.fixture_id: outcome_cal.Counts(m.home, m.away)
            for matches in history.load(conn, measure, since=since, cutoff=until).values() for m in matches}


def measure_counts(conn: psycopg.Connection[Any], *, until: datetime, priority: Collection[int] = (),
                   markets: Iterable[str] | None = None) -> dict[str, Any]:
    """AD-B14's whole measurement (reading only): the counts of each measure its markets need, then
    ``fbi.research.outcome_cal.measure_counts``."""
    keys = list(outcome_cal.BRANCH_D if markets is None else markets)
    counts = {m: read_counts(conn, m, since=outcome_cal.FROM_FAMILY, until=until) for m in sorted({outcome_cal.measure_of(k) for k in keys})}
    return outcome_cal.measure_counts(conn, until=until, counts=counts, priority=priority, markets=keys)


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
            out = measure_counts(conn, until=at, priority=priority)
        else:
            out = outcome_cal.measure(conn, until=at, priority=priority)
    text = json.dumps(out, ensure_ascii=False, indent=1, default=str)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    sys.stdout.write(json.dumps(out["verdicts"], ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
