"""EXP-E8 of the plan (RP-9.8): the COUNTER of the confirmed facts per match and per dollar of the research. It has no runner on purpose.

The protocol (``fbi.research.exp_protocol.E8``) is descriptive and has two steps: first 30 days of counters of the share in force (``fbi.ai.research_yield``,
which already measures them), then the criteria in parallel by a stable draw of matches. This module plugs the first step into the launcher of RP-8.3 so that
``scripts.exp_run --status`` says how far the sample is (it said «no counter»); it does not say more than that:

* THE SAMPLE is the number of matches RESEARCHED (some research cost or some web fact) from the signature of the protocol on, by the day plans that opened the
  days. The protocol asks for 300 matches per criterion; this counts the share in force only, so 300 here means the first criterion has its sample, not that the
  criteria can be compared.
* THERE IS NO RUNNER: comparing the criteria needs them run in parallel on a stable draw of matches (the activation of D1, the owner's), and a verdict made of
  the counters of one criterion would be a number nobody can read as an answer. Without a runner the launcher never starts it (``due_now`` filters it out), and
  it leaves no verdict. When the sample is there the status says so and the next step is the owner's.

It reads only what ``research_yield.read`` reads (day plans, the ledger of calls, the facts of the web); it writes nothing and calls no provider.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Final

import psycopg

from fbi.ai import research_yield
from fbi.core.clock import now
from fbi.research import exp_conditions

KEY: Final = "EXP-E8"
REQUIRED: Final = research_yield.REQUIRED_PER_CRITERION
"""300 matches per criterion (the protocol's own figure)."""


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The matches researched from ``since`` (the signature of the protocol) to now, under the share in force."""
    start = datetime(since.year, since.month, since.day, tzinfo=UTC)
    return sum(1 for m in research_yield.read(conn, since=start, until=now()) if m.researched)


def register() -> exp_conditions.Spec:
    """Say how the experiment counts (``scripts.exp_run`` calls it for each module of its ``PLUGINS``). No runner: see the module's docstring."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=None)


__all__ = ["KEY", "REQUIRED", "count", "register"]
