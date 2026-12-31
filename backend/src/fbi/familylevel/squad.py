"""Who is missing from each side and what that does to the corners, the cards and the shots of a match (sixth axis, IA-578). Pure.

WHAT WAS MISSING. A family (``fbi.families``) states a count from the strengths of two TEAMS: what whoever played their matches of the last
year did. The night a side leaves out half its attack it says the same. The owner (26-dec-2026): «todo esto tiene que pasar antes por el
cruce de los dos equipos, sus estadísticas, su cara a cara... las estadísticas de noticias y al final pues la probabilidad», and of the
news and the context, «su impacto debe evaluarse con datos» (25-dec-2026).

WHAT IS READ. ``usual``: what each man has been of his team in its last matches - his part of its minutes and of its shots. ``Missing``: how
much of that a side does not have in THIS match. Two ways of knowing it, kept apart because they do not know the same:

* ``sheet``  the official sheet of the match, about an hour before it: who starts, who sits and, by what it leaves out, who is not there.
* ``list``   the absences known before - the provider's list, days ahead -, which name only part of the men who will be missing.

WHAT IT DOES. ``Effect.factor``: the mean of a side's count is multiplied by exp(sum of b (x - usual x)), with x what is missing from the side
itself and from its rival. A side without the men who took its shots shoots less; a rival without its usual men gives more away. The numbers
were learnt match by match and judged on matches they had not seen (``squad.json``, ``scripts/ia_family_squad.py``), one set per count and
way of knowing; a count that is said no better by it has no entry and is left as it was. ``usual x`` is what is missing on an average match,
so an average match keeps its mean: what changes is which matches get more and which get less.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

VERSION: Final = "squad-v1"
FILE: Final = Path(__file__).with_name("squad.json")

Basis = Literal["sheet", "list"]
BASES: Final[tuple[Basis, ...]] = ("sheet", "list")

WINDOW: Final = 20
"""The matches of a team that say what each man is of it, and how many days back they may be. Measured beside 5, 10 and 30."""
WINDOW_DAYS: Final = 150
MIN_MATCHES: Final = 6
"""With fewer matches with their minutes nothing is said of the team."""
MIN_MEN: Final = 11
"""A match counts for a team when at least this many of its men have minutes in it: fewer is a sheet half read."""
MIN_SEATED: Final = 5
"""A sheet with fewer men on the bench does not say who is not in the squad."""
HOLD: Final = 30.0
"""The part of the shots of a man is held to his part of the minutes by this many shots: a few matches of shots say little on their own."""

FEATURES: Final = ("minutes_out", "shots_out", "minutes_seated", "shots_seated")
"""What is missing from a side: the parts of the men who are not in the squad and of those who start on the bench."""


@dataclass(frozen=True, slots=True)
class Usual:
    """What each man has been of his team: his part of its minutes and of its shots, each adding up to one."""

    matches: int
    parts: Mapping[int, tuple[float, float]]
    names: Mapping[int, str] = field(default_factory=dict)
    """How the source calls each one in the figures of those matches: to know him on a sheet that has him under another number (IA-680)."""

    def of(self, men: Iterable[int]) -> tuple[float, float]:
        """The parts of some men together; one who had not played adds nothing."""
        found = [self.parts[p] for p in men if p in self.parts]
        return sum(m for m, _ in found), sum(s for _, s in found)


def usual(past: Iterable[Mapping[int, tuple[int, int]]], names: Mapping[int, str] | None = None) -> Usual | None:
    """What a team has been in its matches, the newest first: of each, the (minutes, shots) of every man on its sheet. None with too few. ``names``: how each is called."""
    covered = [m for m in past if sum(1 for minutes, _ in m.values() if minutes > 0) >= MIN_MEN][:WINDOW]
    if len(covered) < MIN_MATCHES:
        return None
    minutes: dict[int, int] = defaultdict(int)
    shots: dict[int, int] = defaultdict(int)
    for match in covered:
        for man, (played, shot) in match.items():
            minutes[man] += played
            shots[man] += shot
    every, taken = sum(minutes.values()), sum(shots.values())
    parts = {man: (m / every, (shots[man] + HOLD * m / every) / (taken + HOLD)) for man, m in minutes.items() if m > 0}
    return Usual(len(covered), parts, {man: name for man, name in (names or {}).items() if man in parts})


@dataclass(frozen=True, slots=True)
class Missing:
    """How much of what a side has been is not on the pitch when this match starts."""

    minutes_out: float = 0.0
    shots_out: float = 0.0
    minutes_seated: float = 0.0
    shots_seated: float = 0.0

    def row(self) -> tuple[float, ...]:
        return tuple(float(getattr(self, name)) for name in FEATURES)


NOBODY: Final = Missing()


def by_the_figures(sheet: Mapping[int, bool], same: Mapping[int, int]) -> dict[int, bool]:
    """A sheet with the numbers its men have in the figures of the matches: ``same``, of the ones the source files twice, the number of the sheet -> the other."""
    return {same.get(man, man): starts for man, starts in sheet.items()}


def off_the_sheet(team: Usual, sheet: Mapping[int, bool]) -> Missing | None:
    """What the official sheet leaves out: ``sheet`` says of each man of the squad whether he starts. None when it is not a whole one."""
    starting = {man for man, starts in sheet.items() if starts}
    if len(starting) != MIN_MEN or len(sheet) - len(starting) < MIN_SEATED:
        return None
    out, seated = team.of(set(team.parts) - set(sheet)), team.of(set(sheet) - starting)
    return Missing(out[0], out[1], seated[0], seated[1])


def listed_out(team: Usual, absent: Collection[int]) -> Missing:
    """What the men known to be out are of their team."""
    minutes, shots = team.of(set(absent))
    return Missing(minutes, shots)


def crossed(home: Usual, away: Usual, home_sheet: Mapping[int, bool], away_sheet: Mapping[int, bool]) -> bool:
    """Whether the two sheets are filed under the other side (it happens in one match of 1,500: IA-523): the men of each team are on the
    sheet of its rival."""
    right = home.of(home_sheet)[0] + away.of(away_sheet)[0]
    return home.of(away_sheet)[0] + away.of(home_sheet)[0] > right


@dataclass(frozen=True, slots=True)
class Effect:
    """What is missing does to one count, known one way: the weight of each part, of the side itself and of its rival."""

    own: Mapping[str, float]
    rival: Mapping[str, float]
    own_usual: Mapping[str, float]
    rival_usual: Mapping[str, float]
    """What is missing on an average match: there the factor is one."""
    limits: tuple[float, float]
    """The factors nine hundred and ninety of a thousand matches had when it was measured: none beyond them is stated."""

    def factor(self, own: Missing, rival: Missing) -> float:
        """What the mean of a side's count is multiplied by."""
        x = sum(b * (getattr(own, name) - self.own_usual[name]) for name, b in self.own.items())
        x += sum(b * (getattr(rival, name) - self.rival_usual[name]) for name, b in self.rival.items())
        return min(max(math.exp(x), self.limits[0]), self.limits[1])


@dataclass(frozen=True, slots=True)
class Effects:
    """What was measured, by count and way of knowing."""

    by: Mapping[tuple[str, str], Effect] = field(default_factory=dict)
    measured: Mapping[str, Any] = field(default_factory=dict)
    digest: str = ""

    def of(self, count: str, basis: Basis) -> Effect | None:
        return self.by.get((count, basis))


def parse(body: Mapping[str, Any]) -> Effects:
    """The effects of a measurement file; one of another version, or with a part this does not know, is refused."""
    if body.get("version") != VERSION:
        raise ValueError(f"the measurement is of {body.get('version')!r}, not of {VERSION}")
    by: dict[tuple[str, str], Effect] = {}
    for count, ways in body["counts"].items():
        for basis, m in ways.items():
            if basis not in BASES or not {*m["own"], *m["rival"]} <= set(FEATURES):
                raise ValueError(f"{count}/{basis}: a way of knowing or a part that does not exist")
            if not m.get("used"):
                continue
            low, high = m["limits"]
            by[(str(count), str(basis))] = Effect(dict(m["own"]), dict(m["rival"]), dict(m["own_usual"]), dict(m["rival_usual"]), (float(low), float(high)))
    said = json.dumps(body["counts"], sort_keys=True, separators=(",", ":"))
    return Effects(by, body, hashlib.sha256(said.encode()).hexdigest()[:10])


@lru_cache(maxsize=1)
def load() -> Effects:
    return parse(json.loads(FILE.read_text(encoding="utf-8")))


@dataclass(frozen=True, slots=True)
class Side:
    """What is known of one side of a match."""

    usual: Usual
    missing: Missing


@dataclass(frozen=True, slots=True)
class Squads:
    """What is known of who plays a match, and how."""

    basis: Basis
    home: Missing
    away: Missing

    def factors(self, effect: Effect) -> tuple[float, float]:
        """What the home side's count and the away side's are multiplied by."""
        return effect.factor(self.home, self.away), effect.factor(self.away, self.home)


def squads(home: Usual | None, away: Usual | None, *, sheets: Mapping[str, Mapping[int, bool]] | None = None,
           absent: Collection[int] = ()) -> Squads | None:
    """What is known of who plays: off the two official sheets when both are whole; before them, off the men known to be out when there is
    one. None when nobody is known to be missing, or one of the teams is not known."""
    if home is None or away is None:
        return None
    mine, theirs = (sheets or {}).get("home"), (sheets or {}).get("away")
    if mine and theirs:
        if crossed(home, away, mine, theirs):
            mine, theirs = theirs, mine
        h, a = off_the_sheet(home, mine), off_the_sheet(away, theirs)
        if h is not None and a is not None:
            return Squads("sheet", h, a)
    if absent:
        return Squads("list", listed_out(home, absent), listed_out(away, absent))
    return None


__all__ = ["BASES", "FEATURES", "FILE", "HOLD", "MIN_MATCHES", "MIN_MEN", "MIN_SEATED", "NOBODY", "VERSION", "WINDOW", "WINDOW_DAYS", "Basis",
           "Effect", "Effects", "Missing", "Squads", "Usual", "by_the_figures", "crossed", "listed_out", "load", "off_the_sheet", "parse", "squads", "usual"]
