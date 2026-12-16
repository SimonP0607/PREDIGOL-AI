"""AD-B11 (IA-407): a calibrator fitted on every outcome of every match - ``outcome-cal-v1``. Reading only.

The protocol is ``fbi.research.protocol.B11``, registered before any result was looked at. The calibrators of ``cal-logit2-v1`` are fitted on the
selections the decision layer flagged, and AD-B10 found that their ``platt`` does not calibrate the figures with no price. This one is fitted
on every outcome of every finished match, per market and line, in a rolling window of 28 days, with only the matches that ended before the
Bogotá day on which the figure is read. Two branches:

    A  1X2, total goals at 2.5 and both teams to score with no price at all (``needs_price``): AD-B10's unit (the reading of
       ``forecast-v1-seal`` in force 12 to 96 hours before the kick-off, the closest qualifying moment), trained on the reading of
       ``forecast-v1`` in force 48 hours before each earlier match's kick-off, whatever its basis.
    B  the goals by half of ``family-v1`` (``BRANCH_B``), which have no calibrator: the reading in force 12 hours before the kick-off, per
       match, market and line, trained on the same unit of the earlier matches.

The method: on a yes/no market, a logistic regression of the outcome on the logit of the model's figure for the first outcome (``platt``, an
L2 penalty of 1 on the slope, as ``cal-logit2-v1``) and the other outcome is its complement; with several outcomes, one ``platt`` per outcome
against the rest and the market scaled to add up to one, as ``forecast-v1`` applies a calibrator.

The verdict per market and line (``judge``): PASA when, with ``MIN_N`` matches over ``MIN_DAYS`` Bogotá days, (1) the upper bound of the
interval of the mean paired difference of the multiclass log loss (calibrated minus raw), by resampling whole days, is below 0; (2) the ECE
of every outcome is at most ``MAX_ECE``. A verdict turns nothing on: the owner signs it (AD-K07).

AD-B12 (``fbi.research.protocol.B12``, the same units): where no calibrator improves on the model, is the model's own figure calibrated
(ECE ≤ 0,03 for every outcome) and better than the frequency of each outcome over the 28 days before (``judge_identity``)? Only matches that
kicked off from ``PROSPECTIVE_FROM`` - after its registration - count for its verdict, and a market and line is looked at only once it has
its sample: before that its count is reported and nothing else (``measure_identity``).

AD-B13 (``fbi.research.protocol.B13``): both teams to score read in the days before a match with a price older than six hours (AD-B03 v2's
unit), calibrated with a ``logit2`` fitted on every outcome (``judge_market``), judged like AD-B12 only on matches from ``PROSPECTIVE_FROM``
(``measure_market``).

AD-B14 (``fbi.research.protocol.B14``, IA-410): the corners and yellow cards of ``family-v1`` that AD-B07 left without a calibrator
(``BRANCH_D``: the total corners, who has more corners and the five yellow-card markets but double chance), on branch B's unit. The
count that settles each market comes through the families' door (``fbi.families.history``: the rule's count, complete and known). Two
branches in a fixed order, per market and line: D, this calibrator scored as ``judge`` scores it; E, only where D gives NO PASA with its
sample, the raw figure scored as ``judge_identity`` scores it (``branch_d``). A market and line has at most one PASA
(``measure_counts``, ``report_counts``).

Pure but for the readers (``read_readings``, ``read_counts``, ``measure``, ``measure_identity``, ``measure_market``,
``measure_counts``): rows in, verdicts out. Nothing is written.
"""

from __future__ import annotations

import bisect
import math
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Final

import numpy as np
import psycopg
from psycopg.rows import dict_row

from fbi.families import history
from fbi.research import noprice_b10, protocol, seal_b03
from fbi.research.seal_b03 import (
    DAY_TZ,
    MARKETS,
    MAX_ECE,
    MIN_DAYS,
    MIN_N,
    NO_PASA,
    PASA,
    PENDIENTE,
    Interval,
    ece,
    interval,
    outcome_of,
)
from fbi.research.seal_b03 import (
    FROM as SEAL_FROM,
)

VERSION: Final = "outcome-cal-v1"
PROTOCOL: Final = "AD-B11"
FORECAST: Final = "forecast-v1"
FAMILY: Final = "family-v1"
FROM_FORECAST: Final = datetime(2026, 10, 23, tzinfo=UTC)
"""The first pass of ``forecast-v1`` (F5, 23-oct-2026)."""
FROM_FAMILY: Final = datetime(2026, 10, 24, tzinfo=UTC)
"""The first pass of ``family-v1`` (F10, 24-oct-2026)."""
EVAL_FROM: Final = datetime(2026, 11, 17, tzinfo=UTC)
"""The first kick-off evaluated (``seal_b03.FROM``): from here every fit has at least three weeks of matches behind it."""
WINDOW: Final = timedelta(days=28)
SETTLE: Final = timedelta(hours=3)
"""A training match kicked off at least this long before the day of the fit began: it had ended."""
MIN_TRAIN: Final = 500
MIN_TRAIN_DAYS: Final = 3
L2: Final = 1.0
"""``fbi.intel.calibration``'s window, minimum and penalty (``cal-logit2-v1``); a test holds them equal."""
PROSPECTIVE_FROM: Final = datetime(2026, 12, 16, 5, 0, tzinfo=UTC)
"""AD-B12: the first kick-off it judges, the start of the Bogotá day after its registration (16-dec-2026)."""
INFORMATIVE: Final = "INFORMATIVO"
"""AD-B12's measurement on matches already looked at: reported for comparison, never a verdict."""
PROTOCOL_IDENTITY: Final = "AD-B12"
PROTOCOL_MARKET: Final = "AD-B13"
PROTOCOL_COUNTS: Final = "AD-B14"
MAX_VS_MARKET: Final = 0.002
"""calib-gate-v1: a calibrated figure with a price is not worse than that price by more than this (AD-B13)."""
TRAIN_HOURS_A: Final = 48
HOURS_B: Final = 12
MIN_SEGMENT: Final = 300
_LOGIT_EPS: Final = 1e-6
_P_CLIP: Final = 1e-4
_EPS: Final = 1e-12


@dataclass(frozen=True, slots=True)
class Score:
    """How a match ended: the regular-time score and the half-time score (``None`` when not stored)."""

    ft_home: int
    ft_away: int
    ht_home: int | None = None
    ht_away: int | None = None

    def half(self, which: str) -> tuple[int, int] | None:
        """The goals of one half (``1H`` or ``2H``); ``None`` without a half-time score or with a negative second half."""
        if self.ht_home is None or self.ht_away is None:
            return None
        if which == "1H":
            return self.ht_home, self.ht_away
        second = self.ft_home - self.ht_home, self.ft_away - self.ht_away
        return None if min(second) < 0 else second


def _result(home: int, away: int) -> str:
    return "Home" if home > away else "Draw" if home == away else "Away"


def _half_result(which: str) -> Callable[[Score, float], str | None]:
    def f(s: Score, line: float) -> str | None:
        g = s.half(which)
        return None if g is None else _result(*g)
    return f


def _half_btts(which: str) -> Callable[[Score, float], str | None]:
    def f(s: Score, line: float) -> str | None:
        g = s.half(which)
        return None if g is None else "Yes" if g[0] > 0 and g[1] > 0 else "No"
    return f


def _half_total(which: str, side: str | None) -> Callable[[Score, float], str | None]:
    def f(s: Score, line: float) -> str | None:
        g = s.half(which)
        if g is None:
            return None
        goals = g[0] + g[1] if side is None else g[0] if side == "home" else g[1]
        return "Over" if goals > line else "Under"
    return f


def _half_dnb(which: str) -> Callable[[Score, float], str | None]:
    def f(s: Score, line: float) -> str | None:
        g = s.half(which)
        if g is None or g[0] == g[1]:
            return None
        return "Home" if g[0] > g[1] else "Away"
    return f


def _highest_half(side: str | None) -> Callable[[Score, float], str | None]:
    def f(s: Score, line: float) -> str | None:
        first, second = s.half("1H"), s.half("2H")
        if first is None or second is None:
            return None
        t1 = first[0] + first[1] if side is None else first[0] if side == "home" else first[1]
        t2 = second[0] + second[1] if side is None else second[0] if side == "home" else second[1]
        return "1st Half" if t1 > t2 else "2nd Half" if t2 > t1 else "Draw"
    return f


def _htft(s: Score, line: float) -> str | None:
    first = s.half("1H")
    if first is None or s.half("2H") is None:
        return None
    return f"{_result(*first)}/{_result(s.ft_home, s.ft_away)}"


def _full_time(market: str) -> Callable[[Score, float], str | None]:
    def f(s: Score, line: float) -> str | None:
        return outcome_of(market, s.ft_home, s.ft_away)
    return f


@dataclass(frozen=True, slots=True)
class Market:
    """A market of the protocol: its key, its outcomes (the first is the one a yes/no fit is about) and what settles it."""

    key: str
    selections: tuple[str, ...]
    outcome: Callable[[Any, float], str | None] = field(compare=False)
    """What settles it from how the match ended and the line: a ``Score`` (goals) or, in ``BRANCH_D``, the ``Counts`` of its count."""

    @property
    def binary(self) -> bool:
        return len(self.selections) == 2


_RESULT: Final = ("Home", "Draw", "Away")
_YES_NO: Final = ("Yes", "No")
_OVER_UNDER: Final = ("Over", "Under")
_HALVES: Final = ("1st Half", "2nd Half", "Draw")
_HTFT: Final = tuple(f"{a}/{b}" for a in _RESULT for b in _RESULT)

BRANCH_A: Final[Mapping[str, Market]] = {m: Market(m, MARKETS[m][1], _full_time(m)) for m in MARKETS}
"""1X2, total goals at 2.5 and both teams to score: the markets of the view (``seal_b03.MARKETS``)."""
BRANCH_B: Final[Mapping[str, Market]] = {m.key: m for m in (
    Market("1X2_1H", _RESULT, _half_result("1H")),
    Market("1X2_2H", _RESULT, _half_result("2H")),
    Market("HSH", _HALVES, _highest_half(None)),
    Market("HSH_HOME", _HALVES, _highest_half("home")),
    Market("HSH_AWAY", _HALVES, _highest_half("away")),
    Market("HTFT", _HTFT, _htft),
    Market("BTTS_1H", _YES_NO, _half_btts("1H")),
    Market("BTTS_2H", _YES_NO, _half_btts("2H")),
    Market("OU_1H", _OVER_UNDER, _half_total("1H", None)),
    Market("OU_2H", _OVER_UNDER, _half_total("2H", None)),
    Market("OU_HOME_1H", _OVER_UNDER, _half_total("1H", "home")),
    Market("OU_AWAY_1H", _OVER_UNDER, _half_total("1H", "away")),
    Market("OU_HOME_2H", _OVER_UNDER, _half_total("2H", "home")),
    Market("OU_AWAY_2H", _OVER_UNDER, _half_total("2H", "away")),
    Market("DNB_1H", ("Home", "Away"), _half_dnb("1H")),
    Market("DNB_2H", ("Home", "Away"), _half_dnb("2H")),
)}
"""The goals by half of ``family-v1``; DC_1H and DC_2H are derived from the 1X2 of their half and are not evaluated."""


@dataclass(frozen=True, slots=True)
class Counts:
    """How many of a thing each side had (corners, yellow cards), as the market's settlement rule counts it."""

    home: int
    away: int


def _count_total(side: str | None) -> Callable[[Counts, float], str | None]:
    def f(c: Counts, line: float) -> str | None:
        n = c.home + c.away if side is None else c.home if side == "home" else c.away
        return None if n == line else "Over" if n > line else "Under"
    return f


def _count_more(c: Counts, line: float) -> str | None:
    return _result(c.home, c.away)


BRANCH_D: Final[Mapping[str, Market]] = {m.key: m for m in (
    Market("CORNERS_OU", _OVER_UNDER, _count_total(None)),
    Market("CORNERS_1X2", _RESULT, _count_more),
    Market("YELLOW_OU", _OVER_UNDER, _count_total(None)),
    Market("YELLOW_OU_HOME", _OVER_UNDER, _count_total("home")),
    Market("YELLOW_OU_AWAY", _OVER_UNDER, _count_total("away")),
    Market("YELLOW_1X2", _RESULT, _count_more),
)}
"""AD-B14: the count markets of ``family-v1`` with no calibrator - AD-B07 validated the corners of each side and the cards, and not the
total corners. CORNERS_DC and YELLOW_DC are derived from who has more of their count and are not evaluated."""
MEASURES: Final[Mapping[str, str]] = {"CORNERS": "corners_ft", "YELLOW": "yellow_ft"}
"""The settlement measure (``fbi.market.rules``) of each family of ``BRANCH_D`` (``fbi.families.score.measure_of``: held equal by a test)."""


def measure_of(market: str) -> str:
    """The settlement measure of a market of ``BRANCH_D``."""
    return MEASURES[market.split("_")[0]]

READINGS_SQL: Final = """
WITH f AS (
    SELECT fx.id, fx.kickoff_at, c.provider_league_id,
           COALESCE(r.reg_goals_home, r.goals_home) AS ft_home, COALESCE(r.reg_goals_away, r.goals_away) AS ft_away,
           r.ht_goals_home AS ht_home, r.ht_goals_away AS ht_away
      FROM core.fixtures fx
      JOIN core.fixture_results r ON r.fixture_id = fx.id
      JOIN core.competition_seasons cs ON cs.id = fx.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
     WHERE fx.status_group = 'finished' AND fx.kickoff_at >= %(since)s AND fx.kickoff_at < %(until)s
),
pick AS (
    SELECT m.fixture_id, m.line, max(m.known_at) AS at
      FROM f JOIN models.match_forecasts m ON m.fixture_id = f.id AND m.version = %(version)s AND m.market_key = %(market)s
                                           AND m.known_at <= f.kickoff_at - make_interval(hours => %(hours)s)
     WHERE %(line)s::numeric IS NULL OR m.line = %(line)s::numeric
     GROUP BY m.fixture_id, m.line
)
SELECT f.id AS fixture_id, f.kickoff_at, f.provider_league_id, f.ft_home, f.ft_away, f.ht_home, f.ht_away, p.line::float8 AS line,
       min(m.model_name) AS model_name, array_agg(m.selection ORDER BY m.selection) AS selections,
       array_agg(m.p_model::float8 ORDER BY m.selection) AS p_model
  FROM pick p
  JOIN f ON f.id = p.fixture_id
  JOIN models.match_forecasts m ON m.fixture_id = p.fixture_id AND m.version = %(version)s AND m.market_key = %(market)s
                               AND m.line = p.line AND m.known_at = p.at
 GROUP BY f.id, f.kickoff_at, f.provider_league_id, f.ft_home, f.ft_away, f.ht_home, f.ht_away, p.line
 ORDER BY f.kickoff_at, f.id, p.line
"""
"""Per finished match and line of one market of one version: the outcomes of the reading in force ``hours`` before the kick-off."""

MARKET_READINGS_SQL: Final = READINGS_SQL.replace(
    "array_agg(m.p_model::float8 ORDER BY m.selection) AS p_model",
    "array_agg(m.p_model::float8 ORDER BY m.selection) AS p_model, array_agg(m.p_market_used::float8 ORDER BY m.selection) AS p_market")
"""AD-B13's training rows: ``READINGS_SQL`` with the consensus each reading used (``NULL`` without a champion)."""


@dataclass(frozen=True, slots=True)
class Obs:
    """One match, market and line: the model's figure read at a moment, and what happened."""

    fixture_id: int
    market: str
    line: float
    kickoff: datetime
    day: date
    fit_day: date
    hours_before: int
    model: str
    priority: bool
    outcome: str
    p_model: Mapping[str, float]
    p_close: Mapping[str, float] | None = None
    p_market: Mapping[str, float] | None = None

    def loss(self, probs: Mapping[str, float]) -> float:
        total = sum(probs.values())
        return -math.log(max(probs[self.outcome] / total, _EPS)) if total > 0 else math.inf


def _complete(spec: Market, p: Mapping[str, float]) -> dict[str, float] | None:
    if set(p) != set(spec.selections) or any(not (0 < v < 1) for v in p.values()):
        return None
    total = sum(p.values())
    return {s: p[s] / total for s in spec.selections}


def _bogota_day(at: datetime) -> date:
    return at.astimezone(DAY_TZ).date()


def from_readings(rows: Iterable[Mapping[str, Any]], spec: Market, *, hours: int, priority: Collection[int] = (),
                  counts: Mapping[int, Counts] | None = None) -> list[Obs]:
    """Rows of ``READINGS_SQL`` as observations (pure): complete readings whose outcome is known (``Market.outcome`` not ``None``). With
    ``counts`` (``BRANCH_D``) the outcome is settled from the match's count instead of its goals, and a match without one does not count."""
    out = []
    for r in rows:
        p = _complete(spec, dict(zip(r["selections"], (float(v) for v in r["p_model"]), strict=True)))
        if p is None:
            continue
        ended: Score | Counts | None
        if counts is None:
            ended = Score(int(r["ft_home"]), int(r["ft_away"]), None if r["ht_home"] is None else int(r["ht_home"]),
                          None if r["ht_away"] is None else int(r["ht_away"]))
        else:
            ended = counts.get(int(r["fixture_id"]))
            if ended is None:
                continue
        line = float(r["line"])
        outcome = spec.outcome(ended, line)
        if outcome is None:
            continue
        kickoff: datetime = r["kickoff_at"]
        league = r["provider_league_id"]
        out.append(Obs(fixture_id=int(r["fixture_id"]), market=spec.key, line=line, kickoff=kickoff, day=_bogota_day(kickoff),
                       fit_day=_bogota_day(kickoff - timedelta(hours=hours)), hours_before=hours, model=str(r["model_name"]),
                       priority=league is not None and int(league) in priority, outcome=outcome, p_model=p))
    return out


def from_noprice(rows: Iterable[Mapping[str, Any]], *, priority: Collection[int] = ()) -> list[Obs]:
    """Rows of ``noprice_b10.read`` as branch A observations (pure): AD-B10's unit - a complete reading with basis ``needs_price``, the
    qualifying moment closest to the kick-off - whatever ``platt`` fit existed (this protocol does not use it)."""
    grouped: dict[tuple[int, str, int], list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        grouped[(int(r["fixture_id"]), str(r["market_key"]), int(r["h"]))].append(r)
    best: dict[tuple[int, str], Obs] = {}
    for (fixture_id, market, h), rs in grouped.items():
        spec = BRANCH_A[market]
        if len(rs) != len(spec.selections) or any(r["basis"] != noprice_b10.NEEDS_PRICE or r["calibration"] != "UNCALIBRATED" for r in rs):
            continue
        p = _complete(spec, {str(r["selection"]): float(r["p_model"]) for r in rs})
        if p is None:
            continue
        first = rs[0]
        outcome = spec.outcome(Score(int(first["goals_home"]), int(first["goals_away"])), float(MARKETS[market][0]))
        if outcome is None:
            continue
        close = None
        if all(r["close_calibration"] == "CALIBRATED" and r["close_p_market"] is not None for r in rs):
            close = {str(r["selection"]): float(r["close_p_market"]) for r in rs}
        kickoff: datetime = first["kickoff_at"]
        league = first["provider_league_id"]
        obs = Obs(fixture_id=fixture_id, market=market, line=float(MARKETS[market][0]), kickoff=kickoff, day=_bogota_day(kickoff),
                  fit_day=_bogota_day(kickoff - timedelta(hours=h)), hours_before=h, model=str(first["model_name"]),
                  priority=league is not None and int(league) in priority, outcome=outcome, p_model=p, p_close=close)
        key = (fixture_id, market)
        if key not in best or h < best[key].hours_before:
            best[key] = obs
    return sorted(best.values(), key=lambda o: (o.market, o.day, o.fixture_id))


def _logit(p: float) -> float:
    x = min(max(p, _LOGIT_EPS), 1 - _LOGIT_EPS)
    return math.log(x / (1 - x))


def _sigmoid(z: float) -> float:
    z = min(max(z, -40.0), 40.0)
    return 1.0 / (1.0 + math.exp(-z))


def fit_logistic(x: Sequence[float], y: Sequence[float], *, l2: float = L2, max_iter: int = 60, tol: float = 1e-9) -> tuple[float, float]:
    """Newton-Raphson on the penalised log likelihood of one regressor: ``fbi.intel.stats.fit_logistic`` with k = 1 (a test holds the two
    equal; not imported: fbi.research stays out of the intelligence layer's import loop). Returns (intercept, slope)."""
    xv, yv = np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
    if xv.size == 0:
        raise ValueError("no data to fit")
    design = np.column_stack([np.ones(xv.size), xv])
    w = np.zeros(2)
    penalty = np.array([0.0, l2])
    for _ in range(max_iter):
        p = 1.0 / (1.0 + np.exp(-np.clip(design @ w, -40.0, 40.0)))
        grad = design.T @ (p - yv) + penalty * w
        hess = (design * (p * (1 - p))[:, None]).T @ design + np.diag(penalty)
        step = np.linalg.solve(hess + 1e-12 * np.eye(2), grad)
        w = w - step
        if float(np.max(np.abs(step))) < tol:
            break
    return float(w[0]), float(w[1])


@dataclass(frozen=True, slots=True)
class Fit:
    """One day's calibrator of a market and line: (intercept, slope) per outcome it fits, and what it was fitted on."""

    params: Mapping[str, tuple[float, float]]
    n: int
    days: int


def fit(train: Sequence[Obs], spec: Market) -> Fit | None:
    """The calibrator of ``spec`` on ``train`` (pure); ``None`` below ``MIN_TRAIN`` matches or ``MIN_TRAIN_DAYS`` days."""
    days = len({o.day for o in train})
    if len(train) < MIN_TRAIN or days < MIN_TRAIN_DAYS:
        return None
    fitted = spec.selections[:1] if spec.binary else spec.selections
    params = {s: fit_logistic([_logit(o.p_model[s]) for o in train], [1.0 if o.outcome == s else 0.0 for o in train]) for s in fitted}
    return Fit(params, len(train), days)


def apply(f: Fit, spec: Market, p_model: Mapping[str, float]) -> dict[str, float]:
    """The calibrated figure of a whole market (pure): yes/no, the fitted outcome and its complement; several outcomes, each one's ``platt``
    scaled to add up to one."""
    def one(s: str) -> float:
        a, b = f.params[s]
        return min(max(_sigmoid(a + b * _logit(p_model[s])), _P_CLIP), 1 - _P_CLIP)
    if spec.binary:
        first, second = spec.selections
        p = one(first)
        return {first: p, second: 1 - p}
    raw = {s: one(s) for s in spec.selections}
    total = sum(raw.values())
    return {s: v / total for s, v in raw.items()}


def cutoff_of(day: date) -> datetime:
    """The start of a Bogotá day, in UTC: a fit for ``day`` may use the matches that kicked off ``SETTLE`` before it."""
    return datetime.combine(day, time(0), DAY_TZ).astimezone(UTC)


class Pool:
    """The training observations of one market and line, sorted by kick-off, with one fit per Bogotá day cached."""

    def __init__(self, obs: Iterable[Obs], spec: Market) -> None:
        self.spec = spec
        self.obs = sorted(obs, key=lambda o: o.kickoff)
        self.kickoffs = [o.kickoff for o in self.obs]
        self.fits: dict[date, Fit | None] = {}
        self.bases: dict[date, dict[str, float] | None] = {}

    def train_set(self, day: date) -> list[Obs]:
        cutoff = cutoff_of(day)
        lo = bisect.bisect_left(self.kickoffs, cutoff - WINDOW)
        hi = bisect.bisect_left(self.kickoffs, cutoff - SETTLE)
        return self.obs[lo:hi]

    def fit_for(self, day: date) -> Fit | None:
        if day not in self.fits:
            self.fits[day] = fit(self.train_set(day), self.spec)
        return self.fits[day]

    def base_for(self, day: date) -> dict[str, float] | None:
        """AD-B12's frequency of each outcome before ``day`` (half a match added to each), on the same training rules."""
        if day not in self.bases:
            self.bases[day] = base_rate(self.train_set(day), self.spec)
        return self.bases[day]


def base_rate(train: Sequence[Obs], spec: Market) -> dict[str, float] | None:
    """The frequency of each outcome in ``train`` with half a match added to each (pure); ``None`` below the training minimum."""
    if len(train) < MIN_TRAIN or len({o.day for o in train}) < MIN_TRAIN_DAYS:
        return None
    counts = dict.fromkeys(spec.selections, 0.5)
    for o in train:
        counts[o.outcome] += 1
    total = sum(counts.values())
    return {s: c / total for s, c in counts.items()}


@dataclass
class Verdict:
    branch: str
    market: str
    line: float
    verdict: str
    reasons: list[str] = field(default_factory=list)
    n: int = 0
    days: int = 0
    without_fit: int = 0
    vs_raw: Interval | None = None
    vs_base: Interval | None = None
    ece: dict[str, float] = field(default_factory=dict)
    ece_raw: dict[str, float] = field(default_factory=dict)
    moments: dict[str, Any] = field(default_factory=dict)
    models: dict[str, Any] = field(default_factory=dict)
    priority: dict[str, Any] = field(default_factory=dict)
    vs_close: dict[str, Any] = field(default_factory=dict)
    fits: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.market}@{self.line:g}" if self.branch == "B" else self.market

    def as_json(self) -> dict[str, Any]:
        return {"branch": self.branch, "market": self.market, "line": self.line, "verdict": self.verdict, "reasons": self.reasons,
                "n": self.n, "days": self.days, "without_fit": self.without_fit,
                "vs_raw": None if self.vs_raw is None else self.vs_raw.as_json(),
                "vs_base": None if self.vs_base is None else self.vs_base.as_json(),
                "ece": {k: round(v, 6) for k, v in self.ece.items()}, "ece_raw": {k: round(v, 6) for k, v in self.ece_raw.items()},
                "moments": self.moments, "models": self.models, "priority": self.priority, "vs_close": self.vs_close, "fits": self.fits}


def _segment(pairs: Sequence[tuple[Obs, dict[str, float]]], *, seed: int) -> dict[str, Any]:
    i = interval([o.loss(p) - o.loss(o.p_model) for o, p in pairs], [o.day for o, _ in pairs], seed=seed)
    return {"n": len(pairs), "vs_raw": None if i is None else i.as_json(), "interpretable": len(pairs) >= MIN_SEGMENT}


def judge(branch: str, spec: Market, line: float, evaluated: Sequence[Obs], pool: Pool, *, seed: int) -> Verdict:
    """The verdict of one market and line (pure): each evaluated observation gets the fit of its moment's day, and the calibrated figure is
    scored against the raw one."""
    pairs: list[tuple[Obs, dict[str, float]]] = []
    without = 0
    for o in evaluated:
        f = pool.fit_for(o.fit_day)
        if f is None:
            without += 1
            continue
        pairs.append((o, apply(f, spec, o.p_model)))
    v = Verdict(branch, spec.key, line, PENDIENTE, n=len(pairs), days=len({o.day for o, _ in pairs}), without_fit=without)
    if pairs:
        v.vs_raw = interval([o.loss(p) - o.loss(o.p_model) for o, p in pairs], [o.day for o, _ in pairs], seed=seed)
        for s in spec.selections:
            y = [1.0 if o.outcome == s else 0.0 for o, _ in pairs]
            v.ece[s] = ece(y, [p[s] for _, p in pairs])
            v.ece_raw[s] = ece(y, [o.p_model[s] for o, _ in pairs])
        for h in sorted({o.hours_before for o, _ in pairs}):
            v.moments[f"{h}h"] = _segment([(o, p) for o, p in pairs if o.hours_before == h], seed=seed)
        for model in sorted({o.model for o, _ in pairs}):
            v.models[model] = _segment([(o, p) for o, p in pairs if o.model == model], seed=seed)
        v.priority = {"prioridad": _segment([(o, p) for o, p in pairs if o.priority], seed=seed),
                      "resto": _segment([(o, p) for o, p in pairs if not o.priority], seed=seed)}
        closed = [(o, p) for o, p in pairs if o.p_close is not None]
        v.vs_close = {"n": len(closed), "mean": (None if not closed else
                                                 round(float(np.mean([o.loss(p) - o.loss(o.p_close or {}) for o, p in closed])), 6))}
        used = [f for f in pool.fits.values() if f is not None]
        slopes = [b for f in used for _, b in f.params.values()]
        v.fits = {"days_fitted": len(used), "mean_slope": None if not slopes else round(float(np.mean(slopes)), 4)}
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


def branch_a(market: str, train: Sequence[Obs], evaluated: Sequence[Obs], *, seed: int) -> Verdict:
    """Branch A for one market (pure): the no-price observations scored with the fits of ``forecast-v1``'s readings."""
    spec = BRANCH_A[market]
    return judge("A", spec, float(MARKETS[market][0]), [o for o in evaluated if o.market == market], Pool(train, spec), seed=seed)


def branch_b(market: str, obs: Sequence[Obs], *, seed: int) -> list[Verdict]:
    """Branch B for one market (pure): per line, the observations from ``EVAL_FROM`` scored with the fits of the earlier ones."""
    spec = BRANCH_B[market]
    out = []
    for line in sorted({o.line for o in obs}):
        mine = [o for o in obs if o.line == line]
        out.append(judge("B", spec, line, [o for o in mine if o.kickoff >= EVAL_FROM], Pool(mine, spec), seed=seed))
    return out


def _base_segment(triples: Sequence[tuple[Obs, dict[str, float]]], *, seed: int) -> dict[str, Any]:
    i = interval([o.loss(o.p_model) - o.loss(b) for o, b in triples], [o.day for o, _ in triples], seed=seed)
    return {"n": len(triples), "vs_base": None if i is None else i.as_json(), "interpretable": len(triples) >= MIN_SEGMENT}


def judge_identity(branch: str, spec: Market, line: float, evaluated: Sequence[Obs], pool: Pool, *, seed: int,
                   informative: bool = False) -> Verdict:
    """AD-B12's verdict of one market and line (pure): the raw figure against the frequency before each reading's day. Below the sample,
    only the count (no metric is computed) unless ``informative`` - the comparison on matches already looked at, which is never a verdict."""
    pairs = [(o, b) for o in evaluated if (b := pool.base_for(o.fit_day)) is not None]
    v = Verdict(branch, spec.key, line, PENDIENTE, n=len(pairs), days=len({o.day for o, _ in pairs}),
                without_fit=len(evaluated) - len(pairs))
    reached = v.n >= MIN_N and v.days >= MIN_DAYS
    if not reached and not informative:
        v.reasons.append(f"pendiente por muestra: {v.n} partidos en {v.days} días (hacen falta {MIN_N} en {MIN_DAYS}); sin mirar")
        return v
    if pairs:
        v.vs_base = interval([o.loss(o.p_model) - o.loss(b) for o, b in pairs], [o.day for o, _ in pairs], seed=seed)
        for s in spec.selections:
            v.ece_raw[s] = ece([1.0 if o.outcome == s else 0.0 for o, _ in pairs], [o.p_model[s] for o, _ in pairs])
        v.ece = dict(v.ece_raw)
        for model in sorted({o.model for o, _ in pairs}):
            v.models[model] = _base_segment([(o, b) for o, b in pairs if o.model == model], seed=seed)
        v.priority = {"prioridad": _base_segment([(o, b) for o, b in pairs if o.priority], seed=seed),
                      "resto": _base_segment([(o, b) for o, b in pairs if not o.priority], seed=seed)}
        for h in sorted({o.hours_before for o, _ in pairs}):
            v.moments[f"{h}h"] = _base_segment([(o, b) for o, b in pairs if o.hours_before == h], seed=seed)
        calibrated = [(o, apply(f, spec, o.p_model)) for o, _ in pairs if (f := pool.fit_for(o.fit_day)) is not None]
        if calibrated:
            v.vs_raw = interval([o.loss(p) - o.loss(o.p_model) for o, p in calibrated], [o.day for o, _ in calibrated], seed=seed)
    if informative:
        v.verdict = INFORMATIVE
        v.reasons.append("partidos ya mirados: solo para comparar, sin veredicto")
        return v
    if not reached:
        return v
    assert v.vs_base is not None
    bad = {s: e for s, e in v.ece.items() if e > MAX_ECE}
    if bad:
        v.reasons.append("ECE > 0,03 en " + ", ".join(f"{s} ({e:.4f})" for s, e in sorted(bad.items())))
    if v.vs_base.high >= 0:
        v.reasons.append(f"no dice más que la frecuencia previa: límite superior {v.vs_base.high:+.4f} ≥ 0")
    v.verdict = NO_PASA if v.reasons else PASA
    if not v.reasons:
        v.reasons.append("cumple las dos condiciones del protocolo")
    return v


def identity_a(market: str, obs: Sequence[Obs], *, since: datetime, until: datetime, seed: int, informative: bool = False) -> Verdict:
    """AD-B12, branch A, one market (pure): the no-price observations of ``[since, until)`` against the frequency of the earlier ones."""
    spec = BRANCH_A[market]
    mine = [o for o in obs if o.market == market]
    return judge_identity("A", spec, float(MARKETS[market][0]), [o for o in mine if since <= o.kickoff < until], Pool(mine, spec),
                          seed=seed, informative=informative)


def identity_b(market: str, obs: Sequence[Obs], *, since: datetime, until: datetime, seed: int, informative: bool = False) -> list[Verdict]:
    """AD-B12, branch B, one market (pure): per line, the observations of ``[since, until)`` against the frequency of the earlier ones."""
    spec = BRANCH_B[market]
    out = []
    for line in sorted({o.line for o in obs}):
        mine = [o for o in obs if o.line == line]
        out.append(judge_identity("B", spec, line, [o for o in mine if since <= o.kickoff < until], Pool(mine, spec), seed=seed,
                                  informative=informative))
    return out


def branch_d(market: str, obs: Sequence[Obs], *, seed: int) -> tuple[list[Verdict], list[Verdict]]:
    """AD-B14 for one market (pure): per line, branch D (the calibrator, as ``judge`` scores it) on the observations from ``EVAL_FROM``
    and, only where D gives NO PASA with its sample, branch E (the raw figure, as ``judge_identity`` scores it) on the same ones."""
    spec = BRANCH_D[market]
    calibrated: list[Verdict] = []
    raw: list[Verdict] = []
    for line in sorted({o.line for o in obs}):
        mine = [o for o in obs if o.line == line]
        evaluated = [o for o in mine if o.kickoff >= EVAL_FROM]
        pool = Pool(mine, spec)
        d = judge("D", spec, line, evaluated, pool, seed=seed)
        calibrated.append(d)
        if d.verdict == NO_PASA:
            raw.append(judge_identity("E", spec, line, evaluated, pool, seed=seed))
    return calibrated, raw


def fit_logistic2(x1: Sequence[float], x2: Sequence[float], y: Sequence[float], *, l2: float = L2, max_iter: int = 60,
                  tol: float = 1e-9) -> tuple[float, float, float]:
    """``fbi.intel.stats.fit_logistic`` with two regressors (a test holds the two equal). Returns (intercept, slope 1, slope 2)."""
    a1, a2, yv = np.asarray(x1, dtype=np.float64), np.asarray(x2, dtype=np.float64), np.asarray(y, dtype=np.float64)
    if a1.size == 0:
        raise ValueError("no data to fit")
    design = np.column_stack([np.ones(a1.size), a1, a2])
    w = np.zeros(3)
    penalty = np.array([0.0, l2, l2])
    for _ in range(max_iter):
        p = 1.0 / (1.0 + np.exp(-np.clip(design @ w, -40.0, 40.0)))
        grad = design.T @ (p - yv) + penalty * w
        hess = (design * (p * (1 - p))[:, None]).T @ design + np.diag(penalty)
        step = np.linalg.solve(hess + 1e-12 * np.eye(3), grad)
        w = w - step
        if float(np.max(np.abs(step))) < tol:
            break
    return float(w[0]), float(w[1]), float(w[2])


@dataclass(frozen=True, slots=True)
class MarketFit:
    """AD-B13's ``logit2`` of a yes/no market for one day: (intercept, model slope, market slope) of its first outcome."""

    params: tuple[float, float, float]
    n: int
    days: int


def fit_market(train: Sequence[Obs], spec: Market) -> MarketFit | None:
    """The ``logit2`` of ``spec`` (yes/no) on the training observations that carry a consensus (pure); ``None`` below the minimum."""
    usable = [o for o in train if o.p_market is not None]
    days = len({o.day for o in usable})
    if len(usable) < MIN_TRAIN or days < MIN_TRAIN_DAYS:
        return None
    first = spec.selections[0]
    params = fit_logistic2([_logit(o.p_model[first]) for o in usable], [_logit((o.p_market or {})[first]) for o in usable],
                           [1.0 if o.outcome == first else 0.0 for o in usable])
    return MarketFit(params, len(usable), days)


def apply_market(f: MarketFit, spec: Market, p_model: Mapping[str, float], p_market: Mapping[str, float]) -> dict[str, float]:
    """The ``logit2`` figure of a yes/no market (pure): the first outcome and its complement."""
    first, second = spec.selections
    a, b, c = f.params
    p = min(max(_sigmoid(a + b * _logit(p_model[first]) + c * _logit(p_market[first])), _P_CLIP), 1 - _P_CLIP)
    return {first: p, second: 1 - p}


class MarketPool(Pool):
    """AD-B13's training pool: the same window rules, a ``logit2`` per day."""

    def __init__(self, obs: Iterable[Obs], spec: Market) -> None:
        super().__init__(obs, spec)
        self.market_fits: dict[date, MarketFit | None] = {}

    def market_fit_for(self, day: date) -> MarketFit | None:
        if day not in self.market_fits:
            self.market_fits[day] = fit_market(self.train_set(day), self.spec)
        return self.market_fits[day]


def from_market_readings(rows: Iterable[Mapping[str, Any]], spec: Market, *, hours: int) -> list[Obs]:
    """Rows of ``MARKET_READINGS_SQL`` as training observations (pure): those of ``from_readings`` with a complete consensus."""
    rows = list(rows)
    by_key = {(int(r["fixture_id"]), float(r["line"])): r for r in rows}
    out = []
    for o in from_readings(rows, spec, hours=hours):
        r = by_key[(o.fixture_id, o.line)]
        market = r.get("p_market")
        if market is None or any(v is None for v in market):
            continue
        p = _complete(spec, dict(zip(r["selections"], (float(v) for v in market), strict=True)))
        if p is not None:
            out.append(Obs(o.fixture_id, o.market, o.line, o.kickoff, o.day, o.fit_day, o.hours_before, o.model, o.priority, o.outcome,
                           o.p_model, None, p))
    return out


def from_seal(rows: Iterable[Mapping[str, Any]], *, market: str = "BTTS", priority: Collection[int] = ()) -> list[Obs]:
    """Rows of ``seal_b03.read`` as AD-B13 observations (pure): AD-B03 v2's unit for ``market``, with the consensus the seal used."""
    rows = list(rows)
    kickoffs: dict[int, datetime] = {int(r["fixture_id"]): r["kickoff_at"] for r in rows}
    spec = BRANCH_A[market]
    out = []
    for o in seal_b03.observations(rows, priority=priority):
        if o.market != market:
            continue
        p_model, p_market = _complete(spec, dict(o.p_model)), _complete(spec, dict(o.p_market))
        if p_model is None or p_market is None:
            continue
        kickoff = kickoffs[o.fixture_id]
        out.append(Obs(o.fixture_id, market, float(MARKETS[market][0]), kickoff, o.day, _bogota_day(kickoff - timedelta(hours=o.hours_before)),
                       o.hours_before, o.model, o.priority, o.outcome, p_model, None, p_market))
    return out


def judge_market(spec: Market, evaluated: Sequence[Obs], pool: MarketPool, *, seed: int) -> Verdict:
    """AD-B13's verdict (pure). Below the sample only the count, nothing else computed."""
    pairs = [(o, apply_market(f, spec, o.p_model, o.p_market or {})) for o in evaluated
             if o.p_market is not None and (f := pool.market_fit_for(o.fit_day)) is not None]
    v = Verdict("C", spec.key, float(MARKETS[spec.key][0]), PENDIENTE, n=len(pairs), days=len({o.day for o, _ in pairs}),
                without_fit=len(evaluated) - len(pairs))
    if v.n < MIN_N or v.days < MIN_DAYS:
        v.reasons.append(f"pendiente por muestra: {v.n} partidos en {v.days} días (hacen falta {MIN_N} en {MIN_DAYS}); sin mirar")
        return v
    v.vs_raw = interval([o.loss(p) - o.loss(o.p_model) for o, p in pairs], [o.day for o, _ in pairs], seed=seed)
    for s in spec.selections:
        y = [1.0 if o.outcome == s else 0.0 for o, _ in pairs]
        v.ece[s] = ece(y, [p[s] for _, p in pairs])
        v.ece_raw[s] = ece(y, [o.p_model[s] for o, _ in pairs])
    vs_market = float(np.mean([o.loss(p) - o.loss(o.p_market or {}) for o, p in pairs]))
    v.vs_close = {"n": len(pairs), "mean": round(vs_market, 6), "of": "el consenso que usó la lectura"}
    for h in sorted({o.hours_before for o, _ in pairs}):
        v.moments[f"{h}h"] = _segment([(o, p) for o, p in pairs if o.hours_before == h], seed=seed)
    v.priority = {"prioridad": _segment([(o, p) for o, p in pairs if o.priority], seed=seed),
                  "resto": _segment([(o, p) for o, p in pairs if not o.priority], seed=seed)}
    assert v.vs_raw is not None
    if v.vs_raw.high >= 0:
        v.reasons.append(f"no baja el log loss del modelo sin calibrar: límite superior {v.vs_raw.high:+.4f} ≥ 0")
    bad = {s: e for s, e in v.ece.items() if e > MAX_ECE}
    if bad:
        v.reasons.append("ECE > 0,03 en " + ", ".join(f"{s} ({e:.4f})" for s, e in sorted(bad.items())))
    if vs_market > MAX_VS_MARKET:
        v.reasons.append(f"peor que el consenso que usó: {vs_market:+.4f} > +0,002")
    v.verdict = NO_PASA if v.reasons else PASA
    if not v.reasons:
        v.reasons.append("cumple las tres condiciones del protocolo")
    return v


def read_readings(conn: psycopg.Connection[Any], *, version: str, market: str, hours: int, since: datetime, until: datetime,
                  line: float | None = None) -> list[dict[str, Any]]:
    """The rows of ``READINGS_SQL`` (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(READINGS_SQL, {"version": version, "market": market, "hours": hours, "since": since, "until": until,
                                   "line": None if line is None else str(line)})
        return [dict(r) for r in cur.fetchall()]


def measure(conn: psycopg.Connection[Any], *, until: datetime, priority: Collection[int] = (),
            markets_b: Iterable[str] | None = None) -> dict[str, Any]:
    """The whole measurement (reading only), stamped with the protocol."""
    seed = protocol.require(PROTOCOL).seed
    verdicts: list[Verdict] = []
    noprice = from_noprice(noprice_b10.read(conn, until=until), priority=priority)
    for market, spec in BRANCH_A.items():
        line = float(MARKETS[market][0]) if market == "OU" else None
        rows = read_readings(conn, version=FORECAST, market=market, hours=TRAIN_HOURS_A, since=FROM_FORECAST, until=until, line=line)
        verdicts.append(branch_a(market, from_readings(rows, spec, hours=TRAIN_HOURS_A, priority=priority), noprice, seed=seed))
    for market in (BRANCH_B if markets_b is None else markets_b):
        spec = BRANCH_B[market]
        rows = read_readings(conn, version=FAMILY, market=market, hours=HOURS_B, since=FROM_FAMILY, until=until)
        verdicts.extend(branch_b(market, from_readings(rows, spec, hours=HOURS_B, priority=priority), seed=seed))
    return report(verdicts, measured_at=until)


def read_market_readings(conn: psycopg.Connection[Any], *, market: str, hours: int, since: datetime, until: datetime) -> list[dict[str, Any]]:
    """The rows of ``MARKET_READINGS_SQL`` of ``forecast-v1`` (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(MARKET_READINGS_SQL, {"version": FORECAST, "market": market, "hours": hours, "since": since, "until": until,
                                          "line": None})
        return [dict(r) for r in cur.fetchall()]


def measure_market(conn: psycopg.Connection[Any], *, until: datetime, priority: Collection[int] = ()) -> dict[str, Any]:
    """AD-B13 (reading only): both teams to score with a price older than six hours, on the matches from ``PROSPECTIVE_FROM``."""
    seed = protocol.require(PROTOCOL_MARKET).seed
    spec = BRANCH_A["BTTS"]
    train = from_market_readings(read_market_readings(conn, market="BTTS", hours=TRAIN_HOURS_A, since=FROM_FORECAST, until=until), spec,
                                 hours=TRAIN_HOURS_A)
    evaluated = [o for o in from_seal(seal_b03.read(conn, until=until), priority=priority) if o.kickoff >= PROSPECTIVE_FROM]
    out = report([judge_market(spec, evaluated, MarketPool(train, spec), seed=seed)], measured_at=until, key=PROTOCOL_MARKET)
    out["prospective_from"] = PROSPECTIVE_FROM.isoformat()
    return out


def measure_identity(conn: psycopg.Connection[Any], *, until: datetime, priority: Collection[int] = ()) -> dict[str, Any]:
    """AD-B12 (reading only): the verdict on the matches from ``PROSPECTIVE_FROM``, and - informative - the same measurement on the
    matches already looked at (branch A from ``seal_b03.FROM``, branch B from ``FROM_FAMILY``, both up to ``PROSPECTIVE_FROM``)."""
    seed = protocol.require(PROTOCOL_IDENTITY).seed
    verdicts: list[Verdict] = []
    informative: list[Verdict] = []
    noprice = from_noprice(noprice_b10.read(conn, until=until), priority=priority)
    for market in BRANCH_A:
        verdicts.append(identity_a(market, noprice, since=PROSPECTIVE_FROM, until=until, seed=seed))
        informative.append(identity_a(market, noprice, since=SEAL_FROM, until=PROSPECTIVE_FROM, seed=seed, informative=True))
    for market, spec in BRANCH_B.items():
        rows = read_readings(conn, version=FAMILY, market=market, hours=HOURS_B, since=FROM_FAMILY, until=until)
        obs = from_readings(rows, spec, hours=HOURS_B, priority=priority)
        verdicts.extend(identity_b(market, obs, since=PROSPECTIVE_FROM, until=until, seed=seed))
        informative.extend(identity_b(market, obs, since=FROM_FAMILY, until=EVAL_FROM, seed=seed, informative=True))
    out = report(verdicts, measured_at=until, key=PROTOCOL_IDENTITY)
    out["prospective_from"] = PROSPECTIVE_FROM.isoformat()
    out["informative"] = {f"{v.branch}:{v.key}": v.as_json() for v in informative}
    return out


def read_counts(conn: psycopg.Connection[Any], measure: str, *, since: datetime, until: datetime) -> dict[int, Counts]:
    """The counts of ``measure`` of the finished matches from ``since``, through the families' door (reading only): only a complete count
    whose result was known at ``until`` (``fbi.families.history.load``)."""
    return {m.fixture_id: Counts(m.home, m.away)
            for matches in history.load(conn, measure, since=since, cutoff=until).values() for m in matches}


def measure_counts(conn: psycopg.Connection[Any], *, until: datetime, priority: Collection[int] = (),
                   markets: Iterable[str] | None = None) -> dict[str, Any]:
    """AD-B14 (reading only): the corners and yellow cards with no calibrator, branches D and E, stamped with the protocol."""
    seed = protocol.require(PROTOCOL_COUNTS).seed
    counts: dict[str, dict[int, Counts]] = {}
    calibrated: list[Verdict] = []
    raw: list[Verdict] = []
    for market in (BRANCH_D if markets is None else markets):
        spec = BRANCH_D[market]
        measure_key = measure_of(market)
        if measure_key not in counts:
            counts[measure_key] = read_counts(conn, measure_key, since=FROM_FAMILY, until=until)
        rows = read_readings(conn, version=FAMILY, market=market, hours=HOURS_B, since=FROM_FAMILY, until=until)
        d, e = branch_d(market, from_readings(rows, spec, hours=HOURS_B, priority=priority, counts=counts[measure_key]), seed=seed)
        calibrated.extend(d)
        raw.extend(e)
    return report_counts(calibrated, raw, measured_at=until)


PASA_CALIBRATED: Final = "PASA (calibrada)"
PASA_RAW: Final = "PASA (sin ajuste)"


def final_verdict(calibrated: Verdict, raw: Verdict | None) -> str:
    """AD-B14's verdict of one market and line (pure): D's PASA first; E's only where D gave NO PASA."""
    if calibrated.verdict in (PASA, PENDIENTE):
        return PASA_CALIBRATED if calibrated.verdict == PASA else PENDIENTE
    if raw is None:
        return NO_PASA
    return PASA_RAW if raw.verdict == PASA else PENDIENTE if raw.verdict == PENDIENTE else NO_PASA


def _line_key(v: Verdict) -> str:
    return f"{v.market}@{v.line:g}"


def report_counts(calibrated: Sequence[Verdict], raw: Sequence[Verdict], *, measured_at: datetime) -> dict[str, Any]:
    """AD-B14's verdicts stamped with its protocol (pure): branch D, branch E and the one verdict of each market and line."""
    by_key = {_line_key(v): v for v in raw}
    return {"version": VERSION, "stamp": protocol.stamp(PROTOCOL_COUNTS), "measured_at": measured_at.isoformat(),
            "eval_from": EVAL_FROM.isoformat(), "window_days": WINDOW.days,
            "D": {_line_key(v): v.as_json() for v in calibrated},
            "E": {_line_key(v): v.as_json() for v in raw},
            "verdicts": {_line_key(v): final_verdict(v, by_key.get(_line_key(v))) for v in calibrated}}


def report(verdicts: Sequence[Verdict], *, measured_at: datetime, key: str = PROTOCOL) -> dict[str, Any]:
    """The verdicts stamped with the protocol (pure)."""
    return {"version": VERSION, "stamp": protocol.stamp(key), "measured_at": measured_at.isoformat(),
            "eval_from": EVAL_FROM.isoformat(), "window_days": WINDOW.days,
            "A": {v.key: v.as_json() for v in verdicts if v.branch == "A"},
            "B": {v.key: v.as_json() for v in verdicts if v.branch == "B"},
            "C": {v.key: v.as_json() for v in verdicts if v.branch == "C"},
            "verdicts": {f"{v.branch}:{v.key}": v.verdict for v in verdicts}}


__all__ = [
    "BRANCH_A",
    "BRANCH_B",
    "BRANCH_D",
    "EVAL_FROM",
    "FAMILY",
    "FORECAST",
    "FROM_FAMILY",
    "FROM_FORECAST",
    "HOURS_B",
    "INFORMATIVE",
    "L2",
    "MAX_VS_MARKET",
    "MEASURES",
    "MIN_TRAIN",
    "MIN_TRAIN_DAYS",
    "PASA_CALIBRATED",
    "PASA_RAW",
    "PROSPECTIVE_FROM",
    "PROTOCOL",
    "PROTOCOL_COUNTS",
    "PROTOCOL_IDENTITY",
    "PROTOCOL_MARKET",
    "SETTLE",
    "TRAIN_HOURS_A",
    "VERSION",
    "WINDOW",
    "Counts",
    "Fit",
    "Market",
    "MarketFit",
    "MarketPool",
    "Obs",
    "Pool",
    "Score",
    "Verdict",
    "apply",
    "apply_market",
    "base_rate",
    "branch_a",
    "branch_b",
    "branch_d",
    "cutoff_of",
    "final_verdict",
    "fit",
    "fit_logistic",
    "fit_logistic2",
    "fit_market",
    "from_market_readings",
    "from_noprice",
    "from_readings",
    "from_seal",
    "identity_a",
    "identity_b",
    "judge",
    "judge_identity",
    "judge_market",
    "measure",
    "measure_counts",
    "measure_identity",
    "measure_market",
    "measure_of",
    "read_counts",
    "read_market_readings",
    "read_readings",
    "report",
    "report_counts",
]
