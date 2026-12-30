"""The probability a reader gets beside every price of Mercados (IA-571, ``reader_lines-v1``; the owner's sixth axis). Reading only: nothing is
fitted, stored or asked of a model here.

Until now C-14 gave a reader three markets - the result, over/under 2.5 and both teams to score - and every other price came alone: on
26 Dec 2026, 407 of the 20,373 prices of 59 matches carried PrediGol's figure. What PrediGol knew of the rest was already computed and kept
for the owner. This module says of each price the ONE figure a reader may be given, in this order:

1. what the page of the match already states of it: the forecast (``forecast.stated_rows``: the caller's, untouched). Two numbers for one bet on one
   page would be worse than none.
2. the goals, read off the forecast itself: the score matrix closest to its calibrated result and over/under 2.5, moved as little as it takes to say
   them exactly (``whole_match``). Every total, every handicap - Asian or European -, draw no bet, the double chance, each side's goals, odd or
   even, every exact score and the bets that ask something else of the goals (``fbi.market.score_events``: to win to nil, the result and both teams to
   score...) are sums over that one distribution, so over 1.5 is never less likely than over 2.5; and so are the goals of each half, half time / full
   time and the half with more goals, falling in the two halves as they were measured to (``score_matrix.Split``). A match with no calibrated
   forecast has none of these.
3. the corners, the cards and the shots: the families with the level of the week (``family-level-v1``, ``family-own-v1``) and, for the cards,
   the yellow cards and the shots, whose level is not the same in every league, that of the match's own and, in the cards, the past meetings of the two
   teams (``family-league-v2``, IA-575 and IA-580). With ``FBI_FAMILY_MATCH`` on they are read off ``family-match-v1`` instead: the same, with what the match
   itself says of each - how strong each side is, and the other counts (IA-582) - and with who is missing from each side when it is known (IA-578). Each line
   is corrected and let through by the measurement (``fbi.market.reader_lines``). What a family does not store is read off what it
   does: whole and quarter lines, the corners and the shots of a half (``fbi.market.half_counts``), and the handicaps of corners and of cards, which
   are the difference between the two sides' counts.

THE LINES THE OWNER SIGNED (17-dec-2026: twenty-five of the corners, the cards, the yellow cards and the half with more goals, read off ``family-v1``
with a calibration fitted once, or none) are said with 2 and 3 like every other, and the page's own block of them with the same number (IA-579,
``forecast.as_measured``). Set against each other on the 18,590 matches of a year, over 2.5 yellow cards and over 2.5 of the home side are signed 2.4 and
3.1 points too high and off in 11 and 4 of 68 competitions, and measured in none; and no signed line is said better than its measured one by more
than chance (``docs/owner/IA_579_UNA_SOLA_CIFRA_TAMBIEN_EN_LAS_LINEAS_FIRMADAS.md``). A signed line keeps its number where nothing measured says it.

WHAT HARDLY EVER HAPPENS (IA-597). A house prices the 10:9 and over 9.5 goals. No line of its own can be measured on what comes in once in fifty thousand
matches, and it needs none: a reader is told «less than 1 %» (or «more than 99 %»), and that saying is what was measured, over every figure of the
market under half a point or over 99.5 (``ReaderLines.end``).

A line that did not pass its test, a count that is off in the match's own competition (``rl.Gate.quiet``), a match whose data is not fit and a
market no model covers get nothing: the price is shown alone.
``FBI_READER_LINES`` (off, on) lets a reader have 2, 3 and the signed lines of 1; off, C-14 answers as it always did.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services import forecast as forecast_service
from fbi.api.switches import family_match_on
from fbi.forecasting import score_matrix as sm
from fbi.market import count_difference, half_corners, half_counts, score_events
from fbi.market import reader_lines as rl
from fbi.market.catalogue import market_key_for
from fbi.market.reader_lines import HALF, ZERO, Gate, Ladder, Result, line_of
from fbi.odds.quote_taxonomy import SHOWN, BetSpec
from fbi.picks.count_settlement import score_of

ORIGIN: Final = rl.VERSION
LEVEL_ORIGIN: Final = "family-level-v1"
"""The families with the week's level (IA-564, ``fbi.familylevel.level.VERSION``: the API does not import that package, and a test holds the
two equal)."""
OWN_ORIGIN: Final = "family-own-v1"
"""The counts no family states, the shots (IA-567, ``fbi.familylevel.own.VERSION``; the same test)."""
LEAGUE_ORIGIN: Final = "family-league-v2"
"""The counts stated with the level of their competition and, the cards, with the past meetings of the two teams (IA-575, IA-580, ``fbi.familylevel.league.VERSION``; the same test)."""
LEAGUE_COUNTS: Final = ("CARDS_", "YELLOW_", "SHOTS_")
"""What the units of those counts begin with. A reader gets them from ``LEAGUE_ORIGIN`` alone: that is what was measured, and without it
their prices are shown alone."""

MATCH_ORIGIN: Final = "family-match-v1"
"""The same counts stated again with their match: what it says of each and who is missing from it (IA-582, IA-578, ``fbi.familylevel.match_job.VERSION``;
the same test)."""
MATCH_COUNTS: Final = ("CORNERS_", "SOT_", "FOULS_", *LEAGUE_COUNTS)
WHO_PLAYS: Final[Mapping[str, str]] = {"-match-sheet": "alineaciones_oficiales", "-match-list": "bajas_conocidas"}
"""How it was known who is missing: what the name of the model of those rows ends with (``fbi.familylevel.match_job.model_of``)."""

TOTAL_LINES: Final = tuple(Decimal(n) + HALF for n in range(10))
"""0.5 ... 9.5: the half lines of the match's goals the matrix is read at (and those of a side's)."""
MARGIN_LINES: Final = tuple(Decimal(n) + HALF for n in range(-7, 7))
"""-6.5 ... 6.5: the half lines of the difference of goals: a handicap is a line of it."""
HALF_COUNT_LINES: Final[Mapping[str, tuple[Decimal, ...]]] = {
    "CORNERS": tuple(Decimal(n) + HALF for n in range(13)), "SHOTS": tuple(Decimal(n) + HALF for n in range(31)),
    "SOT": tuple(Decimal(n) + HALF for n in range(16))}
"""The half lines the corners, the shots and the shots on target of a half are read at, from 0.5 to where nothing is left to say."""
BEYOND: Final[Mapping[str, tuple[Decimal, ...]]] = {"CORNERS_OU": tuple(Decimal(n) + HALF for n in (0, 1, 2, 3, 19, 20, 21, 22))}
"""The half lines the houses ask for on either side of the ones a family stores (4.5 to 18.5 corners of a match): read off the same count (IA-597)."""
HALVES: Final = half_counts.HALVES
PART_UNITS: Final = frozenset({"OU", "OU_HOME", "OU_AWAY", "AH", "1X2", "DC", "DNB", "BTTS", "OE", "EH", "CS"})
"""The units of the goals of the match; with the half after them (``OU_1H``) they are the half's."""
MATCH_UNITS: Final = PART_UNITS | {"OE_HOME", "OE_AWAY"}
"""And the ones only the whole match has: whether the goals of one side are odd or even."""
EVENTS: Final[Mapping[str, BetSpec]] = {
    key: s for s in SHOWN if s.kind in (*score_events.ON_ONE_COUNT, *score_events.ON_BOTH_HALVES) and (key := market_key_for(s)) is not None}
"""The bets that are a condition of their own on the goals (IA-577): unit -> what the provider's bet asks."""
COUNT_MARGINS: Final[Mapping[str, tuple[str, str]]] = {f"{count}_{kind}": (count, kind) for count in ("CORNERS", "CARDS") for kind in ("AH", "EH")}
"""The handicaps of corners and of cards: (count, kind of handicap)."""
COUNT_RESULTS: Final[Mapping[str, str]] = {f"{count}_1X2": count for count in ("CORNERS", "CARDS", "YELLOW")}
"""Who takes more of a count, read off the difference between its two sides (IA-629), and the count."""
COUNT_MARGIN_LINES: Final = tuple(Decimal(n) + HALF for n in range(-16, 16))
"""-15.5 ... 15.5: the half lines of the difference of corners or of cards."""

Key = tuple[str, str, Decimal]
"""(market unit of the catalogue, selection, the selection's own line)."""


NO_PRICE: Final = "calibrated_no_market"
"""What the figure of a family rests on (``figure_base``): the model's own number put right - the week's level, its shape - with no price in it."""


@dataclass(frozen=True, slots=True)
class Figure:
    p: float
    """The chance that the bet wins, what is given back left out (``rl.decided``)."""
    as_of: datetime
    base: str | None = NO_PRICE
    """What it rests on; of the goals of the match, what the forecast they are read off rests on."""


@dataclass(slots=True)
class _Set:
    """One market at one line as it is stored: its outcomes and when they were said."""

    p: dict[str, float] = field(default_factory=dict)
    at: datetime | None = None
    model: str = ""


Sets = dict[tuple[str, Decimal], _Set]


def _sets(rows: Iterable[Mapping[str, Any]]) -> Sets:
    out: Sets = {}
    for r in rows:
        s = out.setdefault((str(r["market_key"]), line_of(r["line"])), _Set())
        s.p[str(r["selection"])] = float(r["p"])
        s.at = r["known_at"] if s.at is None else max(s.at, r["known_at"])
        s.model = str(r.get("model_name") or "")
    return out


def who_plays(counts: Sets) -> tuple[str, datetime] | None:
    """How the figures of the counts know who is missing from the match and since when, or None when none of them does. The newest rows say it: once
    the official line-ups are in, every count is stated again with them."""
    known = [(s.at, basis) for s in counts.values() if s.at is not None for ending, basis in WHO_PLAYS.items() if s.model.endswith(ending)]
    if not known:
        return None
    at, basis = max(known)
    return basis, at


def counts_of(level: Sets, own: Sets, league: Sets, match: Sets | None = None) -> Sets:
    """The corners, the cards and the shots a reader's figures are read off: each count from the version it was measured in or, once it is
    stated with its match (``match``), whole from there: never a line of one and the next of the other."""
    base = {**{k: s for k, s in {**level, **own}.items() if not k[0].startswith(LEAGUE_COUNTS)},
            **{k: s for k, s in league.items() if k[0].startswith(LEAGUE_COUNTS)}}
    again = {k: s for k, s in (match or {}).items() if k in base}
    whole = {count for count in MATCH_COUNTS if (lines := {k for k in base if k[0].startswith(count)}) and lines <= again.keys()}
    return {**base, **{k: s for k, s in again.items() if k[0].startswith(tuple(whole))}} if whole else base


def european(margin: Ladder, selection: str, line: Decimal) -> float | None:
    """The result once the home side is given ``line`` whole goals, corners or cards: read off the difference, like every other handicap."""
    up, down = margin.over.get(-line + HALF), margin.over.get(-line - HALF)
    if up is None or down is None:
        return None
    return {"Home": up, "Draw": down - up, "Away": 1.0 - down}.get(selection)


def _tail(pmf: NDArray[np.float64], lines: Iterable[Decimal], *, zero: int = 0) -> Ladder:
    """P(the count passes x) at each half line, from its distribution; ``zero`` is where the count is nought."""
    left = np.concatenate([np.cumsum(pmf[::-1])[::-1], [0.0]])
    return Ladder({x: float(left[min(max(math.floor(x) + 1 + zero, 0), pmf.size)]) for x in lines})


@dataclass(frozen=True, slots=True)
class Goals:
    """The goals of the match, or of one of its halves: the distribution over the score, and what is read off it - the result, the total, each
    side's and the difference."""

    score: sm.ScoreMatrix
    result: Result
    total: Ladder
    home: Ladder
    away: Ladder
    margin: Ladder

    @classmethod
    def of(cls, score: sm.ScoreMatrix) -> Goals:
        p, n = score.p, score.p.shape[0]
        i, j = np.indices((n, n))
        margin = np.bincount((i - j + n - 1).ravel(), weights=p.ravel())
        return cls(score, Result(float(margin[n:].sum()), float(margin[n - 1]), float(margin[:n - 1].sum())),
                   _tail(np.bincount((i + j).ravel(), weights=p.ravel()), TOTAL_LINES), _tail(p.sum(axis=1), TOTAL_LINES), _tail(p.sum(axis=0), TOTAL_LINES),
                   _tail(margin, MARGIN_LINES, zero=n - 1))

    def both_score(self, selection: str) -> float | None:
        yes = float(self.score.p[1:, 1:].sum())
        return {"Yes": yes, "No": 1.0 - yes}.get(selection)

    def parity(self, selection: str, side: str = "") -> float | None:
        """Whether the goals - of both sides, or of one (``HOME``, ``AWAY``) - are an odd number."""
        i, j = np.indices(self.score.p.shape)
        count = {"": i + j, "HOME": i, "AWAY": j}[side]
        odd = float(self.score.p[count % 2 == 1].sum())
        return {"Odd": odd, "Even": 1.0 - odd}.get(selection)

    def exactly(self, selection: str) -> float | None:
        """The chance of one score, "2:1"; nought for one beyond the matrix, which holds every goal there is to say something of."""
        home, away = score_of(selection)
        return float(self.score.p[home, away]) if max(home, away) <= self.score.max_goals else 0.0

    def comes_in(self, spec: BetSpec, selection: str, line: Decimal) -> float:
        """The chance of a bet that is a condition on these goals (``score_events.ON_ONE_COUNT``)."""
        home, away = np.indices(self.score.p.shape)
        return float(self.score.p[score_events.on_one_count(spec.kind, spec.subject, selection, line, home, away)].sum())


@dataclass(frozen=True, slots=True)
class WholeMatch:
    """The goals of a match as its calibrated forecast says them, and how they fall in its two halves."""

    goals: Goals
    split: sm.Split
    """How they fall in the two halves (``rl.Gate.first_half`` and ``halves``)."""
    at: datetime
    base: str | None = None

    def part(self, period: str) -> Goals:
        """The goals of the match (``FT``) or of a half."""
        if period == "FT":
            return self.goals
        return Goals.of(sm.half(self.goals.score, self.split, second=period != "1H"))

    def in_both_halves(self, spec: BetSpec, selection: str) -> float:
        """The chance of a bet that is a condition on the goals of each half (``score_events.ON_BOTH_HALVES``)."""
        ways = sm.by_halves(self.goals.score, self.split)
        hits = score_events.on_both_halves(spec.kind, spec.subject, selection, (ways.home_first, ways.away_first), (ways.home_second, ways.away_second))
        return float(ways.p[hits].sum())

    def half_time_full_time(self) -> dict[str, float]:
        """In the words of the price tables: "Home/Draw" is a home side ahead at half time that does not win."""
        return {f"{first}/{last}": p for (first, last), p in sm.half_time_full_time(self.goals.score, self.split).items()}

    def busier_half(self, side: str) -> dict[str, float]:
        """The half with more goals: of the match, or of one side (``HOME``, ``AWAY``)."""
        first, level, second = sm.busier_half(self.goals.score, self.split, side)
        return {"1st Half": first, "Draw": level, "2nd Half": second}


EACH_GOAL_ALONE: Final = sm.Split(rl.FIRST_HALF)
"""How the goals fall in the halves while no measurement says otherwise."""
SAID: Final = sm.RESULT_AND_TOTAL
"""What the goals of a match are read off (IA-624): who wins and over/under 2.5. Until then both teams to score was a third thing they had to say, and
its figure is put right on its own: once its price was older than six hours it was said with none beside a result and a total that had theirs, and
one match in twenty had no distribution of goals that said the three, so nothing else of its goals could be said. Read off the other two, it
says what happened as well as its own figure did and nearer on the whole (``docs/owner/IA_624_UNA_SOLA_CUENTA_DE_GOLES.md``)."""
STATED: Final = tuple((market, selection, line_of(line)) for market, selections, line in SAID for selection in selections)
"""The five calibrated figures of a forecast they are read off."""


def whole_match(stated: Mapping[Key, tuple[float, datetime]], *, base: str | None = None, home_by: tuple[float, float] = (0.0, 0.0),
                split: sm.Split = EACH_GOAL_ALONE) -> WholeMatch | None:
    """The goals of the match read off its calibrated result and total; None while one of the figures is missing, or when no score distribution says them.

    The goal models' own kind of matrix (independent goals with Dixon-Coles' correction of the low scores) at the parameters whose
    figures are closest, with the home side's wins as they are told apart (``home_by``: ``rl.Gate``), moved as little as it takes to say
    them exactly (``score_matrix.stating``). Every other market of the goals, of the match and of its halves, is a sum over that one
    distribution: a reader sees again, to the digit, what the page states, and no two figures of the match contradict."""
    if any(k not in stated for k in STATED):
        return None
    said = {(m, s, Decimal(line)): stated[(m, s, line)][0] for m, s, line in STATED}
    found = sm.nearest(said, markets=SAID)
    score = None if found is None else sm.stating(sm.build(found.params), said, home_by=home_by, markets=SAID)
    return None if score is None else WholeMatch(Goals.of(score), split, max(stated[k][1] for k in STATED), base)


class ReaderLines:
    """Every figure a reader may be given of the prices of one match."""

    def __init__(self, *, gate: Gate, stated: Mapping[Key, tuple[float, datetime]], signed: Sets, counts: Sets,
                 stated_base: str | None = None) -> None:
        self.gate, self.base = gate, counts
        self.who_plays = who_plays(counts)
        self.whole = whole_match(stated, base=stated_base, home_by=gate.home_by, split=sm.Split(gate.first_half, **gate.halves))
        self.signed = {k: s for k, s in signed.items() if not self._measured(*k)}
        self._parts: dict[str, Goals] = {}
        self._both: dict[str, dict[str, float]] = {}
        self._ladders: dict[str, tuple[Ladder, datetime] | None] = {}
        self._results: dict[str, tuple[Result, datetime] | None] = {}
        self._differences: dict[str, tuple[Ladder, datetime] | None] = {}
        self._counts: dict[str, tuple[NDArray[np.float64], datetime] | None] = {}
        self._every: ReaderLines | None = None

    # -- what a unit is ---------------------------------------------------------------------------------------------------------------------

    def _measured(self, unit: str, line: Decimal) -> bool:
        """Whether a line the owner signed is said here by what was measured: its count is stated for this match, or its goals are, and it passed."""
        there = self.whole is not None if unit == "HSH" or unit.startswith("HSH_") else (unit, line) in self.base
        return there and self.gate.allows(unit, line)

    def figure(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        """The figure of a price, or None: no model covers it, its line did not pass, or it would read «0 %» or «100 %» (``end``)."""
        found = self._figure(unit, selection, line_of(line))
        return found if found is not None and rl.sayable(found.p) else None

    def end(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        """The figure of a price that hardly ever comes in, or nearly always does: under half a point or over 99.5, so what a reader is told of it is
        «less than 1 %» or «more than 99 %» (IA-597). The houses price the 10:9, and no line of its own can be measured on what happens once in
        fifty thousand matches: what was measured is the saying, over every figure of the market at an end (``rl.ends_hold``). None for any
        other figure, whether it passed or not."""
        if unit not in self.gate.ends:
            return None
        if self._every is None:
            self._every = self._with_every_line()
        found = self._every._figure(unit, selection, line_of(line))
        return found if found is not None and not rl.sayable(found.p) else None

    def told(self, unit: str, selection: str, line: Decimal, odds: float | None = None) -> Figure | None:
        """What a reader is told of a price: its figure or, of what hardly ever happens and what nearly always does, the one that says so - unless its
        best price (``odds``) says it does happen (``rl.beside``)."""
        found = self.figure(unit, selection, line)
        if found is not None:
            return found
        last = self.end(unit, selection, line)
        return last if last is not None and rl.beside(last.p, odds) else None

    def _with_every_line(self) -> ReaderLines:
        """The same match read with every line let through. What no line changes - the goals, each count and its ladder - is read once for both."""
        out = copy.copy(self)
        out.gate = self.gate.every_line()
        out._results, out._differences = {}, {}
        return out

    def error(self, unit: str, selection: str, line: Decimal) -> tuple[float, int] | None:
        """(error, matches) measured for the figure of a price: the largest error of the lines it is settled on and the fewest matches. The
        handicaps are measured by the home side's line. A figure at an end has the error of the ends of its market. None for one that was not
        measured here (a line the owner signed)."""
        if self.figure(unit, selection, line) is None and self.end(unit, selection, line) is not None:
            return self.gate.ends[unit]
        at = line_of(-line if "AH" in unit.split("_") and selection == "Away" else line)
        found = [self.gate.error(unit, leg, selection) for leg in rl.legs(at)]
        told = [x for x in found if x is not None]
        return (max(e for e, _ in told), min(n for _, n in told)) if len(told) == len(found) else None

    def _figure(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        signed = self.signed.get((unit, line))
        if signed is not None and signed.at is not None and selection in signed.p:
            return Figure(signed.p[selection], signed.at)
        if unit in EVENTS:
            return self._of_an_event(EVENTS[unit], unit, selection, line)
        base, _, period = unit.rpartition("_")
        if period in HALVES and base in PART_UNITS:
            return self._of_the_goals(unit, base, period, selection, line)
        if unit in MATCH_UNITS:
            return self._of_the_goals(unit, unit, "FT", selection, line)
        if unit == "HTFT" or unit == "HSH" or unit.startswith("HSH_"):
            return self._of_both_halves(unit, selection, line)
        if unit in COUNT_MARGINS:
            return self._of_a_difference(unit, selection, line)
        if unit.endswith("_OXU"):
            return self._over_exactly_or_under(unit, selection, line)
        if "_OU" in unit:
            return self._on_a_ladder(unit, selection, line)
        if line != ZERO:
            return None
        if unit.endswith("_DC"):
            return self._double_chance_of_a_count(unit, selection)
        if unit.endswith("_OE"):
            return self._parity_of_a_count(unit, selection)
        if unit in COUNT_RESULTS:
            read = self._result(unit)
            p = None if read is None else read[0].one(selection)
            return None if read is None or p is None else Figure(p, read[1])
        found = self._set(unit)
        return None if found is None or selection not in found[0] else Figure(found[0][selection], found[1])

    # -- the goals: of the match, of a half, of both ------------------------------------------------------------------------------------------

    def _part(self, w: WholeMatch, period: str) -> Goals:
        if period not in self._parts:
            self._parts[period] = w.part(period)
        return self._parts[period]

    def _of_the_goals(self, unit: str, kind: str, period: str, selection: str, line: Decimal) -> Figure | None:
        """A bet on the goals of the match or of a half, read off their distribution when the lines it is settled on passed. ``kind`` is the
        unit without the half."""
        w = self.whole
        if w is None:
            return None
        if kind in ("OU", "OU_HOME", "OU_AWAY", "AH"):
            goals = self._part(w, period)
            if kind == "AH":
                if selection not in ("Home", "Away"):
                    return None
                return self._handicap(unit, goals.margin, selection, line, w.at, w.base)
            return self._decided(unit, {"OU": goals.total, "OU_HOME": goals.home, "OU_AWAY": goals.away}[kind], selection, line, w.at, w.base)
        if kind == "EH":
            p = european(self._part(w, period).margin, selection, line) if self.gate.allows(unit, line) else None
            return None if p is None else Figure(p, w.at, w.base)
        if line != ZERO or not (self.gate.allows_one(unit, ZERO, selection) if kind == "CS" else self.gate.allows(unit, ZERO)):
            return None
        goals = self._part(w, period)
        parity, _, side = kind.partition("_")
        if parity == "OE":
            p = goals.parity(selection, side)
        else:
            p = {"1X2": goals.result.one, "DC": goals.result.double_chance, "DNB": goals.result.draw_no_bet, "BTTS": goals.both_score,
                 "CS": goals.exactly}[kind](selection)
        return None if p is None else Figure(p, w.at, w.base)

    def _of_an_event(self, spec: BetSpec, unit: str, selection: str, line: Decimal) -> Figure | None:
        """A bet that is a condition of its own on the goals of the match, of a half or of both (IA-577), when that outcome passed."""
        w = self.whole
        if w is None or not self.gate.allows_one(unit, line, selection):
            return None
        p = (w.in_both_halves(spec, selection) if spec.kind in score_events.ON_BOTH_HALVES
             else self._part(w, spec.period).comes_in(spec, selection, line))
        return Figure(p, w.at, w.base)

    def _of_both_halves(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        """Half time / full time, each of its nine on its own, and the half with more goals."""
        w = self.whole
        if w is None or line != ZERO or not (self.gate.allows_one(unit, ZERO, selection) if unit == "HTFT" else self.gate.allows(unit, ZERO)):
            return None
        if unit not in self._both:
            self._both[unit] = w.half_time_full_time() if unit == "HTFT" else w.busier_half(unit.partition("_")[2])
        p = self._both[unit].get(selection)
        return None if p is None else Figure(p, w.at, w.base)

    def _decided(self, unit: str, ladder: Ladder, selection: str, line: Decimal, at: datetime, base: str | None, *, sign: int = 1) -> Figure | None:
        """The figure of a line of a ladder, when every line it is settled on passed. The handicaps are measured by the home side's line, the
        other way round of the difference (``sign``)."""
        if not all(self.gate.allows(unit, x * sign + 0) for x in rl.legs(line)):
            return None
        found = ladder.outcome(selection, line)
        p = None if found is None else rl.decided(*found)
        return None if p is None else Figure(p, at, base)

    def _handicap(self, unit: str, margin: Ladder, selection: str, line: Decimal, at: datetime, base: str | None) -> Figure | None:
        """An Asian handicap off the difference between the two sides: the line of it the side needs to pass."""
        if selection not in ("Home", "Away"):
            return None
        return self._decided(unit, margin, "Over" if selection == "Home" else "Under", -line if selection == "Home" else line, at, base, sign=-1)

    # -- the families -----------------------------------------------------------------------------------------------------------------------

    def _set(self, unit: str) -> tuple[dict[str, float], datetime] | None:
        """The outcomes of a market without a line: as the owner signed them, or corrected and only if the market passed."""
        s = self.signed.get((unit, ZERO))
        if s is not None and s.at is not None:
            return s.p, s.at
        b = self.base.get((unit, ZERO))
        if b is None or b.at is None or not self.gate.allows(unit, ZERO):
            return None
        return self.gate.corrected(unit, ZERO, b.p), b.at

    def _result(self, unit: str) -> tuple[Result, datetime] | None:
        """Who takes more of a count: off the difference between its two sides, unless a line the owner signed says it (``COUNT_RESULTS``)."""
        if unit not in self._results:
            count = COUNT_RESULTS.get(unit)
            if count is not None and (unit, ZERO) not in self.signed:
                apart = self._margin(count) if self.gate.allows(unit, ZERO) else None
                self._results[unit] = None if apart is None else (Result(*(float(p[0]) for p in count_difference.result(apart[0]))), apart[1])
                return self._results[unit]
            found = self._set(unit)
            result = None if found is None else Result.of(found[0])
            self._results[unit] = None if found is None or result is None else (result, found[1])
        return self._results[unit]

    def _cells(self, unit: str) -> tuple[NDArray[np.float64], datetime] | None:
        """The distribution of a count of the match, or of one side's, read back off its stored half lines as the family states it."""
        if unit not in self._counts:
            stated = {ln: s for (u, ln), s in self.base.items() if u == unit and "Over" in s.p}
            times = [s.at for s in stated.values() if s.at is not None]
            found = half_corners.recover({ln: s.p["Over"] for ln, s in stated.items()}) if times else None
            self._counts[unit] = None if found is None else (np.array(half_corners.cells(*found)), max(times))
        return self._counts[unit]

    def _margin(self, count: str) -> tuple[NDArray[np.float64], datetime] | None:
        """The distribution of the difference between the two sides' counts: each as the family states it, with how much the two go together."""
        home, away = self._cells(f"{count}_OU_HOME"), self._cells(f"{count}_OU_AWAY")
        if home is None or away is None:
            return None
        apart, more = count_difference.apart_and_together(home[0][None, :], away[0][None, :])
        return count_difference.told(apart, more, self.gate.together.get(count, 0.0), self.gate.level.get(count, 0.0)), max(home[1], away[1])

    def _difference(self, count: str) -> tuple[Ladder, datetime] | None:
        """The ladder of the difference between the corners or the cards of the two sides (``count_difference``), saying who takes more as a reader sees it,
        so a handicap of half a corner is the same bet as the result of the corners."""
        if count not in self._differences:
            margin, result = self._margin(count), self._result(f"{count}_1X2")
            found = None
            if margin is not None and result is not None:
                told = count_difference.as_told(margin[0], *(np.array([p]) for p in (result[0].home, result[0].draw, result[0].away)))[0]
                found = _tail(told, COUNT_MARGIN_LINES, zero=told.size // 2), max(margin[1], result[1])
            self._differences[count] = found
        return self._differences[count]

    def _of_a_difference(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        """The Asian or the European handicap of corners or of cards."""
        count, kind = COUNT_MARGINS[unit]
        found = self._difference(count)
        if found is None:
            return None
        if kind == "AH":
            return self._handicap(unit, found[0], selection, line, found[1], NO_PRICE)
        p = european(found[0], selection, line) if self.gate.allows(unit, line) else None
        return None if p is None else Figure(p, found[1])

    def _over_exactly_or_under(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        """A total on a whole line where the exact number is an outcome of its own: read off the two half lines beside it."""
        found = self._ladder(unit.removesuffix("_OXU") + "_OU")
        if found is None or line % 1 != 0 or not self.gate.allows(unit, line):
            return None
        above, below = found[0].over.get(line + HALF), found[0].over.get(line - HALF)
        if above is None or below is None:
            return None
        p = {"Over": above, "Exactly": below - above, "Under": 1.0 - below}.get(selection)
        return None if p is None else Figure(p, found[1])

    def _parity_of_a_count(self, unit: str, selection: str) -> Figure | None:
        """Whether the corners add up to an odd number."""
        found = self._cells(unit.removesuffix("_OE") + "_OU") if self.gate.allows(unit, ZERO) else None
        if found is None:
            return None
        odd = float(found[0][1::2].sum())
        p = {"Odd": odd, "Even": 1.0 - odd}.get(selection)
        return None if p is None else Figure(p, found[1])

    def _double_chance_of_a_count(self, unit: str, selection: str) -> Figure | None:
        """Two outcomes of three of who takes more of a count."""
        found = self._result(f"{unit.removesuffix('_DC')}_1X2")
        if found is None or not self.gate.allows(unit, ZERO):
            return None
        p = found[0].double_chance(selection)
        return None if p is None else Figure(p, found[1])

    def _ladder(self, unit: str) -> tuple[Ladder, datetime] | None:
        """The ladder of a count: its signed lines as they are, the rest corrected, and the count of a half read off the match's."""
        if unit not in self._ladders:
            stored = {ln: s for (u, ln), s in self.base.items() if u == unit and "Over" in s.p} or self._count_of_a_half(unit)
            stored = {**self._beyond(unit), **stored} if stored else stored
            over = {ln: self.gate.corrected(unit, ln, s.p)["Over"] for ln, s in stored.items()}
            signed = {ln: s for (u, ln), s in self.signed.items() if u == unit and "Over" in s.p}
            over |= {ln: s.p["Over"] for ln, s in signed.items()}
            times = [s.at for s in (*stored.values(), *signed.values()) if s.at is not None]
            self._ladders[unit] = (rl.ladder(over, signed), max(times)) if over and times else None
        return self._ladders[unit]

    def _beyond(self, unit: str) -> dict[Decimal, _Set]:
        """The half lines past the ones the family stores (``BEYOND``), off the count they say."""
        found = self._cells(unit) if unit in BEYOND else None
        if found is None:
            return {}
        past = _tail(found[0], BEYOND[unit]).over
        return {ln: _Set({"Over": p, "Under": 1.0 - p}, found[1]) for ln, p in past.items()}

    def _on_a_ladder(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        found = self._ladder(unit)
        if found is None:
            return None
        if not all(self.gate.allows(unit, x) or (unit, x) in self.signed for x in rl.legs(line)):
            return None
        outcome = found[0].outcome(selection, line)
        p = None if outcome is None else rl.decided(*outcome)
        return None if p is None else Figure(p, found[1])

    def _count_of_a_half(self, unit: str) -> dict[Decimal, _Set]:
        """The half lines of the corners or the shots of one half: the match's count, thinned by the share of a half."""
        half = half_counts.UNITS.get(unit)
        if half is None:
            return {}
        stated = {ln: s for (u, ln), s in self.base.items() if u == half.base and "Over" in s.p}
        times = [s.at for s in stated.values() if s.at is not None]
        if not times:
            return {}
        past = half_counts.read_off(half, {ln: s.p["Over"] for ln, s in stated.items()}, HALF_COUNT_LINES[half.count])
        return {ln: _Set({"Over": p, "Under": 1.0 - p}, max(times)) for ln, p in past.items()}


COMPETITION_SQL: Final = """
SELECT cs.competition_id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE f.id = %(f)s
"""


def read(conn: Conn, fixture_id: int, *, at: datetime, stated: Sequence[Mapping[str, Any]], gate: Gate | None = None,
         match: bool | None = None) -> ReaderLines | None:
    """The figures of a match as of ``at``; None when its data is not fit for one. ``stated``: the calibrated rows of its forecast. ``match``:
    whether the counts are read off the ones stated with their match (as ``FBI_FAMILY_MATCH`` says, unless the caller does)."""
    fit = fetch_one(conn, forecast_service.FIXTURE_SQL, {"f": fixture_id})
    if fit is None or fit["quarantined"] or fit["data_class"] in forecast_service.NOT_FIT:
        return None

    def newest(version: str) -> list[dict[str, Any]]:
        return forecast_service.whole_double_chances(fetch_all(conn, forecast_service.FORECAST_SQL, {"f": fixture_id, "version": version, "at": at}))

    gate = gate or rl.load()
    where = fetch_one(conn, COMPETITION_SQL, {"f": fixture_id})
    with_it = _sets(newest(MATCH_ORIGIN)) if (family_match_on() if match is None else match) else {}
    counts_here = {k: s for k, s in counts_of(_sets(newest(LEVEL_ORIGIN)), _sets(newest(OWN_ORIGIN)), _sets(newest(LEAGUE_ORIGIN)), with_it).items()
                   if where is None or gate.speaks(k[0], int(where["competition_id"]))}
    family = newest(forecast_service.FAMILY_VERSION)
    counts, outcomes = forecast_service.family_calibrators(conn, at) if family else ({}, {})
    signed = [r for r in forecast_service.signed_family_sets(family, counts=counts, outcomes=outcomes)
              if where is None or gate.speaks(str(r["market_key"]), int(where["competition_id"]))] if family else []
    said = {(str(r["market_key"]), str(r["selection"]), line_of(r["line"])): (float(r["p"]), r["known_at"]) for r in stated}
    bases = {r.get("figure_label") for r in stated}
    return ReaderLines(gate=gate, stated=said, signed=_sets(signed), counts=counts_here, stated_base=bases.pop() if len(bases) == 1 else None)


__all__ = [
    "BEYOND",
    "LEAGUE_COUNTS",
    "LEAGUE_ORIGIN",
    "LEVEL_ORIGIN",
    "MATCH_COUNTS",
    "MATCH_ORIGIN",
    "NO_PRICE",
    "ORIGIN",
    "OWN_ORIGIN",
    "Figure",
    "Goals",
    "ReaderLines",
    "WholeMatch",
    "counts_of",
    "read",
    "who_plays",
    "whole_match",
]
