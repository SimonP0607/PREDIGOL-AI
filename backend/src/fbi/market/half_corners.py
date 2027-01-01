"""The corners of ONE half from the corners of the match (IA-563, the owner's sixth axis). Pure: no database, no clock, no setting.

The family «corners of the match» (``fbi.families``) states the match's corners, and each side's, as an over-dispersed count (a negative
binomial NB2: a mean and a dispersion) and stores its ladder of half lines. Nothing it stores says how those corners fall between the two
halves, and no model of PrediGol's said it. This module adds the ONE number that was missing and that was measured:

    FIRST_HALF_SHARE - of the corners of a match, the share taken in its first half.

Measured on 26 Dec 2026 over the 47,033 matches of 95 competitions that have the corners of both halves (1 Jan 2024 to 25 Dec 2026,
``market.fixture_outcomes``): 47.24 %. Read as of each of the 54 weeks from 18 Dec 2025 - each reading with the matches finished before
it, 28,232 to 47,027 - it stayed between 47.24 % and 47.33 %. By half-year it went from 47.0 % to 47.7 % (the second half of each year
a little lower: other competitions are playing); the home side's is 47.5 % and the away side's 47.0 %. One share per competition, shrunk
towards the whole, predicts the first half's count no better than one for all (log loss 0.0004 better, standard error 0.0003), and one
share predicts it better than a half of the match (0.0033, standard error 0.0009). Given the corners of the match, those of its first
half vary 1.05 times what a coin with that share would give. So each corner of the match is taken in the first half with that
probability, and the half's count is the match's count thinned - which, for a negative binomial, is a negative binomial with the mean
scaled and the SAME dispersion.

``recover`` reads the mean and the dispersion back off the ladder the family stores (two unknowns, up to fifteen lines), and refuses when
the count it finds does not give back every stored line: the day the family states another kind of count, nothing is read here.

The level is the family's: measured on the 16,537 matches of its 12-month walk-forward that have both halves (18 Dec 2025 to 25 Dec
2026), the first half came out 1.4 points under at its central line (said 47.3 %, happened 48.7 % at over 4.5), and 2.3 under in the
last 60 days - the shortfall the family has on the match itself. With the family's level put right from its own last 28 days the gap
of the 12 months is at most 0.6 of a point on any line of either half: the share is not what misses.

A model of its own for the corners of a half (the families' library fitted on the corners of that half alone, 15,400 matches of the
same 12 months) was measured beside it: it says the totals no better (log loss of the first half's count 0.0001 better, standard error
0.0008; of the second half's 0.0013 worse) and each side's corners worse (0.0015 to 0.0026 at the central lines, standard error
0.0007): a half holds half the corners, so a model of one half learns each team from half the evidence.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

VERSION: Final = "half-corners-v1"
FIRST_HALF_SHARE: Final = 0.4725
"""Measured, not assumed (the module's docstring). A new measurement that leaves it is a new version, never an edit."""
SHARE: Final[Mapping[str, float]] = {"1H": FIRST_HALF_SHARE, "2H": 1.0 - FIRST_HALF_SHARE}

PHI_FLOOR: Final = 2e-3
"""Below this dispersion the count is a Poisson (``fbi.families.counts.PHI_FLOOR``; a test holds the two equal)."""
PHI_CEILING: Final = 4.0
MAX_CELLS: Final = 60
"""The counts that are added up (``2 * fbi.families.counts.MAX_COUNT``, what the family adds for a total)."""
MIN_LINES: Final = 4
"""Stored lines needed to read a mean and a dispersion AND to check them: with fewer the fit proves nothing."""
TOLERANCE: Final = 5.5e-3
"""How far the count that is found may sit from any stored line. A negative binomial comes back from its six decimals to a millionth, but the
newest rows of a ladder are not always of one pass: a line is written again when it has moved by half a point
(``fbi.forecasting.match_forecast.MATERIAL_CHANGE``) and its neighbours stay. Hours after the first pass 62 of the 1,776 ladders of the
next four days held lines of two of them, and with 2e-4 none of those was read (26-dec-2026). Another kind of count sits further off."""
DRIFT: Final = 0.005
"""How far a new measurement of the share may sit from ``FIRST_HALF_SHARE`` before it is called a drift: half a point. Between the 54
weekly readings of the first measurement it moved 0.1 of a point, and a half-year on its own sits within 0.5 of it; half a point is
0.05 of a corner in a half of a match of ten. Measure a whole year: a few months lean with the competitions that are playing."""
MIN_MATCHES: Final = 2000
"""Matches with the corners of both halves a measurement needs to be compared with the constant: fewer say too little (at 2,000 the
share is known to a third of a point)."""
_MEAN_CEILING: Final = 60.0
_GRID: Final = 24
_STEPS: Final = 44


def cells(mean: float, phi: float) -> list[float]:
    """P(count = k) for k = 0..MAX_CELLS of an NB2 count, normalised (``fbi.families.counts.nb_pmf`` without the arrays)."""
    if not mean > 0.0:
        raise ValueError(f"the mean of a count must be positive, got {mean!r}")
    if phi < 0.0:
        raise ValueError("the dispersion cannot be negative")
    if phi < PHI_FLOOR:
        out = [math.exp(-mean)]
        for k in range(MAX_CELLS):
            out.append(out[-1] * mean / (k + 1))
    else:
        r = 1.0 / phi
        step = mean / (r + mean)
        out = [math.exp(r * math.log(r / (r + mean)))]
        for k in range(MAX_CELLS):
            out.append(out[-1] * (k + r) / (k + 1) * step)
    total = sum(out)
    return [c / total for c in out]


def over(pmf: list[float], line: Decimal | float) -> float:
    """P(count > line)."""
    return sum(pmf[math.floor(float(line)) + 1:])


def _mean_for(phi: float, line: Decimal, target: float) -> float:
    """The mean at which a count of this dispersion passes ``line`` with probability ``target`` (it grows with the mean)."""
    low, high = 1e-3, _MEAN_CEILING
    for _ in range(_STEPS):
        mid = (low + high) / 2.0
        if over(cells(mid, phi), line) < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def recover(stated: Mapping[Decimal, float]) -> tuple[float, float] | None:
    """The mean and the dispersion of the NB2 count whose chances of passing each half line are ``stated``; None when the lines are too
    few or no such count gives every one of them back within ``TOLERANCE``.

    The mean is read off the line nearest to an even chance. In a ladder of two passes that line may be the one that sits off, by up to half a
    point, and the others then sit off by up to a whole one (IA-708: West Brom - Stoke City of 1 Jan 2027 had no «más córners», nor its handicap,
    for eleven hours, with a pick on it): when it gives no count, the mean is the one that leaves every line the least far off."""
    lines = sorted(ln for ln, p in stated.items() if 0.0 < p < 1.0)
    if len(lines) < MIN_LINES:
        return None
    central = min(lines, key=lambda ln: abs(stated[ln] - 0.5))

    def gaps(mean: float, phi: float) -> list[float]:
        pmf = cells(mean, phi)
        return [over(pmf, ln) - stated[ln] for ln in lines]

    def off_the_central_line(phi: float) -> tuple[float, float, float]:
        mean = _mean_for(phi, central, stated[central])
        found = gaps(mean, phi)
        return sum(g * g for g in found), max(abs(g) for g in found), mean

    def off_every_line(phi: float) -> tuple[float, float, float]:
        low, high = 1e-3, _MEAN_CEILING
        for _ in range(_STEPS):  # every gap grows with the mean: the least far off is where the largest and the smallest balance
            mid = (low + high) / 2.0
            found = gaps(mid, phi)
            low, high = (mid, high) if max(found) + min(found) < 0.0 else (low, mid)
        mean = (low + high) / 2.0
        worst = max(abs(g) for g in gaps(mean, phi))
        return worst, worst, mean

    for miss in (off_the_central_line, off_every_line):
        mean, phi, worst = _least(miss)
        if worst <= TOLERANCE:
            return mean, phi
    return None


def _least(miss: Callable[[float], tuple[float, float, float]]) -> tuple[float, float, float]:
    """The mean, the dispersion and the worst line of the count that misses least. ``miss``: of a dispersion, how much is missed, its worst line and its mean."""
    grid = [0.0] + [PHI_FLOOR * (PHI_CEILING / PHI_FLOOR) ** (i / (_GRID - 1)) for i in range(_GRID)]
    scored = [miss(phi)[0] for phi in grid]
    best = min(range(len(grid)), key=scored.__getitem__)
    low, high = grid[max(0, best - 1)], grid[min(len(grid) - 1, best + 1)]
    ratio = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = high - ratio * (high - low), low + ratio * (high - low)
    fa, fb = miss(a)[0], miss(b)[0]
    for _ in range(_STEPS):
        if fa <= fb:
            high, b, fb = b, a, fa
            a = high - ratio * (high - low)
            fa = miss(a)[0]
        else:
            low, a, fa = a, b, fb
            b = low + ratio * (high - low)
            fb = miss(b)[0]
    found = min(((low + high) / 2.0, grid[best]), key=lambda phi: miss(phi)[0])
    _, worst, mean = miss(found)
    return mean, found, worst


def of_half(mean: float, phi: float, period: str) -> list[float]:
    """The distribution of the corners of one half of a match whose corners are an NB2 count: the same dispersion, the mean scaled by
    the share of the half."""
    return cells(SHARE[period] * mean, phi)


@dataclass(frozen=True, slots=True)
class Measurement:
    """The share measured again on matches whose corners of both halves are known."""

    matches: int
    share: float | None
    """Of the corners of those matches, the part taken in the first half."""
    home: float | None
    away: float | None
    spread: float | None
    """The variance of the first half's corners given the match's, over the one a coin with that share would give (1 = the model)."""

    @property
    def enough(self) -> bool:
        return self.matches >= MIN_MATCHES and self.share is not None

    @property
    def drift(self) -> bool:
        """The share has left ``FIRST_HALF_SHARE`` by more than ``DRIFT``, on enough matches to say so: a new version is due."""
        return self.enough and self.share is not None and abs(self.share - FIRST_HALF_SHARE) > DRIFT


def measure(matches: Iterable[tuple[int, int, int, int]]) -> Measurement:
    """What the matches say: each is (home corners of the first half, away of the first, home of the second, away of the second), the
    four known. Nothing here reads a database: ``scripts.ia_half_corners`` does, read only."""
    n = first = home_first = home_all = away_first = away_all = 0
    rows: list[tuple[int, int]] = []
    for h1, a1, h2, a2 in matches:
        n += 1
        first += h1 + a1
        home_first, home_all = home_first + h1, home_all + h1 + h2
        away_first, away_all = away_first + a1, away_all + a1 + a2
        rows.append((h1 + a1, h1 + a1 + h2 + a2))
    every = home_all + away_all
    if not every:
        return Measurement(n, None, None, None, None)
    share = first / every
    around = sum((c1 - share * total) ** 2 for c1, total in rows)
    coin = share * (1.0 - share) * every
    return Measurement(n, share, home_first / home_all if home_all else None, away_first / away_all if away_all else None,
                       around / coin if coin > 0 else None)


__all__ = ["DRIFT", "FIRST_HALF_SHARE", "MAX_CELLS", "MIN_LINES", "MIN_MATCHES", "PHI_CEILING", "PHI_FLOOR", "SHARE", "TOLERANCE",
           "VERSION", "Measurement", "cells", "measure", "of_half", "over", "recover"]
