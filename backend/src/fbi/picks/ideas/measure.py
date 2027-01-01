"""How the picks born from a reading are doing (IA-635): the two things the owner asked for before a reader sees one - that what we say happens, and that the price taken is
worth at the close what was paid - and the rest to be read beside them. Pure.

The reading that decides is the registered one, ``SA-IA712-IDEAS2`` (``fbi.research.protocol``): written before the first pick it counts was given, one evaluation at two hundred
picks and, if it says nothing yet, one more at four hundred. ``verdict`` refuses before that. Counting them in between is allowed; looking at how they go is not. The one before it,
``SA-IA635-IDEAS``, was closed on 1 January 2027 without being looked at, when its rule changed: a new version of the ideas carries its own protocol.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from statistics import fmean
from typing import Any, Final, Literal

PROTOCOL: Final = "SA-IA712-IDEAS2"
CLOSED: Final = "SA-IA635-IDEAS"
"""The one of ``ideas-v1``: closed with the picks it had, and never looked at (IA-712)."""
COUNTS_PROTOCOL: Final = "SA-IA636-COUNTS"
"""The corners, the cards and the shots are measured apart, by the same two questions (IA-636)."""
LOOKS: Final = (200, 400)
MIN_DAYS: Final = 21
DRAWS: Final = 2000
V_FLOOR: Final = -0.01

Verdict = Literal["PASA", "NO PASA", "INCONCLUSO"]


@dataclass(frozen=True, slots=True)
class Settled:
    """A pick whose match is over: what was said of it when it was given and what happened."""

    pick_id: int
    day: date
    """In Bogotá: the picks of one day share their matchday and its news."""
    idea: str
    band: str
    evidence: str
    layers: int
    confirmed: bool
    """Whether a confirmed fact of its match is among its reasons."""
    stood: bool
    """Whether it stood when its match began."""
    said: float
    houses: float | None
    odds: float
    second: float | None
    won: bool
    closing: float | None
    """The last thing the houses together said before the match, without their margin."""

    @property
    def value_at_close(self) -> float | None:
        return None if self.closing is None else self.odds * self.closing - 1

    def paid(self, odds: float | None) -> float | None:
        return None if odds is None else odds - 1 if self.won else -1.0


def interval(rows: Sequence[Settled], of: Callable[[Settled], float | None], *, seed: int, draws: int = DRAWS) -> tuple[float, float] | None:
    """The 95 % interval of a mean, drawing whole days again; None with fewer than two of them."""
    by_day: dict[date, list[float]] = defaultdict(list)
    for r in rows:
        if (x := of(r)) is not None:
            by_day[r.day].append(x)
    days = [by_day[d] for d in sorted(by_day)]
    if len(days) < 2:
        return None
    rng = random.Random(seed)
    means = []
    for _ in range(draws):
        drawn = [x for d in rng.choices(days, k=len(days)) for x in d]
        means.append(fmean(drawn))
    means.sort()
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def _mean(xs: Iterable[float | None]) -> float | None:
    found = [x for x in xs if x is not None]
    return fmean(found) if found else None


def summary(rows: Sequence[Settled], *, seed: int, draws: int = DRAWS) -> dict[str, Any]:
    """What was said, what happened and what the price was worth, each with its interval."""
    if not rows:
        return {"picks": 0}
    return {
        "picks": len(rows), "days": len({r.day for r in rows}), "said": fmean(r.said for r in rows), "happened": fmean(float(r.won) for r in rows),
        "houses": _mean(r.houses for r in rows), "difference": fmean(r.won - r.said for r in rows), "difference_95": interval(rows, lambda r: r.won - r.said, seed=seed, draws=draws),
        "with_close": sum(r.closing is not None for r in rows), "value_at_close": _mean(r.value_at_close for r in rows),
        "value_at_close_95": interval(rows, lambda r: r.value_at_close, seed=seed, draws=draws), "odds": fmean(r.odds for r in rows),
        "profit": _mean(r.paid(r.odds) for r in rows), "profit_95": interval(rows, lambda r: r.paid(r.odds), seed=seed, draws=draws),
        "profit_second": _mean(r.paid(r.second) for r in rows)}


def by(rows: Sequence[Settled], key: Callable[[Settled], Hashable], *, seed: int, draws: int = 500) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[Settled]] = defaultdict(list)
    for r in rows:
        groups[str(key(r))].append(r)
    return {k: summary(groups[k], seed=seed, draws=draws) for k in sorted(groups)}


def ready(rows: Sequence[Settled], *, taken: int = 0) -> int | None:
    """Which of the two looks the sample allows (``taken``: how many were made already): its number of picks, or None."""
    whole = [r for r in rows if r.closing is not None]
    if taken >= len(LOOKS) or len({r.day for r in whole}) < MIN_DAYS:
        return None
    return LOOKS[taken] if len(whole) >= LOOKS[taken] else None


def verdict(rows: Sequence[Settled], *, seed: int, taken: int = 0, protocol: str = PROTOCOL) -> dict[str, Any]:
    """The registered look: over the first two hundred picks with a closing price (or four hundred), in the order they were given - never the ones that came after."""
    size = ready(rows, taken=taken)
    if size is None:
        raise LookupError(f"{protocol} no permite mirar todavía: {sum(r.closing is not None for r in rows)} picks con cierre en {len({r.day for r in rows})} días")
    sample = sorted((r for r in rows if r.closing is not None), key=lambda r: r.pick_id)[:size]
    found = summary(sample, seed=seed)
    (_, d_high), (v_low, v_high) = found["difference_95"], found["value_at_close_95"]
    word: Verdict = "NO PASA" if d_high < 0 or v_high < 0 else "PASA" if found["value_at_close"] >= 0 and v_low > V_FLOOR else "INCONCLUSO"
    return {"protocol": protocol, "look": taken + 1, "size": size, "verdict": word, **found}
