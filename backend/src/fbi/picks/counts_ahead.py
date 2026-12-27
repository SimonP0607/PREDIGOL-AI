"""What PrediGol knows of the corners, the cards and the shots a day before a match and the houses do not say yet: ``counts-ahead-v1`` (IA-598). Pure:
no database, no clock, no setting. It chooses nothing a reader sees; it is the rule its protocol measures (``fbi.research.protocol``, SA-IA598-COUNTS).

WHY. Until now a candidate was born where a raw model of the GOALS stood above the price, and what happened followed the price (``fbi.picks.argued``). On
27 Dec 2026 the counts of ``family-match-v1`` - stated week by week with what was known before each match - were set beside the prices that were still
standing at every answer of the provider, on the matches from 1 Oct to 25 Dec with three houses or more. Between 60 and 15 hours before the kick-off:

* the further PrediGol stood from the houses, the more it was right: where it said 8 to 12 points more than they did (59.3 % against 49.8), 57.1 % came
  in; where it said 8 points less or more (42.3 against 53.3), 46.5 %;
* ``first`` - what follows - would have chosen 2,881 matches, 34 a day, at 2.03: 53.5 % came in where the houses said 48.7 (4.7 points, error 0.9), 7.4 %
  of what was staked at the best price (error 1.9) and 1.7 at the second best (error 1.8);
* on those the houses moved 1.3 points towards PrediGol by the close (error 0.05): the price taken was worth 0.4 % more than the closing one (error 0.1),
  and any other price of the same moment 4.5 % less. In the last hours nearly nothing of it is left.

It was found on the same matches it is told of here, among several ways of looking: that is what the protocol is for. Only matches that kick off after it
was registered count, and nothing here is a claim of profit.

THE RULE. At each answer of the provider that comes between 60 and 15 hours before the kick-off, every price of a count is weighed with one probability
made of two - PrediGol's (six parts of ten, on the log scale) and the houses' without their margin (four) -. The first answer in which that probability
times the best price is 1.02 or more gives the offer of the match: of those that are, the one worth the most. One per match.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Final

VERSION: Final = "counts-ahead-v1"
FIGURES: Final = "family-match-v1"
"""The version of PrediGol's figures the rule was measured with and its protocol reads."""
UNITS: Final = ("CORNERS_OU", "CORNERS_OU_HOME", "CORNERS_OU_AWAY", "CORNERS_1X2", "CARDS_OU", "CARDS_OU_HOME", "CARDS_OU_AWAY", "SHOTS_OU", "SOT_OU")
EARLIEST: Final = timedelta(hours=60)
LATEST: Final = timedelta(hours=15)
"""How long before the kick-off an answer of the provider can come and be read by the rule."""
SAME_ANSWER: Final = timedelta(hours=1)
"""The pages of one answer come within minutes of each other: what came this soon after the first is the same answer."""
OURS: Final = 0.6
LEAST: Final = 1.02
ODDS: Final = (1.30, 2.60)
HOUSES: Final = 3
CLIP: Final = 1e-4


@dataclass(frozen=True, slots=True)
class Offer:
    """One price of a count at one answer of the provider, with what each side says of it."""

    unit: str
    line: Decimal
    selection: str
    ours: float
    theirs: float
    """The houses' chance without their margin: the mean over the ones that price the whole line."""
    houses: int
    odds: float
    """The best price among those houses."""
    second: float | None
    captured_at: datetime

    @property
    def together(self) -> float:
        return pooled(self.ours, self.theirs)

    @property
    def worth(self) -> float:
        """What a unit staked at the best price gives back on average, if the two together are right."""
        return self.together * self.odds


def pooled(ours: float, theirs: float) -> float:
    """One probability made of two, on the log scale."""
    def logit(p: float) -> float:
        q = min(max(p, CLIP), 1.0 - CLIP)
        return math.log(q / (1.0 - q))

    return 1.0 / (1.0 + math.exp(-(OURS * logit(ours) + (1.0 - OURS) * logit(theirs))))


def comparable(unit: str, line: Decimal, selection: str) -> bool:
    """Whether a price is one the rule reads: a count of ``UNITS`` at a line nothing is given back on, and of who takes more corners, a side."""
    if unit == "CORNERS_1X2":
        return line == 0 and selection in ("Home", "Away")
    return unit in UNITS and line % 1 == Decimal("0.5") and selection in ("Over", "Under")


def qualifies(o: Offer, kickoff_at: datetime) -> bool:
    return (comparable(o.unit, o.line, o.selection) and LATEST <= kickoff_at - o.captured_at < EARLIEST and o.houses >= HOUSES
            and ODDS[0] <= o.odds < ODDS[1] and o.worth >= LEAST)


def first(offers: Iterable[Offer], kickoff_at: datetime) -> Offer | None:
    """The offer of a match, or None: at the first answer with one that is worth it, the one worth the most."""
    good = [o for o in offers if qualifies(o, kickoff_at)]
    if not good:
        return None
    came = min(o.captured_at for o in good)
    now = [o for o in good if o.captured_at - came < SAME_ANSWER]
    return max(now, key=lambda o: (round(o.worth, 6), o.houses, o.unit, -o.line, o.selection))


__all__ = ["EARLIEST", "FIGURES", "HOUSES", "LATEST", "LEAST", "ODDS", "OURS", "UNITS", "VERSION", "Offer", "comparable", "first", "pooled", "qualifies"]
