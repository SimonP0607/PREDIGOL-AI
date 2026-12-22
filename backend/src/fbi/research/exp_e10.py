"""EXP-E10 (IA-399): the COUNTER of the experiment «unreported absences of regular starters», the second protocol of the owner's triage of 15-dec-2026.

The protocol (``fbi.research.exp_protocol.E10``, registered on ``SIGNATURE_TRIAGE``) asks whether counting, per team, the regular starters missing from the
official line-up without an absence reported before it lowers the 1X2 log loss of the model, judged on the matches where such an absence happens:

* THE SAMPLE is the number of finished matches, from the signature on, whose official line-up we saw before kick-off (``core.fixture_lineups.first_seen_at``)
  and that had a 1X2 forecast stored before kick-off. The protocol fixes 1.500 of them, of which at least 300 with an unreported absence (that share is the
  runner's to count: it needs the line-ups of the previous matches).
* THERE IS NO RUNNER YET, on purpose: the variable and the refit of the model with and without it come in their own change, before the sample is there (at
  the rate of December, a few weeks). Without a runner the launcher never starts it.

It counts matches and computes no outcome. It writes nothing and calls no provider.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Final

import psycopg

from fbi.research import exp_conditions

KEY: Final = "EXP-E10"
REQUIRED: Final = 1500
"""Test matches with a line-up and a forecast (the protocol's figure)."""
WITH_ABSENCE: Final = 300
"""Of them, the matches with at least one unreported absence the verdict needs (``exp_protocol.THRESHOLDS``)."""
TZ: Final = "America/Bogota"

MATCHES_SQL: Final = """
SELECT count(*)
  FROM core.fixtures f
 WHERE f.status_group = 'finished' AND f.kickoff_at >= (%(since)s::timestamp AT TIME ZONE %(tz)s)
   AND EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = f.id AND l.first_seen_at IS NOT NULL AND l.first_seen_at < f.kickoff_at)
   AND EXISTS (SELECT 1 FROM models.match_forecasts m WHERE m.fixture_id = f.id AND m.market_key = '1X2' AND m.known_at < f.kickoff_at)
"""
"""The finished matches, from the signature on, with the official line-up seen and a 1X2 forecast, both before kick-off."""


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The matches of the population from ``since`` (the protocol's signature, a Bogotá day) on."""
    with conn.cursor() as cur:
        cur.execute(MATCHES_SQL, {"tz": TZ, "since": since})
        row = cur.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def register() -> exp_conditions.Spec:
    """Say how the experiment counts (``scripts.exp_run`` calls it for each module of its ``PLUGINS``). No runner yet: see the module's docstring."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=None)


__all__ = ["KEY", "MATCHES_SQL", "REQUIRED", "TZ", "WITH_ABSENCE", "count", "register"]
