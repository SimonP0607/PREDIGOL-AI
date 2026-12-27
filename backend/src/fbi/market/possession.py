"""How much of the ball each side of a match will have (sixth axis, IA-581, ``possession-v1``). Pure: no database, no clock, no setting.

The owner's list of what he wants a probability of (25-dec-2026) has the possession, «calcular la probabilidad de todo», with a price or without one.
No house of ours prices it and no rule settles it: it is said in the owner's sheet of a match (``fbi.api.services.market_sheet``), beside the markets,
and nothing else reads it.

THE STATEMENT. Within a competition, on the scale of the logarithm of the odds (a share cannot leave 0 and 100): the home side's share is the ground plus
what the home side keeps the ball more than the average less what the away side does. The strengths are the ridge regression of the matches of the last
``HISTORY_DAYS``, the newer counting for more (``DECAY`` a day), held to nought by ``RIDGE``; around the mean, a normal whose width depends on how many
matches the team seen least has (``SPREAD``). ``DECAY``, ``RIDGE`` and ``SPREAD`` were chosen on the six months before the year they were judged on.

MEASURED on 21,759 matches of the twelve months to 25 Dec 2026, each said with what was known at the start of its week: said and seen go together 0.60;
every half line from 29.5 to 71.5 is within ``ERROR`` of what happened, over the year, and within 1.8 points in its last sixty days; which side has more
of the ball is told right 70.5 % of the times (the home side has it in 54.3 %).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

import numpy as np

VERSION: Final = "possession-v1"
HISTORY_DAYS: Final = 540
DECAY: Final = 0.006
RIDGE: Final = 1.0
MIN_MATCHES: Final = 30
"""The matches of a competition, with the possession of both sides, it takes to say anything of it."""
MIN_TEAM: Final = 1
KNOWN_AFTER: Final = timedelta(hours=3)
SPREAD: Final[tuple[tuple[int, float], ...]] = ((4, 0.459), (8, 0.382), (15, 0.358), (10**9, 0.360))
"""(fewer matches seen than, width): on the scale of the statement, by the team of the two that has been seen least."""
ERROR: Final = 0.010
MEASURED_ON: Final = 21759
LINES: Final = tuple(n + 0.5 for n in range(29, 72))
"""The half lines that were measured."""
SAID: Final = (5.0, 95.0)
"""A possession outside these is a mistake of the source, not a match."""


@dataclass(frozen=True, slots=True)
class Shared:
    """A finished match: the share of the ball of its home side, in points of a hundred."""

    kickoff_at: datetime
    home_id: int
    away_id: int
    home_share: float


@dataclass(frozen=True, slots=True)
class Ball:
    """The share of the home side in one match, as a normal on the scale of the logarithm of the odds."""

    mean: float
    width: float
    seen: int
    """Matches of the team seen least."""

    @property
    def expected(self) -> float:
        """The share in the middle: as often over it as under it."""
        return 100.0 / (1.0 + math.exp(-self.mean))

    def over(self, line: float) -> float:
        """The chance that the home side has more than ``line`` points of a hundred."""
        x = line / 100.0
        return 0.5 * math.erfc((math.log(x / (1.0 - x)) - self.mean) / (self.width * math.sqrt(2.0)))

    def between(self, chance: float = 0.8) -> tuple[float, float]:
        """The shares between which it falls with this chance, as many times under as over."""
        low, high = 0.0, 10.0
        for _ in range(60):
            mid = (low + high) / 2
            low, high = (mid, high) if math.erf(mid / math.sqrt(2.0)) < chance else (low, mid)
        return tuple(100.0 / (1.0 + math.exp(-(self.mean + s * low * self.width))) for s in (-1, 1))  # type: ignore[return-value]

    @property
    def more(self) -> tuple[float, float, float]:
        """The home side has more of the ball, neither does, the away side does: the share is given in whole points."""
        home, away = self.over(50.5), 1.0 - self.over(49.5)
        return home, 1.0 - home - away, away


def ball(played: Sequence[Shared], home_id: int, away_id: int, *, at: datetime) -> Ball | None:
    """What is said of a match from the finished ones of its competition known by ``at``; None with too few of them, or of one of its teams."""
    since = at - timedelta(days=HISTORY_DAYS)
    used = [m for m in played if since < m.kickoff_at <= at - KNOWN_AFTER and SAID[0] <= m.home_share <= SAID[1]]
    if len(used) < MIN_MATCHES:
        return None
    teams = {t: i for i, t in enumerate(sorted({m.home_id for m in used} | {m.away_id for m in used}))}
    if home_id not in teams or away_id not in teams:
        return None
    n, rows = len(teams), np.arange(len(used))
    home, away = np.array([teams[m.home_id] for m in used]), np.array([teams[m.away_id] for m in used])
    share = np.array([m.home_share / 100.0 for m in used])
    y = np.log(share / (1.0 - share))
    weight = np.exp(-DECAY * np.array([(at - m.kickoff_at) / timedelta(days=1) for m in used]))
    x = np.zeros((len(used), n + 1))
    x[rows, home] = 1.0
    x[rows, away] -= 1.0
    x[:, n] = 1.0
    hold = np.eye(n + 1) * RIDGE
    hold[n, n] = 1e-3  # the ground is not held
    b = np.linalg.solve((x * weight[:, None]).T @ x + hold, (x * weight[:, None]).T @ y)
    seen = np.bincount(np.concatenate([home, away]), minlength=n)
    least = int(min(seen[teams[home_id]], seen[teams[away_id]]))
    if least < MIN_TEAM:
        return None
    width = next(w for under, w in SPREAD if least < under)
    return Ball(float(b[n] + b[teams[home_id]] - b[teams[away_id]]), width, least)


__all__ = ["DECAY", "ERROR", "HISTORY_DAYS", "LINES", "MEASURED_ON", "RIDGE", "SPREAD", "VERSION", "Ball", "Shared", "ball"]
