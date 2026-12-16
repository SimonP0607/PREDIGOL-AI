"""AD-B10 (IA-406): the model's own calibrator for the figures that have no price at all - ``noprice-b10-v1``. Reading only.

The protocol is ``fbi.research.protocol.B10``, registered before any result was looked at. A match whose forecast has no market price
in the seal's window (four days) is stated UNCALIBRATED with basis ``needs_price``: the champion of its market (``logit2``) needs the
de-vigged consensus, and since IA-394 a reader sees no figure for it. That is most of the days before a match, when no bookmaker has
opened the market yet. ``cal-logit2-v1`` fits, every day and for every market and model, a calibrator of the model alone too
(``platt``: z = a + b·logit(p_model)), with the same walk-forward; it needs no price. The question is whether that one gives, on those
matches, a probability that forecasts better than the raw model and is calibrated.

For every finished match since ``FROM`` and each market of the view (1X2, total goals at 2.5, both teams to score), at fixed moments
before the kick-off (``MOMENTS``: 12 to 96 hours), the reading of ``forecast-v1-seal`` in force at that moment - the newest whose
``known_at`` is not after it - is an observation when its basis was ``needs_price``, all its outcomes are there and its market and model
had a ``platt`` fit known at that moment. The newest such fit is applied to each outcome's ``p_model`` and the market is scaled to add up
to one, as ``forecast-v1`` applies a champion. One observation per match and market: the qualifying moment closest to the kick-off.

The verdict per market (``evaluate``): PASA when, with ``MIN_N`` matches over ``MIN_DAYS`` Bogotá days, (1) the upper bound of the
interval of the mean paired difference of the multiclass log loss (platt minus raw), by resampling whole days, is below 0; (2) the ECE
of every outcome is at most ``MAX_ECE``. Without a price there is no market to compare with: informative only, where the match had a
calibrated ``forecast-v1`` reading at the kick-off, the platt figure against that reading's consensus. A verdict turns nothing on: the
owner signs it (AD-K07), and only then may a reader see the «calibrated without market» figure of that market.

Pure but for ``read`` and ``read_coverage``: rows in, verdicts out. No model is fitted, no calibrator changes role, nothing is written.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Final

import numpy as np
import psycopg
from psycopg.rows import dict_row

from fbi.research import protocol
from fbi.research.seal_b03 import (
    CURRENT,
    DAY_TZ,
    FROM,
    MARKETS,
    MAX_ECE,
    MIN_DAYS,
    MIN_N,
    NO_PASA,
    PASA,
    PENDIENTE,
    SEAL,
    Interval,
    ece,
    interval,
    outcome_of,
)

VERSION: Final = "noprice-b10-v1"
PROTOCOL: Final = "AD-B10"
MOMENTS: Final[tuple[int, ...]] = (12, 24, 48, 72, 96)
"""Hours before the kick-off at which the reading in force is looked at, closest first."""
CALIBRATOR: Final = "cal-logit2-v1"
"""The calibrators' version whose ``platt`` fits are applied (``intel.calibrators.version``)."""
NEEDS_PRICE: Final = "needs_price"
"""``fbi.forecasting.market_view.BASIS_NEEDS_PRICE``: a champion exists but there was no price in the window."""
MIN_SEGMENT: Final = 300
"""A segment with fewer matches is reported but marked not interpretable."""
COVERAGE_HOURS: Final = 96
_EPS: Final = 1e-12
_LOGIT_EPS: Final = 1e-6
"""``fbi.intel.stats.EPS``: the clip of a probability before its logit."""
_Z_CLIP: Final = 40.0
"""``fbi.intel.stats.sigmoid``'s clip of the score."""
_P_CLIP: Final = 1e-4
"""``fbi.intel.calibration.apply_params``'s clip of the calibrated probability."""

ROWS_SQL: Final = """
WITH f AS (
    SELECT fx.id, fx.kickoff_at, c.provider_league_id,
           COALESCE(r.reg_goals_home, r.goals_home) AS goals_home, COALESCE(r.reg_goals_away, r.goals_away) AS goals_away
      FROM core.fixtures fx
      JOIN core.fixture_results r ON r.fixture_id = fx.id
      JOIN core.competition_seasons cs ON cs.id = fx.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
     WHERE fx.status_group = 'finished' AND fx.kickoff_at >= %(since)s AND fx.kickoff_at < %(until)s
),
mk (market_key, line) AS (VALUES ('1X2', 0::numeric), ('OU', 2.5::numeric), ('BTTS', 0::numeric)),
mo (h) AS (SELECT unnest(%(moments)s::int[])),
pick AS (
    SELECT f.id AS fixture_id, f.kickoff_at, f.provider_league_id, f.goals_home, f.goals_away, mk.market_key, mk.line, mo.h,
           f.kickoff_at - make_interval(hours => mo.h) AS moment,
           (SELECT max(m.known_at) FROM models.match_forecasts m
             WHERE m.fixture_id = f.id AND m.version = %(seal)s AND m.market_key = mk.market_key AND m.line = mk.line
               AND m.known_at <= f.kickoff_at - make_interval(hours => mo.h)) AS seal_at,
           (SELECT max(m.known_at) FROM models.match_forecasts m
             WHERE m.fixture_id = f.id AND m.version = %(current)s AND m.market_key = mk.market_key AND m.line = mk.line
               AND m.known_at <= f.kickoff_at) AS close_at
      FROM f CROSS JOIN mk CROSS JOIN mo
)
SELECT p.fixture_id, p.kickoff_at, p.provider_league_id, p.goals_home, p.goals_away, p.market_key, p.h, p.moment,
       s.selection, s.model_name, s.calibration, s.basis, s.p_model::float8 AS p_model,
       cal.id AS platt_id, (cal.params->>'a')::float8 AS platt_a, (cal.params->>'b')::float8 AS platt_b,
       k.calibration AS close_calibration, k.p_market_used::float8 AS close_p_market
  FROM pick p
  JOIN models.match_forecasts s ON s.fixture_id = p.fixture_id AND s.version = %(seal)s AND s.market_key = p.market_key
                               AND s.line = p.line AND s.known_at = p.seal_at
  LEFT JOIN LATERAL (
        SELECT ic.id, ic.params FROM intel.calibrators ic
         WHERE ic.market_key = p.market_key AND ic.model_name = s.model_name AND ic.method = 'platt' AND ic.version = %(calibrator)s
           AND ic.known_at <= p.moment
         ORDER BY ic.known_at DESC LIMIT 1) cal ON true
  LEFT JOIN models.match_forecasts k ON k.fixture_id = p.fixture_id AND k.version = %(current)s AND k.market_key = p.market_key
                                    AND k.line = p.line AND k.known_at = p.close_at AND k.selection = s.selection
 ORDER BY p.fixture_id, p.market_key, p.h, s.selection
"""
"""For each finished match, market and moment: the outcomes of the seal's reading in force, the newest ``platt`` fit of its market and
model known at that moment, and ``forecast-v1``'s reading in force at the kick-off (informative)."""

COVERAGE_SQL: Final = """
WITH f AS (
    SELECT fx.id FROM core.fixtures fx
     WHERE fx.status_group = 'scheduled' AND fx.kickoff_at > %(at)s AND fx.kickoff_at <= %(at)s + make_interval(hours => %(hours)s)
),
mk (market_key, line) AS (VALUES ('1X2', 0::numeric), ('OU', 2.5::numeric), ('BTTS', 0::numeric)),
latest AS (
    SELECT f.id AS fixture_id, mk.market_key,
           (SELECT m.calibration FROM models.match_forecasts m
             WHERE m.fixture_id = f.id AND m.version = %(current)s AND m.market_key = mk.market_key AND m.line = mk.line
               AND m.known_at <= %(at)s ORDER BY m.known_at DESC LIMIT 1) AS current_calibration,
           (SELECT m.basis FROM models.match_forecasts m
             WHERE m.fixture_id = f.id AND m.version = %(seal)s AND m.market_key = mk.market_key AND m.line = mk.line
               AND m.known_at <= %(at)s ORDER BY m.known_at DESC LIMIT 1) AS seal_basis,
           (SELECT m.model_name FROM models.match_forecasts m
             WHERE m.fixture_id = f.id AND m.version = %(seal)s AND m.market_key = mk.market_key AND m.line = mk.line
               AND m.known_at <= %(at)s ORDER BY m.known_at DESC LIMIT 1) AS seal_model
      FROM f CROSS JOIN mk
)
SELECT l.fixture_id, l.market_key, l.current_calibration, l.seal_basis,
       EXISTS (SELECT 1 FROM intel.calibrators ic
                WHERE ic.market_key = l.market_key AND ic.model_name = l.seal_model AND ic.method = 'platt'
                  AND ic.version = %(calibrator)s AND ic.known_at <= %(at)s) AS has_platt
  FROM latest l
 WHERE l.current_calibration IS NOT NULL OR l.seal_basis IS NOT NULL
"""
"""For each match of the next ``COVERAGE_HOURS`` hours and market of the view: whether its figure is calibrated today, and whether a
``platt`` fit exists for the market and model of its seal's reading."""


def platt(a: float, b: float, p_model: float) -> float | None:
    """``fbi.intel.calibration.apply_params("platt", {"a": a, "b": b}, p_model, None)`` (pure; a test holds the two equal - not imported:
    fbi.research stays out of the intelligence layer's import loop)."""
    if not (0 < p_model < 1):
        return None
    x = min(max(p_model, _LOGIT_EPS), 1 - _LOGIT_EPS)
    z = min(max(a + b * math.log(x / (1 - x)), -_Z_CLIP), _Z_CLIP)
    p = 1.0 / (1.0 + math.exp(-z))
    return min(max(p, _P_CLIP), 1 - _P_CLIP)


def calibrate(a: float, b: float, p_model: Mapping[str, float]) -> dict[str, float] | None:
    """The platt figure of a whole market: the fit applied to each outcome, then scaled to add up to one (pure)."""
    raw = {s: platt(a, b, p) for s, p in p_model.items()}
    if any(v is None for v in raw.values()):
        return None
    values = {s: float(v) for s, v in raw.items() if v is not None}
    total = sum(values.values())
    return {s: v / total for s, v in values.items()} if total > 0 else None


@dataclass(frozen=True, slots=True)
class Observation:
    """One match and market at its qualifying moment."""

    fixture_id: int
    market: str
    day: date
    hours_before: int
    model: str
    priority: bool
    outcome: str
    platt_id: int
    p_model: Mapping[str, float]
    p_platt: Mapping[str, float]
    p_close: Mapping[str, float] | None

    def loss(self, probs: Mapping[str, float]) -> float:
        total = sum(probs.values())
        return -math.log(max(probs[self.outcome] / total, _EPS)) if total > 0 else math.inf


def observations(rows: Iterable[Mapping[str, Any]], *, priority: Collection[int] = ()) -> list[Observation]:
    """The rows grouped by match, market and moment, kept when the seal's reading had basis ``needs_price``, all its outcomes and a
    ``platt`` fit; then, per match and market, the qualifying moment closest to the kick-off (pure). ``priority``: the API-Football ids
    of the competitions of the priority groups 1 to 3 (``fbi.intel.day_priority``, given by the caller)."""
    grouped: dict[tuple[int, str, int], list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        grouped[(int(r["fixture_id"]), str(r["market_key"]), int(r["h"]))].append(r)
    best: dict[tuple[int, str], Observation] = {}
    for (fixture_id, market, h), rs in grouped.items():
        selections = MARKETS[market][1]
        by_sel = {str(r["selection"]): r for r in rs}
        if set(by_sel) != set(selections) or len(rs) != len(selections):
            continue
        if any(r["basis"] != NEEDS_PRICE or r["calibration"] != "UNCALIBRATED" for r in rs):
            continue
        first = rs[0]
        if first["platt_id"] is None or first["platt_a"] is None or first["platt_b"] is None:
            continue
        p_model = {s: float(by_sel[s]["p_model"]) for s in selections}
        p_platt = calibrate(float(first["platt_a"]), float(first["platt_b"]), p_model)
        if p_platt is None:
            continue
        close = None
        if all(r["close_calibration"] == "CALIBRATED" and r["close_p_market"] is not None for r in rs):
            close = {s: float(by_sel[s]["close_p_market"]) for s in selections}
        obs = Observation(
            fixture_id=fixture_id, market=market, day=first["kickoff_at"].astimezone(DAY_TZ).date(), hours_before=h,
            model=str(first["model_name"]),
            priority=first["provider_league_id"] is not None and int(first["provider_league_id"]) in priority,
            outcome=outcome_of(market, int(first["goals_home"]), int(first["goals_away"])), platt_id=int(first["platt_id"]),
            p_model=p_model, p_platt=p_platt, p_close=close)
        key = (fixture_id, market)
        if key not in best or h < best[key].hours_before:
            best[key] = obs
    return sorted(best.values(), key=lambda o: (o.market, o.day, o.fixture_id))


@dataclass
class MarketVerdict:
    market: str
    verdict: str
    reasons: list[str] = field(default_factory=list)
    n: int = 0
    days: int = 0
    vs_raw: Interval | None = None
    ece: dict[str, float] = field(default_factory=dict)
    ece_raw: dict[str, float] = field(default_factory=dict)
    moments: dict[str, Any] = field(default_factory=dict)
    models: dict[str, Any] = field(default_factory=dict)
    priority: dict[str, Any] = field(default_factory=dict)
    vs_close: dict[str, Any] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {"market": self.market, "verdict": self.verdict, "reasons": self.reasons, "n": self.n, "days": self.days,
                "vs_raw": None if self.vs_raw is None else self.vs_raw.as_json(),
                "ece": {k: round(v, 6) for k, v in self.ece.items()}, "ece_raw": {k: round(v, 6) for k, v in self.ece_raw.items()},
                "moments": self.moments, "models": self.models, "priority": self.priority, "vs_close": self.vs_close}


def _diffs(obs: Sequence[Observation]) -> tuple[list[float], list[date]]:
    return [o.loss(o.p_platt) - o.loss(o.p_model) for o in obs], [o.day for o in obs]


def _segment(obs: Sequence[Observation], *, seed: int) -> dict[str, Any]:
    values, days = _diffs(obs)
    i = interval(values, days, seed=seed)
    return {"n": len(obs), "vs_raw": None if i is None else i.as_json(), "interpretable": len(obs) >= MIN_SEGMENT}


def _ece(obs: Sequence[Observation], selection: str, which: str) -> float:
    probs = [o.p_platt if which == "platt" else o.p_model for o in obs]
    return ece([1.0 if o.outcome == selection else 0.0 for o in obs], [p[selection] / sum(p.values()) for p in probs])


def judge(market: str, obs: Sequence[Observation], *, seed: int) -> MarketVerdict:
    """The verdict of one market (pure)."""
    v = MarketVerdict(market, PENDIENTE, n=len(obs), days=len({o.day for o in obs}))
    if obs:
        values, days = _diffs(obs)
        v.vs_raw = interval(values, days, seed=seed)
        for s in MARKETS[market][1]:
            v.ece[s] = _ece(obs, s, "platt")
            v.ece_raw[s] = _ece(obs, s, "raw")
        for h in MOMENTS:
            v.moments[f"{h}h"] = _segment([o for o in obs if o.hours_before == h], seed=seed)
        for model in sorted({o.model for o in obs}):
            v.models[model] = _segment([o for o in obs if o.model == model], seed=seed)
        v.priority = {"prioridad": _segment([o for o in obs if o.priority], seed=seed),
                      "resto": _segment([o for o in obs if not o.priority], seed=seed)}
        closed = [o for o in obs if o.p_close is not None]
        v.vs_close = {"n": len(closed), "mean": (None if not closed else
                                                 round(float(np.mean([o.loss(o.p_platt) - o.loss(o.p_close or {}) for o in closed])), 6))}
    if v.n < MIN_N or v.days < MIN_DAYS:
        v.reasons.append(f"pendiente por muestra: {v.n} partidos en {v.days} días (hacen falta {MIN_N} en {MIN_DAYS})")
        return v
    assert v.vs_raw is not None
    if v.vs_raw.high >= 0:
        v.reasons.append(f"no baja el log loss del modelo sin calibrar: límite superior {v.vs_raw.high:+.4f} ≥ 0")
    bad = {s: e for s, e in v.ece.items() if e > MAX_ECE}
    if bad:
        v.reasons.append("ECE > 0,03 en " + ", ".join(f"{s} ({e:.4f})" for s, e in sorted(bad.items())))
    v.verdict = NO_PASA if v.reasons else PASA
    if not v.reasons:
        v.reasons.append("cumple las dos condiciones del protocolo")
    return v


def evaluate(obs: Sequence[Observation], *, seed: int | None = None) -> dict[str, MarketVerdict]:
    """The verdict of every market of the view (pure). ``seed``: the protocol's by default."""
    s = protocol.require(PROTOCOL).seed if seed is None else seed
    return {m: judge(m, [o for o in obs if o.market == m], seed=s) for m in MARKETS}


def coverage(rows: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    """Per market of the view, the matches of the next hours: how many have a figure, how many are calibrated today
    (``forecast-v1``), how many lack a price (``needs_price`` in the seal) and how many of those a ``platt`` fit would cover (pure)."""
    out = {m: {"partidos": 0, "calibrados_hoy": 0, "sin_precio": 0, "sin_precio_con_platt": 0} for m in MARKETS}
    for r in rows:
        market = str(r["market_key"])
        if market not in out:
            continue
        c = out[market]
        c["partidos"] += 1
        if r["current_calibration"] == "CALIBRATED":
            c["calibrados_hoy"] += 1
        elif r["seal_basis"] == NEEDS_PRICE:
            c["sin_precio"] += 1
            if r["has_platt"]:
                c["sin_precio_con_platt"] += 1
    return out


def read(conn: psycopg.Connection[Any], *, until: datetime) -> list[dict[str, Any]]:
    """The rows of every finished match from ``FROM`` to ``until`` (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"since": FROM, "until": until, "moments": list(MOMENTS), "seal": SEAL, "current": CURRENT,
                               "calibrator": CALIBRATOR})
        return [dict(r) for r in cur.fetchall()]


def read_coverage(conn: psycopg.Connection[Any], *, at: datetime) -> list[dict[str, Any]]:
    """The rows of the matches of the next ``COVERAGE_HOURS`` hours (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(COVERAGE_SQL, {"at": at, "hours": COVERAGE_HOURS, "seal": SEAL, "current": CURRENT, "calibrator": CALIBRATOR})
        return [dict(r) for r in cur.fetchall()]


def report(rows: Iterable[Mapping[str, Any]], *, measured_at: datetime, priority: Collection[int] = (),
           upcoming: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The whole measurement, stamped with the protocol (pure)."""
    obs = observations(rows, priority=priority)
    verdicts = evaluate(obs)
    return {"version": VERSION, "stamp": protocol.stamp(PROTOCOL), "measured_at": measured_at.isoformat(), "from": FROM.isoformat(),
            "moments_hours": list(MOMENTS), "calibrator": CALIBRATOR, "observations": len(obs),
            "markets": {m: v.as_json() for m, v in verdicts.items()}, "verdicts": {m: v.verdict for m, v in verdicts.items()},
            "coverage_next_hours": {"hours": COVERAGE_HOURS, "markets": coverage(upcoming)}}


__all__ = ["CALIBRATOR", "COVERAGE_HOURS", "MOMENTS", "NEEDS_PRICE", "PROTOCOL", "VERSION", "MarketVerdict", "Observation", "calibrate",
           "coverage", "evaluate", "judge", "observations", "platt", "read", "read_coverage", "report"]
