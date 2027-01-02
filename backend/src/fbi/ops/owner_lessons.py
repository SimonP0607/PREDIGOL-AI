"""What the owner's own parlays teach (IA-728, ``owner-lessons-v1``): counted against what the houses gave each selection, and told apart from chance. Pure.

His tenth axis (2-jan-2027) asks which ones he won and lost, which fell by one selection, which markets fail the most, the prices and the mistakes that come back, and of each one that fell by
a single selection whether there had been a sign of it. And it forbids two things: taking his history for evidence of what suits everybody, and calling a lesson what chance leaves by itself.

    bets      a parlay is a list of bets: each selection one, except the several of a same match, which come in together or not at all as one (IA-726)
    expected  how many the houses expected to be won: of each, the product of what they gave its bets when it was made
    luck      how many times of a hundred chance alone would leave as much, or as little: every selection drawn once by what the houses gave it, whatever the parlays it is in
    away      the groups of selections that depart from what the houses gave them by more than chance leaves, with all the groups looked at (5 % shared out among them)
    signs     what was known before the match of the selection that failed alone, beside the same of the ones that came in: a sign seen as often in both is no sign
    repeated  the selections put in three parlays or more: one match takes them all

Nothing here is a forecast, a rule for anybody else or advice to stake more.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Final

VERSION: Final = "owner-lessons-v1"
SETTLED: Final = frozenset({"WON", "LOST", "VOID", "PARTIAL_VOID"})
HIT: Final = frozenset({"WIN", "HALF_WIN"})
MISS: Final = frozenset({"LOSS", "HALF_LOSS"})
MIN_LEGS: Final = 20
"""A group of selections is looked at for a lesson only with this many that ended, each counted once."""
MIN_ALONE: Final = 10
"""The signs are weighed once this many parlays fell by one."""
ALPHA: Final = 0.05
DRAWS: Final = 5_000
SEED: Final = 728
OFTEN: Final = 3
"""In this many parlays or more, a selection is a repeated one."""
DOWN: Final = 0.02
BELOW: Final = 0.03
BANDS: Final[tuple[tuple[Decimal, Decimal | None, str], ...]] = (
    (Decimal("1"), Decimal("1.30"), "menos de 1,30"),
    (Decimal("1.30"), Decimal("1.60"), "de 1,30 a 1,59"),
    (Decimal("1.60"), Decimal("2.20"), "de 1,60 a 2,19"),
    (Decimal("2.20"), None, "2,20 o más"),
)
FAMILIES: Final[tuple[tuple[str, str], ...]] = (
    ("CORNERS", "córners"), ("CARDS", "tarjetas"), ("YELLOW", "tarjetas"), ("BTTS", "ambos marcan"), ("HTFT", "descanso/final"),
    ("DNB", "empate no apuesta"), ("DC", "doble oportunidad"), ("AH", "hándicap asiático"), ("EH", "hándicap europeo"),
    ("OU", "goles más/menos"), ("1X2", "resultado (1X2)"),
)
"""The market's family by the prefix of its key (``picks.user_parlay_legs.market_key``), the first that matches."""
KINDS: Final[Mapping[tuple[str, str], str]] = {
    ("1X2", "Home"): "gana el local", ("1X2", "Away"): "gana el visitante", ("1X2", "Draw"): "empate", ("OU", "Over"): "más goles", ("OU", "Under"): "menos goles",
    ("BTTS", "Yes"): "marcan los dos", ("BTTS", "No"): "no marcan los dos"}


@dataclass(frozen=True, slots=True)
class Leg:
    market_key: str
    odds: Decimal | None
    status: str
    match: int | None = None
    selection: str = ""
    line: Decimal | None = None
    name: str = ""
    """As the page writes it: «Gana Troyes»."""
    houses: float | None = None
    """What the houses gave it, without their margin, when he made the parlay."""
    close: float | None = None
    """The last time before its match."""
    page: float | None = None
    """What the page gave it when he made the parlay."""
    out_then: bool | None = None
    """A key man of the side it needs was out when he made it. None: nobody had read it, or it is of neither side."""
    out_later: bool | None = None
    """The same by the start of the match."""
    together: tuple[int, ...] = ()
    """The places, from 1, of the selections of the same match it goes with (IA-726)."""
    factor: float = 1.0
    """What their prices multiplied have to be multiplied by: the houses pay them as one bet."""

    @property
    def key(self) -> tuple[object, ...]:
        """The same selection, whatever the parlay it is in. Of a parlay of before the match is not known: then it is one of its own."""
        return (self.match, self.market_key, self.selection, self.line) if self.match is not None else (id(self),)

    @property
    def said(self) -> float | None:
        """What the houses gave it; where nobody kept that, what its price says."""
        return self.houses if self.houses is not None else float(1 / self.odds) if self.odds else None


@dataclass(frozen=True, slots=True)
class Parlay:
    id: int
    created_at: datetime
    status: str
    profit_units: Decimal | None
    legs: tuple[Leg, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class Bet:
    legs: tuple[Leg, ...]
    p: float

    @property
    def key(self) -> tuple[object, ...]:
        return tuple(x.key for x in self.legs)

    @property
    def missed(self) -> bool:
        return any(x.status in MISS for x in self.legs)


def bets(p: Parlay) -> list[Bet]:
    """What a parlay needs, one by one: the selections given back are out of it, and the several of a match are one, as likely as the houses pay it."""
    out: list[Bet] = []
    seen: set[int] = set()
    for n, x in enumerate(p.legs, 1):
        if n in seen:
            continue
        places = x.together if n in x.together else (n,)
        seen.update(places)
        of = [p.legs[i - 1] for i in places if p.legs[i - 1].status in HIT | MISS]
        if not of:
            continue
        each = math.prod(y.said or 0.0 for y in of)
        out.append(Bet(tuple(of), min(1.0, each / x.factor) if len(of) == len(places) else each))
    return out


def decided(parlays: Iterable[Parlay]) -> list[Parlay]:
    """The ones with a unit won or lost and with every price kept."""
    return [p for p in parlays if p.status in SETTLED - {"VOID"} and p.profit_units is not None and p.legs and all(x.said is not None for x in p.legs)]


def expected(parlays: Sequence[Parlay]) -> float:
    """How many of them the houses expected to be won."""
    return sum(math.prod(b.p for b in bets(p)) for p in parlays)


def paid(p: Parlay) -> float:
    """What a parlay leaves when it comes in, by the unit: what its prices pay, without the ones given back."""
    total = 1.0
    for b in bets(p):
        price = math.prod(float(x.odds or 1) for x in b.legs)
        total *= price * (b.legs[0].factor if len(b.legs) == len(b.legs[0].together) else 1.0)
    return total - 1


def luck(parlays: Sequence[Parlay], *, draws: int = DRAWS) -> tuple[bool, float] | None:
    """Whether he is ahead of what the houses expected, and how many times of a hundred chance alone leaves that much or more (or that little or less). None without parlays."""
    if not parlays:
        return None
    of = [(bets(p), paid(p)) for p in parlays]
    keys = {b.key: b.p for each, _ in of for b in each}
    place = {k: i for i, k in enumerate(keys)}
    chances = list(keys.values())
    needs = [([place[b.key] for b in each], pays) for each, pays in of]
    had = float(sum(p.profit_units or 0 for p in parlays))
    rng = random.Random(SEED)
    more = less = 0
    total = 0.0
    for _ in range(draws):
        came = [rng.random() < c for c in chances]
        left = sum(pays if all(came[i] for i in needed) else -1.0 for needed, pays in needs)
        total += left
        more += left >= had - 1e-9
        less += left <= had + 1e-9
    ahead = had >= total / draws
    return ahead, 100 * (more if ahead else less) / draws


def once(parlays: Iterable[Parlay]) -> list[Leg]:
    """Every selection that ended, once, as it was the first time he put it in a parlay."""
    found: dict[tuple[object, ...], Leg] = {}
    for p in sorted(parlays, key=lambda p: (p.created_at, p.id)):
        for x in p.legs:
            if x.status in HIT | MISS and x.said is not None:
                found.setdefault(x.key, x)
    return list(found.values())


@dataclass(frozen=True, slots=True)
class Group:
    name: str
    hits: int
    n: int
    said: float
    """How many the houses expected of them."""
    spread: float
    """The variance of that."""

    @property
    def chance(self) -> float:
        """How likely chance alone is to leave them this far from what was expected, on either side."""
        return 1.0 if self.spread <= 0 else math.erfc(abs(self.hits - self.said) / math.sqrt(2 * self.spread))


def family_of(market_key: str) -> str:
    key = market_key.upper()
    return next((name for prefix, name in FAMILIES if key.startswith(prefix)), "otros mercados")


def kind_of(x: Leg) -> str:
    return KINDS.get((x.market_key, x.selection)) or family_of(x.market_key)


def band_of(odds: Decimal | None) -> str | None:
    if odds is None:
        return None
    return next((name for lo, hi, name in BANDS if odds >= lo and (hi is None or odds < hi)), None)


def groups(legs: Iterable[Leg], by: Callable[[Leg], str | None]) -> list[Group]:
    """The selections by what ``by`` says of each, the most numerous first."""
    found: dict[str, list[Leg]] = defaultdict(list)
    for x in legs:
        if (name := by(x)) is not None:
            found[name].append(x)
    out = [Group(name, sum(x.status in HIT for x in of), len(of), sum(x.said or 0.0 for x in of), sum((x.said or 0.0) * (1 - (x.said or 0.0)) for x in of)) for name, of in found.items()]
    return sorted(out, key=lambda g: (-g.n, g.name))


def away(*looked: Sequence[Group]) -> list[Group]:
    """The groups that depart from what the houses gave them by more than chance leaves, with all the ones big enough to be looked at."""
    enough = [g for of in looked for g in of if g.n >= MIN_LEGS]
    return [g for g in enough if g.chance < ALPHA / len(enough)]


SIGNS: Final[Mapping[str, tuple[str, Callable[[Leg], bool]]]] = {
    "casas": ("las casas le bajaron 2 puntos o más antes de empezar", lambda x: x.close is not None and x.houses is not None and x.close - x.houses <= -DOWN + 1e-9),
    "pagina": ("la página le daba 3 puntos menos que las casas", lambda x: x.page is not None and x.houses is not None and x.page - x.houses <= -BELOW + 1e-9),
    "baja": ("faltaba un jugador clave de su lado cuando lo armaste", lambda x: bool(x.out_then)),
    "baja_despues": ("un jugador clave de su lado cayó después de armarlo", lambda x: bool(x.out_later) and x.out_then is False)}
"""What could have been seen before a match, of a selection: how it is said, and when it was there."""


def signs_of(x: Leg) -> list[str]:
    return [k for k, (_, there) in SIGNS.items() if there(x)]


def alone(parlays: Iterable[Parlay]) -> list[tuple[Parlay, Leg]]:
    """The lost ones that fell by one bet, and the selection that failed in it."""
    out = []
    for p in parlays:
        missed = [b for b in bets(p) if b.missed] if p.status == "LOST" else []
        if len(missed) == 1:
            out.append((p, next(x for x in missed[0].legs if x.status in MISS)))
    return out


def alone_expected(parlays: Sequence[Parlay]) -> float:
    """How many of them the houses expected to fall by one alone."""
    total = 0.0
    for p in parlays:
        each = [b.p for b in bets(p)]
        total += sum((1 - q) * math.prod(each[:i] + each[i + 1:]) for i, q in enumerate(each))
    return total


@dataclass(frozen=True, slots=True)
class Sign:
    key: str
    failed: int
    of_failed: int
    came: int
    of_came: int

    @property
    def chance(self) -> float:
        """If it says nothing, how likely it is to be seen this much, or more, in the ones that failed (Fisher, one side)."""
        whole, with_it = self.of_failed + self.of_came, self.failed + self.came
        ways = math.comb(whole, self.of_failed)
        return sum(math.comb(with_it, k) * math.comb(whole - with_it, self.of_failed - k) for k in range(self.failed, min(with_it, self.of_failed) + 1)) / ways


def signs(parlays: Sequence[Parlay]) -> list[Sign]:
    """Each sign in the selections that failed alone and in the ones that came in, each selection once."""
    failed = list({x.key: x for _, x in alone(parlays)}.values())
    came = [x for x in once(parlays) if x.status in HIT]
    return [Sign(k, sum(map(there, failed)), len(failed), sum(map(there, came)), len(came)) for k, (_, there) in SIGNS.items()]


def telling(found: Sequence[Sign]) -> list[Sign]:
    """The signs seen in the ones that failed more than chance leaves."""
    return [s for s in found if s.of_failed >= MIN_ALONE and s.chance < ALPHA / len(found)]


@dataclass(frozen=True, slots=True)
class Repeated:
    selections: int
    missed: int
    parlays: int
    """The lost parlays that held one of the repeated ones that failed."""


def repeated(parlays: Sequence[Parlay]) -> Repeated:
    held: dict[tuple[object, ...], set[int]] = defaultdict(set)
    failed: set[tuple[object, ...]] = set()
    for p in parlays:
        for x in p.legs:
            if x.status in HIT | MISS:
                held[x.key].add(p.id)
                if x.status in MISS:
                    failed.add(x.key)
    often = {k: ids for k, ids in held.items() if len(ids) >= OFTEN}
    return Repeated(len(often), sum(k in failed for k in often), len(set().union(*(ids for k, ids in often.items() if k in failed))))


__all__ = ["ALPHA", "BANDS", "DRAWS", "FAMILIES", "HIT", "KINDS", "MIN_ALONE", "MIN_LEGS", "MISS", "OFTEN", "SETTLED", "SIGNS", "VERSION", "Bet", "Group", "Leg", "Parlay", "Repeated", "Sign", "alone",
           "alone_expected", "away", "band_of", "bets", "decided", "expected", "family_of", "groups", "kind_of", "luck", "once", "paid", "repeated", "signs", "signs_of", "telling"]
