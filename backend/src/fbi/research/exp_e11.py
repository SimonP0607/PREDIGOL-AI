"""EXP-E11 (IA-399, its runner IA-688): «Under and BTTS No when the model strays from the market», the third protocol of the owner's triage of 15-dec-2026.

The protocol (``fbi.research.exp_protocol.E11``, registered on ``SIGNATURE_TRIAGE``) asks whether pulling the raw probability of the model halfway to the market,
when it exceeds the market's by more than 0,25 in Under (goals, any line) or BTTS No, beats the probability that is published today. This module COUNTS the sample
and RUNS the comparison; the thresholds, the interval by days and the verdict are the ones of ``exp_protocol``:

* THE SAMPLE is the number of forecasts, from the signature on, of finished matches: the last forecast of ``forecast-v1`` stored before kick-off for each match,
  market and line, with ``p_model - p_market_used`` above ``GAP``. The protocol fixes 150 (in the 14 days before the signature there were 39 matches like that;
  the published probability strayed that far in none of 1.425).
* EACH FORECAST is scored on the result in 90 minutes: the log loss of the pulled probability, ``(p_model + p_market_used) / 2``, minus the one of the published
  probability (``p``). Out of the comparison, and of the sample it says it had: a match the historical validation quarantined and a line the goals land on.
* THE VERDICT is over all of them together, days resampled: success below -0,005 with its interval and both halves; abandonment if the interval stays at 0 or above
  (the published probability already does what the hypothesis asks); insufficient otherwise. It is looked at once.

DESCRIBED, NEVER JUDGED: each market on its own, and the pulled and the published probability against the raw one: how much of it the calibration already corrects.
It writes nothing and calls no provider."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.research import exp_conditions, exp_protocol
from fbi.research.exp_protocol import Judgement

KEY: Final = "EXP-E11"
REQUIRED: Final = 150
GAP: Final = 0.25
"""How far above the market's the raw probability must be (the protocol's figure)."""
FORECAST: Final = "forecast-v1"
"""The forecast the worker writes and the API reads (``fbi.forecasting.match_forecast.VERSION``; a test holds the two equal)."""
TZ: Final = "America/Bogota"
CLIP: Final = 1e-6
MARKETS: Final = ("OU", "BTTS")
"""Under any line of the goals, and BTTS No."""

_LAST: Final = """
WITH last AS (
  SELECT DISTINCT ON (m.fixture_id, m.market_key, m.line) m.fixture_id, m.market_key, m.line, m.p_model, m.p, m.p_market_used, f.kickoff_at
    FROM models.match_forecasts m JOIN core.fixtures f ON f.id = m.fixture_id
   WHERE f.status_group = 'finished' AND f.kickoff_at >= (%(since)s::timestamp AT TIME ZONE %(tz)s)
     AND m.version = %(forecast)s AND m.known_at < f.kickoff_at
     AND ((m.market_key = 'OU' AND m.selection = 'Under') OR (m.market_key = 'BTTS' AND m.selection = 'No'))
   ORDER BY m.fixture_id, m.market_key, m.line, m.known_at DESC, m.id DESC)
"""
FORECASTS_SQL: Final = _LAST + "SELECT count(*) FROM last WHERE p_market_used IS NOT NULL AND p_model - p_market_used > %(gap)s"
"""The last forecast before kick-off of each finished match, market and line, from the signature on, whose raw probability is above the market's by more
than the gap."""
ROWS_SQL: Final = _LAST + """
SELECT l.fixture_id, l.market_key, l.line, l.p_model::float8 AS raw, l.p::float8 AS published, l.p_market_used::float8 AS market, (l.kickoff_at AT TIME ZONE %(tz)s)::date AS day,
       r.reg_goals_home AS h, r.reg_goals_away AS a
  FROM last l JOIN core.fixture_results r ON r.fixture_id = l.fixture_id
 WHERE l.p_market_used IS NOT NULL AND l.p_model - l.p_market_used > %(gap)s AND l.kickoff_at < %(until)s
   AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM analytics.fixture_validation v WHERE v.fixture_id = l.fixture_id AND v.state IN ('QUARANTINED', 'INGESTED'))
 ORDER BY l.kickoff_at, l.fixture_id, l.market_key, l.line
"""


@dataclass(frozen=True, slots=True)
class Forecast:
    """A forecast of the experiment: what the model said, what the page published, what the market gave it, and whether it happened."""

    fixture: int
    day: date
    market_key: str
    raw: float
    published: float
    market: float
    happened: bool

    @property
    def pulled(self) -> float:
        return (self.raw + self.market) / 2


def happened(market_key: str, line: float, home: int, away: int) -> bool | None:
    """Whether Under that line, or BTTS No, happened; None when the goals land on the line."""
    if market_key == "BTTS":
        return home == 0 or away == 0
    return None if home + away == line else home + away < line


def log_loss(p: float, y: bool) -> float:
    q = min(max(p, CLIP), 1.0 - CLIP)
    return -math.log(q if y else 1.0 - q)


def load(conn: psycopg.Connection[Any], *, since: date, until: datetime) -> list[Forecast]:
    """The forecasts of the experiment, scored. Reads only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"tz": TZ, "since": since, "until": until, "forecast": FORECAST, "gap": GAP})
        rows = cur.fetchall()
    out = []
    for r in rows:
        y = happened(str(r["market_key"]), float(r["line"]), int(r["h"]), int(r["a"]))
        if y is not None:
            out.append(Forecast(int(r["fixture_id"]), r["day"], str(r["market_key"]), r["raw"], r["published"], r["market"], y))
    return out


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def judge(found: Sequence[Forecast], *, seed: int, thresholds: Mapping[str, Any] | None = None) -> tuple[Judgement, dict[str, Any]]:
    """The verdict over all the forecasts together, and the figures beside it: none before the sample is there."""
    t = exp_protocol.THRESHOLDS[KEY] if thresholds is None else thresholds
    if len(found) < int(t["n_required"]):
        return exp_protocol.difference_verdict([0.0] * len(found), [m.day for m in found], success_below=float(t["success_below"]), n_required=int(t["n_required"]), seed=seed), {
            "looked": False, "matches_judged": len({m.fixture for m in found})}

    def against(ms: Sequence[Forecast], one: str, other: str) -> list[float]:
        return [log_loss(getattr(m, one), m.happened) - log_loss(getattr(m, other), m.happened) for m in ms]

    j = exp_protocol.difference_verdict(against(found, "pulled", "published"), [m.day for m in found], success_below=float(t["success_below"]), n_required=int(t["n_required"]), seed=seed,
                                        abandon_at_or_above=float(t["abandon_at_or_above"]))
    figures = {"looked": True, "matches_judged": len({m.fixture for m in found}), "happened": sum(m.happened for m in found),
               "said": {name: _mean([getattr(m, name) for m in found]) for name in ("raw", "market", "pulled", "published")},
               "markets": {key: {"n": len(ms := [m for m in found if m.market_key == key]), "mean": _mean(against(ms, "pulled", "published"))} for key in MARKETS},
               "pulled_against_raw": _mean(against(found, "pulled", "raw")), "published_against_raw": _mean(against(found, "published", "raw"))}
    return j, figures


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The forecasts of the population from ``since`` (the protocol's signature, a Bogotá day) on."""
    with conn.cursor() as cur:
        cur.execute(FORECASTS_SQL, {"tz": TZ, "since": since, "forecast": FORECAST, "gap": GAP})
        row = cur.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def run(conn: psycopg.Connection[Any], at: datetime) -> tuple[Judgement, dict[str, Any]]:
    """The runner the launcher calls once the sample is there."""
    return judge(load(conn, since=exp_conditions.signed_on(KEY), until=at), seed=exp_protocol.EXPERIMENTS[KEY].seed)


def register() -> exp_conditions.Spec:
    """Say how the experiment counts and runs (``scripts.exp_run`` calls it for each module of its ``PLUGINS``). It is looked at once."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=run, one_look=True)


__all__ = ["FORECAST", "FORECASTS_SQL", "GAP", "KEY", "REQUIRED", "ROWS_SQL", "TZ", "Forecast", "count", "happened", "judge", "load", "log_loss", "register", "run"]
