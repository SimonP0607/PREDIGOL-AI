"""What PrediGol says beside every price of a match (IA-571, the owner's sixth axis; 26 Dec 2026: «quiero que cada cuota tenga su
probabilidad para enseñársela al lector, siempre y cuando pase por todos los análisis y todas las correcciones»). Pure: no database, no
clock, no setting. ``fbi.api.services.reader_lines`` reads what is stored of a match and asks here.

THE TEST. A reader is only given the figure of a line that was measured against matches already played, stated then as production states it
now (``reader_lines.json``, one entry per market and line: how many matches, what was said, what happened, the distance of the whole window,
the one of its last sixty days and the distance by bands of probability). The limits are in the file, beside the numbers they are held to.
A line that is not in it, or did not pass, has no figure: the price is shown without one.

THE CORRECTION. The families' figures come with the level of the week (``family-level-v1``, IA-564). On top of it some markets need their
SHAPE put right - the model says too little of the extremes, or too much - and that is one pair of numbers per line and outcome,
logit(p') = a + b logit(p). It was fitted on the matches BEFORE the ones it is judged on, month by month, and it is applied only to the
markets whose months it said better; the others keep a = 0, b = 1.

COMPETITION BY COMPETITION (IA-575). A line that passes over every competition together can be off in one of them, so each count is read in each
competition too: where what happened over what was said is off by more than ``LEAGUE_LIMITS`` says, that count is not said there
(``Gate.quiet``) and its prices are shown alone.

THE GOALS OF THE MATCH are one distribution over the score that says the calibrated forecast exactly, and they need one thing put right: a home
side wins by two goals or more less often than a matrix of goals says (``Gate.home_by``: how much likelier, on the log scale, winning by
two and by three or more are beside winning by one). It is fitted on the scores themselves, and each part of the matches is judged with
what the other part taught.

THE DIFFERENCE OF CORNERS OR OF CARDS (IA-577) is made of the count of each side, and the two do not go their own way: how much they go together
is one number per count (``Gate.together``, ``fbi.market.count_difference``) and how much likelier the same count of both is another (``Gate.level``),
learnt and judged like the home side's wins. Who takes more and the handicaps are read off it (IA-629).

THE GOALS OF A HALF are read off that same distribution, falling in the two halves as they were measured to (``Gate.first_half`` and ``Gate.halves``,
six numbers learnt on every match with its half-time score; IA-628): the halves are more alike than one goal after another would make them, a second
half ends level less often, the home side scores a little earlier and there are more comebacks. A family of its own states the halves too
(``fbi.families``), without the price and with a share of its own for each match; on the same 3,935 matches this says them much better (the
result of the first half by 24 thousandths a match and of the second by 25, some seven sampling errors each; half time / full time by 51)
and says them WITH the match: whoever is likelier to win it is likelier to be ahead at half time.

ONE BET, ONE FIGURE. What is made of the outcomes of a result is read off them: the double chance, draw no bet and the handicaps of half a
goal are the same event as the result, so they are never corrected on their own. A whole line and a quarter line are read off the half
lines beside them. A line cannot be passed more often than a lower one: where two corrections cross, the figures between the ones a
reader already sees elsewhere (``fixed``) give way.

WHAT THE NUMBER IS. The chance that the bet wins, leaving out what would be given back: over 2 wins with three goals and is returned with
two, so its figure is P(3 or more) / (1 - P(2)). That is the one the odds of the bet are comparable with, for a half, a whole and a
quarter line alike (``decided``).
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from fbi.market import coherence

VERSION: Final = "reader_lines-v1"
FILE: Final = Path(__file__).with_name("reader_lines.json")
HALF: Final = Decimal("0.5")
QUARTER: Final = Decimal("0.25")
ZERO: Final = Decimal(0)
CLIP: Final = 1e-6
SAYABLE: Final = (0.005, 0.995)
"""A reader is given whole percentages: under half a point the figure would read «0 %» and over 99.5 «100 %», and neither is true. Those prices are
told «less than 1 %» and «more than 99 %» where that was measured to hold (``ENDS``, IA-597), and nothing where it was not."""
ENDS: Final = (0.0025, 0.005)
"""The two bands the figures at an end are measured in, from nought: up to a quarter of a point and from there to half a point (what is said over 99.5
is the same said of the other side)."""
END_LIMIT: Final = 0.01
END_PRICE: Final = 0.03
"""«Less than 1 %» is not told of a price that pays as if it came in three times in a hundred or more (nor «more than 99 %» of one that pays as if it
failed that often): beside it the saying would read as a mistake, and one price like that in a thousand is what the houses know and we do not."""
FIRST_HALF: Final = 0.4455
"""The share of a match's goals that fall in its first half: 139,209 matches of four years (Dec 2022 - Dec 2026), between 0.439 and 0.451 in every
four months of them. The file of the measurement says the one in use."""
LEAD: Final[Mapping[frozenset[str], str]] = {
    frozenset({"Over", "Under"}): "Over", frozenset({"Yes", "No"}): "Yes", frozenset({"Odd", "Even"}): "Odd", frozenset({"Home", "Away"}): "Home"}
"""Of a market of two outcomes, the one that is measured and corrected: the other is what is left."""
LEAD_OF: Final[Mapping[str, str]] = {s: lead for pair, lead in LEAD.items() for s in pair}


OPEN_UNITS: Final = frozenset({
    "HTFT", "CS", "CS_1H", "CS_2H", "1X2BTTS", "1X2OU", "OUBTTS", "EXACT", "EXACT_HOME", "EXACT_AWAY", "EXACT_1H", "EXACT_2H", "BAND", "MARGIN", "CLEAN_HOME",
    "CLEAN_AWAY", "NIL", "WINBOTH", "WINEITHER", "GOALBOTH", "GOALBOTH_HOME", "GOALBOTH_AWAY", "BTTSBOTH"})
"""The markets whose outcomes are measured and let through one by one: the exact score, which nobody lists whole, half time / full time, whose nine
bets are as many scores in two steps (IA-597), and the other bets on the goals that are a condition of their own (``fbi.market.score_events``, IA-577).
A test holds the list equal to the taxonomy's."""


def line_of(x: Decimal | float | str | int) -> Decimal:
    """A line as a key: two decimals, no negative zero."""
    return Decimal(str(x)).quantize(Decimal("0.01")) + 0


def is_half(line: Decimal) -> bool:
    return abs(line) % 1 == HALF


LIMITS: Final[Mapping[str, float]] = {"matches": 3000, "gap": 0.015, "share": 0.5, "recent": 0.025, "bands": 0.02}
"""What every outcome of a line has to keep to be given to a reader, on matches already played: how many of them; the distance between what
was said and what happened, in points and as a share of the smaller of the figure and what is left to one (a line said 2 % of the time may
not be off by a point and a half); the distance over the last sixty days, where fewer matches say it; the mean distance by tenths of
probability. Set on 26 Dec 2026 before the lines were read against them: the sampling error of 3,000 matches is 0.9 of a point."""


TAIL_LIMITS: Final[Mapping[str, float]] = {"tenth": 0.1, "matches": 300, "points": 0.03, "share": 0.25, "chance": 0.01}
"""IA-683, the ends of a line: the tenth of its matches where the page says the most and the tenth where it says the least, among the ones it is said of (1 % - 99 %). An end is OFF when
what was said and what happened there are further apart than three points (or a quarter of the smaller of the figure and what is left to one, if that is less) and than chance gives once
in a hundred. A line does not hold when an end is off over all its matches and further than that, on the same side, in the most recent half of them too: what was off a year ago and
keeps its word now is no fault of the figure it says today. With fewer than three hundred matches at an end nothing is asked of it. The mean distance by tenths (``LIMITS``: ``bands``)
weighs each tenth by its matches, and five points at one end do not show in it. Written on 31 Dec 2026 before the ends of any line but the 29 of the goals were read."""


def tail_limit(said: float) -> float:
    """How far an end may be."""
    return min(TAIL_LIMITS["points"], TAIL_LIMITS["share"] * min(said, 1.0 - said))


def tails_hold(m: Mapping[str, Any]) -> bool:
    """Whether no end of an outcome is off in a way that lasts. ``tails``: of all its matches and of the recent half, (matches, said, happened, whether it is further than chance)."""
    tails = m.get("tails")
    if not tails:
        return True
    for end in ("high", "low"):
        whole, recent = tails["all"].get(end), (tails.get("recent") or {}).get(end)
        if whole is None or recent is None:
            continue
        gap, now = float(whole[1]) - float(whole[2]), float(recent[1]) - float(recent[2])
        if whole[3] and abs(gap) > tail_limit(float(whole[1])) and gap * now > 0 and abs(now) > tail_limit(float(recent[1])):
            return False
    return True


LEAGUE_LIMITS: Final[Mapping[str, float]] = {"matches": 60, "ratio": 0.05, "errors": 2.5}
"""A count is not said in a competition with this many matches of the window or more when what happened there is off what was said by more
than a twentieth and by more than two and a half errors of chance: with some seventy competitions, one in a hundred is there by chance."""


def out_of_step(matches: int, ratio: float, error: float) -> bool:
    """Whether a count is off in one competition: ``ratio`` is what happened over what was said, and ``error`` that of chance alone."""
    off = abs(ratio - 1.0)
    return matches >= LEAGUE_LIMITS["matches"] and off > LEAGUE_LIMITS["ratio"] and off > LEAGUE_LIMITS["errors"] * error


def _near(m: Mapping[str, Any]) -> bool:
    said, recent = float(m["said"]), m["recent"]
    gap = abs(said - float(m["happened"]))
    return bool(gap <= LIMITS["gap"] and gap <= LIMITS["share"] * min(said, 1.0 - said)
                and recent is not None and abs(float(recent)) <= LIMITS["recent"] and float(m["bands"]) <= LIMITS["bands"])


def passes(m: Mapping[str, Any]) -> bool:
    """Whether the numbers of one outcome of a line are inside ``LIMITS``.

    A bet on the goals of a half is measured twice: as it is said before the match, on the matches that had a calibrated forecast, and how
    the goals of a match fall in its halves on its own (``split``: said with the final score known, on every match of the window). It has to be
    near both times, and one of the two samples has to have the matches the limits ask for. And its ends have to hold (``tails_hold``)."""
    told = [m] if m.get("split") is None else [m, m["split"]]
    return max(x["matches"] for x in told) >= LIMITS["matches"] and all(_near(x) for x in told) and tails_hold(m)


def error_of(m: Mapping[str, Any]) -> tuple[float, int]:
    """(error, matches) of one outcome of a line: the largest distance it was found at, of the whole window or by tenths of probability - and,
    of a bet measured twice, of the two times -, over the matches it was said of (IA-576)."""
    told = [m] if m.get("split") is None else [m, m["split"]]
    return max(max(abs(float(x["said"]) - float(x["happened"])), float(x["bands"])) for x in told), int(m["matches"])


def sayable(p: float) -> bool:
    return SAYABLE[0] <= p < SAYABLE[1]


def beside(p: float, odds: float | None) -> bool:
    """Whether a figure at an end can be read beside the best price of its bet (``END_PRICE``); with no price there is nothing beside it."""
    paid = None if odds is None else 1.0 / odds
    return paid is None or (paid < END_PRICE if p < 0.5 else paid > 1.0 - END_PRICE)


def ends_hold(m: Mapping[str, Any]) -> bool:
    """Whether «less than 1 %» can be told of a market where its figure is under half a point (and «more than 99 %» where it is over 99.5): of the
    figures said in each band of ``ENDS``, what happened stays under one in a hundred by two errors of chance. The matches are as many as a line
    needs (``LIMITS``); a band nobody was said in proves nothing and asks nothing."""
    bands = [b for b in m["bands"] if b["figures"]]
    return bool(bands) and m["matches"] >= LIMITS["matches"] and all(float(b["happened"]) + 2 * float(b["error"]) < END_LIMIT for b in bands)


def decided(win: float, push: float) -> float | None:
    """The chance that a bet wins once what is given back is left out, or None when nothing else can happen."""
    rest = 1.0 - push
    return None if rest <= CLIP else min(1.0, max(0.0, win / rest))


@dataclass(frozen=True, slots=True)
class Shape:
    a: float = 0.0
    b: float = 1.0

    def __call__(self, p: float) -> float:
        if self.a == 0.0 and self.b == 1.0:
            return p
        x = min(max(p, CLIP), 1.0 - CLIP)
        return 1.0 / (1.0 + math.exp(-(self.a + self.b * math.log(x / (1.0 - x)))))


@dataclass(frozen=True, slots=True)
class Gate:
    """The lines that passed and how each is corrected."""

    shapes: Mapping[tuple[str, Decimal, str], Shape] = field(default_factory=dict)
    passed: frozenset[tuple[str, Decimal]] = frozenset()
    home_by: tuple[float, float] = (0.0, 0.0)
    first_half: float = FIRST_HALF
    together: Mapping[str, float] = field(default_factory=dict)
    """How much the two sides' counts go together, by count (``CORNERS``, ``CARDS``, ``YELLOW``); nought where it was not measured."""
    quiet: frozenset[tuple[str, int]] = frozenset()
    """(count, competition): what is not said there, by the word its units begin with (``CARDS``, ``SHOTS``)."""
    ones: frozenset[tuple[str, Decimal, str]] = frozenset()
    """(market, line, selection) of the markets whose outcomes are judged one by one (``OPEN_UNITS``)."""
    errors: Mapping[tuple[str, Decimal, str], tuple[float, int]] = field(default_factory=dict)
    """(error, matches) of each outcome that was measured: the larger of its two distances, of the whole window and by bands."""
    ends: Mapping[str, tuple[float, int]] = field(default_factory=dict)
    """The markets where a figure under half a point can be told as «less than 1 %» and one over 99.5 as «more than 99 %» (``ends_hold``), with the
    (error, matches) those figures were found at: the larger distance of the two bands."""
    halves: Mapping[str, float] = field(default_factory=dict)
    """The rest of how the goals fall in the two halves, by its name in ``score_matrix.Split``; empty where it was not measured (each goal on its own)."""
    level: Mapping[str, float] = field(default_factory=dict)
    """How much likelier than its two counts say the same count of both sides is, on the log scale, by count; nought where it was not measured."""

    def every_line(self) -> Gate:
        """The same corrections with every line let through: what a figure at an end is read off, a line of its own or not."""
        return _Every(self.shapes, self.passed, self.home_by, self.first_half, self.together, self.quiet, self.ones, self.errors, self.ends,
                      self.halves, self.level)

    def allows(self, unit: str, line: Decimal) -> bool:
        return (unit, line) in self.passed

    def allows_one(self, unit: str, line: Decimal, selection: str) -> bool:
        """Whether one outcome passed on its own; «no» stands on its «yes», which is the one that was measured."""
        measured = (unit, line, selection) in self.errors
        return (unit, line, selection if measured else LEAD_OF.get(selection, selection)) in self.ones

    def error(self, unit: str, line: Decimal, selection: str) -> tuple[float, int] | None:
        """The error measured for one outcome of a line; of a market of two outcomes, that of the one that was measured."""
        return self.errors.get((unit, line, selection)) or self.errors.get((unit, line, LEAD_OF.get(selection, selection)))

    def speaks(self, unit: str, competition: int) -> bool:
        """Whether the count of ``unit`` is said in a competition."""
        return (unit.partition("_")[0], competition) not in self.quiet

    def corrected(self, unit: str, line: Decimal, figures: Mapping[str, float]) -> dict[str, float]:
        """The outcomes of one market at one line with its shape on: a market of two outcomes is its leading one and the rest, one of more
        is corrected outcome by outcome and scaled to add up to one again."""
        lead = LEAD.get(frozenset(figures))
        if lead is not None:
            p = self.shapes.get((unit, line, lead), Shape())(figures[lead])
            return {s: p if s == lead else 1.0 - p for s in figures}
        out = {s: self.shapes.get((unit, line, s), Shape())(p) for s, p in figures.items()}
        total = sum(out.values())
        return {s: p / total for s, p in out.items()} if total > 0 else out


@dataclass(frozen=True, slots=True)
class _Every(Gate):
    def allows(self, unit: str, line: Decimal) -> bool:
        return True

    def allows_one(self, unit: str, line: Decimal, selection: str) -> bool:
        return True


def parse(body: Mapping[str, Any]) -> Gate:
    """The gate of a measurement file; one of another version is refused."""
    if body.get("version") != VERSION:
        raise ValueError(f"the measurement is of {body.get('version')!r}, not of {VERSION}")
    shapes: dict[tuple[str, Decimal, str], Shape] = {}
    passed: set[tuple[str, Decimal]] = set()
    ones: set[tuple[str, Decimal, str]] = set()
    errors: dict[tuple[str, Decimal, str], tuple[float, int]] = {}
    for row in body["lines"]:
        unit, line = str(row["unit"]), line_of(row["line"])
        for selection, m in row["selections"].items():
            shapes[(unit, line, str(selection))] = Shape(float(m["a"]), float(m["b"]))
            errors[(unit, line, str(selection))] = error_of(m)
        if unit in OPEN_UNITS:
            ones |= {(unit, line, str(selection)) for selection, m in row["selections"].items() if passes(m)}
        elif row["passes"]:
            passed.add((unit, line))
    two, more = body.get("home_by") or (0.0, 0.0)
    return Gate(shapes, frozenset(passed), (float(two), float(more)), float(body.get("first_half") or FIRST_HALF),
                {str(count): float(t) for count, t in (body.get("together") or {}).items()},
                frozenset((str(x["count"]), int(x["competition"])) for x in body.get("quiet") or ()), frozenset(ones), errors,
                {str(unit): (max(abs(float(b["said"]) - float(b["happened"])) for b in m["bands"]), int(m["matches"]))
                 for unit, m in (body.get("ends") or {}).items() if ends_hold(m)},
                {str(name): float(x) for name, x in (body.get("halves") or {}).items()}, {str(count): float(x) for count, x in (body.get("level") or {}).items()})


@lru_cache(maxsize=1)
def load() -> Gate:
    return parse(json.loads(FILE.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def measured_at() -> str:
    """When the measurement in force was made: beside ``VERSION``, what says WHICH one a figure was read with (IA-668, the seal of a match)."""
    return str(json.loads(FILE.read_text(encoding="utf-8"))["measured_at"])


# -- a line -----------------------------------------------------------------------------------------------------------------------------------

def legs(line: Decimal) -> tuple[Decimal, ...]:
    """The lines a bet on ``line`` is settled on: itself, or - a quarter line - the two beside it with half the stake each. Each of them is
    a line of the measurement."""
    return (line,) if line % HALF == 0 else (line - QUARTER, line + QUARTER)


def combine(outcomes: Sequence[tuple[float, float]]) -> tuple[float, float]:
    """(wins, is given back) of a stake split alike between ``outcomes``."""
    return sum(w for w, _ in outcomes) / len(outcomes), sum(p for _, p in outcomes) / len(outcomes)


# -- a ladder ---------------------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class Ladder:
    """P(the count passes x) at half lines, never rising with x."""

    over: Mapping[Decimal, float]

    def outcome(self, selection: str, line: Decimal) -> tuple[float, float] | None:
        """(wins, is given back) of «over» or «under» at any line - half, whole or quarter - or None when a neighbour is missing."""
        if selection not in ("Over", "Under"):
            return None
        if is_half(line):
            over, push = self.over.get(line), 0.0
        elif line % 1 == 0:
            above, below = self.over.get(line + HALF), self.over.get(line - HALF)
            over, push = above, 0.0 if above is None or below is None else below - above
            if below is None:
                return None
        else:
            found = [self.outcome(selection, leg) for leg in legs(line)]
            return combine([x for x in found if x is not None]) if None not in found else None
        if over is None:
            return None
        return (over, push) if selection == "Over" else (max(0.0, 1.0 - over - push), push)


def ladder(figures: Mapping[Decimal, float], fixed: Iterable[Decimal] = ()) -> Ladder:
    """The figures of the half lines made one ladder: from the lowest line up none is higher than the one before. The ``fixed`` lines are
    figures a reader already sees elsewhere: they stay, and the others give way."""
    lines, kept = sorted(figures), set(fixed)
    out = dict(figures)
    for i, line in enumerate(lines):
        if line in kept:
            continue
        above = [out[x] for x in lines[:i] if x in kept]
        below = [out[x] for x in lines[i + 1:] if x in kept]
        top, floor = min(above, default=1.0), max(below, default=0.0)
        if floor <= top:
            out[line] = min(max(out[line], floor), top)
    last = 1.0
    for line in lines:
        if line not in kept:
            out[line] = min(out[line], last)
        last = min(last, out[line])
    return Ladder(out)


# -- a result ---------------------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class Result:
    """The three outcomes of a result - the match's, a half's, a count's - adding up to one, and every bet that is made of them."""

    home: float
    draw: float
    away: float

    @classmethod
    def of(cls, figures: Mapping[str, float]) -> Result | None:
        if not {"Home", "Draw", "Away"} <= set(figures):
            return None
        total = figures["Home"] + figures["Draw"] + figures["Away"]
        return None if total <= 0 else cls(figures["Home"] / total, figures["Draw"] / total, figures["Away"] / total)

    def one(self, selection: str) -> float | None:
        return {"Home": self.home, "Draw": self.draw, "Away": self.away}.get(selection)

    def double_chance(self, selection: str) -> float | None:
        return coherence.double_chance(selection, self.one)

    def draw_no_bet(self, selection: str) -> float | None:
        side = {"Home": self.home, "Away": self.away}.get(selection)
        return None if side is None else decided(side, self.draw)

    def handicap(self, selection: str, line: Decimal) -> tuple[float, float] | None:
        """(wins, is given back) of a side with ``line`` goals added, for the lines that are the result itself: -0.5 to +0.5."""
        side = {"Home": self.home, "Away": self.away}.get(selection)
        if side is None or abs(line) > HALF:
            return None
        if line == ZERO:
            return side, self.draw
        if is_half(line):
            return (side + self.draw, 0.0) if line > 0 else (side, 0.0)
        found = [self.handicap(selection, leg) for leg in legs(line)]
        return combine([x for x in found if x is not None]) if None not in found else None


__all__ = ["CLIP", "ENDS", "END_LIMIT", "END_PRICE", "FILE", "HALF", "LEAD", "LEAGUE_LIMITS", "LIMITS", "OPEN_UNITS", "SAYABLE", "TAIL_LIMITS", "VERSION", "Gate", "Ladder", "Result", "Shape",
           "beside", "combine", "decided", "ends_hold", "is_half", "ladder", "legs", "line_of", "load", "measured_at", "out_of_step", "parse", "passes", "sayable", "tail_limit", "tails_hold"]
