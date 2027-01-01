"""What a club's matches say about it, line by line, and whether a line stands out (``club-lines-v1``; the protocol is ``SA-IA671-CLUB``). Pure: numbers in, numbers out.

A LINE is one thing of a club in a competition and a season - its points against the top third of the table, the share of its matches with more than two goals, what it collects
without one of its regulars - measured against THE SAME THING IN ITS LEAGUE OVER THE SAME DAYS. A league where everybody draws at home says nothing about a club that does.

Every line has three things: how far it is from its league (``distance``), how far it would be by chance with those matches (``error``), and whether both halves of the matches,
by date, say it too. It STANDS OUT (``stands_out``) when it is 1.96 errors away or more and each half is on the same side with half that distance or more.

Standing out is not a tendency. Out of a hundred lines of noise some stand out by chance, and a club has twenty lines. Which KINDS of line go on in the matches that follow was
asked of three and a half seasons, with the question written before the data were looked at (``fbi.research.protocol.SA_IA671``): only those may be called a tendency, and
they are the ones of ``PROVEN``.

The study (``scripts/ia_club_lines.py``) and the sheet of a club (``fbi.stats.club_sheet``) use these same functions: what was proved is what is told.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, fields, replace
from typing import Any, Final, Literal

import numpy as np

VERSION: Final = "club-lines-v1"
Arr = np.ndarray[Any, np.dtype[np.float64]]
IntArr = np.ndarray[Any, np.dtype[np.int64]]
BoolArr = np.ndarray[Any, np.dtype[np.bool_]]

ERRORS: Final = 1.96
"""How many errors away a line has to be to stand out."""
HALF: Final = 0.5
"""And how much of its distance has to be in each half of its matches."""
SHORT_REST: Final = 3.5
"""Days from one kick-off to the next: three days of rest or fewer (a Sunday night and a Wednesday night are 3; a Saturday afternoon and a Wednesday, 4)."""
LAST: Final = 5
"""The matches of the form."""
REGULAR: Final = 0.5
"""A regular started at least this share of the matches whose eleven is known."""

TOP, MIDDLE, BOTTOM, NOWHERE = 0, 1, 2, -1
"""The third of the table a rival stands in; ``NOWHERE``: the table does not have it."""


@dataclass(frozen=True, slots=True)
class Sides:
    """Matches from the side of each club that played them: a row per club and match, by kick-off. ``nan``: not known."""

    club: IntArr
    rival: IntArr
    match: IntArr
    day: Arr
    home: BoolArr
    points: Arr
    scored: Arr
    conceded: Arr
    half: Arr
    """The goals of both before half-time."""
    corners: Arr
    cards: Arr
    xf: Arr
    xa: Arr
    first: Arr
    """1: it scored first; -1: its rival did; 0: nobody scored."""
    reds: Arr
    """Its own men sent off."""
    rest: Arr
    """Days since its last match, of any competition."""
    third: IntArr
    weight: Arr
    """What each match counts: 1 this season, and less the further back it is."""

    def __len__(self) -> int:
        return int(self.club.size)

    def take(self, which: Any) -> Sides:
        return Sides(**{f.name: getattr(self, f.name)[which] for f in fields(self)})


Kind = Literal["share", "level", "case", "within", "versus", "change"]
Pick = Callable[[Sides], Arr]


@dataclass(frozen=True, slots=True)
class Spec:
    """How a line is measured, and the matches it needs: seen, and after (the second number is only for the study)."""

    key: str
    kind: Kind
    value: Pick
    least: int
    least_after: int
    among: Pick | None = None
    """``case`` and ``within``: 1 for the matches of the line, 0 for the others, ``nan`` for the ones that cannot be told."""


@dataclass(frozen=True, slots=True)
class Seen:
    """A line of a club: what it did, what is normal, how far and with how much error."""

    value: float
    normal: float
    distance: float
    error: float
    n: float
    """The matches behind it, each one by what it counts."""
    halves: tuple[float, float]

    @property
    def stands_out(self) -> bool:
        side = 1.0 if self.distance > 0 else -1.0
        return bool(self.error > 0 and abs(self.distance) >= ERRORS * self.error and all(side * h >= HALF * abs(self.distance) for h in self.halves))


def mean(x: Arr, w: Arr) -> float:
    return float((x * w).sum() / w.sum())


def matches(w: Arr) -> float:
    """How many whole matches some weighted ones are worth."""
    total = float(w.sum())
    return total * total / float((w * w).sum()) if total > 0 else 0.0


def spread(x: Arr, w: Arr) -> float:
    """The variance of one match."""
    m = mean(x, w)
    return float((w * (x - m) ** 2).sum() / w.sum())


def _halves(x: Arr, w: Arr) -> tuple[float, float]:
    h = x.size // 2
    if h == 0:
        return float("nan"), float("nan")
    return mean(x[:h], w[:h]), mean(x[h:], w[h:])


def _of(spec: Spec, sides: Sides) -> tuple[Arr, Arr, Arr]:
    """The value, the weight and the membership of the matches in which the line can be told."""
    x = spec.value(sides)
    among = np.ones_like(x) if spec.among is None else spec.among(sides)
    known = ~(np.isnan(x) | np.isnan(among))
    return x[known], sides.weight[known], among[known]


def seen(spec: Spec, club: Sides, league: Sides) -> Seen | None:
    """A line of ``club`` against its ``league`` over the same days; None without the matches it needs."""
    x, w, a = _of(spec, club)
    lx, lw, la = _of(spec, league)
    if spec.kind == "case":
        x, w, lx, lw = x[a == 1], w[a == 1], lx[la == 1], lw[la == 1]
    if x.size == 0 or lx.size == 0:
        return None
    if spec.kind in ("share", "level", "case"):
        n = matches(w)
        if n < spec.least:
            return None
        normal = mean(lx, lw)
        var = normal * (1 - normal) if spec.kind == "share" else spread(lx, lw)
        value, halves = mean(x, w), _halves(x, w)
        return Seen(value, normal, value - normal, float(np.sqrt(var / n)), n, (halves[0] - normal, halves[1] - normal))
    if spec.kind == "within":
        inside, linside = a == 1, la == 1
        n = matches(w[inside])
        if n < spec.least or not linside.any() or inside.all():
            return None
        whole, normal = mean(x, w), mean(lx[linside], lw[linside]) - mean(lx, lw)
        value = mean(x[inside], w[inside]) - whole
        halves = _halves(x[inside], w[inside])
        error = float(np.sqrt(max(0.0, spread(lx, lw) * (1 / n - 1 / matches(w)))))
        return Seen(value, normal, value - normal, error, n, (halves[0] - whole - normal, halves[1] - whole - normal))
    if spec.kind == "versus":
        return _versus(spec, x, w, a, lx, lw, la)
    return _change(spec, club, league)


def _versus(spec: Spec, x: Arr, w: Arr, a: Arr, lx: Arr, lw: Arr, la: Arr) -> Seen | None:
    one, other = a == 1, a == 0
    n1, n0 = matches(w[one]), matches(w[other])
    if min(n1, n0) < spec.least or not (la == 1).any() or not (la == 0).any():
        return None

    def gap(v: Arr, u: Arr, m: Arr) -> float:
        return mean(v[m == 1], u[m == 1]) - mean(v[m == 0], u[m == 0]) if (m == 1).any() and (m == 0).any() else float("nan")

    normal, h = gap(lx, lw, la), x.size // 2
    value = gap(x, w, a)
    error = float(np.sqrt(spread(lx, lw) * (1 / n1 + 1 / n0)))
    return Seen(value, normal, value - normal, error, n1 + n0, (gap(x[:h], w[:h], a[:h]) - normal, gap(x[h:], w[h:], a[h:]) - normal))


def _change(spec: Spec, club: Sides, league: Sides) -> Seen | None:
    """The last five against the ones before them. The ones before are dealt in two: what is seen is measured from one half and what comes after from the other (``later``), or
    the same mistake in the reference would make a change that never was seem to go on."""
    x, w, day = _told(spec, club)
    lx, lw, lday = _told(spec, league)
    if x.size < LAST + 2 * spec.least:
        return None
    last, before = x[-LAST:], x[:-LAST]
    start = day[-LAST]
    now, then = lday >= start, lday < start
    if not now.any() or not then.any():
        return None
    ref, wref = before[0::2], w[:-LAST][0::2]
    normal = mean(lx[now], lw[now]) - mean(lx[then], lw[then])
    base = mean(ref, wref)
    value = float(last.mean()) - base
    error = float(np.sqrt(spread(lx, lw) * (1 / LAST + 1 / matches(wref))))
    return Seen(value, normal, value - normal, error, float(LAST), (float(last[:2].mean()) - base - normal, float(last[2:].mean()) - base - normal))


def _told(spec: Spec, sides: Sides) -> tuple[Arr, Arr, Arr]:
    x = spec.value(sides)
    known = ~np.isnan(x)
    return x[known], sides.weight[known], sides.day[known]


@dataclass(frozen=True, slots=True)
class After:
    """What the line did in the matches that followed, against the league of those days."""

    distance: float
    n: int


def later(spec: Spec, club: Sides, league: Sides, before: Sides, league_before: Sides) -> After | None:
    """For the study: the same line in the matches that came after. ``before``: what was seen, which only the change of form needs."""
    if spec.kind == "change":
        return _changed_later(spec, club, league, before, league_before)
    x, _, a = _of(spec, club)
    lx, _, la = _of(spec, league)
    if x.size == 0 or lx.size == 0:
        return None
    if spec.kind in ("share", "level"):
        return After(float(x.mean()) - float(lx.mean()), int(x.size)) if x.size >= spec.least_after else None
    one, other, l1, l0 = a == 1, a == 0, la == 1, la == 0
    if spec.kind == "within":
        if one.sum() < spec.least_after or not l1.any():
            return None
        return After(float(x[one].mean() - x.mean()) - float(lx[l1].mean() - lx.mean()), int(one.sum()))
    if min(one.sum(), other.sum()) < spec.least_after or not l1.any() or not l0.any():
        return None
    return After(float(x[one].mean() - x[other].mean()) - float(lx[l1].mean() - lx[l0].mean()), int(x.size))


def _changed_later(spec: Spec, club: Sides, league: Sides, before: Sides, league_before: Sides) -> After | None:
    x, _, _ = _told(spec, club)
    b, bw, bday = _told(spec, before)
    lx, _, _ = _told(spec, league)
    lb, lbw, lbday = _told(spec, league_before)
    if x.size < spec.least_after or b.size < LAST + 2 * spec.least or lx.size == 0:
        return None
    then = lbday < bday[-LAST]
    if not then.any():
        return None
    ref, wref = b[:-LAST][1::2], bw[:-LAST][1::2]
    return After(float(x.mean()) - mean(ref, wref) - (float(lx.mean()) - mean(lb[then], lbw[then])), int(x.size))


# ── the lines ─────────────────────────────────────────────────────────────────────────────────

def _over(goals: float) -> Pick:
    return lambda s: (s.scored + s.conceded > goals).astype(np.float64)


def _above(field: str, level: float) -> Pick:
    def pick(s: Sides) -> Arr:
        x: Arr = getattr(s, field)
        return np.where(np.isnan(x), np.nan, (x > level).astype(np.float64))
    return pick


def _third(which: int) -> Pick:
    return lambda s: np.where(s.third == NOWHERE, np.nan, (s.third == which).astype(np.float64))


def _first(which: float) -> Pick:
    return lambda s: np.where(np.isnan(s.first), np.nan, (s.first == which).astype(np.float64))


def _points(s: Sides) -> Arr:
    return s.points


def _rested(s: Sides) -> Arr:
    return np.where(np.isnan(s.rest), np.nan, (s.rest <= SHORT_REST).astype(np.float64))


POINTS: Final = Spec("points", "level", _points, 10, 5)
"""The control that has to hold: how good a club is goes on."""
EVEN: Final = Spec("even_goals", "share", lambda s: ((s.scored + s.conceded) % 2 == 0).astype(np.float64), 10, 5)
"""The control that must not: an even number of goals is nobody's."""

FIXED: Final[tuple[Spec, ...]] = (
    Spec("top_third", "within", _points, 5, 2, _third(TOP)),
    Spec("bottom_third", "within", _points, 5, 2, _third(BOTTOM)),
    Spec("home_away", "versus", _points, 5, 2, lambda s: s.home.astype(np.float64)),
    Spec("over_1_5", "share", _over(1.5), 10, 5),
    Spec("over_2_5", "share", _over(2.5), 10, 5),
    Spec("over_3_5", "share", _over(3.5), 10, 5),
    Spec("both_score", "share", lambda s: ((s.scored > 0) & (s.conceded > 0)).astype(np.float64), 10, 5),
    Spec("first_half_goal", "share", _above("half", 0.0), 10, 5),
    Spec("scores_first", "within", _points, 5, 2, _first(1.0)),
    Spec("concedes_first", "within", _points, 5, 2, _first(-1.0)),
    Spec("short_rest", "within", _points, 5, 2, _rested),
    Spec("xg_for", "level", lambda s: s.xf, 8, 4),
    Spec("xg_against", "level", lambda s: s.xa, 8, 4),
    Spec("xg_for_change", "change", lambda s: s.xf, 4, 4),
    Spec("xg_against_change", "change", lambda s: s.xa, 4, 4),
)
def _man_down(s: Sides) -> Arr:
    return np.where(np.isnan(s.reds), np.nan, (s.reds >= 1).astype(np.float64))


CASES: Final[tuple[Spec, ...]] = tuple(Spec(key, "case", _points, 5, 2, among) for key, among in (
    ("against_alto", _third(TOP)), ("against_medio", _third(MIDDLE)), ("against_bajo", _third(BOTTOM)),
    ("at_casa", lambda s: s.home.astype(np.float64)), ("at_fuera", lambda s: (~s.home).astype(np.float64)),
    ("when_scores_first", _first(1.0)), ("when_concedes_first", _first(-1.0)), ("when_man_down", _man_down), ("when_short_rest", _rested)))
"""What a club takes from the matches of a case against what the sides of its league take from the same ones: the two figures a sheet puts side by side, so its word says what they say
(IA-690). The study asked another thing of these matches - what a club ADDS there over what it does always (``within``, ``versus``) - and it went on in none: a good club adds little when it
scores first because it always wins. Nobody has asked whether these go on, so they may be a hint, never a tendency."""
ABSENCE: Final = "without"
MANY: Final = ("corners_high", "cards_high")
"""The two that need the league's own level: «more than the median of its league»."""


PROVEN: Final[Mapping[str, tuple[float, float, float]]] = {"xg_for": (0.67, 0.58, 0.75), "xg_against": (0.62, 0.53, 0.71)}
"""The kinds of line that may be called a tendency, each with what remains of it in the next ten matches and its 99 % interval (31 December 2026, 173,254 lines of 11,316 sheets):
the chances a club makes and the ones it allows. Over 2.5 goals 0.20, both to score 0.05, corners 0.18, cards 0.25, without one regular -0.02: they are counted and called nothing.
Who scores first passed the numbers and is not here: in 93 to 96 of every 100 what stood out had the sign opposite to the club's points, so what goes on is how good the club is."""


def specs(league: Sides) -> tuple[Spec, ...]:
    """Every line of a club that does not name a player, with the level of its league for corners and cards; the two controls first."""
    out = [POINTS, EVEN, *FIXED]
    for key, field in zip(MANY, ("corners", "cards"), strict=True):
        x: Arr = getattr(league, field)
        known = x[~np.isnan(x)]
        if known.size:
            out.append(Spec(key, "share", _above(field, float(np.median(known))), 10, 5))
    return tuple(out)


def without(started: BoolArr, known: BoolArr) -> Spec:
    """What a club collects in the matches one of its regulars did not start, less what it collects in the ones he did. ``started`` and ``known`` go with the rows of the CLUB:
    the league has no normal for one man, so his own absence is measured from zero (``absent``)."""
    member = np.where(known, (~started).astype(np.float64), np.nan)
    return Spec(ABSENCE, "versus", _points, 4, 2, lambda _s: member)


def absent(spec: Spec, club: Sides, league: Sides) -> Seen | None:
    """``without`` of a club: the spread of a match comes from its league, and the normal is that a man changes nothing."""
    x, w, a = _of(spec, club)
    one, other = a == 1, a == 0
    n1, n0 = matches(w[one]), matches(w[other])
    if min(n1, n0) < spec.least:
        return None
    with_him = mean(x[other], w[other])
    value = mean(x[one], w[one]) - with_him
    halves = _halves(x[one], w[one])
    error = float(np.sqrt(spread(league.points, league.weight) * (1 / n1 + 1 / n0)))
    return Seen(value, 0.0, value, error, n1, (halves[0] - with_him, halves[1] - with_him))


def absent_later(spec: Spec, club: Sides) -> After | None:
    x, _, a = _of(spec, club)
    one, other = a == 1, a == 0
    if min(one.sum(), other.sum()) < spec.least_after:
        return None
    return After(float(x[one].mean() - x[other].mean()), int(x.size))


def table(sides: Sides) -> dict[int, int]:
    """The third of the table each club stands in with these matches and no other, by points, goal difference and goals."""
    clubs, where = np.unique(sides.club, return_inverse=True)
    points = np.bincount(where, weights=sides.points)
    scored = np.bincount(where, weights=sides.scored)
    difference = scored - np.bincount(where, weights=sides.conceded)
    ranked = np.lexsort((clubs, -scored, -difference, -points))
    k = round(clubs.size / 3)
    return {int(clubs[c]): TOP if i < k else BOTTOM if i >= clubs.size - k else MIDDLE for i, c in enumerate(ranked)}


def place(sides: Sides, thirds: Mapping[int, int]) -> Sides:
    """Each match with the third its rival stands in."""
    return replace(sides, third=np.array([thirds.get(int(r), NOWHERE) for r in sides.rival], dtype=np.int64))


__all__ = ["ABSENCE", "BOTTOM", "CASES", "EVEN", "FIXED", "LAST", "MIDDLE", "NOWHERE", "POINTS", "PROVEN", "REGULAR", "SHORT_REST", "TOP", "VERSION", "After", "Seen", "Sides", "Spec", "absent", "absent_later",
           "later", "place", "seen", "specs", "table", "without"]
