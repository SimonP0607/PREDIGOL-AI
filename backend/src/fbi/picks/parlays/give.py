"""The parlays of a day (IA-726): once, in the morning of Bogotá, for the matches of the day and for two days, each frozen as it is given beside one drawn at random.

They are built from what every match offered at its last look, so they say the figures the page says and never an idea its reading does not hold. No match is in two of them: of the owner's own
82 parlays that were lost until 1 January 2027, 26 held one of seven selections that he had put in three or more. A day with too few selections with reasons has fewer parlays, and none is
padded to have them all.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from math import prod
from typing import Any

import psycopg

from fbi.core.calendar import DAY_TZ, local_day
from fbi.picks.parlays import build, pair, rules, store
from fbi.picks.parlays.build import CENT, Asked, Built, Leg
from fbi.picks.parlays.pair import Pair
from fbi.picks.parlays.pool import Match, Offer
from fbi.picks.parlays.rules import Arm, Size
from fbi.picks.parlays.store import Given, GivenLeg


@dataclass
class Morning:
    given: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    """The sizes the day had not enough selections for."""
    twins: int = 0


def elsewhere(legs: Sequence[Leg], house: int) -> dict[int, Decimal]:
    """What the same parlay pays in every other house that prices all of it."""
    priced = set.intersection(*(set(leg.offer.paid) for leg in legs)) - {house}
    return {h: prod((leg.offer.paid[h] for leg in legs), start=Decimal(1)).quantize(CENT) for h in sorted(priced)}


def _said(m: Match, o: Offer) -> dict[str, Any]:
    """What is kept of a selection beside its figures: the reasons of its idea, what goes against it and what each house paid."""
    idea = None if o.idea is None else m.ideas[o.idea]
    return {"role": o.role, "evidence": None if idea is None else idea.evidence, "reasons": [] if idea is None else [dict(r) for r in idea.reasons],
            "against": None if idea is None or idea.against is None else dict(idea.against), "looked_at": m.at.isoformat(), "paid": {str(h): float(x) for h, x in o.paid.items()}}


def _leg(m: Match, o: Offer, odds: Decimal) -> GivenLeg:
    return GivenLeg(m.fixture_id, m.kickoff_at, o.market, o.selection, o.line, odds, o.page, o.houses, o.books, o.asked_at, o.idea, _said(m, o))


def given_of(b: Built, size: Size, arm: Arm, *, among: int) -> Given:
    """A parlay of distinct matches as it is kept. ``among``: how many matches there were to choose from."""
    chances = [leg.offer.page for leg in b.legs]
    content = {
        "keeps": round(b.keeps, 6), "hardest": build.hardest(b.legs) + 1, "falls_by_one": round(build.falls_by_one(chances), 6), "among": among,
        "elsewhere": {str(h): float(x) for h, x in elsewhere(b.legs, b.house).items()}}
    return Given(size.kind, size.name, arm, b.house, b.odds, b.page, b.houses, build.units(b.odds, b.keeps), tuple(_leg(leg.match, leg.offer, leg.odds) for leg in b.legs), content)


def given_pair(p: Pair, size: Size, *, among: int) -> Given:
    content = {"keeps": round(p.keeps, 6), "among": among, "multiplied": round(p.first.page * p.second.page, 6), "apart": None if p.apart is None else float(p.apart.quantize(CENT)),
               "sold_by": p.books}
    # its two halves are told with the best price of each: what is paid is the price of the two together
    legs = tuple(_leg(p.match, o, o.paid.get(p.house, max(o.paid.values()))) for o in (p.first, p.second))
    return Given(size.kind, size.name, "armado", p.house, p.odds.quantize(CENT), p.page, p.houses, build.units(p.odds, p.keeps), legs, content)


def _spans(b: Built) -> bool:
    return len({local_day(leg.match.kickoff_at) for leg in b.legs}) > 1


def of_a_day(matches: Sequence[Match], day: date, *, pairs_of: Callable[[Sequence[Match]], Sequence[Pair]]) -> tuple[list[Given], list[str]]:
    """The parlays of a day out of what its matches offer, each with its twin, and the sizes there was not enough for. ``pairs_of``: who reads what the houses ask for two things of a match."""
    out: list[Given] = []
    missing: list[str] = []
    used: set[int] = set()
    drawn: set[int] = set()
    for size in rules.SIZES:
        there = [m for m in matches if size.kind == "varios_dias" or local_day(m.kickoff_at) == day]
        left = [m for m in there if m.fixture_id not in used]
        if size.kind == "del_partido":
            two = pair.best(pairs_of(left), size)
            if two is None:
                missing.append(size.name)
                continue
            used.add(two.match.fixture_id)
            out.append(given_pair(two, size, among=sum(1 for m in left if pair.twos(m))))
            continue
        asked = Asked(size.low, size.high, size.least, size.most)
        b = build.build(left, asked)
        if b is None or b.keeps < size.keeps or (size.kind == "varios_dias" and not _spans(b)):
            missing.append(size.name)
            continue
        used.update(leg.match.fixture_id for leg in b.legs)
        out.append(given_of(b, size, "armado", among=sum(1 for m in left if m.said())))
        twin = build.at_random([m for m in there if m.fixture_id not in drawn], asked, house=b.house, seed=f"{rules.VERSION}:{day.isoformat()}:{size.name}")
        if twin is not None:
            drawn.update(leg.match.fixture_id for leg in twin.legs)
            out.append(given_of(twin, size, "control", among=len(there)))
    return out, missing


def is_time(at: datetime) -> bool:
    return rules.GIVEN_FROM <= at.astimezone(DAY_TZ).time() < rules.GIVEN_UNTIL


def give_pass(conn: psycopg.Connection[Any], *, at: datetime, code_version: str) -> Morning | None:
    """Gives the parlays of the day when it is time and nobody has; None when there is nothing to do."""
    day = local_day(at)
    if not is_time(at) or store.any_of(conn, day):
        return None
    matches = store.read_pool(conn, after=at + rules.LEAST_NOTICE, until=at + rules.WINDOW, looked_since=at - rules.LOOKED_WITHIN)
    found, missing = of_a_day(matches, day, pairs_of=lambda left: pair.read(conn, left))
    report = Morning(missing=missing)
    for g in found:
        if store.give(conn, g, day=day, at=at, code_version=code_version) is None:
            continue
        if g.arm == "control":
            report.twins += 1
        else:
            report.given.append(f"{g.size} a {g.odds}")
    return report


__all__ = ["Morning", "elsewhere", "give_pass", "given_of", "given_pair", "is_time", "of_a_day"]
