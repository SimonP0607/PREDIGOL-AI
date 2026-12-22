"""EXP-E11 (IA-399): the COUNTER of the experiment «Under and BTTS No when the model strays from the market», the third protocol of the owner's triage of
15-dec-2026.

The protocol (``fbi.research.exp_protocol.E11``, registered on ``SIGNATURE_TRIAGE``) asks whether pulling the raw probability of the model halfway to the market,
when it exceeds the market's by more than 0,25 in Under (goals, any line) or BTTS No, beats the probability that is published today:

* THE SAMPLE is the number of forecasts, from the signature on, of finished matches: the last forecast of ``forecast-v1`` stored before kick-off for each match,
  market and line, with ``p_model - p_market_used`` above ``GAP``. The protocol fixes 150 (in the 14 days before the signature there were 39 matches like that;
  the published probability strayed that far in none of 1.425).
* THERE IS NO RUNNER YET, on purpose: the comparison (shrunk minus published log loss, days resampled) comes in its own change before the sample is there.

It counts forecasts and computes no outcome. It writes nothing and calls no provider.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Final

import psycopg

from fbi.research import exp_conditions

KEY: Final = "EXP-E11"
REQUIRED: Final = 150
GAP: Final = 0.25
"""How far above the market's the raw probability must be (the protocol's figure)."""
FORECAST: Final = "forecast-v1"
"""The forecast the worker writes and the API reads (``fbi.forecasting.match_forecast.VERSION``; a test holds the two equal)."""
TZ: Final = "America/Bogota"

FORECASTS_SQL: Final = """
WITH last AS (
  SELECT DISTINCT ON (m.fixture_id, m.market_key, m.line) m.p_model, m.p_market_used
    FROM models.match_forecasts m JOIN core.fixtures f ON f.id = m.fixture_id
   WHERE f.status_group = 'finished' AND f.kickoff_at >= (%(since)s::timestamp AT TIME ZONE %(tz)s)
     AND m.version = %(forecast)s AND m.known_at < f.kickoff_at
     AND ((m.market_key = 'OU' AND m.selection = 'Under') OR (m.market_key = 'BTTS' AND m.selection = 'No'))
   ORDER BY m.fixture_id, m.market_key, m.line, m.known_at DESC, m.id DESC)
SELECT count(*) FROM last WHERE p_market_used IS NOT NULL AND p_model - p_market_used > %(gap)s
"""
"""The last forecast before kick-off of each finished match, market and line, from the signature on, whose raw probability is above the market's by more
than the gap."""


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The forecasts of the population from ``since`` (the protocol's signature, a Bogotá day) on."""
    with conn.cursor() as cur:
        cur.execute(FORECASTS_SQL, {"tz": TZ, "since": since, "forecast": FORECAST, "gap": GAP})
        row = cur.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def register() -> exp_conditions.Spec:
    """Say how the experiment counts (``scripts.exp_run`` calls it for each module of its ``PLUGINS``). No runner yet: see the module's docstring."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=None)


__all__ = ["FORECAST", "FORECASTS_SQL", "GAP", "KEY", "REQUIRED", "TZ", "count", "register"]
