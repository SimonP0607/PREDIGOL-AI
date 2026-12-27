"""What each man who starts a match will do in it (sixth axis, IA-584): ``starters-v1``. Pure: no database, no clock.

THE QUESTION. The owner's list of markets (25-dec-2026) has the players in it «únicamente con datos y alineaciones suficientes». So nothing is said of a man
before the OFFICIAL SHEET says he starts; from then on, the chance that he scores (one or more, two or more), gives an assist, has one, two or three shots on
target, commits one to four fouls and sees a card.

HOW. The mean of his count is three things multiplied:

* what his SIDE is said to count in this match: its goals, its shots on target, its fouls, its cards, stated with their match (``fbi.familylevel.match_job``:
  the strengths of the two teams, the count of the rival, who is missing). So a player's figure comes from the same place as the match's;
* his PART of what his team counts while he is on the pitch, over his matches of the last year and a half, the newest weighing most (``HALF_LIFE_DAYS``), held
  to the part of a man of his position by ``Stat.hold`` counts: three matches say little on their own;
* the MINUTES he plays when he starts, over ninety: his own, held to the usual ones by three matches.

A count of that mean (a Poisson, or a negative binomial where the counts are more spread) gives the chance of passing each line; and THE CORRECTION puts it
where it happened: every week, by line and position, a level, a slope and a curve learnt from the last ``LEARN_DAYS`` days, and the level of the competition
over the last ``LEAGUE_DAYS`` held to nothing by ``LEAGUE_HOLD``. ``starters.json`` holds what twelve months of matches already played taught
(``scripts/ia_starters.py learn``); each week the job learns again from what this module itself said, and what the file knows weighs less as its days pass.

WHAT A ZERO IS. The source left a count EMPTY when it was zero (six of ten empty shots until September 2026, one of ten since), so an empty count is a zero
in a match that brings that count - and a match in which nobody has one shot on target, or one foul, does not bring it: that is how three leagues (the third
German one, Korea's, Ukraine's) stopped having them in October 2026. ``player-engine-v2`` left the empty ones out with their minutes and so said that one
starter in seven scored when one in ten did.

WHAT IS NOT SAID. The shots of a man in all. The source counts them without the blocked ones - all the players of a team add up to three of every four of its
shots -, it changed how twice between September and December 2026, and the houses settle that market with the blocked ones in: «no evaluable».

MEASURED (1 oct - 27 dec 2026, each week learnt from the weeks before it, 115,807 starts in 72 competitions): the eleven lines pass the test a figure needs to
be shown to a reader (IA-571: within a point and a half in all and within two points in every stretch of five with a thousand cases). ``starters.json`` says
by how much; the guide is ``docs/owner/IA_584_LO_QUE_HACE_CADA_TITULAR.md``.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

VERSION: Final = "starters-v1"
FILE: Final = Path(__file__).with_name("starters.json")

STATS: Final = ("goals", "assists", "shots_on", "fouls", "cards")
LINES: Final[Mapping[str, tuple[float, ...]]] = {"goals": (0.5, 1.5), "assists": (0.5,), "shots_on": (0.5, 1.5, 2.5), "fouls": (0.5, 1.5, 2.5, 3.5), "cards": (0.5,)}
POSITIONS: Final = ("G", "D", "M", "F", "?")
"""As the official sheet gives them: goalkeeper, defender, midfielder, forward; ``?`` when it does not."""
SHOWN_BY_SOMEONE: Final = ("shots_on", "fouls")
"""The counts that a match may not bring: it does when at least one man has one. Goals, assists and cards are always known."""

HALF_LIFE_DAYS: Final = 300.0
HISTORY_DAYS: Final = 550
MIN_MEN: Final = 20
"""The men with minutes a past match needs, both sides together: fewer is a match half read."""
USUAL_MINUTES: Final = 80.0
USUAL_MINUTES_KEEPER: Final = 89.5
MINUTES_HOLD: Final = 3.0
LEARN_DAYS: Final = 60
LEAGUE_DAYS: Final = 120
LEAGUE_HOLD: Final = 400.0
RIDGE: Final = 20.0
MIN_CHANCE: Final = 1e-5

Array = NDArray[np.float64]


# ── his part and his minutes ────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Past:
    """One match a man has played: his minutes, whether he started, his counts and those of all the men of his side; a count the match does not bring is in
    neither of the two."""

    kickoff: datetime
    minutes: int
    started: bool
    his: Mapping[str, int]
    side: Mapping[str, int]


def weight(kickoff: datetime, at: datetime) -> float:
    """What a match weighs: half as much every ``HALF_LIFE_DAYS``."""
    return float(0.5 ** (max(0.0, (at - kickoff).total_seconds() / 86400.0) / HALF_LIFE_DAYS))


@dataclass(frozen=True, slots=True)
class Stat:
    """How one count is said: what was measured of it."""

    hold: float
    """The counts of a team that hold a man's part to his position's."""
    phi: float
    """The dispersion of the count; zero is a Poisson."""
    base: Mapping[str, float]
    """The part of a man of each position in what his team counts while he is on the pitch."""


def part(past: Iterable[tuple[Past, float]], stat: str, position: str, how: Stat) -> float:
    """His part of what his team counts while he is on the pitch."""
    mine = theirs = 0.0
    for p, w in past:
        if stat in p.side:
            mine += w * p.his.get(stat, 0)
            theirs += w * p.side[stat] * p.minutes / 90.0
    return (mine + how.hold * how.base[position]) / (theirs + how.hold)


def minutes_when_starting(past: Iterable[tuple[Past, float]], position: str) -> float:
    """The minutes he plays when he starts."""
    usual = USUAL_MINUTES_KEEPER if position == "G" else USUAL_MINUTES
    played = starts = 0.0
    for p, w in past:
        if p.started:
            played += w * p.minutes
            starts += w
    return (played + MINUTES_HOLD * usual) / (starts + MINUTES_HOLD)


def over(mean: float | Array, phi: float, line: float) -> Array:
    """The chance that a count of this mean passes a half line: a Poisson, or a negative binomial of dispersion ``phi``."""
    mu = np.maximum(np.asarray(mean, dtype=float), 1e-6)
    below = np.zeros_like(mu)
    for k in range(math.floor(line) + 1):
        if phi < 1e-6:
            below += np.exp(k * np.log(mu) - mu - math.lgamma(k + 1))
        else:
            r = 1.0 / phi
            below += np.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1) + r * np.log(r / (r + mu)) + k * np.log(mu / (r + mu)))
    return np.asarray(np.clip(1.0 - below, MIN_CHANCE, 1.0 - MIN_CHANCE), dtype=float)


# ── the correction ──────────────────────────────────────────────────────────────────────────────────────────────

def _logit(p: Array) -> Array:
    return np.asarray(np.log(p / (1.0 - p)), dtype=float)


def _sigmoid(x: Array) -> Array:
    return np.asarray(1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0))), dtype=float)


def _terms(p: Array) -> Array:
    z = _logit(p)
    return np.column_stack([np.ones(len(z)), z, z * z / 4.0])


@dataclass(frozen=True, slots=True)
class Curve:
    """The level, the slope and the curve of one line and position, and how sure they are (the curvature of what taught them)."""

    terms: tuple[float, float, float] = (0.0, 1.0, 0.0)
    sure: tuple[tuple[float, float, float], ...] = ((0.0, 0.0, 0.0),) * 3


@dataclass(frozen=True, slots=True)
class Line:
    """The correction of one line: a curve per position and the level of each competition."""

    curves: Mapping[str, Curve] = field(default_factory=dict)
    leagues: Mapping[int, tuple[float, float]] = field(default_factory=dict)
    """By competition: what happened less what was said, and the information behind it."""

    def league(self, competition: int) -> float:
        got, info = self.leagues.get(competition, (0.0, 0.0))
        return got / (info + LEAGUE_HOLD)

    def of(self, chance: Array, position: Array, competition: Array) -> Array:
        """What is said where the count alone says ``chance``: one start a row, its position by its index in ``POSITIONS``."""
        terms = np.array([self.curves.get(p, Curve()).terms for p in POSITIONS], dtype=float)[position.astype(int)]
        leagues, where = np.unique(competition, return_inverse=True)
        level = np.array([self.league(int(c)) for c in leagues], dtype=float)[where]
        return np.asarray(np.clip(_sigmoid((_terms(chance) * terms).sum(axis=1) + level), MIN_CHANCE, 1.0 - MIN_CHANCE), dtype=float)

    def says(self, chance: float, position: str, competition: int) -> float:
        """The same for one man."""
        return float(self.of(np.array([chance]), np.array([POSITIONS.index(position)], dtype=float), np.array([competition], dtype=float))[0])


@dataclass(frozen=True, slots=True)
class Said:
    """What was said of some starts and what happened, for one count: one array per column."""

    mean: Array
    position: Array
    """The index in ``POSITIONS``."""
    competition: Array
    days: Array
    """Days before the moment the week begins."""
    count: Array

    def __len__(self) -> int:
        return len(self.mean)


def _fit(x: Array, y: Array, start: Array, sure: Array) -> tuple[Array, Array]:
    """The terms that say best what happened, held to ``start`` as strongly as ``sure`` says, and the curvature of the data alone."""
    w = start.copy()
    held = sure + RIDGE * np.eye(len(start))
    curvature = np.zeros_like(held)
    for _ in range(25):
        p = _sigmoid(x @ w)
        curvature = (x * (p * (1.0 - p))[:, None]).T @ x
        step = np.linalg.solve(curvature + held, x.T @ (y - p) - held @ (w - start))
        w = w + step
        if float(np.abs(step).max()) < 1e-7:
            break
    return w, curvature


def learnt(line: float, how: Stat, said: Said, before: Line, *, kept: float, kept_leagues: float) -> Line:
    """The correction of a line for the week that begins: from what was said of the starts of the last days and what happened, and from the correction
    ``before``, which counts for what is left of its window (``kept`` and ``kept_leagues``: one the day it was learnt, zero once its days are gone)."""
    p = over(said.mean, how.phi, line)
    y = (said.count > line).astype(float)
    x = _terms(p)
    recent = said.days <= LEARN_DAYS
    curves: dict[str, Curve] = {}
    q = np.zeros(len(said))
    for i, position in enumerate(POSITIONS):
        old = before.curves.get(position, Curve())
        prior = kept * np.array(old.sure, dtype=float)
        mine = said.position == i
        k = mine & recent
        w, curvature = _fit(x[k], y[k], np.array(old.terms, dtype=float), prior)
        total = prior + curvature
        curves[position] = Curve((float(w[0]), float(w[1]), float(w[2])), tuple((float(r[0]), float(r[1]), float(r[2])) for r in total))
        q[mine] = _sigmoid(x[mine] @ w)
    leagues: dict[int, tuple[float, float]] = {c: (kept_leagues * got, kept_leagues * info) for c, (got, info) in before.leagues.items() if kept_leagues > 0}
    in_window = said.days <= LEAGUE_DAYS
    for c in np.unique(said.competition[in_window]):
        k = in_window & (said.competition == c)
        got, info = leagues.get(int(c), (0.0, 0.0))
        leagues[int(c)] = (got + float((y[k] - q[k]).sum()), info + float((q[k] * (1.0 - q[k])).sum()))
    return Line(curves, leagues)


# ── what is said of one man ─────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Known:
    """Everything a week says with."""

    stats: Mapping[str, Stat]
    lines: Mapping[tuple[str, float], Line]
    left_out: Mapping[tuple[str, float], frozenset[int]] = field(default_factory=dict)
    """The competitions where a line did not say well: there it is not said."""
    measured: Mapping[str, Any] = field(default_factory=dict)
    digest: str = ""
    file: str = ""
    """The digest of the measurement file all of it started from: the same as ``digest`` until a week is learnt."""


@dataclass(frozen=True, slots=True)
class Chance:
    """What is said of one count of one man."""

    stat: str
    side: float
    """What his side is said to count."""
    part: float
    minutes: float
    mean: float
    over: Mapping[float, float]
    """The chance of passing each line, once corrected; a line that is not said in his competition is not here."""


def says(known: Known, stat: str, *, side: float, past: Sequence[tuple[Past, float]], position: str, competition: int, minutes: float) -> Chance:
    """One count of a man who starts, given what his side is said to count."""
    how = known.stats[stat]
    his = part(past, stat, position, how)
    mean = side * his * minutes / 90.0
    out: dict[float, float] = {}
    ceiling = 1.0
    for line in LINES[stat]:
        chance = min(known.lines[(stat, line)].says(float(over(mean, how.phi, line)), position, competition), ceiling)
        ceiling = chance  # two or more is never likelier than one or more
        if competition not in known.left_out.get((stat, line), frozenset()):
            out[line] = chance
    return Chance(stat, side, his, minutes, mean, out)


# ── the file ────────────────────────────────────────────────────────────────────────────────────────────────────

def line_as_json(line: Line) -> dict[str, Any]:
    return {"curves": {p: {"terms": [round(x, 6) for x in c.terms], "sure": [[round(x, 3) for x in r] for r in c.sure]} for p, c in line.curves.items()},
            "leagues": {str(c): [round(got, 3), round(info, 3)] for c, (got, info) in sorted(line.leagues.items())}}


def line_from_json(body: Mapping[str, Any]) -> Line:
    curves: dict[str, Curve] = {}
    for position, c in body["curves"].items():
        if position not in POSITIONS or len(c["terms"]) != 3 or [len(r) for r in c["sure"]] != [3, 3, 3]:
            raise ValueError(f"{position}: a position or a shape that does not exist")
        a, b, d = (float(x) for x in c["terms"])
        curves[str(position)] = Curve((a, b, d), tuple((float(r[0]), float(r[1]), float(r[2])) for r in c["sure"]))
    return Line(curves, {int(c): (float(x[0]), float(x[1])) for c, x in body["leagues"].items()})


def digest_of(lines: Mapping[tuple[str, float], Line], stats: Mapping[str, Stat]) -> str:
    said = {"stats": {s: [h.hold, h.phi, dict(h.base)] for s, h in sorted(stats.items())},
            "lines": {f"{s}:{ln}": line_as_json(x) for (s, ln), x in sorted(lines.items())}}
    return hashlib.sha256(json.dumps(said, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:10]


def parse(body: Mapping[str, Any]) -> Known:
    """What a measurement file knows; one of another version, or with a count, a line or a position this does not know, is refused."""
    if body.get("version") != VERSION:
        raise ValueError(f"the measurement is of {body.get('version')!r}, not of {VERSION}")
    if set(body["stats"]) != set(STATS):
        raise ValueError(f"the counts are {sorted(body['stats'])}, not {sorted(STATS)}")
    stats: dict[str, Stat] = {}
    lines: dict[tuple[str, float], Line] = {}
    out: dict[tuple[str, float], frozenset[int]] = {}
    for stat, m in body["stats"].items():
        if set(m["base"]) != set(POSITIONS) or {float(x) for x in m["lines"]} != set(LINES[stat]):
            raise ValueError(f"{stat}: a position or a line that does not exist")
        stats[stat] = Stat(float(m["hold"]), float(m["phi"]), {p: float(x) for p, x in m["base"].items()})
        for line, said in m["lines"].items():
            lines[(stat, float(line))] = line_from_json(said)
            out[(stat, float(line))] = frozenset(int(c) for c in said["measured"]["left_out"])
    digest = digest_of(lines, stats)
    return Known(stats, lines, out, body, digest, digest)


@lru_cache(maxsize=1)
def load() -> Known:
    return parse(json.loads(FILE.read_text(encoding="utf-8")))


__all__ = ["FILE", "HALF_LIFE_DAYS", "HISTORY_DAYS", "LEAGUE_DAYS", "LEAGUE_HOLD", "LEARN_DAYS", "LINES", "MIN_MEN", "POSITIONS", "SHOWN_BY_SOMEONE", "STATS",
           "VERSION", "Chance", "Curve", "Known", "Line", "Past", "Said", "Stat", "digest_of", "learnt", "line_as_json", "line_from_json", "load",
           "minutes_when_starting", "over", "parse", "part", "says", "weight"]
