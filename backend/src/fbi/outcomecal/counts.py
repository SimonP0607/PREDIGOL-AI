"""AD-B14 (IA-410): the counts of the finished matches that settle the corners and the yellow cards, for
``fbi.research.outcome_cal.measure_counts``. Reading only.

The counts come through the one door the families read outcomes through (``fbi.families.history``): the number the market's settlement
rule compares a line with, only once the result is known and, for the cards, only when the team statistics give a complete count; a
match without one is not returned, never as zero. The door is read here, beside the store of ``outcome-cal-v1``, and not in either
neighbour: ``fbi.research`` does not import ``fbi.families`` (it would close the import cycle that ``tests/unit/test_architecture.py``
holds down), and a module more in ``fbi.families`` would be a new family version (``fbi.families.versioning`` fingerprints its sources).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from datetime import datetime
from typing import Any

import psycopg

from fbi.families import history
from fbi.research import outcome_cal as oc


def read_counts(conn: psycopg.Connection[Any], measure: str, *, since: datetime, until: datetime) -> dict[int, oc.Counts]:
    """The counts of ``measure`` of the finished matches that kicked off from ``since``, as known at ``until`` (reading only)."""
    return {m.fixture_id: oc.Counts(m.home, m.away)
            for matches in history.load(conn, measure, since=since, cutoff=until).values() for m in matches}


def measure(conn: psycopg.Connection[Any], *, until: datetime, priority: Collection[int] = (),
            markets: Iterable[str] | None = None) -> dict[str, Any]:
    """AD-B14's whole measurement (reading only): the counts of each measure its markets need, then ``measure_counts``."""
    keys = list(oc.BRANCH_D if markets is None else markets)
    counts = {m: read_counts(conn, m, since=oc.FROM_FAMILY, until=until) for m in sorted({oc.measure_of(k) for k in keys})}
    return oc.measure_counts(conn, until=until, counts=counts, priority=priority, markets=keys)


__all__ = ["measure", "read_counts"]
