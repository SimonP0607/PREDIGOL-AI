"""The bets on the goals of ONE half from the mean goals of each side (IA-562, the owner's sixth axis): the Asian handicap and odd/even.
Pure: nothing here reads a database, a clock or a setting.

The family «goals by half» (``fbi.families``) states each side's goals in a half as a Poisson count, the two sides independent given the
strengths of the teams, and stores the chance that each side scores in it (its line 0.5). A Poisson count has no goal with probability
exp(-mean), so that one stored line gives the mean back, and the two means give every bet of the half. The family itself does not store
the handicap (one line per outcome, which the forecast table has no column for) nor odd/even; the sheet of a match reads them here.

This is the arithmetic of ``fbi.families.derive`` on two Poisson counts, written again because the sheet lives where the families'
package cannot be imported without closing a loop of packages (``tests/unit/test_architecture.py``); ``tests/unit/test_half_markets_ia562.py``
holds the two equal, line by line, and fails the day the family stops stating a Poisson count.
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Final

POISSON: Final = True
"""The family of the goals of a half states a Poisson count for each side (``families.forecast.SPECS``: not over-dispersed). The test
named above reads the family and fails if that changes: then nothing may be read this way."""
QUARTER: Final = Decimal("0.25")
MAX_GOALS: Final = 20
"""The goals of one side in a half that are added up: past them a mean of 4 leaves less than a millionth."""


def mean_of(scores: float) -> float | None:
    """The mean of a Poisson count from the chance that it is at least one; None when that chance is not a probability strictly
    between 0 and 1 (nothing can be read off a certainty)."""
    return -math.log(1.0 - scores) if 0.0 < scores < 1.0 else None


def _poisson(mean: float) -> list[float]:
    cells = [math.exp(-mean)]
    for k in range(1, MAX_GOALS + 1):
        cells.append(cells[-1] * mean / k)
    total = sum(cells)
    return [c / total for c in cells]


def handicap(home_mean: float, away_mean: float, line: Decimal) -> tuple[float, float, float]:
    """The home side with ``line`` goals added against the away side, over the half: the share of the stake that wins, the share that
    is returned and the share that loses. A quarter line is half the stake on each of its two neighbours."""
    home, away = _poisson(home_mean), _poisson(away_mean)
    legs = (line - QUARTER, line + QUARTER) if (line * 4) % 2 != 0 else (line,)
    win = push = 0.0
    for leg in legs:
        add = float(leg)
        for h, ph in enumerate(home):
            for a, pa in enumerate(away):
                ahead = h - a + add
                if ahead > 0:
                    win += ph * pa
                elif ahead == 0:
                    push += ph * pa
    win, push = win / len(legs), push / len(legs)
    return win, push, max(0.0, 1.0 - win - push)


def odd(home_mean: float, away_mean: float) -> float:
    """P(an odd number of goals in the half): the total of two independent Poisson counts is one of their summed means."""
    return (1.0 - math.exp(-2.0 * (home_mean + away_mean))) / 2.0


__all__ = ["MAX_GOALS", "POISSON", "handicap", "mean_of", "odd"]
