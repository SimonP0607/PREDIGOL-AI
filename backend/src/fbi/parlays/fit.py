"""The combination that reaches the odds asked for losing as little as possible (IA-726, ``fit-v1``; the owner's tenth axis). Pure: no football here, only numbers.

WHAT A PARLAY COSTS. A selection that pays ``o`` and comes in with chance ``q`` keeps ``o x q`` of every unit: 0.97 loses 3 of 100. Several of distinct matches keep the product. So of all the
ways of reaching one total, the one most likely to come in is the one whose selections keep most - and each selection more costs its own share again. Measured on 71 days already played
(127,595 selections, 24-oct-2026 to 1-ene-2027): what a price promises against the houses is what it gives (said -3.9, gave -3.7; said -0.9, gave -0.5), in every band of price.

HOW IT IS FOUND. One option at most of each group (a match, or something built of one), a total between two limits, a number of selections between two: a knapsack over the logarithm of the
odds, solved whole and not by taking the best one each time. A total is kept to a hundredth of its logarithm while it is looked for, and told with its own odds.

WHAT IS NOT REWARDED. An option that seems to pay more than it is worth counts as paying exactly its worth (``CAP``): looking for the ones that seem to pay more is looking for a house's
mistake, or for a price already gone.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

VERSION: Final = "fit-v1"
STEP: Final = 0.01
"""The logarithm of the odds is looked at in steps of a hundredth: one per cent of the price."""
CAP: Final = 0.0


@dataclass(frozen=True, slots=True)
class Option:
    """Something a group can put in the parlay."""

    odds: float
    keeps: float
    """What is left of a unit staked on it alone: its odds by how likely it is."""
    legs: int = 1
    """How many selections it is made of: two things of one match sold as one are two."""
    liked: float = 0.0
    """What it gives up to be there instead of another, in hundredths of a unit: how a selection with reasons behind it goes ahead of one without them at the same price."""


@dataclass(frozen=True, slots=True)
class Fit:
    picks: tuple[tuple[int, int], ...]
    """(group, option of the group), in the order of the groups."""
    odds: float
    keeps: float
    legs: int


def _worth(x: Option) -> float:
    return min(math.log(x.keeps), CAP) - x.liked / 100


def fit(groups: Sequence[Sequence[Option]], *, low: float, high: float, least: int = 2, most: int = 20) -> Fit | None:
    """The combination with a total from ``low`` to ``high`` and from ``least`` to ``most`` selections that keeps most; None when there is none."""
    if not (1.0 < low <= high) or not (1 <= least <= most):
        raise ValueError(f"a total above 1 and a number of selections, not {low}-{high} and {least}-{most}")
    size = math.ceil(math.log(high) / STEP) + 1
    first = max(0, math.floor(math.log(low) / STEP))
    best = np.full((most + 1, size), -np.inf)
    best[0, 0] = 0.0
    behind: list[np.ndarray] = []
    for group in groups:
        now, who = best.copy(), np.full(best.shape, -1, dtype=np.int32)
        for i, x in enumerate(group):
            step = round(math.log(x.odds) / STEP) if x.odds > 1 and x.keeps > 0 else 0
            if step <= 0 or step >= size or x.legs > most:
                continue
            asked = np.full(best.shape, -np.inf)
            asked[x.legs:, step:] = best[:most + 1 - x.legs, :size - step] + _worth(x)
            better = asked > now + 1e-12
            now[better], who[better] = asked[better], i
        behind.append(who)
        best = now
    # of the totals inside the limits, the one that keeps most; a total is checked with its own odds, not with the steps it was looked for with
    ends = [(float(best[k, b]), k, b) for k in range(least, most + 1) for b in range(first, size) if np.isfinite(best[k, b])]
    for _, k, b in sorted(ends, key=lambda e: (-round(e[0], 9), e[1], e[2])):
        picks = _trace(groups, behind, k, b)
        odds = math.prod(groups[g][i].odds for g, i in picks)
        if low - 1e-9 <= odds <= high + 1e-9:
            return Fit(tuple(picks), odds, math.prod(groups[g][i].keeps for g, i in picks), sum(groups[g][i].legs for g, i in picks))
    return None


def _trace(groups: Sequence[Sequence[Option]], behind: Sequence[np.ndarray], k: int, b: int) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for g in range(len(groups) - 1, -1, -1):
        i = int(behind[g][k, b])
        if i >= 0:
            out.append((g, i))
            x = groups[g][i]
            k, b = k - x.legs, b - round(math.log(x.odds) / STEP)
    return out[::-1]


__all__ = ["CAP", "STEP", "VERSION", "Fit", "Option", "fit"]
