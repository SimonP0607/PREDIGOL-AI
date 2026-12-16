"""EXP-E9 (IA-399): the COUNTER of the experiment «signals of the review as a filter», the first protocol of the owner's triage of 15-dec-2026.

The protocol (``fbi.research.exp_protocol.E9``, registered on ``SIGNATURE_TRIAGE``) answers six accepted hypotheses at once, one segment per signal of the rules
reviewer (rumour against, data not model-ready, nothing to play for, rotation risk, market strongly against, market dispersion), and through two of those
segments the hypothesis that the reviewer over-penalizes with a rumour or the market against. It is looked at ONCE, eight weeks after its signature:

* THE SAMPLE is the number of Bogotá days, from the signature on, with at least one selection of the population (evaluated by ``eval-sel-v1`` in the layer
  ``decision-v2``, with its closing price, reviewed by the rules before kick-off). The protocol fixes 56 of them; at that look each signal needs 200 selections
  of its own, and one below that stays insufficient.
* THERE IS NO RUNNER YET, on purpose: nothing is due before 56 days, and the measurement (each selection's CLV minus the mean CLV of the same day without the
  signal, days resampled, Holm across the six) comes in its own change before then. Without a runner the launcher never starts it (``due_now`` filters it out).

It reads two tables, counts days and computes no outcome: no peeking. It writes nothing and calls no provider.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Final

import psycopg

from fbi.research import exp_conditions

KEY: Final = "EXP-E9"
REQUIRED: Final = 56
"""Eight weeks of Bogotá days with selections (the protocol's look)."""
PER_SIGNAL: Final = 200
"""The selections each signal needs at that look (``exp_protocol.THRESHOLDS``)."""
EVALUATION: Final = "eval-sel-v1"
LAYER: Final = "decision-v2"
TZ: Final = "America/Bogota"
SIGNALS: Final[tuple[str, ...]] = ("rumour_against", "data_not_model_ready", "nothing_to_play_for", "rotation_risk", "market_against_strong",
                                   "market_dispersion")
"""The six segments, in the order of the protocol."""

DAYS_SQL: Final = """
SELECT count(DISTINCT (ev.kickoff_at AT TIME ZONE %(tz)s)::date)
  FROM intel.selection_evaluations ev
 WHERE ev.version = %(evaluation)s AND ev.layer = %(layer)s AND ev.clv IS NOT NULL
   AND ev.kickoff_at >= (%(since)s::timestamp AT TIME ZONE %(tz)s)
   AND EXISTS (SELECT 1 FROM ai.pick_reviews r
                WHERE r.fixture_id = ev.fixture_id AND r.market_key = ev.market_key AND r.selection = ev.selection AND r.line = ev.line
                  AND r.engine = 'rules' AND r.reviewed_at < ev.kickoff_at)
"""
"""The Bogotá days, from the signature on, with a selection of the population."""


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The days with selections of the population from ``since`` (the protocol's signature, a Bogotá day) on."""
    with conn.cursor() as cur:
        cur.execute(DAYS_SQL, {"tz": TZ, "evaluation": EVALUATION, "layer": LAYER, "since": since})
        row = cur.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def register() -> exp_conditions.Spec:
    """Say how the experiment counts (``scripts.exp_run`` calls it for each module of its ``PLUGINS``). No runner yet: see the module's docstring."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=None)


__all__ = ["DAYS_SQL", "EVALUATION", "KEY", "LAYER", "PER_SIGNAL", "REQUIRED", "SIGNALS", "TZ", "count", "register"]
