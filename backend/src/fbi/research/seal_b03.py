"""AD-B03 v2 (IA-403): the stable seal judged on the figure a reader sees in the days before a match - ``seal-b03-v2``. Reading only.

The protocol is ``fbi.research.protocol.B03_V2``, registered before any result was looked at. For every finished match since ``FROM``
and each market of the view (1X2, total goals at 2.5, both teams to score), at fixed moments before the kick-off (``MOMENTS``: 12, 24 and
48 hours), the reading of ``forecast-v1-seal`` in force at that moment - the newest whose ``known_at`` is not after it - is an observation
when it was CALIBRATED and its price was older than ``FRESH`` (6 hours) at that moment (with several outcomes, the oldest price counts).
One observation per match and market: the qualifying moment closest to the kick-off. Beside it, from the same reading: the model's raw
numbers (``p_model``) and the de-vigged consensus the calibrator used (``p_market_used``); and, informative only, ``forecast-v1``'s
reading in force at the same moment when it was calibrated against a fresh price.

The verdict per market (``evaluate``): PASA when, with ``MIN_N`` matches over ``MIN_DAYS`` Bogotá days, (1) the upper bound of the
interval of the mean paired difference of the multiclass log loss (calibrated minus raw), by resampling whole days, is below 0; (2) the
ECE of every outcome is at most ``MAX_ECE``; (3) the calibrated log loss is not above the consensus's by more than ``MAX_VS_MARKET``.
Otherwise NO PASA with its reasons, or PENDIENTE with less than the sample. A verdict turns nothing on: the owner signs it (AD-K07), and
only then may a reader see the seal's figure of that market (AD-B05).

Pure but for ``read``: rows in, verdicts out. No model is fitted, no calibrator changes role, nothing is written.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final
from zoneinfo import ZoneInfo

import numpy as np
import psycopg
from psycopg.rows import dict_row

from fbi.research import protocol
from fbi.research.exp_protocol import day_bootstrap_ci

DAY_TZ: Final = ZoneInfo("America/Bogota")
"""The day of a match is its Bogotá day (``fbi.ai.calendar.DAY_TZ``; not imported: fbi.research stays out of the AI layer's import loop)."""
VERSION: Final = "seal-b03-v2"
PROTOCOL: Final = "AD-B03"
FROM: Final = datetime(2026, 11, 17, tzinfo=UTC)
"""The first kick-off scored: the shadow version ``forecast-v1-seal`` writes since IA-073's deploy (16-nov-2026)."""
MOMENTS: Final[tuple[int, ...]] = (12, 24, 48)
"""Hours before the kick-off at which the reading in force is looked at, closest first."""
FRESH: Final = timedelta(hours=6)
"""``forecast-v1``'s own window (``market_view.MAX_MARKET_AGE``): a price this old or younger is today's rule, not judged here."""
LONG: Final = timedelta(hours=24)
"""The border of the two age bands (6-24 h, 24-96 h), informative."""
MARKETS: Final[Mapping[str, tuple[Decimal, tuple[str, ...]]]] = {
    "1X2": (Decimal(0), ("Home", "Draw", "Away")),
    "OU": (Decimal("2.5"), ("Over", "Under")),
    "BTTS": (Decimal(0), ("Yes", "No")),
}
SEAL: Final = "forecast-v1-seal"
CURRENT: Final = "forecast-v1"
MIN_N: Final = 1500
MIN_DAYS: Final = 5
MAX_ECE: Final = 0.03
MAX_VS_MARKET: Final = 0.002
MIN_BAND: Final = 300
DRAWS: Final = 2000
PASA: Final = "PASA"
NO_PASA: Final = "NO PASA"
PENDIENTE: Final = "PENDIENTE"
_EPS: Final = 1e-12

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
               AND m.known_at <= f.kickoff_at - make_interval(hours => mo.h)) AS current_at
      FROM f CROSS JOIN mk CROSS JOIN mo
)
SELECT p.fixture_id, p.kickoff_at, p.provider_league_id, p.goals_home, p.goals_away, p.market_key, p.h, p.moment,
       s.selection, s.model_name, s.calibration, s.p::float8 AS p, s.p_model::float8 AS p_model,
       s.p_market_used::float8 AS p_market_used, s.market_as_of,
       c.calibration AS current_calibration, c.p::float8 AS current_p, c.market_as_of AS current_market_as_of
  FROM pick p
  JOIN models.match_forecasts s ON s.fixture_id = p.fixture_id AND s.version = %(seal)s AND s.market_key = p.market_key
                               AND s.line = p.line AND s.known_at = p.seal_at
  LEFT JOIN models.match_forecasts c ON c.fixture_id = p.fixture_id AND c.version = %(current)s AND c.market_key = p.market_key
                                    AND c.line = p.line AND c.known_at = p.current_at AND c.selection = s.selection
 ORDER BY p.fixture_id, p.market_key, p.h, s.selection
"""
"""For each finished match, market and moment: the outcomes of the seal's reading in force, and ``forecast-v1``'s in force beside them."""


@dataclass(frozen=True, slots=True)
class Observation:
    """One match and market at its qualifying moment."""

    fixture_id: int
    market: str
    day: date
    hours_before: int
    age: timedelta
    model: str
    priority: bool
    outcome: str
    p: Mapping[str, float]
    p_model: Mapping[str, float]
    p_market: Mapping[str, float]
    p_current: Mapping[str, float] | None

    def band(self) -> str:
        return "6-24h" if self.age <= LONG else "24-96h"

    def loss(self, probs: Mapping[str, float]) -> float:
        total = sum(probs.values())
        return -math.log(max(probs[self.outcome] / total, _EPS)) if total > 0 else math.inf


def outcome_of(market: str, goals_home: int, goals_away: int) -> str:
    """What happened in the market (pure): the 1X2 by the regular-time score, over/under 2.5, both teams to score."""
    if market == "1X2":
        return "Home" if goals_home > goals_away else "Draw" if goals_home == goals_away else "Away"
    if market == "OU":
        return "Over" if goals_home + goals_away > 2.5 else "Under"
    if market == "BTTS":
        return "Yes" if goals_home > 0 and goals_away > 0 else "No"
    raise ValueError(f"no outcome rule for {market}")


def observations(rows: Iterable[Mapping[str, Any]], *, priority: Collection[int] = ()) -> list[Observation]:
    """The rows grouped by match, market and moment, kept when the seal's reading was calibrated with a price older than ``FRESH`` at that
    moment and complete; then, per match and market, the qualifying moment closest to the kick-off (pure). ``priority``: the API-Football
    ids of the competitions of the priority groups 1 to 3 (``fbi.intel.day_priority``, given by the caller)."""
    grouped: dict[tuple[int, str, int], list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        grouped[(int(r["fixture_id"]), str(r["market_key"]), int(r["h"]))].append(r)
    best: dict[tuple[int, str], Observation] = {}
    for (fixture_id, market, h), rs in grouped.items():
        selections = MARKETS[market][1]
        by_sel = {str(r["selection"]): r for r in rs}
        if set(by_sel) != set(selections) or any(r["calibration"] != "CALIBRATED" for r in rs):
            continue
        if any(r["market_as_of"] is None or r["p_market_used"] is None for r in rs):
            continue
        moment: datetime = rs[0]["moment"]
        age = max(moment - r["market_as_of"] for r in rs)
        if age <= FRESH:
            continue
        current = None
        if all(r["current_calibration"] == "CALIBRATED" and r["current_p"] is not None and r["current_market_as_of"] is not None
               and moment - r["current_market_as_of"] <= FRESH for r in rs):
            current = {s: float(by_sel[s]["current_p"]) for s in selections}
        first = rs[0]
        obs = Observation(
            fixture_id=fixture_id, market=market, day=first["kickoff_at"].astimezone(DAY_TZ).date(), hours_before=h, age=age,
            model=str(first["model_name"]), priority=first["provider_league_id"] is not None and int(first["provider_league_id"]) in priority,
            outcome=outcome_of(market, int(first["goals_home"]), int(first["goals_away"])),
            p={s: float(by_sel[s]["p"]) for s in selections}, p_model={s: float(by_sel[s]["p_model"]) for s in selections},
            p_market={s: float(by_sel[s]["p_market_used"]) for s in selections}, p_current=current)
        key = (fixture_id, market)
        if key not in best or h < best[key].hours_before:
            best[key] = obs
    return sorted(best.values(), key=lambda o: (o.market, o.day, o.fixture_id))


@dataclass(frozen=True, slots=True)
class Interval:
    n: int
    days: int
    mean: float
    low: float
    high: float
    sd_daily: float
    mde: float

    def as_json(self) -> dict[str, Any]:
        return {"n": self.n, "days": self.days, "mean": round(self.mean, 6), "low": round(self.low, 6), "high": round(self.high, 6),
                "sd_daily": round(self.sd_daily, 6), "mde": round(self.mde, 6)}


def interval(values: Sequence[float], days: Sequence[date], *, seed: int) -> Interval | None:
    """The mean of ``values`` with its 95 % interval by resampling whole days, the s.d. of the daily means and the detectable difference."""
    if not values:
        return None
    mean, low, high = day_bootstrap_ci(values, days, seed=seed, draws=DRAWS)
    by_day: dict[date, list[float]] = defaultdict(list)
    for v, d in zip(values, days, strict=True):
        by_day[d].append(v)
    daily = [sum(v) / len(v) for v in by_day.values()]
    sd = float(np.std(daily, ddof=1)) if len(daily) > 1 else 0.0
    mde = math.inf if len(daily) < 2 else 0.0 if sd <= 0 else protocol.mde_for_mean(sd, len(daily))
    return Interval(len(values), len(by_day), mean, low, high, sd, mde)


@dataclass
class MarketVerdict:
    market: str
    verdict: str
    reasons: list[str] = field(default_factory=list)
    n: int = 0
    days: int = 0
    vs_raw: Interval | None = None
    vs_market: float | None = None
    ece: dict[str, float] = field(default_factory=dict)
    bands: dict[str, Any] = field(default_factory=dict)
    models: dict[str, Any] = field(default_factory=dict)
    priority: dict[str, Any] = field(default_factory=dict)
    vs_current: dict[str, Any] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {"market": self.market, "verdict": self.verdict, "reasons": self.reasons, "n": self.n, "days": self.days,
                "vs_raw": None if self.vs_raw is None else self.vs_raw.as_json(),
                "vs_market": None if self.vs_market is None else round(self.vs_market, 6),
                "ece": {k: round(v, 6) for k, v in self.ece.items()}, "bands": self.bands, "models": self.models,
                "priority": self.priority, "vs_current": self.vs_current}


def ece(y: Sequence[float], p: Sequence[float], bins: int = 10) -> float:
    """The expected calibration error over ``bins`` bands of equal width - the formula of ``fbi.intel.stats.ece`` that ``calib-gate-v1``
    uses (a test holds the two equal; not imported, for the same reason as ``DAY_TZ``)."""
    yv, pv = np.asarray(y, dtype=np.float64), np.asarray(p, dtype=np.float64)
    if yv.size == 0:
        return float("nan")
    idx = np.minimum((pv * bins).astype(int), bins - 1)
    out = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            out += float(m.mean()) * abs(float(pv[m].mean()) - float(yv[m].mean()))
    return out


def _diffs(obs: Sequence[Observation]) -> tuple[list[float], list[date]]:
    return [o.loss(o.p) - o.loss(o.p_model) for o in obs], [o.day for o in obs]


def _segment(obs: Sequence[Observation], *, seed: int) -> dict[str, Any]:
    values, days = _diffs(obs)
    i = interval(values, days, seed=seed)
    return {"n": len(obs), "vs_raw": None if i is None else i.as_json(), "interpretable": len(obs) >= MIN_BAND}


def judge(market: str, obs: Sequence[Observation], *, seed: int) -> MarketVerdict:
    """The verdict of one market (pure)."""
    v = MarketVerdict(market, PENDIENTE, n=len(obs), days=len({o.day for o in obs}))
    if obs:
        values, days = _diffs(obs)
        v.vs_raw = interval(values, days, seed=seed)
        v.vs_market = float(np.mean([o.loss(o.p) - o.loss(o.p_market) for o in obs]))
        for s in MARKETS[market][1]:
            v.ece[s] = ece([1.0 if o.outcome == s else 0.0 for o in obs], [o.p[s] / sum(o.p.values()) for o in obs])
        for band in ("6-24h", "24-96h"):
            v.bands[band] = _segment([o for o in obs if o.band() == band], seed=seed)
        for model in sorted({o.model for o in obs}):
            v.models[model] = _segment([o for o in obs if o.model == model], seed=seed)
        v.priority = {"prioridad": _segment([o for o in obs if o.priority], seed=seed),
                      "resto": _segment([o for o in obs if not o.priority], seed=seed)}
        paired = [o for o in obs if o.p_current is not None]
        v.vs_current = {"n": len(paired), "mean": (None if not paired else
                                                    round(float(np.mean([o.loss(o.p) - o.loss(o.p_current or {}) for o in paired])), 6))}
    if v.n < MIN_N or v.days < MIN_DAYS:
        v.reasons.append(f"pendiente por muestra: {v.n} partidos en {v.days} días (hacen falta {MIN_N} en {MIN_DAYS})")
        return v
    assert v.vs_raw is not None and v.vs_market is not None
    if v.vs_raw.high >= 0:
        v.reasons.append(f"no baja el log loss del modelo sin calibrar: límite superior {v.vs_raw.high:+.4f} ≥ 0")
    bad = {s: e for s, e in v.ece.items() if e > MAX_ECE}
    if bad:
        v.reasons.append("ECE > 0,03 en " + ", ".join(f"{s} ({e:.4f})" for s, e in sorted(bad.items())))
    if v.vs_market > MAX_VS_MARKET:
        v.reasons.append(f"peor que el consenso que usó: {v.vs_market:+.4f} > +0,002")
    v.verdict = NO_PASA if v.reasons else PASA
    if not v.reasons:
        v.reasons.append("cumple las tres condiciones del protocolo")
    return v


def evaluate(obs: Sequence[Observation], *, seed: int | None = None) -> dict[str, MarketVerdict]:
    """The verdict of every market of the view (pure). ``seed``: the protocol's by default."""
    s = protocol.require(PROTOCOL).seed if seed is None else seed
    return {m: judge(m, [o for o in obs if o.market == m], seed=s) for m in MARKETS}


def read(conn: psycopg.Connection[Any], *, until: datetime) -> list[dict[str, Any]]:
    """The rows of every finished match from ``FROM`` to ``until`` (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"since": FROM, "until": until, "moments": list(MOMENTS), "seal": SEAL, "current": CURRENT})
        return [dict(r) for r in cur.fetchall()]


def report(rows: Iterable[Mapping[str, Any]], *, measured_at: datetime, priority: Collection[int] = ()) -> dict[str, Any]:
    """The whole measurement, stamped with the protocol (pure)."""
    obs = observations(rows, priority=priority)
    verdicts = evaluate(obs)
    return {"version": VERSION, "stamp": protocol.stamp(PROTOCOL), "measured_at": measured_at.isoformat(), "from": FROM.isoformat(),
            "moments_hours": list(MOMENTS), "observations": len(obs),
            "markets": {m: v.as_json() for m, v in verdicts.items()}, "verdicts": {m: v.verdict for m, v in verdicts.items()}}


__all__ = ["CURRENT", "FRESH", "FROM", "MARKETS", "MAX_ECE", "MAX_VS_MARKET", "MIN_DAYS", "MIN_N", "MOMENTS", "NO_PASA", "PASA", "PENDIENTE",
           "PROTOCOL", "SEAL", "VERSION", "Interval", "MarketVerdict", "Observation", "ece", "evaluate", "interval", "judge", "observations",
           "outcome_of", "read", "report"]
