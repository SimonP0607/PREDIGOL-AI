"""The probability a reader gets beside every price of Mercados (IA-571, ``reader_lines-v1``; the owner's sixth axis). Reading only: nothing is
fitted, stored or asked of a model here.

Until now C-14 gave a reader three markets - the result, over/under 2.5 and both teams to score - and every other price came alone: on
26 Dec 2026, 407 of the 20,373 prices of 59 matches carried PrediGol's figure. What PrediGol knew of the rest was already computed and kept
for the owner. This module says of each price the ONE figure a reader may be given, in this order:

1. what the page of the match already states of it: the forecast (``forecast.stated_rows``: the caller's, untouched) and the family lines
   the owner signed (``forecast.signed_family_sets``). Two numbers for one bet on one page would be worse than none.
2. the goals, read off the forecast itself: the score matrix closest to its seven calibrated figures, moved as little as it takes to say them
   exactly (``whole_match``). Every total, every handicap - Asian or European -, draw no bet, the double chance, each side's goals, odd or
   even and every exact score are sums over that one distribution, so over 1.5 is never less likely than over 2.5; and so are the goals of each half, half time / full time and the half with
   more goals, each goal falling in the first half with one measured probability. A match with no calibrated forecast has none of these.
3. the corners, the cards and the shots: the families with the level of the week (``family-level-v1``, ``family-own-v1``) and, for the cards,
   the yellow cards and the shots, whose level is not the same in every league, that of the match's own (``family-league-v1``, IA-575);
   each line corrected and let through by the measurement (``fbi.market.reader_lines``). What a family does not store is read off what it
   does: whole and quarter lines, and the corners and the shots of a half (``fbi.market.half_counts``).

A line that did not pass its test, a count that is off in the match's own competition (``rl.Gate.quiet``), a match whose data is not fit and a
market no model covers get nothing: the price is shown alone.
``FBI_READER_LINES`` (off, on) lets a reader have 2, 3 and the signed lines of 1; off, C-14 answers as it always did.
"""

from __future__ import annotations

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
from fbi.forecasting import score_matrix as sm
from fbi.market import half_counts
from fbi.market import reader_lines as rl
from fbi.market.reader_lines import HALF, ZERO, Gate, Ladder, Result, line_of
from fbi.picks.count_settlement import score_of

ORIGIN: Final = rl.VERSION
LEVEL_ORIGIN: Final = "family-level-v1"
"""The families with the week's level (IA-564, ``fbi.familylevel.level.VERSION``: the API does not import that package, and a test holds the
two equal)."""
OWN_ORIGIN: Final = "family-own-v1"
"""The counts no family states, the shots (IA-567, ``fbi.familylevel.own.VERSION``; the same test)."""
LEAGUE_ORIGIN: Final = "family-league-v1"
"""The counts stated with the level of their competition (IA-575, ``fbi.familylevel.league.VERSION``; the same test)."""
LEAGUE_COUNTS: Final = ("CARDS_", "YELLOW_", "SHOTS_")
"""What the units of those counts begin with. A reader gets them from ``LEAGUE_ORIGIN`` alone: that is what was measured, and without it
their prices are shown alone."""

TOTAL_LINES: Final = tuple(Decimal(n) + HALF for n in range(10))
"""0.5 ... 9.5: the half lines of the match's goals the matrix is read at (and those of a side's)."""
MARGIN_LINES: Final = tuple(Decimal(n) + HALF for n in range(-7, 7))
"""-6.5 ... 6.5: the half lines of the difference of goals: a handicap is a line of it."""
HALF_COUNT_LINES: Final[Mapping[str, tuple[Decimal, ...]]] = {
    "CORNERS": tuple(Decimal(n) + HALF for n in range(13)), "SHOTS": tuple(Decimal(n) + HALF for n in range(31)),
    "SOT": tuple(Decimal(n) + HALF for n in range(16))}
"""The half lines the corners, the shots and the shots on target of a half are read at, from 0.5 to where nothing is left to say."""
HALVES: Final = half_counts.HALVES
PART_UNITS: Final = frozenset({"OU", "OU_HOME", "OU_AWAY", "AH", "1X2", "DC", "DNB", "BTTS", "OE"})
"""The units of the goals of the match; with the half after them (``OU_1H``) they are the half's."""
MATCH_UNITS: Final = PART_UNITS | {"EH", "CS"}
"""And the ones only the whole match has: the European handicap and the exact score."""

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


Sets = dict[tuple[str, Decimal], _Set]


def _sets(rows: Iterable[Mapping[str, Any]]) -> Sets:
    out: Sets = {}
    for r in rows:
        s = out.setdefault((str(r["market_key"]), line_of(r["line"])), _Set())
        s.p[str(r["selection"])] = float(r["p"])
        s.at = r["known_at"] if s.at is None else max(s.at, r["known_at"])
    return out


def counts_of(level: Sets, own: Sets, league: Sets) -> Sets:
    """The corners, the cards and the shots a reader's figures are read off: each count from the version it was measured in."""
    return {**{k: s for k, s in {**level, **own}.items() if not k[0].startswith(LEAGUE_COUNTS)},
            **{k: s for k, s in league.items() if k[0].startswith(LEAGUE_COUNTS)}}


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

    def parity(self, selection: str) -> float | None:
        """Whether the goals add up to an odd number."""
        i, j = np.indices(self.score.p.shape)
        odd = float(self.score.p[(i + j) % 2 == 1].sum())
        return {"Odd": odd, "Even": 1.0 - odd}.get(selection)

    def exactly(self, selection: str) -> float | None:
        """The chance of one score, "2:1"; None for one beyond the matrix (it would read «0 %»)."""
        home, away = score_of(selection)
        return float(self.score.p[home, away]) if max(home, away) <= self.score.max_goals else None

    def european(self, selection: str, line: Decimal) -> float | None:
        """The result once the home side is given ``line`` whole goals: read off the difference of goals, like every other handicap."""
        up, down = self.margin.over.get(-line + HALF), self.margin.over.get(-line - HALF)
        if up is None or down is None:
            return None
        return {"Home": up, "Draw": down - up, "Away": 1.0 - down}.get(selection)


@dataclass(frozen=True, slots=True)
class WholeMatch:
    """The goals of a match as its calibrated forecast says them, and how they fall in its two halves."""

    goals: Goals
    share: float
    """The part of the goals that falls in the first half (``rl.Gate.first_half``)."""
    at: datetime
    base: str | None = None

    def part(self, period: str) -> Goals:
        """The goals of the match (``FT``) or of a half."""
        if period == "FT":
            return self.goals
        return Goals.of(sm.half(self.goals.score, self.share if period == "1H" else 1.0 - self.share))

    def half_time_full_time(self) -> dict[str, float]:
        """In the words of the price tables: "Home/Draw" is a home side ahead at half time that does not win."""
        return {f"{first}/{last}": p for (first, last), p in sm.half_time_full_time(self.goals.score, self.share).items()}

    def busier_half(self, side: str) -> dict[str, float]:
        """The half with more goals: of the match, or of one side (``HOME``, ``AWAY``)."""
        p = self.goals.score.p
        i, j = np.indices(p.shape)
        counts = {"HOME": p.sum(axis=1), "AWAY": p.sum(axis=0)}.get(side)
        first, level, second = sm.busier_half(np.bincount((i + j).ravel(), weights=p.ravel()) if counts is None else counts, self.share)
        return {"1st Half": first, "Draw": level, "2nd Half": second}


STATED: Final = tuple((market, selection, line_of(line)) for market, selections, line in sm.STATED_MARKETS for selection in selections)
"""The seven calibrated figures of a forecast: the result, over/under 2.5 and both teams to score."""


def whole_match(stated: Mapping[Key, tuple[float, datetime]], *, base: str | None = None, home_by: tuple[float, float] = (0.0, 0.0),
                share: float = rl.FIRST_HALF) -> WholeMatch | None:
    """The goals of the match read off its seven calibrated figures; None while one is missing, or when no score distribution says them.

    The goal models' own kind of matrix (independent goals with Dixon-Coles' correction of the low scores) at the parameters whose seven
    figures are closest, with the home side's wins as they are told apart (``home_by``: ``rl.Gate``), moved as little as it takes to say
    them exactly (``score_matrix.stating``). Every other market of the goals, of the match and of its halves, is a sum over that one
    distribution: a reader sees again, to the digit, what the page states, and no two figures of the match contradict."""
    if any(k not in stated for k in STATED):
        return None
    said = {(m, s, Decimal(line)): stated[(m, s, line)][0] for m, s, line in STATED}
    found = sm.nearest(said)
    score = None if found is None else sm.stating(sm.build(found.params), said, home_by=home_by)
    return None if score is None else WholeMatch(Goals.of(score), share, max(stated[k][1] for k in STATED), base)


class ReaderLines:
    """Every figure a reader may be given of the prices of one match."""

    def __init__(self, *, gate: Gate, stated: Mapping[Key, tuple[float, datetime]], signed: Sets, counts: Sets,
                 stated_base: str | None = None) -> None:
        self.gate, self.signed, self.base = gate, signed, counts
        self.whole = whole_match(stated, base=stated_base, home_by=gate.home_by, share=gate.first_half)
        self._parts: dict[str, Goals] = {}
        self._both: dict[str, dict[str, float]] = {}
        self._ladders: dict[str, tuple[Ladder, datetime] | None] = {}
        self._results: dict[str, tuple[Result, datetime] | None] = {}

    # -- what a unit is ---------------------------------------------------------------------------------------------------------------------

    def figure(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        """The figure of a price, or None: no model covers it, its line did not pass, or it would read «0 %» or «100 %»."""
        found = self._figure(unit, selection, line_of(line))
        return found if found is not None and rl.sayable(found.p) else None

    def error(self, unit: str, selection: str, line: Decimal) -> tuple[float, int] | None:
        """(error, matches) measured for the figure of a price: the largest error of the lines it is settled on and the fewest matches. The
        handicaps are measured by the home side's line. None for a figure that was not measured here (a line the owner signed)."""
        at = line_of(-line if unit.partition("_")[0] == "AH" and selection == "Away" else line)
        found = [self.gate.error(unit, leg, selection) for leg in rl.legs(at)]
        told = [x for x in found if x is not None]
        return (max(e for e, _ in told), min(n for _, n in told)) if len(told) == len(found) else None

    def _figure(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        signed = self.signed.get((unit, line))
        if signed is not None and signed.at is not None and selection in signed.p:
            return Figure(signed.p[selection], signed.at)
        base, _, period = unit.rpartition("_")
        if period in HALVES and base in PART_UNITS:
            return self._of_the_goals(unit, base, period, selection, line)
        if unit in MATCH_UNITS:
            return self._of_the_goals(unit, unit, "FT", selection, line)
        if unit == "HTFT" or unit == "HSH" or unit.startswith("HSH_"):
            return self._of_both_halves(unit, selection, line)
        if "_OU" in unit:
            return self._on_a_ladder(unit, selection, line)
        if line != ZERO:
            return None
        if unit.endswith("_DC"):
            return self._double_chance_of_a_count(unit, selection)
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
                at = -line if selection == "Home" else line  # the line of the difference of goals the side needs
                return self._decided(unit, goals.margin, "Over" if selection == "Home" else "Under", at, w, sign=-1)
            return self._decided(unit, {"OU": goals.total, "OU_HOME": goals.home, "OU_AWAY": goals.away}[kind], selection, line, w)
        if kind == "EH":
            p = self._part(w, period).european(selection, line) if self.gate.allows(unit, line) else None
            return None if p is None else Figure(p, w.at, w.base)
        if line != ZERO or not (self.gate.allows_one(unit, selection) if kind == "CS" else self.gate.allows(unit, ZERO)):
            return None
        goals = self._part(w, period)
        p = {"1X2": goals.result.one, "DC": goals.result.double_chance, "DNB": goals.result.draw_no_bet, "BTTS": goals.both_score,
             "OE": goals.parity, "CS": goals.exactly}[kind](selection)
        return None if p is None else Figure(p, w.at, w.base)

    def _of_both_halves(self, unit: str, selection: str, line: Decimal) -> Figure | None:
        """Half time / full time, and the half with more goals."""
        w = self.whole
        if w is None or line != ZERO or not self.gate.allows(unit, ZERO):
            return None
        if unit not in self._both:
            self._both[unit] = w.half_time_full_time() if unit == "HTFT" else w.busier_half(unit.partition("_")[2])
        p = self._both[unit].get(selection)
        return None if p is None else Figure(p, w.at, w.base)

    def _decided(self, unit: str, ladder: Ladder, selection: str, line: Decimal, w: WholeMatch, *, sign: int = 1) -> Figure | None:
        """The figure of a line of a ladder, when every line it is settled on passed. The handicaps are measured by the home side's line, the
        other way round of the difference of goals (``sign``)."""
        if not all(self.gate.allows(unit, x * sign + 0) for x in rl.legs(line)):
            return None
        found = ladder.outcome(selection, line)
        p = None if found is None else rl.decided(*found)
        return None if p is None else Figure(p, w.at, w.base)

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
        if unit not in self._results:
            found = self._set(unit)
            result = None if found is None else Result.of(found[0])
            self._results[unit] = None if found is None or result is None else (result, found[1])
        return self._results[unit]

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
            over = {ln: self.gate.corrected(unit, ln, s.p)["Over"] for ln, s in stored.items()}
            signed = {ln: s for (u, ln), s in self.signed.items() if u == unit and "Over" in s.p}
            over |= {ln: s.p["Over"] for ln, s in signed.items()}
            times = [s.at for s in (*stored.values(), *signed.values()) if s.at is not None]
            self._ladders[unit] = (rl.ladder(over, signed), max(times)) if over and times else None
        return self._ladders[unit]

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


def read(conn: Conn, fixture_id: int, *, at: datetime, stated: Sequence[Mapping[str, Any]], gate: Gate | None = None) -> ReaderLines | None:
    """The figures of a match as of ``at``; None when its data is not fit for one. ``stated``: the calibrated rows of its forecast."""
    fit = fetch_one(conn, forecast_service.FIXTURE_SQL, {"f": fixture_id})
    if fit is None or fit["quarantined"] or fit["data_class"] in forecast_service.NOT_FIT:
        return None

    def newest(version: str) -> list[dict[str, Any]]:
        return forecast_service.whole_double_chances(fetch_all(conn, forecast_service.FORECAST_SQL, {"f": fixture_id, "version": version, "at": at}))

    gate = gate or rl.load()
    where = fetch_one(conn, COMPETITION_SQL, {"f": fixture_id})
    counts_here = {k: s for k, s in counts_of(_sets(newest(LEVEL_ORIGIN)), _sets(newest(OWN_ORIGIN)), _sets(newest(LEAGUE_ORIGIN))).items()
                   if where is None or gate.speaks(k[0], int(where["competition_id"]))}
    family = newest(forecast_service.FAMILY_VERSION)
    counts, outcomes = forecast_service.family_calibrators(conn, at) if family else ({}, {})
    signed = forecast_service.signed_family_sets(family, counts=counts, outcomes=outcomes) if family else []
    said = {(str(r["market_key"]), str(r["selection"]), line_of(r["line"])): (float(r["p"]), r["known_at"]) for r in stated}
    bases = {r.get("figure_label") for r in stated}
    return ReaderLines(gate=gate, stated=said, signed=_sets(signed), counts=counts_here, stated_base=bases.pop() if len(bases) == 1 else None)


__all__ = ["LEAGUE_COUNTS", "LEAGUE_ORIGIN", "LEVEL_ORIGIN", "NO_PRICE", "ORIGIN", "OWN_ORIGIN", "Figure", "Goals", "ReaderLines", "WholeMatch",
           "counts_of", "read", "whole_match"]
