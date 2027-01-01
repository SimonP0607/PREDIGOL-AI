"""From an idea to a pick, or to why there is none (IA-635; steps 2 to 4 of the owner's seventh axis). Pure.

In this order, and the first thing that fails is what is said: the match can give a pick at all (no friendly, a league with statistics); the reading holds the
idea (two layers for it, more than against it, three looked at); the page's figure agrees with it; one market and one line say it; and the price is one to take.
The price never chooses: it is asked last, and only of the line the idea is best said with. A line is not moved to make a price fit («la línea no se cambia para
forzar la cuota»), with one exception written down beforehand: where the straight way of saying it pays under 1,30, the next one is looked at - a handicap of a
goal and a half when there are reasons for a margin, one goal more or fewer when it is about the goals.

A match gives two picks at most, of different families and never opposite; the others of the same idea travel inside the pick, one more prudent and one with
more risk, each with its own figure.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from decimal import Decimal
from typing import Final, Literal

from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import counts
from fbi.picks.ideas.catalogue import Idea, WhyNot, band_of
from fbi.picks.ideas.prices import ZERO, Board, Key, Price
from fbi.picks.ideas.reasons import Reading, margin, waits_for
from fbi.picks.ideas.sheet import Sheet

Outcome = Literal["pick", "estudio", "sin_pick"]
SaidAs = Literal["win", "margin", "goals", "goals_next", "both", "count", "count_next", "who"]
"""How the idea is said: a win; a win by two or more; three goals or more (or two or fewer); one goal further; both sides scoring, or not; and of the counts, with the line
of the competition, with the one after it, or with who takes more corners (``fbi.picks.ideas.counts``)."""
Evidence = Literal["alta", "media", "justa"]
Condition = Literal["hecho_confirmado", "partidos", "del_mercado", "en_contra_escrito", "valor"]
"""The owner's five conditions of 2,20 to 3,00, in his order."""

HALF: Final = Decimal("0.5")
STEP: Final = Decimal(1)
GOAL_LINE: Final = Decimal("2.5")
MARGIN_LINE: Final = Decimal("-1.5")
WINS: Final = {"home": "Home", "away": "Away"}
DOUBLE: Final = {"home": "1X", "away": "X2"}


@dataclass(frozen=True, slots=True)
class Alternative:
    """The same idea said another way: never a pick of its own."""

    role: Literal["prudente", "arriesgada"]
    price: Price


@dataclass(frozen=True, slots=True)
class Choice:
    """What became of one idea of a match."""

    reading: Reading
    outcome: Outcome
    why_not: WhyNot | None = None
    price: Price | None = None
    said_as: SaidAs | None = None
    alternatives: tuple[Alternative, ...] = ()
    strength: int = 0
    unmet: tuple[Condition, ...] = field(default=())
    """Which of the five conditions of 2,20 to 3,00 it does not meet."""
    waits_for: tuple[str, ...] = ()
    """The players in doubt it hangs on, when it waits for the official line-ups."""

    @property
    def idea(self) -> Idea:
        return self.reading.idea

    @property
    def band(self) -> cat.Band | None:
        return None if self.price is None else band_of(self.price.odds)

    @property
    def evidence(self) -> Evidence:
        """How much is behind it: high with three layers or more and none against; fair when it is one layer ahead; medium between the two."""
        ahead, behind = len(self.reading.layers_for), len(self.reading.layers_against)
        return "alta" if ahead >= 3 and behind == 0 else "media" if ahead - behind >= 2 else "justa"


def agrees(idea: Idea, board: Board) -> bool | None:
    """Whether the page's figure says the same as the idea; None when the page has none."""
    if idea.side is not None:
        result = board.result
        if result is None:
            return None
        mine, theirs = (result[0], result[2]) if idea.side == "home" else (result[2], result[0])
        return mine >= cat.PAGE_BETTER and mine - theirs >= cat.PAGE_AHEAD
    total = board.get("OU", "Over" if idea.key == "abierto" else "Under", GOAL_LINE)
    return None if total is None or total.page is None else total.page >= cat.PAGE_GOALS


def against_chronicle(idea: Idea, said: SaidAs, sheet: Sheet, board: Board) -> bool:
    """Whether «Qué puede esperarse» of the match's chronicle says the contrary (step 6: «un control automático impide que el pick contradiga» it): another likeliest
    result, or goals - or both sides scoring, when it is what the pick says - leaning the other way. The two are read from the same figures and should never part;
    this is what stops the pick if one day they do."""
    if idea.apart:
        told = None if idea.count is None else board.expects.get(idea.count)
        return told is not None and told.outcome != ("over" if idea.points == "more" else "under")
    result, goals, both = (sheet.expects.get(m) for m in ("1X2", "OU", "BTTS"))
    if idea.side is not None:
        return result is not None and result.outcome != idea.side
    more = idea.key == "abierto"
    if goals is not None and goals.line == float(GOAL_LINE) and goals.probability >= cat.EXPECTED_FROM and (goals.outcome == "over") != more:
        return True
    return said == "both" and both is not None and both.probability >= cat.EXPECTED_FROM and (both.outcome == "yes") != more


def _both(reading: Reading) -> bool:
    """Whether what the last matches say is of both sides scoring rather than of how many goals there were."""
    codes = {s.code for s in reading.speaks_for}
    return "both_scored" in codes and "goals_seen" not in codes


def said_with(reading: Reading, sheet: Sheet, board: Board) -> tuple[Price, SaidAs] | None:
    """The one market and line the idea is said with, or None: nobody prices it."""
    idea = reading.idea
    if idea.side is not None:
        win = board.get("1X2", WINS[idea.side])
        if win is None:
            return None
        if band_of(win.odds) == "baja" and margin(sheet, idea.side):
            by_two = board.get("AH", WINS[idea.side], MARGIN_LINE)
            if by_two is not None and by_two.page is not None and by_two.page >= cat.PAGE_GOALS:
                return by_two, "margin"
        return win, "win"
    more = idea.key == "abierto"
    if _both(reading):
        both = board.get("BTTS", "Yes" if more else "No")
        if both is not None and both.page is not None and both.page >= cat.PAGE_GOALS:
            return both, "both"
    side = "Over" if more else "Under"
    total = board.get("OU", side, GOAL_LINE)
    if total is None:
        return None
    if band_of(total.odds) == "baja":
        further = board.get("OU", side, GOAL_LINE + (STEP if more else -STEP))
        if further is not None and further.page is not None and further.page >= cat.PAGE_GOALS:
            return further, "goals_next"
    return total, "goals"


def _others(idea: Idea, said: SaidAs, line: Decimal) -> tuple[tuple[Literal["prudente", "arriesgada"], Key], ...]:
    if idea.side is not None:
        name = WINS[idea.side]
        if said == "margin":
            return (("prudente", ("1X2", name, ZERO)), ("arriesgada", ("AH", name, line - STEP)))
        return (("prudente", ("DC", DOUBLE[idea.side], ZERO)), ("arriesgada", ("AH", name, MARGIN_LINE)))
    more = idea.key == "abierto"
    side, step = ("Over", STEP) if more else ("Under", -STEP)
    if said == "both":
        return (("prudente", ("OU", side, GOAL_LINE - step)),)
    return (("prudente", ("OU", side, line - step)), ("arriesgada", ("OU", side, line + step)))


def alternatives(idea: Idea, price: Price, said: SaidAs, board: Board) -> tuple[Alternative, ...]:
    """The more prudent way of saying it and the one with more risk, where the page has a figure for them."""
    if idea.apart:
        return tuple(Alternative(role, p) for role, p in counts.others(idea, price, board) if p.page is not None)
    found = ((role, board.get(*key)) for role, key in _others(idea, said, price.line))
    return tuple(Alternative(role, p) for role, p in found if p is not None and p.page is not None)


def unmet(reading: Reading, sheet: Sheet, price: Price) -> tuple[Condition, ...]:
    """Which of the owner's five conditions of 2,20 to 3,00 are not met."""
    met: dict[Condition, bool] = {
        "hecho_confirmado": reading.confirmed,
        "partidos": min(sheet.matches("home"), sheet.matches("away")) >= cat.BAND_MATCHES and price.books >= cat.MIN_HOUSES,
        "del_mercado": reading.idea.apart or reading.idea.side is not None or any(s.code in ("goals_seen", "both_scored", "chances_total", "shots_total") for s in reading.speaks_for),
        "en_contra_escrito": bool(reading.speaks_against),
        "valor": (price.over_houses or 0) >= cat.BAND_OVER_HOUSES and (price.over_fair or 0) >= cat.BAND_OVER_FAIR}
    return tuple(c for c, ok in met.items() if not ok)


def _price_fails(price: Price, *, at: datetime, kickoff: datetime, least_houses: int) -> WhyNot | None:
    if price.books < least_houses:
        return "pocas_casas"
    if price.old(at, kickoff):
        return "cuota_vieja"
    return "cuota_atipica" if price.outlier else None


def strength(reading: Reading, sheet: Sheet, price: Price) -> int:
    """What the picks are put in order by: how many independent reasons are left once what goes against it is taken away, first; then how clear they are, whether
    one is a confirmed fact of this match, how much of both sides' matches has statistics and how far the page's figure is with it. Never the value."""
    ahead = len(reading.layers_for) - len(reading.layers_against)
    page = price.page or 0.0
    least = cat.PAGE_BETTER if reading.idea.side is not None else cat.PAGE_GOALS
    whole_data = min(sheet.with_stats("home"), sheet.with_stats("away")) >= cat.BAND_MATCHES
    return 100 * ahead + 10 * min(reading.strong, 4) + 15 * reading.confirmed + 10 * whole_data + min(20, max(0, int((page - least) * 100)))


def choose(reading: Reading, sheet: Sheet, board: Board, *, at: datetime) -> Choice:
    """What becomes of one idea."""
    idea = reading.idea
    if sheet.kind == "friendly":
        return Choice(reading, "sin_pick", "amistoso")
    if not (counts.readable(sheet, idea) if idea.apart else sheet.has_stats):
        return Choice(reading, "sin_pick", "sin_estadistica")
    if reading.why_not is not None:
        return Choice(reading, "sin_pick", reading.why_not)
    if not (counts.of_the_count(reading) if idea.apart else reading.of_its_own):
        return Choice(reading, "sin_pick", "razones_ajenas")
    found: tuple[Price, SaidAs] | None = counts.said_with(idea, sheet, board) if idea.apart else said_with(reading, sheet, board)
    if found is None:
        return Choice(reading, "sin_pick", "sin_cuota")
    price, said = found
    agreed = counts.agrees(idea, price, board) if idea.apart else agrees(idea, board)
    base = Choice(reading, "sin_pick", None, price, said, alternatives(idea, price, said, board), strength(reading, sheet, price))
    if agreed is None or price.page is None or (price.state != "evaluable" and not idea.apart):  # a count is in evaluation before its calibration is signed
        return replace(base, why_not="sin_cifra")
    failed = _price_fails(price, at=at, kickoff=sheet.kickoff_at, least_houses=cat.MIN_HOUSES_APART if idea.apart else cat.MIN_HOUSES)
    band = band_of(price.odds)
    if band == "estudio" and failed is None:  # what the reading says and the price does not: the owner's «en estudio», for the axis of what is learnt
        return replace(base, outcome="estudio", why_not="en_estudio")
    if not agreed:
        return replace(base, why_not="cifra_en_contra")
    if against_chronicle(idea, said, sheet, board):
        return replace(base, why_not="contra_cronica")
    if failed is not None:
        return replace(base, why_not=failed)
    if band == "baja":
        return replace(base, why_not="cuota_baja")
    if (price.over_fair or 0) < 0:
        return replace(base, why_not="precio_corto")
    if price.stale:  # it seems to pay its worth only because its figure is of before the houses moved: it is asked again with the next one (IA-712)
        return replace(base, why_not="cifra_atrasada")
    if band == "alta" and (lacks := unmet(reading, sheet, price)):
        return replace(base, why_not="condiciones", unmet=lacks)
    if doubts := waits_for(sheet, idea):
        return replace(base, why_not="en_duda", waits_for=tuple(dict.fromkeys(a.player for a in doubts)))
    return replace(base, outcome="pick")


def decide(readings: Sequence[Reading], sheet: Sheet, board: Board, *, at: datetime) -> tuple[Choice, ...]:
    """What becomes of every idea of a match: two picks at most, of different families and never opposite - the one with more behind it stays. The counts, measured apart,
    take the room the result and the goals leave."""
    found = [choose(r, sheet, board, at=at) for r in readings]
    kept: list[Idea] = []
    for c in sorted((c for c in found if c.outcome == "pick"), key=lambda c: (c.idea.apart, -c.strength, c.idea.name)):
        taken = len(kept) >= cat.PER_MATCH or any(k.family == c.idea.family or k.opposite(c.idea) for k in kept)
        if taken:
            found[found.index(c)] = replace(c, outcome="sin_pick", why_not="otra_idea")
        else:
            kept.append(c.idea)
    return tuple(found)
