"""The lines of the families' markets that the rules which DECIDE read (sixth axis, IA-560). Pure.

Until IA-560 the families (the goals of each half, the corners, the cards and the yellow cards: ``family-v1``) stated a short ladder of
lines - corners from 8.5 to 12.5, cards from 3.5 to 5.5, one or two lines of each side - while our houses price many more (measured on 25
Dec 2026: corners from 4.5 to 18.5, cards from 1.5 to 9.5, the goals of a half up to 4.5). The owner's answer of 25 Dec 2026 asks for a
probability of every line, priced or not, so the families now state every half line of ``fbi.families.rows``.

Three readers do more than show those figures - they judge a value with them or hand them to a model - and each one is in the middle of a
measurement that more lines would change without anybody deciding it:

    fbi.families.bets ............ the simulated bets of the plan's criterion (300 bets and a closing-line value that is not negative): «the
                                   best line of each market of each match» among the lines it has always read
    fbi.familydecisions.decide ... the shadow decisions of the families, by the same rule
    fbi.ai.package ............... the ``families`` block of the agents' package (``mcp-v1``): with every line it would be near three times
                                   as long, for an agent that runs in shadow on the readers' budget; and the nightly audit rebuilds each
                                   packet from the rows of its hour, so the block must read today what it read then

They keep reading the FIRST ladder, below: the lines the families stated from the plan F10 until IA-560. A market with no entry has no
ladder (a result, a double chance, both teams to score, HT/FT) or is new, and is read whole. A line joins the ladder a rule reads only with
its own measurement and the owner's decision - what a pick reads is the seventh axis.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Final


def _lines(*values: str) -> frozenset[Decimal]:
    return frozenset(Decimal(v) for v in values)


FIRST_LADDER: Final[Mapping[str, frozenset[Decimal]]] = {
    "OU_1H": _lines("0.5", "1.5", "2.5"),
    "OU_2H": _lines("0.5", "1.5", "2.5", "3.5"),
    "OU_HOME_1H": _lines("0.5"),
    "OU_AWAY_1H": _lines("0.5"),
    "OU_HOME_2H": _lines("0.5", "1.5"),
    "OU_AWAY_2H": _lines("0.5", "1.5"),
    "CORNERS_OU": _lines("8.5", "9.5", "10.5", "11.5", "12.5"),
    "CORNERS_OU_HOME": _lines("3.5", "4.5", "5.5", "6.5"),
    "CORNERS_OU_AWAY": _lines("3.5", "4.5", "5.5", "6.5"),
    "CARDS_OU": _lines("3.5", "4.5", "5.5"),
    "CARDS_OU_HOME": _lines("1.5", "2.5"),
    "CARDS_OU_AWAY": _lines("1.5", "2.5"),
    "YELLOW_OU": _lines("2.5", "3.5", "4.5"),
    "YELLOW_OU_HOME": _lines("1.5", "2.5"),
    "YELLOW_OU_AWAY": _lines("1.5", "2.5"),
}
"""Market key -> the half lines ``family-v1`` stated before IA-560 (``fbi.families.forecast.SPECS`` and ``fbi.families.rows`` as they were on
25 Dec 2026). Closed: a test holds every line of it inside what the families state today, so no rule reads a line nobody states."""


def judged(key: str, line: Decimal | float | str | int) -> bool:
    """Whether the rules that decide read this line of this market: a line of the first ladder, or any line of a market without one."""
    ladder = FIRST_LADDER.get(key)
    return ladder is None or Decimal(str(line)) in ladder
