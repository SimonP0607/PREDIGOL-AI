"""The combination that reaches the odds asked for and loses least, in one house (IA-726). Pure.

A parlay is made in ONE house, so each house is tried whole with its own prices and the one that leaves most is taken. Which selections is a knapsack (``fbi.parlays.fit``): what a selection
keeps is its odds by what the houses say together - on 71 days already played it was what the price gave -, and the page's figure is what is told of it. Looking back on those days, without
repeating a match, the ones made so said 48.5, 20.2 and 5.1 of a hundred for 2, 5 and 20, and came in 52.0, 22.1 and 5.6.

Between two that cost the same the one with more behind it goes first, and one without reasons has to cost two points of a hundred less to take the place of one that has them.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from random import Random
from typing import Final

from fbi.parlays.fit import Option, fit
from fbi.picks.parlays import rules
from fbi.picks.parlays.pool import Match, Offer

CENT: Final = Decimal("0.01")
LESS_BEHIND: Final[Mapping[str, float]] = {"alta": 0.0, "media": 0.5, "justa": 1.0}
"""What a selection gives up, in hundredths of a unit, for how much there is behind its idea."""
WITHOUT_READING: Final = 2.0
STEP: Final = 0.05
"""Of the selections of a match that pay about the same - one twentieth apart - only the one that keeps most is looked at."""
LEAST_SHARE: Final = 0.4
"""A house that prices fewer than two of five of what is looked for is not tried: what it lacks is not there to be chosen."""
TRIES: Final = 400


@dataclass(frozen=True, slots=True)
class Asked:
    """What is looked for: the final odds, how many selections, and what each may be."""

    low: float
    high: float
    least: int = 2
    most: int = 20
    odds_from: Decimal = rules.OWN_LOWEST
    odds_to: Decimal = rules.OWN_HIGHEST
    markets: frozenset[str] = frozenset()
    """Empty: any."""
    reasoned: bool = True
    """Only what says an idea a reading holds."""


@dataclass(frozen=True, slots=True)
class Leg:
    match: Match
    offer: Offer
    odds: Decimal


@dataclass(frozen=True, slots=True)
class Built:
    house: int
    legs: tuple[Leg, ...]

    @property
    def odds(self) -> Decimal:
        """What the house pays for all of them: its prices multiplied, to the cent."""
        return math.prod((leg.odds for leg in self.legs), start=Decimal(1)).quantize(CENT, ROUND_HALF_UP)

    @property
    def page(self) -> float:
        """How likely it is that all come in, by the page: they are of distinct matches."""
        return math.prod(leg.offer.page for leg in self.legs)

    @property
    def houses(self) -> float:
        return math.prod(leg.offer.houses for leg in self.legs)

    @property
    def keeps(self) -> float:
        """What is left of a unit, by the houses."""
        return float(self.odds) * self.houses


def falls_by_one(chances: Sequence[float]) -> float:
    """Of every parlay that is lost, how many are lost by one selection alone."""
    every = math.prod(chances)
    if every >= 1:
        return 0.0
    return sum(math.prod(p for j, p in enumerate(chances) if j != i) * (1 - q) for i, q in enumerate(chances)) / (1 - every)


def hardest(legs: Sequence[Leg]) -> int:
    """The selection most likely to fail, by its place."""
    return min(range(len(legs)), key=lambda i: (legs[i].offer.page, i))


def units(odds: Decimal, keeps: float) -> Decimal:
    """Half a unit at most, whatever it pays (the owner's D3)."""
    return rules.MOST_UNITS if keeps >= rules.HALF_KEEPS and odds <= rules.HALF_ODDS else rules.LEAST_UNITS


def _liked(m: Match, o: Offer) -> float:
    return WITHOUT_READING if o.idea is None else LESS_BEHIND.get(m.ideas[o.idea].evidence, 1.0)


def wanted(m: Match, asked: Asked) -> tuple[Offer, ...]:
    """What a match has of what is looked for, whatever the house."""
    among = m.said() if asked.reasoned else tuple(o for o in m.offers if o.idea is None or not m.ideas[o.idea].waits_for)
    return tuple(o for o in among if not asked.markets or o.market in asked.markets)


def _choices(m: Match, offers: Iterable[Offer], house: int, asked: Asked) -> list[tuple[Option, Leg]]:
    """What a house pays for them, one for each step of the odds."""
    best: dict[int, tuple[float, Option, Leg]] = {}
    for o in offers:
        odds = o.paid.get(house)
        if odds is None or not asked.odds_from <= odds <= asked.odds_to:
            continue
        option = Option(float(odds), float(odds) * o.houses, liked=_liked(m, o))
        worth = min(math.log(option.keeps), 0.0) - option.liked / 100
        at = round(math.log(option.odds) / STEP)
        if at not in best or worth > best[at][0]:
            best[at] = (worth, option, Leg(m, o, odds))
    return [(option, leg) for _, option, leg in best.values()]


def houses_of(found: Sequence[tuple[Match, tuple[Offer, ...]]]) -> list[int]:
    """The houses worth trying, the ones that price most first."""
    priced: dict[int, int] = {}
    for _, offers in found:
        for house in {h for o in offers for h in o.paid}:
            priced[house] = priced.get(house, 0) + 1
    most = max(priced.values(), default=0)
    return sorted((h for h, n in priced.items() if n >= LEAST_SHARE * most), key=lambda h: (-priced[h], h))


def build(matches: Sequence[Match], asked: Asked, *, houses: Collection[int] | None = None) -> Built | None:
    """The one that leaves most of all the houses (or of ``houses``); None when none reaches it. One selection of each match."""
    found = [(m, offers) for m in matches if (offers := wanted(m, asked))]
    best: tuple[float, Built] | None = None
    for house in houses_of(found) if houses is None else houses:
        groups = [x for m, offers in found if (x := _choices(m, offers, house, asked))]
        if len(groups) < asked.least:
            continue
        got = fit([[option for option, _ in g] for g in groups], low=asked.low, high=asked.high, least=asked.least, most=asked.most)
        if got is None:
            continue
        built = Built(house, tuple(sorted((groups[g][i][1] for g, i in got.picks), key=lambda leg: (leg.match.kickoff_at, leg.match.fixture_id))))
        worth = sum(min(math.log(groups[g][i][0].keeps), 0.0) - groups[g][i][0].liked / 100 for g, i in got.picks)
        if best is None or worth > best[0] + 1e-9:
            best = (worth, built)
    return None if best is None else best[1]


def at_random(matches: Sequence[Match], asked: Asked, *, house: int, seed: str) -> Built | None:
    """One drawn from everything the same house prices, with no reasons asked and nothing chosen: what one that is built is set against. The same ``seed`` draws the same."""
    rng = Random(seed)
    found = [(m, offers) for m in sorted(matches, key=lambda m: m.fixture_id)
             if (offers := [o for o in m.offers if asked.odds_from <= o.paid.get(house, Decimal(0)) <= asked.odds_to])]
    for _ in range(TRIES):
        legs: list[Leg] = []
        total = 1.0
        for m, offers in rng.sample(found, len(found)):
            o = rng.choice(offers)
            if total * float(o.paid[house]) > asked.high:
                continue
            legs.append(Leg(m, o, o.paid[house]))
            total *= float(o.paid[house])
            if total >= asked.low and len(legs) >= asked.least:
                return Built(house, tuple(sorted(legs, key=lambda leg: (leg.match.kickoff_at, leg.match.fixture_id))))
            if len(legs) >= asked.most:
                break
    return None


__all__ = ["Asked", "Built", "Leg", "at_random", "build", "falls_by_one", "hardest", "houses_of", "units", "wanted"]
