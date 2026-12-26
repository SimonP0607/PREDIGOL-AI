"""A count of the match split between its two halves: the corners (IA-563), the shots and the shots on target (IA-568, the owner's sixth axis).
Pure: no database, no clock, no setting.

One reading for the three, the one ``fbi.market.half_corners`` measured first: every corner, shot or shot on target of the match falls in its
first half with one probability, so the count of a half is the count of the match thinned - for a negative binomial, another with the mean scaled
and the SAME dispersion. The mean and the dispersion are read back off the ladder of half lines that is stored for the match
(``half_corners.recover``). What each count adds is its share:

* CORNERS  47.25 %, one for the match and for each side (``half_corners.FIRST_HALF_SHARE``: 47,033 matches);
* SHOTS    45.8 % of the match's, 46.2 % of the home side's and 45.4 % of the away side's;
* SOT      45.3 % of the shots on target, 45.5 % and 45.05 %.

Measured on 26 Dec 2026 over the matches with the four figures that add up and no extra time: the 18,534 (shots) and 18,261 (on target) of the last
twelve months. With the 47,012 since January 2024 the shots give 46.0 %: the share went down two tenths of a point in the last year, the twelve
months are what is said, and a new measurement that leaves a share by more than ``half_corners.DRIFT`` is a new version. Given the shots of a match,
those of its first half vary 1.04 times what a coin with that share would give (0.98 for the shots on target): the split is a coin's. One share per
competition says the first half's count of shots 0.0017 better (log loss a match, standard error 0.0005) and that of the shots on target no better.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from fbi.market import half_corners

VERSION: Final = "half-counts-v1"
HALVES: Final = ("1H", "2H")
SUBJECTS: Final[Mapping[str, str]] = {"": "match", "_HOME": "home", "_AWAY": "away"}
FIRST_HALF: Final[Mapping[str, Mapping[str, float]]] = {
    "CORNERS": dict.fromkeys(("match", "home", "away"), half_corners.FIRST_HALF_SHARE),
    "SHOTS": {"match": 0.458, "home": 0.462, "away": 0.454},
    "SOT": {"match": 0.453, "home": 0.455, "away": 0.4505}}
"""Of each count of the match, and of each side's, the part that falls in the first half. Measured, not assumed (the module's docstring)."""
MEASURE: Final[Mapping[str, str]] = {"CORNERS": "corners", "SHOTS": "shots", "SOT": "shots_on_target"}
"""What the settlement rule of each is called: ``corners_1h``, ``shots_on_target_2h`` (``fbi.market.rules``)."""


@dataclass(frozen=True, slots=True)
class HalfUnit:
    """A market of a count of one half: ``SHOTS_OU_HOME_1H``, read off ``SHOTS_OU_HOME``."""

    unit: str
    base: str
    """The market of the match it is read off."""
    count: str
    subject: str
    period: str

    @property
    def share(self) -> float:
        first = FIRST_HALF[self.count][self.subject]
        return first if self.period == "1H" else 1.0 - first

    @property
    def measure(self) -> str:
        """The settlement rule's own word for what is counted."""
        return f"{MEASURE[self.count]}_{self.period.lower()}"

    def cells(self, mean: float, phi: float) -> list[float]:
        """The distribution of the count of this half in a match whose count is a negative binomial of that mean and dispersion."""
        return half_corners.cells(self.share * mean, phi)


UNITS: Final[Mapping[str, HalfUnit]] = {
    f"{count}_OU{side}_{period}": HalfUnit(f"{count}_OU{side}_{period}", f"{count}_OU{side}", count, subject, period)
    for count in FIRST_HALF for side, subject in SUBJECTS.items() for period in HALVES}


def drifted(count: str, found: half_corners.Measurement) -> bool:
    """Whether a new measurement of a count (``half_corners.measure`` reads the four figures of any of them) has left a share in use by more than
    ``half_corners.DRIFT``, on enough matches to say so: the match's and, of a count whose sides have their own, each side's."""
    in_use = FIRST_HALF[count]
    now = {"match": found.share, "home": found.home, "away": found.away}
    return found.enough and any(p is not None and abs(p - in_use[s]) > half_corners.DRIFT for s, p in now.items()
                                if s == "match" or in_use[s] != in_use["match"])


def read_off(unit: HalfUnit, stated: Mapping[Decimal, float], lines: Iterable[Decimal]) -> dict[Decimal, float]:
    """P(the count of the half passes each line), from the chances of the match's count at its half lines; nothing when they are not those of
    such a count."""
    found = half_corners.recover(stated)
    if found is None:
        return {}
    pmf = unit.cells(*found)
    return {line: half_corners.over(pmf, line) for line in lines}


__all__ = ["FIRST_HALF", "HALVES", "MEASURE", "SUBJECTS", "UNITS", "VERSION", "HalfUnit", "drifted", "read_off"]
