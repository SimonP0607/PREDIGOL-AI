"""The difference between the two sides' counts of a match - the corners, the cards - from the distribution of each side's own (IA-577). Pure.

A handicap of corners asks how many more one side takes than the other. The families state the count of each side on its own, and the two do not
go their own way: the side that dominates takes the corners the other does not, and a rough match has more cards for both. Taken as if they did,
a difference of four corners or more was said less often than it happens (17.8 % and 20.3 %) and one of two cards more often (18.1 % and 15.7 %).

How much the two go together is one number per count, measured on the matches already played (``fbi.market.reader_lines``: ``Gate.together``), and
how much likelier than that both end with the same count is another (``Gate.level``). Who takes more is read off that same difference (IA-629), so it
and the handicaps are one account: until then it was read off the two counts as if they went their own way, and of the cards it said a draw 1.5 points
less often than it happens, which left every handicap of cards without a figure.
The pair is Farlie, Gumbel and Morgenstern's:

    P(home = i, away = j) = h(i) a(j) (1 + t u(i) v(j))

with u and v how far each count is from the middle of its own distribution: from -1 to 1 and nought on average, so each side's count stays exactly
as it was stated whatever ``t`` is. Below nought, the more one side takes the fewer the other; above, both many or both few; ``t`` is between -1
and 1. Every function takes one match per row.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]

TINY: Final = 1e-12


def middle(pmf: Array) -> Array:
    """How far each count is from the middle of its distribution: nought on average, near -1 for the fewest and near 1 for the most."""
    upto = np.cumsum(pmf, axis=1)
    return 2.0 * upto - pmf - 1.0


def _across(home: Array, away: Array) -> Array:
    """Sum over the pairs with the same difference, from -(size - 1) to size - 1."""
    size = home.shape[1]
    out = np.empty((home.shape[0], 2 * size - 1))
    for d in range(-size + 1, size):
        out[:, d + size - 1] = (home[:, max(0, d):size + min(0, d)] * away[:, max(0, -d):size - max(0, d)]).sum(axis=1)
    return out


def apart_and_together(home: Array, away: Array) -> tuple[Array, Array]:
    """The distribution of home - away when the two go their own way, and what one unit of ``t`` adds to it. Two distributions of the same size."""
    if home.shape != away.shape:
        raise ValueError(f"the two sides' distributions are of different sizes: {home.shape} and {away.shape}")
    h, a = home / home.sum(axis=1, keepdims=True), away / away.sum(axis=1, keepdims=True)
    return _across(h, a), _across(h * middle(h), a * middle(a))


def told(apart: Array, more: Array, together: float | Array = 0.0, level: float | Array = 0.0) -> Array:
    """The difference as it is said: the two counts going together as ``together`` says and the same count of both ``exp(level)`` times as likely as
    that makes it. One number of each for every match, or one per match."""
    out = np.maximum(apart + np.reshape(np.asarray(together, dtype=np.float64), (-1, 1)) * more, 0.0)
    out[:, out.shape[1] // 2] *= np.exp(np.asarray(level, dtype=np.float64))
    return np.asarray(out / out.sum(axis=1, keepdims=True), dtype=np.float64)


def result(margin: Array) -> tuple[Array, Array, Array]:
    """Who takes more, one row per match: (the home side, the same, the visitors)."""
    level = margin.shape[1] // 2
    return margin[:, level + 1:].sum(axis=1), margin[:, level], margin[:, :level].sum(axis=1)


def as_told(margin: Array, home: Array, draw: Array, away: Array) -> Array:
    """The same difference saying who takes more as it is told elsewhere (a line the owner signed): each of the three parts - the home side's, level, the visitors' - scaled to
    its figure, one per match. A handicap of half a corner is then the very result of the corners."""
    level = margin.shape[1] // 2
    out = margin.copy()
    for part, said in ((slice(level + 1, None), home), (slice(level, level + 1), draw), (slice(None, level), away)):
        out[:, part] *= (said / np.maximum(margin[:, part].sum(axis=1), TINY))[:, None]
    return out


__all__ = ["apart_and_together", "as_told", "middle", "result", "told"]
