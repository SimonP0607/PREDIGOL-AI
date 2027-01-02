"""What a parlay of the readings may hold, which ones are given each day and when (IA-726). Data and nothing else, all of it written down before the first one was given: a number that changes is
a new version, with its own protocol."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time, timedelta
from decimal import Decimal
from typing import Final, Literal

VERSION: Final = "reading-parlays-v1"
SWITCH: Final = "FBI_PARLAY_IDEAS"

Kind = Literal["del_dia", "varios_dias", "del_partido"]
Arm = Literal["armado", "control"]
"""The one given, and the one drawn at random beside it: same matches to choose from, same house, same total."""
Role = Literal["idea", "prudente"]
"""How a selection says an idea of the reading: with the market the reading says it with, or with the more prudent one («gana o empata» for «gana»)."""

# ── what a selection needs ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

MIN_HOUSES: Final = 3
"""Decision n.º 7 of the owner (16-nov-2026)."""
MAX_OVER_HOUSES: Final = 0.06
"""A house that pays this much over what all of them say together is not believed: of 127,595 selections of 71 days, the ones at 3 to 6 per cent over gave 12 and the ones past it gave 1."""
MAX_UNDER_HOUSES: Final = 0.03
"""How far the page's figure may be under the houses': where it was 3 to 5 points under, selections that should have lost 2.4 of a hundred lost 6.3."""
LOWEST: Final = Decimal("1.05")
HIGHEST: Final = Decimal("5.00")
"""What is kept of each match, for whoever asks for something else than PrediGol gives."""
OWN_LOWEST: Final = Decimal("1.10")
OWN_HIGHEST: Final = Decimal("3.00")
"""And what PrediGol puts in its own."""
AGAINST: Final = 0.97
"""A selection that comes in with an idea of the reading less often than multiplying the two speaks against it, and is not offered: the reading says a low-scoring match, and «gana y marcan
los dos» is not built on top of it."""
HOLDS: Final = frozenset({None, "cuota_baja", "precio_corto", "condiciones", "en_estudio", "en_duda"})
"""Why an idea its reading holds gave no pick, when the reason is its price alone (None: it gave one), or a player in doubt: that one is kept with his name, and nothing is built with it until the
line-ups."""

# ── which ones, and when ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Size:
    kind: Kind
    name: str
    low: float
    high: float
    least: int
    most: int
    """The final odds and the number of selections it may have."""
    keeps: float
    """The least it has to leave of a unit, by the houses. Made without choosing, in one house, one of 5 leaves 0.82 at best, one of 20 leaves 0.72 and one of 200 leaves 0.56 (32,675 prices of
    ten houses, 2 January 2027); chosen among 15 matches with reasons, 0.95, 0.86 and 0.67. A day whose matches give no better than without choosing gives none."""


SIZES: Final[tuple[Size, ...]] = (
    Size("del_dia", "dos", 1.80, 2.40, 2, 4, 0.92), Size("del_dia", "cinco", 4.50, 6.00, 2, 8, 0.88), Size("del_partido", "dos_cosas", 1.50, 6.00, 2, 2, 0.85),
    Size("varios_dias", "veinte", 17.0, 25.0, 3, 15, 0.78), Size("varios_dias", "doscientos", 170.0, 260.0, 4, 20, 0.62))
"""In the order they choose: the shortest one takes the best, and a match is in one of them alone. Twenty selections is as many as the houses take. Two things of one match cost what
the two cost apart, some 16 of a hundred (13,652 prices of five houses, 2 January 2027), and there are few pairs to choose from: so less is asked of them."""
WINDOW: Final = timedelta(hours=48)
"""How far ahead a parlay of several days looks: as far as the matches are read."""
LEAST_NOTICE: Final = timedelta(minutes=45)
"""The time there is to take it, once given, before its first match."""
GIVEN_FROM: Final = time(6)
GIVEN_UNTIL: Final = time(13)
"""The hours of Bogotá between which the ones of a day are given: on the first pass after six; and not at all when nothing ran until one in the afternoon."""
LOOKED_WITHIN: Final = timedelta(hours=5)
"""A match not looked at since is not used: the ones of tomorrow are looked at every four hours."""

# ── the unit ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

MOST_UNITS: Final = Decimal("0.5")
"""The owner's condition of 20 November 2026 (D3): a parlay never carries more than half a unit."""
LEAST_UNITS: Final = Decimal("0.25")
HALF_KEEPS: Final = 0.98
HALF_ODDS: Final = Decimal("6.00")
"""Half a unit when it is expected to lose two of a hundred or less and pays six at most; a quarter for any other."""

__all__ = ["AGAINST", "GIVEN_FROM", "GIVEN_UNTIL", "HALF_KEEPS", "HALF_ODDS", "HIGHEST", "HOLDS", "LEAST_NOTICE", "LEAST_UNITS", "LOOKED_WITHIN", "LOWEST", "MAX_OVER_HOUSES", "MAX_UNDER_HOUSES",
           "MIN_HOUSES", "MOST_UNITS", "OWN_HIGHEST", "OWN_LOWEST", "SIZES", "SWITCH", "VERSION", "WINDOW", "Arm", "Kind", "Role", "Size"]
