"""What the match itself says of each of its counts (sixth axis, IA-582). Pure.

THE QUESTION. The owner (26-dec-2026): «todo esto tiene que pasar antes por el cruce de los dos equipos, sus estadísticas… todo tiene que ir entrelazado». A
family states one count from that count alone: the corners of a match from the corners its two teams have given and taken. Of the 18,700 matches of a year
said before they were played, each count was asked what else of the same match, known at the same moment, says of it:

* HOW STRONG EACH SIDE IS, by the rating the result of the match is said with (``features.elo_ratings``): the stronger side takes more corners and shots than
  its own past says, and gets fewer cards; an uneven match has fewer cards and fouls for both;
* THE COUNT ITSELF, of the side and of its rival: a side that is said to take many takes fewer than it is said, and the other way round;
* ANOTHER COUNT of the match: the shots a side is said to have, for its corners and its shots on target; its fouls, for its cards.

Each count is said better, judged on stretches of time it had not seen and looking ahead (thousandths of log loss a match, each side's count, 26-dec-2026):
the corners 19, the shots on target 17, the shots 12, the cards 11, the yellow cards 10 and the fouls 5, with errors between 0.8 and 1.4 - six times what who
is missing says of them (``squad``) and more than ten times the past meetings (``pairs``). The goals are not here: a reader's figure of the result and of the
goals comes from the page, which rests on the same rating and says them better than any of this does.

WHAT IS STATED. The mean of each side times exp(level of its side + sum of weight x (part - the part of an average match)), and the dispersions of the count
times what is left of them: with better means the counts are less spread around them. The numbers are in ``cross.json``, written by
``scripts/ia_family_cross.py`` with the measurement they come from.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from fbi.families.fit import Dispersion

VERSION: Final = "cross-v1"
FILE: Final = Path(__file__).with_name("cross.json")

OTHER: Final[Mapping[str, str | None]] = {"corners_ft": "shots_ft", "shots_on_target_ft": "shots_ft", "shots_ft": None, "cards_lines_ft": "fouls_ft",
                                          "yellow_ft": "fouls_ft", "fouls_ft": None}
"""The counts that are stated with their match, and the other count each is read beside (None: no other said anything of it)."""
PARTS: Final = ("strength", "uneven", "own", "rival", "other", "other_rival")
MIN_RATED: Final = 10
"""The rated matches a team needs for its rating to say something: what the model of the result asks for."""
POINTS: Final = 400.0 / math.log(10.0)

Sides = tuple[float, float]
"""Of the home side and of the away side."""


def strength(home: float, away: float, *, advantage: float) -> float:
    """How much stronger the home side is, its ground counted: the log odds of the score the ratings expect of it."""
    return (home + advantage - away) / POINTS


def parts(stronger: float, mine: Sides, other: Sides | None) -> tuple[dict[str, float], dict[str, float]]:
    """What the match says of a count, from the home side and from the away side: ``mine`` are the means of the count, ``other`` those of the other."""
    def of(sign: float, i: int) -> dict[str, float]:
        out = {"strength": sign * stronger, "uneven": abs(stronger), "own": math.log(mine[i]), "rival": math.log(mine[1 - i])}
        if other is not None:
            out |= {"other": math.log(other[i]), "other_rival": math.log(other[1 - i])}
        return out

    return of(1.0, 0), of(-1.0, 1)


@dataclass(frozen=True, slots=True)
class Effect:
    """What the match does to one count."""

    other: str | None
    weights: Mapping[str, float]
    usual: Mapping[str, float]
    """The parts of an average match: there each factor is the level of its side."""
    level: Sides
    limits: Sides
    """The factors nine hundred and ninety of a thousand matches had when it was measured: none beyond them is stated."""
    spread: tuple[float, float, float]
    """What the dispersion of the home side, of the away side and of the total are multiplied by."""

    def factors(self, stronger: float, mine: Sides, other: Sides | None) -> Sides:
        """What the mean of each side is multiplied by."""
        home, away = (self.level[i] + sum(w * (of[name] - self.usual[name]) for name, w in self.weights.items()) for i, of in enumerate(parts(stronger, mine, other)))
        low, high = self.limits
        return min(max(math.exp(home), low), high), min(max(math.exp(away), low), high)

    def dispersion(self, d: Dispersion) -> Dispersion:
        return Dispersion(d.home * self.spread[0], d.away * self.spread[1], d.total * self.spread[2])


@dataclass(frozen=True, slots=True)
class Effects:
    """What was measured, by count."""

    by: Mapping[str, Effect] = field(default_factory=dict)
    measured: Mapping[str, Any] = field(default_factory=dict)
    digest: str = ""

    def of(self, count: str) -> Effect | None:
        return self.by.get(count)


NOTHING: Final = Effects()


def parse(body: Mapping[str, Any]) -> Effects:
    """The effects of a measurement file; one of another version, or with a count or a part this does not know, is refused."""
    if body.get("version") != VERSION:
        raise ValueError(f"the measurement is of {body.get('version')!r}, not of {VERSION}")
    by: dict[str, Effect] = {}
    for count, m in body["counts"].items():
        wanted = PARTS if m["other"] else PARTS[:4]
        if count not in OTHER or m["other"] != OTHER[count] or tuple(m["weights"]) != wanted or set(m["usual"]) != set(wanted):
            raise ValueError(f"{count}: a count or a part that does not exist")
        if not m.get("used"):
            continue
        (home, away), (low, high), (dh, da, dt) = m["level"], m["limits"], m["spread"]
        by[str(count)] = Effect(m["other"], dict(m["weights"]), dict(m["usual"]), (float(home), float(away)), (float(low), float(high)), (float(dh), float(da), float(dt)))
    said = json.dumps(body["counts"], sort_keys=True, separators=(",", ":"))
    return Effects(by, body, hashlib.sha256(said.encode()).hexdigest()[:10])


@lru_cache(maxsize=1)
def load() -> Effects:
    return parse(json.loads(FILE.read_text(encoding="utf-8")))


__all__ = ["FILE", "MIN_RATED", "NOTHING", "OTHER", "PARTS", "POINTS", "VERSION", "Effect", "Effects", "Sides", "load", "parse", "parts", "strength"]
