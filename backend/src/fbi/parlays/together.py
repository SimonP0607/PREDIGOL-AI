"""Several things of ONE match in a parlay (IA-726, ``together-v1``; the owner's tenth axis, 2-ene-2027: «uno puede combinar cuantas selecciones uno quiera de un
partido en especial… y hay que entender bien esa fórmula matemática»): how likely they are all at once, and about what a house pays for them together. Pure.

WHY THEY ARE NOT MULTIPLIED
---------------------------
Two things of one match share its goals. Measured on 5,437 matches with the page's figures (15-oct to 30-dic-2026): over 2.5 and both sides scoring came in together 44.6 times of a
hundred and multiplying says 32.1; over 2.5 and not both, 11.4 and 24.7. Between DISTINCT matches multiplying is right (6,301 matches, 70 days: two to six selections, never more than
one point from what happened): that is not done here.

HOW LIKELY
----------
* What is asked of the goals - of the match or of a half - is counted on the ONE account of the goals its page is written from (``goals_of``: the distribution over the score that says
  the page's result and over/under 2.5 to the digit; the same one Mercados reads). All of them at once is a sum over that distribution. On those 5,437 matches it was within 1.2 points of
  what happened in each of sixteen pairs.
* Corners, cards and shots have accounts of their own. With the goals, and with each other, what was measured on 59,252 matches is used (``measured_pairs.json``: how many times more often
  than multiplying two such things come out), and only where its interval leaves no doubt; goals and corners hardly touch (x0.98). Two things of the SAME count - over 8.5 corners and the
  home side over 4.5 - are not put together: nothing says how often both come in.

WHAT A HOUSE PAYS
-----------------
Not the product of its prices either. A house keeps on the two together the same share it keeps on each, and corrects for how they go together: its price is about

    a x b x (the two figures multiplied / the two at once)

Measured on 2-ene-2027 against 13,652 prices that five houses publish for two such things in one market (the result and the total, the result and both scoring, the total and both scoring):
no bias, half of them within 4.5 %, nine of ten within 16 %. Multiplying is off by 12 % on half of them and by 46 % on one of ten. It is an approximation and is said to be one: the price
is the one the house shows when the bet is made.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray

from fbi.forecasting import score_matrix as sm
from fbi.market import reader_lines as rl
from fbi.market.eligibility import CORE, spec_for_key
from fbi.market.rules import Rule, rule_for
from fbi.odds.quote_taxonomy import BetSpec
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status, market_outcome

VERSION: Final = "together-v1"
FILE: Final = Path(__file__).with_name("measured_pairs.json")
CENT: Final = Decimal("0.01")
NEVER: Final = 1e-4
"""Under one in ten thousand two things cannot come in at once: one says the contrary of the other."""
INSIDE: Final = 0.995
"""From here on one of the two already holds the other: «gana» and «gana o empata» are one bet, and the second only costs its margin."""
ROWS: Final = 11
"""Goals of each side looked at (0 to 10) where nobody states the goals of the match."""
GOALS: Final = frozenset({"goals", "goals_half"})
"""The families of rules that are read off the goals of the match (``fbi.market.rules``)."""

Problem = Literal["contradictorias", "repetida", "sin_medir", "sin_goles"]
"""Why several things of a match are not put together: two that cannot both come in; one that the other already holds; two of one count, whose dependence nobody has measured; or a match whose
page states no account of its goals."""
Mask = NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class Thing:
    """One selection of the match."""

    market: str
    """One of the five (``1X2`` ...) or the stable key of the catalogue (``corners_over_under.FT.match``), as Mi parlay asks for it."""
    selection: str
    line: Decimal
    page: float
    """What the page writes beside its price."""


@dataclass(frozen=True, slots=True)
class Goals:
    """The goals of a match as its page states them, and how they fall in its two halves."""

    matrix: sm.ScoreMatrix
    split: sm.Split


@dataclass(frozen=True, slots=True)
class Together:
    p: float | None
    """All of them at once; None with a ``problem``."""
    multiplied: float
    """What multiplying their figures says."""
    problem: Problem | None = None
    between: tuple[int, int] | None = None
    """Which two of them it is about."""
    measured: bool = True
    """Whether every dependence used is the goals' own or was measured; False: one was not, and counts as none."""

    @property
    def lift(self) -> float | None:
        """How many times more often than multiplying they come in together."""
        return None if self.p is None or self.multiplied <= 0 else self.p / self.multiplied


def goals_of(result: tuple[float, float, float], over: float, *, gate: rl.Gate | None = None) -> Goals | None:
    """The account of the goals of a match whose page gives ``result`` (home, draw, away) and ``over`` 2.5: the one of ``reader_lines.whole_match``, figure by figure (a test holds them
    equal). None when no distribution of goals says them."""
    gate = gate or rl.load()
    line = Decimal("2.5")
    rows = {("1X2", "Home", Decimal(0)): result[0], ("1X2", "Draw", Decimal(0)): result[1], ("1X2", "Away", Decimal(0)): result[2], ("OU", "Over", line): over, ("OU", "Under", line): 1 - over}
    near = sm.nearest(rows, markets=sm.RESULT_AND_TOTAL)
    matrix = None if near is None else sm.stating(sm.build(near.params), rows, home_by=gate.home_by, markets=sm.RESULT_AND_TOTAL)
    return None if matrix is None else Goals(matrix, sm.Split(gate.first_half, **gate.halves))


# ── what a selection asks ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class _Asked:
    spec: BetSpec
    rule: Rule

    @property
    def count(self) -> str:
        """What is counted: the goals, or the corners, the cards or the shots of the match or of a half."""
        return "goals" if self.rule.family in GOALS else self.rule.family


@lru_cache(maxsize=512)
def _asked(market: str) -> _Asked | None:
    spec = spec_for_key(market)
    rule = None if spec is None else rule_for(spec)
    return None if spec is None or rule is None or not rule.liquidable else _Asked(spec, rule)


def _status(asked: _Asked, market: str, selection: str, line: Decimal, goals: dict[str, int]) -> Status | None:
    if market in CORE:
        return market_outcome(market, selection, line, goals["goals_ft_home"], goals["goals_ft_away"])
    return settle_numbers(asked.rule, asked.spec.kind, asked.spec.subject, selection, line, goals)


@lru_cache(maxsize=2048)
def _falls_out(market: str, selection: str, line: Decimal, size: int, halves: bool) -> tuple[Mask, Mask]:
    """Where a selection comes in and where its stake comes back, over every score (or every way the goals fall in the halves), by the rule it is settled with."""
    asked = _asked(market)
    assert asked is not None
    if halves:  # the ways the goals can fall are the same in every match: only how likely each is changes
        ways = sm.by_halves(sm.from_array(np.ones((size, size))), sm.Split(rl.FIRST_HALF))
        cells = [{"goals_ft_home": a + c, "goals_ft_away": b + d, "goals_1h_home": a, "goals_1h_away": b, "goals_2h_home": c, "goals_2h_away": d}
                 for a, b, c, d in zip(ways.home_first.tolist(), ways.away_first.tolist(), ways.home_second.tolist(), ways.away_second.tolist(), strict=True)]
    else:
        cells = [{"goals_ft_home": i, "goals_ft_away": j} for i in range(size) for j in range(size)]
    told = [_status(asked, market, selection, line, c) for c in cells]
    return np.array([s is Status.WIN for s in told]), np.array([s not in (Status.WIN, Status.LOSS) for s in told])


def _of_the_goals(things: Sequence[Thing], goals: Goals | None) -> tuple[list[Mask], list[Mask], NDArray[np.float64] | None]:
    size = ROWS if goals is None else goals.matrix.p.shape[0]
    halves = any((a := _asked(t.market)) is not None and a.rule.measure != "goals_ft" for t in things)
    chance = None if goals is None else sm.by_halves(goals.matrix, goals.split).p if halves else goals.matrix.p.ravel()
    found = [_falls_out(t.market, t.selection, t.line, size, halves) for t in things]
    return [w for w, _ in found], [b for _, b in found], chance


def _clash(a: Mask, b: Mask, chance: NDArray[np.float64] | None) -> Problem | None:
    """Whether one of two things says the contrary of the other, or already holds it: by how likely each score is or, where nobody states the goals of the match, by what each of them asks."""
    both = a & b
    if chance is None:
        return "contradictorias" if not both.any() else "repetida" if np.array_equal(both, a) or np.array_equal(both, b) else None
    p = float(chance[both].sum())
    if p < NEVER:
        return "contradictorias"
    return "repetida" if p >= INSIDE * min(float(chance[a].sum()), float(chance[b].sum())) else None


# ── what was measured between two counts ─────────────────────────────────────────────────────────────────────────────────────────────────────────

_LINES: Final = {"goals": (1.5, 2.5, 3.5), "corners": (8.5, 9.5, 10.5, 11.5), "cards": (3.5, 4.5, 5.5)}


@lru_cache(maxsize=1)
def _pairs() -> dict[tuple[str, str], tuple[tuple[float, float, float], ...]]:
    return {(a, b): tuple((x[0], x[1], x[2]) for x in cells) for a, b, *cells in json.loads(FILE.read_text(encoding="utf-8"))["pairs"]}


def _question(t: Thing) -> tuple[str, bool] | None:
    """The question of ``measured_pairs.json`` a selection asks, and whether it says yes or no to it; the nearest line of its count. None: none of them is near it."""
    asked = _asked(t.market)
    if asked is None or asked.rule.period != "FT" or asked.spec.subject != "match" or asked.count not in _LINES:
        return None
    count, kind = asked.count, asked.spec.kind
    if kind == "over_under":
        line = min(_LINES[count], key=lambda x: (abs(x - float(t.line)), x))
        return f"{count}.over_{str(line).replace('.', '_')}", t.selection == "Over"
    if kind == "both_teams_score":
        return "goals.btts", t.selection == "Yes"
    more = {"Home": (f"{count}.home_more", True), "Away": (f"{count}.away_more", True)}
    if kind == "one_x_two":
        return more.get(t.selection)
    if kind == "double_chance":
        return {"1X": (f"{count}.away_more", False), "X2": (f"{count}.home_more", False)}.get(t.selection)
    if kind == "asian_handicap":  # a side that gives goals has to win; one that is given them has not to lose by more
        mine, theirs = ("home", "away") if t.selection == "Home" else ("away", "home")
        return (f"{count}.{mine}_more", True) if t.line <= 0 else (f"{count}.{theirs}_more", False)
    return None


def factor(a: Thing, b: Thing) -> float | None:
    """How many times more often than multiplying two things of different counts come in together; 1 where the measure leaves a doubt; None where nobody measured it."""
    qa, qb = _question(a), _question(b)
    if qa is None or qb is None:
        return None
    cells = _pairs().get((qa[0], qb[0]))
    if cells is None:
        cells, qa, qb = _pairs().get((qb[0], qa[0])), qb, qa
    if cells is None:
        return None
    lift, low, high = cells[{(True, True): 0, (True, False): 1, (False, True): 2, (False, False): 3}[(qa[1], qb[1])]]
    return lift if low > 1 or high < 1 else 1.0


# ── all of them at once ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def together(things: Sequence[Thing], goals: Goals | None) -> Together:
    """Every one of ``things`` at once, given that none is given back. One alone is what its page says."""
    multiplied = math.prod(t.page for t in things)
    if len(things) < 2:
        return Together(multiplied, multiplied)
    asked = [_asked(t.market) for t in things]
    unknown = next((i for i, a in enumerate(asked) if a is None), None)
    if unknown is not None:
        return Together(None, multiplied, "sin_medir", (0, unknown or 1))
    counts = ["" if a is None else a.count for a in asked]
    for i, j in combinations(range(len(things)), 2):
        if counts[i] == counts[j] != "goals":
            return Together(None, multiplied, "sin_medir", (i, j))
    scored = [i for i, c in enumerate(counts) if c == "goals"]
    p = 1.0
    if len(scored) == 1:
        p = things[scored[0]].page
    elif scored:
        wins, back, chance = _of_the_goals([things[i] for i in scored], goals)
        for (x, i), (y, j) in combinations(enumerate(scored), 2):
            if (clash := _clash(wins[x], wins[y], chance)) is not None:
                return Together(None, multiplied, clash, (i, j))
        if chance is None:
            return Together(None, multiplied, "sin_goles", (scored[0], scored[1]))
        decided = ~np.logical_or.reduce(back)
        every = float(chance[np.logical_and.reduce(wins) & decided].sum())
        if every < NEVER:  # two by two they could; all of them at once, no
            return Together(None, multiplied, "contradictorias", (scored[0], scored[-1]))
        p = every / float(chance[decided].sum())
    measured = True
    others = [i for i, c in enumerate(counts) if c != "goals"]
    for i in others:
        p *= things[i].page
    for i, j in combinations(range(len(things)), 2):
        if counts[i] != counts[j]:
            how = factor(things[i], things[j])
            measured = measured and how is not None
            p *= 1.0 if how is None else how
    return Together(min(p, min(t.page for t in things)), multiplied, measured=measured)


def pays(odds: Sequence[Decimal], found: Together) -> Decimal | None:
    """About what a house that pays ``odds`` for each pays for all of them: its prices multiplied, corrected by how they go together. Never less than the best of them alone."""
    if found.p is None or found.lift is None or len(odds) < 1:
        return None
    about = Decimal(str(math.prod(float(o) for o in odds) / found.lift)).quantize(CENT, ROUND_HALF_UP)
    return max(about, *odds)


__all__ = ["VERSION", "Goals", "Problem", "Thing", "Together", "factor", "goals_of", "pays", "together"]
