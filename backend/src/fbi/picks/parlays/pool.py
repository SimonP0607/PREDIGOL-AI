"""What a match can put in a parlay (IA-726), from the same look that gives its picks: nothing is read twice, and the page, the picks and the parlays say one number. Pure.

A match offers every selection of its five markets that the page has a calibrated figure for and three houses price, with what each of them pays - a parlay is made in one house. The ones
that say an idea its reading holds go with the idea's reasons; they are the only ones PrediGol puts in its own. What speaks against an idea of the reading is not offered at all.

Only what comes in or not: the result, the double chance, both sides scoring and the lines of a half. A line that can give the stake back changes the total of a parlay, and one of a quarter
leaves half a parlay.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, cast

from fbi.market.eligibility import CORE
from fbi.parlays.together import Goals, Thing, goals_of, together
from fbi.picks.ideas import words
from fbi.picks.ideas.choose import Choice, against_chronicle, agrees
from fbi.picks.ideas.prices import TOTAL, Board, Key, Price
from fbi.picks.ideas.reasons import Reading, waits_for
from fbi.picks.ideas.sheet import Sheet
from fbi.picks.parlays import rules
from fbi.picks.parlays.rules import Role

HALF: Final = Decimal("0.5")
RESULT: Final = ("Home", "Draw", "Away")
MOST_REASONS: Final = 3
Account = tuple[float, float, float, float]
"""What is needed to count the goals of a match: home, draw, away, and over 2.5."""


@dataclass(frozen=True, slots=True)
class Idea:
    """An idea the reading of the match holds, and why."""

    name: str
    strength: int
    evidence: str
    reasons: tuple[Mapping[str, str], ...]
    """The ones told first: ``es``, ``en`` and the fact each comes from (``ref``)."""
    against: Mapping[str, str] | None = None
    waits_for: tuple[str, ...] = ()
    """The players in doubt it hangs on: nothing is built with it until the line-ups."""


@dataclass(frozen=True, slots=True)
class Offer:
    market: str
    selection: str
    line: Decimal
    page: float
    houses: float
    books: int
    asked_at: datetime
    paid: Mapping[int, Decimal] = field(default_factory=dict)
    """What each house pays for it."""
    idea: str | None = None
    role: Role | None = None

    @property
    def ref(self) -> Key:
        return (self.market, self.selection, self.line)

    @property
    def thing(self) -> Thing:
        return Thing(self.market, self.selection, self.line, self.page)


@dataclass(frozen=True, slots=True)
class Match:
    fixture_id: int
    kickoff_at: datetime
    at: datetime
    """When it was looked at."""
    account: Account | None
    fair: Account | None
    """The same by the houses."""
    ideas: Mapping[str, Idea] = field(default_factory=dict)
    offers: tuple[Offer, ...] = ()
    competition_id: int = 0

    def said(self) -> tuple[Offer, ...]:
        """The ones that say an idea its reading holds and that waits for nobody."""
        return tuple(o for o in self.offers if o.idea is not None and not self.ideas[o.idea].waits_for)


def _account(board: Board, of: Callable[[Price], float | None]) -> Account | None:
    found = [board.get("1X2", s) for s in RESULT] + [board.get("OU", "Over", TOTAL)]
    values = [v for p in found if p is not None and (v := of(p)) is not None and 0 < v < 1]
    return cast(Account, tuple(values)) if len(values) == len(found) else None


def goals(account: Account | None) -> Goals | None:
    return None if account is None else goals_of(account[:3], account[3])


def _settled_whole(p: Price) -> bool:
    """Whether it comes in or not, and nothing between: and a handicap of half a goal, which is the result said again, is left out."""
    return p.market not in ("OU", "AH") or (abs(p.line) % 1 == HALF and not (p.market == "AH" and abs(p.line) == HALF))


def _taken(p: Price, *, at: datetime, kickoff: datetime) -> bool:
    return (p.market in CORE and p.state == "evaluable" and p.page is not None and p.houses is not None and p.books >= rules.MIN_HOUSES and not p.old(at, kickoff)
            and not p.stale and round(p.page - p.houses, 6) >= -rules.MAX_UNDER_HOUSES and _settled_whole(p))


def _paid(p: Price) -> dict[int, Decimal]:
    """The houses whose price is believed."""
    assert p.houses is not None
    return {house: odds for house, odds in p.paid.items() if rules.LOWEST <= odds <= rules.HIGHEST and float(odds) * p.houses - 1 <= rules.MAX_OVER_HOUSES}


def _reasons(reading: Reading, seed: int) -> tuple[dict[str, str], ...]:
    told = ((words.clause(s, seed), s.ref) for s in reading.told()[:MOST_REASONS])
    return tuple({"es": words.sentence(es), "en": words.sentence(en), "ref": ref} for (es, en), ref in told)


def _idea(c: Choice, sheet: Sheet) -> Idea:
    first = max(c.reading.speaks_against, key=lambda s: s.weight, default=None)
    es, en = ("", "") if first is None else words.clause(first, sheet.fixture_id)
    return Idea(c.idea.name, c.strength, c.evidence, _reasons(c.reading, sheet.fixture_id), None if first is None else {"es": words.sentence(es), "en": words.sentence(en)},
                tuple(dict.fromkeys(a.player for a in waits_for(sheet, c.idea))))


def held(choices: Sequence[Choice], sheet: Sheet, board: Board) -> list[Choice]:
    """The ideas of the result and of the goals that the reading holds and the page's figure agrees with, whatever their price did to them."""
    return [c for c in choices if not c.idea.apart and c.why_not in rules.HOLDS and c.price is not None and c.said_as is not None and agrees(c.idea, board) is True
            and not against_chronicle(c.idea, c.said_as, sheet, board)]


def _ways(c: Choice) -> Iterable[tuple[Key, Role]]:
    """The market the reading says its idea with, and the more prudent one."""
    assert c.price is not None
    yield c.price.ref, "idea"
    yield from ((a.price.ref, "prudente") for a in c.alternatives if a.role == "prudente")


def _goes_with(thing: Thing, ideas: Sequence[Thing], account: Goals | None) -> bool:
    """Whether a selection can stand beside every idea of its match. Without an account of the goals nothing but the ideas themselves is offered."""
    for idea in ideas:
        found = together((idea, thing), account)
        if found.problem in ("contradictorias", "sin_goles", "sin_medir") or (found.lift is not None and found.lift < rules.AGAINST):
            return False
    return True


def offered(sheet: Sheet, board: Board, choices: Sequence[Choice], *, at: datetime) -> Match:
    """What a match offers at a look."""
    account = _account(board, lambda p: p.page)
    ideas = held(choices, sheet, board)
    says: dict[Key, tuple[str, Role]] = {}
    for c in sorted(ideas, key=lambda c: -c.strength):
        for ref, role in _ways(c):
            says.setdefault(ref, (c.idea.name, role))
    matrix = goals(account) if ideas else None
    things = [Thing(*c.price.ref, c.price.page or 0.0) for c in ideas if c.price is not None]
    offers = []
    for p in board.prices.values():
        if not _taken(p, at=at, kickoff=sheet.kickoff_at) or not (paid := _paid(p)):
            continue
        assert p.page is not None and p.houses is not None
        said = says.get(p.ref)
        if said is None and things and not _goes_with(Thing(*p.ref, p.page), things, matrix):
            continue
        offers.append(Offer(p.market, p.selection, p.line, p.page, p.houses, p.books, p.asked_at, paid, *(said or (None, None))))
    return Match(sheet.fixture_id, sheet.kickoff_at, at, account, _account(board, lambda p: p.houses), {c.idea.name: _idea(c, sheet) for c in ideas},
                 tuple(sorted(offers, key=lambda o: (o.market, o.line, o.selection))))


# ── as it is kept ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def as_json(m: Match) -> dict[str, Any]:
    return {
        "v": rules.VERSION, "account": None if m.account is None else list(m.account), "fair": None if m.fair is None else list(m.fair),
        "ideas": {k: {"strength": i.strength, "evidence": i.evidence, "reasons": [dict(r) for r in i.reasons], "against": None if i.against is None else dict(i.against),
                      "waits_for": list(i.waits_for)} for k, i in m.ideas.items()},
        "offers": [{"m": o.market, "s": o.selection, "l": float(o.line), "p": round(o.page, 6), "h": round(o.houses, 6), "n": o.books, "at": o.asked_at.isoformat(),
                    "o": {str(h): float(x) for h, x in o.paid.items()}, **({} if o.idea is None else {"i": o.idea, "r": o.role})} for o in m.offers]}


def of_json(fixture_id: int, kickoff_at: datetime, at: datetime, content: Mapping[str, Any], *, competition_id: int = 0) -> Match:
    def account(x: Any) -> Account | None:
        return None if x is None else cast(Account, tuple(float(v) for v in x))

    return Match(
        fixture_id, kickoff_at, at, account(content["account"]), account(content["fair"]),
        {k: Idea(k, int(i["strength"]), str(i["evidence"]), tuple(i["reasons"]), i["against"], tuple(i["waits_for"])) for k, i in content["ideas"].items()},
        tuple(Offer(str(o["m"]), str(o["s"]), Decimal(str(o["l"])), float(o["p"]), float(o["h"]), int(o["n"]), datetime.fromisoformat(o["at"]),
                    {int(h): Decimal(str(x)) for h, x in o["o"].items()}, o.get("i"), cast("Role | None", o.get("r"))) for o in content["offers"]), competition_id)


__all__ = ["Account", "Idea", "Match", "Offer", "as_json", "goals", "held", "of_json", "offered"]
