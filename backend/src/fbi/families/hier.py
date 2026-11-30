"""The level and the dispersion of the cards of a league, shrunk towards its type of competition (plan RP-9.4 and RP-3.3, ``hier-cards-v1``).

The cards model of today (``fbi.families.forecast``, ``cards_lines_ft``) fits every league alone - its level is only its own - and states one
dispersion for all of them. Section 8 of the restructuring plan puts those two parameters on a ladder (league -> type of competition -> global):
a league keeps its own figure as far as it is precise and borrows from the leagues of its type as far as it is not. This module is that
borrowing, and nothing else: the strengths of the teams and the multiplier of the referee are untouched.

HOW MUCH A LEAGUE BORROWS is not a constant chosen by hand. It is the standard rule of a hierarchical model with two levels (empirical Bayes
with the method-of-moments estimate of DerSimonian and Laird): with the leagues of a type, each with its estimate and the variance of that
estimate, ``pool`` measures how much they REALLY differ once the noise of each one is taken out (``between``), and a league weighs its own
estimate by ``between / (between + its own variance)``. A league with many matches hardly moves; one with few goes to its type; if the leagues
of a type differ by nothing but noise, all of them take the value of the type. A type with fewer than ``MIN_TYPE_LEAGUES`` leagues that have an
estimate is not a group: its leagues borrow from all the leagues together.

THE TWO PARAMETERS:

* the LEVEL (``level_factors``): the logarithm of the league's mean of cards a match, with the time decay of the model; its variance is the
  league's own (the decayed variance of its matches over its effective sample). What comes out is a FACTOR, the shrunk level over the league's
  own, which scales both means of a match - as the multiplier of the referee does;
* the DISPERSION (``league_dispersions``): the negative-binomial dispersion the engine measures today for all the leagues together, measured for
  each league on its own out-of-sample predictions. The value of a group is that same measure of today on all the predictions of the group
  together, and the variance of a league's estimate is the inverse of the information its predictions hold about the dispersion, read at the
  value of its group: the variance the estimate has if the league is like its group, so that the noise of a league's own figure does not decide
  how much that figure is believed. (A mean of the leagues' estimates would come out high as the value of the group, because an estimate cannot
  go below zero; with leagues that do not differ, every league is stated exactly the figure of today.) A league with fewer than
  ``MIN_DISPERSION_ROWS`` predictions has no estimate and takes the value of its type.

It is pure: numbers in, numbers out; no database, no clock. It is read only by the experiment EXP-E4 (``fbi.families.exp_e4``): nothing here
states a forecast, a price or a pick, and the cards model of today does not read it.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.special import gammaln

from fbi.families.counts import MAX_COUNT, PHI_CEILING, PHI_FLOOR, fit_dispersion
from fbi.families.fit import DAY, Dispersion, Match

VERSION: Final = "hier-cards-v1"
LEVEL: Final = "S1"
DISPERSION: Final = "S2"
BOTH: Final = "S3"
SPECS: Final = (LEVEL, DISPERSION, BOTH)
"""The three specifications, in the order of how little each changes the model of today: the level of the league shrunk towards its type (S1),
its dispersion (S2), both (S3)."""
WITH_LEVEL: Final = frozenset({LEVEL, BOTH})
WITH_DISPERSION: Final = frozenset({DISPERSION, BOTH})
MIN_TYPE_LEAGUES: Final = 3
"""A type of competition is a group of its own with this many leagues that have an estimate; with fewer, its leagues borrow from all the leagues."""
MIN_DISPERSION_ROWS: Final = 30
"""A league with fewer out-of-sample predictions than this in the window has no dispersion of its own: it takes the value of its type."""
STEP: Final = 0.05
"""The relative step of the numerical score of the dispersion (``information``)."""

Estimate = tuple[float, float]
"""A figure of a league and the variance of that figure."""


@dataclass(frozen=True, slots=True)
class Group:
    """What the leagues of a group say together: the value of the group, how much its leagues really differ (a variance), and how many they are."""

    centre: float
    between: float
    members: int

    def weight(self, variance: float) -> float:
        """How much a league with that variance weighs its own estimate (0: it takes the value of the group; 1: it keeps its own)."""
        return self.between / (self.between + variance) if self.between > 0.0 else 0.0

    def shrunk(self, estimate: Estimate) -> float:
        value, variance = estimate
        return self.centre + self.weight(variance) * (value - self.centre)


def usable(estimate: Estimate) -> bool:
    value, variance = estimate
    return math.isfinite(value) and math.isfinite(variance) and variance > 0.0


def pool(estimates: Sequence[Estimate]) -> Group:
    """The group of those estimates (DerSimonian-Laird). ``between`` is the method-of-moments estimate of the variance of the true values, zero when the
    estimates differ by no more than their own noise; ``centre`` is their mean weighted by the precision each one has inside that group."""
    if not estimates or not all(usable(e) for e in estimates):
        raise ValueError("a group needs estimates with a positive, finite variance")
    values = np.array([e[0] for e in estimates], dtype=np.float64)
    variances = np.array([e[1] for e in estimates], dtype=np.float64)
    k = values.size
    w = 1.0 / variances
    fixed = float((w * values).sum() / w.sum())
    between = 0.0
    if k > 1:
        q = float((w * (values - fixed) ** 2).sum())
        scale = float(w.sum() - (w * w).sum() / w.sum())
        between = max(0.0, (q - (k - 1)) / scale) if scale > 0.0 else 0.0
    inside = 1.0 / (variances + between)
    return Group(float((inside * values).sum() / inside.sum()), between, k)


def grouping(have: Iterable[int], types: Mapping[int, str]) -> tuple[dict[str, list[int]], list[int]]:
    """The groups of the leagues that have an estimate: every type of competition with ``MIN_TYPE_LEAGUES`` of them or more, and all of them together
    (the group of the leagues whose type is not one)."""
    everyone = sorted(set(have))
    kinds: dict[str, list[int]] = {}
    for c in everyone:
        if c in types:
            kinds.setdefault(types[c], []).append(c)
    return {kind: leagues for kind, leagues in sorted(kinds.items()) if len(leagues) >= MIN_TYPE_LEAGUES}, everyone


def by_type(estimates: Mapping[int, Estimate], types: Mapping[int, str], members: Iterable[int]) -> dict[int, float]:
    """The value of every league of ``members``: its own estimate shrunk towards the group of its type (``MIN_TYPE_LEAGUES`` leagues with an estimate
    or more) or, when its type is not a group, towards all the leagues with an estimate; a league without an estimate takes the value of its group.
    Empty when not even all the leagues together are a group: the caller then keeps what the model of today says."""
    clean = {c: e for c, e in estimates.items() if usable(e)}
    kinds, everyone = grouping(clean, types)
    if len(everyone) < MIN_TYPE_LEAGUES:
        return {}
    whole = pool([clean[c] for c in everyone])
    groups = {kind: pool([clean[c] for c in leagues]) for kind, leagues in kinds.items()}
    out: dict[int, float] = {}
    for c in members:
        group = groups.get(types.get(c, ""), whole)
        out[c] = group.shrunk(clean[c]) if c in clean else group.centre
    return out


# ── the level ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def level_estimate(train: Sequence[Match], *, at: datetime, xi: float) -> Estimate | None:
    """The logarithm of the league's mean of cards a match over ``train`` (the matches the fit knows), with the time decay of the model, and the
    variance of that logarithm: the decayed variance of the totals over the effective sample (delta method). ``None`` when it cannot be said."""
    if len(train) < 2:
        return None
    w = np.array([math.exp(-xi * max(0.0, (at - m.kickoff_at).total_seconds() / DAY)) for m in train], dtype=np.float64)
    y = np.array([m.home + m.away for m in train], dtype=np.float64)
    total = float(w.sum())
    mean = float((w * y).sum() / total)
    effective = total * total / float((w * w).sum())
    if mean <= 0.0 or effective <= 1.0:
        return None
    variance = float((w * (y - mean) ** 2).sum() / total) * effective / (effective - 1.0)
    estimate = (math.log(mean), variance / (effective * mean * mean))
    return estimate if usable(estimate) else None


def level_factors(trains: Mapping[int, Sequence[Match]], types: Mapping[int, str], *, at: datetime, xi: float) -> dict[int, float]:
    """The factor of every league that has a level: its level shrunk towards its type, over its own. It scales both means of a match of the league.
    A league that is not in the answer keeps its means as they are."""
    estimates = {c: e for c in sorted(trains) if (e := level_estimate(trains[c], at=at, xi=xi)) is not None}
    values = by_type(estimates, types, estimates)
    return {c: math.exp(values[c] - estimates[c][0]) for c in values}


# ── the dispersion ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Oos:
    """The out-of-sample predictions of a league in the window of the dispersion: what happened and the means that were stated."""

    y_home: NDArray[np.float64]
    y_away: NDArray[np.float64]
    mu_home: NDArray[np.float64]
    mu_away: NDArray[np.float64]

    def __len__(self) -> int:
        return int(self.y_home.size)

    def scaled(self, factor: float) -> Oos:
        """The same predictions with both means scaled (the level factor the league had when they were made)."""
        return self if factor == 1.0 else Oos(self.y_home, self.y_away, self.mu_home * factor, self.mu_away * factor)

    def counts(self) -> dict[str, tuple[NDArray[np.float64], NDArray[np.float64]]]:
        return {"home": (self.y_home, self.mu_home), "away": (self.y_away, self.mu_away),
                "total": (self.y_home + self.y_away, self.mu_home + self.mu_away)}


def oos(y_home: ArrayLike, y_away: ArrayLike, mu_home: ArrayLike, mu_away: ArrayLike) -> Oos:
    return Oos(np.asarray(y_home, dtype=np.float64), np.asarray(y_away, dtype=np.float64), np.asarray(mu_home, dtype=np.float64),
               np.asarray(mu_away, dtype=np.float64))


def _log_pmf(mu: NDArray[np.float64], phi: float, kmax: int) -> NDArray[np.float64]:
    """log P(X = k) of the negative binomial (NB2) for every mean (rows) and k = 0..kmax (columns)."""
    k = np.arange(kmax + 1, dtype=np.float64)[None, :]
    m = mu[:, None]
    r = 1.0 / phi
    return np.asarray(gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) + r * np.log(r / (r + m)) + k * np.log(m / (r + m)), dtype=np.float64)


def information(mu: NDArray[np.float64], phi: float, kmax: int = 2 * MAX_COUNT) -> float:
    """The information that counts with those means hold about the dispersion ``phi`` (the expected square of its score, by a central difference):
    its inverse is the variance of the dispersion measured on them. Never negative."""
    if phi <= 0.0 or mu.size == 0:
        raise ValueError("the information of a dispersion needs a positive dispersion and at least one mean")
    h = STEP * phi
    means = np.maximum(mu, 1e-9)
    score = (_log_pmf(means, phi + h, kmax) - _log_pmf(means, phi - h, kmax)) / (2.0 * h)
    return float((np.exp(_log_pmf(means, phi, kmax)) * score * score).sum())


def _stated(phi: float) -> float:
    """A dispersion as the engine states it: zero below the floor (the count is Poisson for every practical purpose), never above the ceiling."""
    return 0.0 if phi < PHI_FLOOR else min(phi, PHI_CEILING)


Counts = tuple[NDArray[np.float64], NDArray[np.float64]]
"""What happened and the means that were stated, for one count of the matches of a league."""


def _within(leagues: Sequence[int], counts: Mapping[int, Counts], own: Mapping[int, float]) -> tuple[Group, dict[int, Estimate]]:
    """The group of those leagues for one count. Its value is the dispersion measured as the engine measures it today, on all the predictions of the
    group together; the estimate of each league is its own dispersion with the variance it has at that value; how much the leagues really differ
    comes from those estimates (``pool``). With leagues that do not differ, every league is therefore stated exactly the figure of today."""
    value = fit_dispersion(np.concatenate([counts[c][0] for c in leagues]), np.concatenate([counts[c][1] for c in leagues]))
    estimates: dict[int, Estimate] = {}
    for c in leagues:
        held = information(counts[c][1], max(value, PHI_FLOOR))
        if held > 0.0 and usable((own[c], 1.0 / held)):
            estimates[c] = (own[c], 1.0 / held)
    between = pool([estimates[c] for c in sorted(estimates)]).between if estimates else 0.0
    return Group(value, between, len(estimates)), estimates


def dispersion_values(counts: Mapping[int, Counts], types: Mapping[int, str], members: Iterable[int]) -> dict[int, float]:
    """The dispersion of one count for every league of ``members``, from the leagues that have predictions enough (``counts``): its own (the engine's
    maximum likelihood given the means that were stated, ``counts.fit_dispersion``) shrunk towards its type, or the value of its type when it has
    none. Empty when the leagues with an estimate are not even one group."""
    kinds, everyone = grouping(counts, types)
    if len(everyone) < MIN_TYPE_LEAGUES:
        return {}
    own = {c: fit_dispersion(*counts[c]) for c in everyone}
    whole = _within(everyone, counts, own)
    groups = {kind: _within(leagues, counts, own) for kind, leagues in kinds.items()}
    out: dict[int, float] = {}
    for c in members:
        group, estimates = groups.get(types.get(c, ""), whole)
        out[c] = group.shrunk(estimates[c]) if c in estimates else group.centre
    return out


def league_dispersions(rows: Mapping[int, Oos], types: Mapping[int, str], members: Iterable[int]) -> dict[int, Dispersion]:
    """The dispersion of the home side, the away side and the total for every league of ``members``: its own (when it has ``MIN_DISPERSION_ROWS``
    predictions) shrunk towards its type. A league that is not in the answer keeps the dispersion of today."""
    wanted = sorted(set(members))
    enough = {c: rows[c].counts() for c in sorted(rows) if len(rows[c]) >= MIN_DISPERSION_ROWS}
    parts = {name: dispersion_values({c: found[name] for c, found in enough.items()}, types, wanted) for name in ("home", "away", "total")}
    return {c: Dispersion(_stated(parts["home"][c]), _stated(parts["away"][c]), _stated(parts["total"][c]))
            for c in wanted if all(c in parts[name] for name in parts)}


__all__ = ["BOTH", "DISPERSION", "LEVEL", "MIN_DISPERSION_ROWS", "MIN_TYPE_LEAGUES", "SPECS", "VERSION", "WITH_DISPERSION", "WITH_LEVEL", "Counts", "Estimate",
           "Group", "Oos", "by_type", "dispersion_values", "grouping", "information", "league_dispersions", "level_estimate", "level_factors", "oos", "pool",
           "usable"]
