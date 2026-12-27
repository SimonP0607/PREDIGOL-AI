"""The prices in force of a match, read the same way by the Mercados tab (C-14, plan EA) and by Mi parlay (EA-501): one price per
house, market, selection and line (``unify``, the lower provider id where two ids are one market), and the implied probability of each
selection without the margin (``implied``: per house, the margin taken out of its prices of one line by SHIN's method, then the mean over
the houses that price the whole line). Read only.

WHY SHIN AND NOT THE PROPORTIONAL SHARE (IA-573; the owner, 26 Dec 2026: «sí, si ves que va a funcionar este cambio»). A house puts more of
its margin on what hardly ever happens, and the proportional share takes the same part out of every price: it says too much of the unlikely
and too little of the likely. Measured on the closing prices of 6,814 matches already played (60 days; 178,571 selections that three houses
or more price whole: the result, the goals, both teams to score and each side's goals): of what the proportional share said between 5 and
10 % (7.9 % on average) 4.5 % happened and Shin says 5.5; of what it said at 75 % or more (85.7) 88.4 % happened and Shin says 88.2. Shin is
nearer in every band and its log loss is better (0.49338 against 0.49575). It is also what the five markets of the pipeline
(``fbi.market.consensus``), Cuotas (``fbi.odds.book``) and the calibrators already read: one consensus everywhere.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from fbi.core.config import settings
from fbi.core.errors import InvalidDistributionError, InvalidOddsError
from fbi.domain.market_probability import DevigMethod, devig
from fbi.domain.odds import DecimalOdds
from fbi.market.coherence import OPEN_KINDS
from fbi.market.consensus import MAX_TWO_WAY_BOOK
from fbi.odds.book_catalog import read_book_in_force
from fbi.odds.quote_current import CurrentBook, CurrentQuote, market_key, read_in_force


def key_of(q: CurrentQuote) -> str:
    return market_key(q.bet_id, q.period, q.subject)


def unify(quotes: Iterable[CurrentQuote]) -> list[CurrentQuote]:
    """One price per bookmaker, market, selection and line: where two provider ids price the same market (307 and 339), the
    lower id's price; within one id, the newest body's."""
    best: dict[tuple[int, str, str, Decimal], CurrentQuote] = {}
    for q in quotes:
        k = (q.bookmaker_id, key_of(q), q.selection, q.line)
        held = best.get(k)
        if held is None or (q.bet_id, -q.captured_at.timestamp()) < (held.bet_id, -held.captured_at.timestamp()):
            best[k] = q
    return list(best.values())


def book(conn: psycopg.Connection[Any], fixture_id: int, *, shown: bool = False) -> CurrentBook | None:
    """The match's prices in force: the book when its refreshes are on and it holds the match (the Cuotas page's reading), else the
    reading of the structured quotes. ``shown``: with the bets on the score, which only the book holds (IA-574)."""
    return (read_book_in_force(conn, fixture_id, shown=shown) if settings.odds.book_refresh_enabled else None) or read_in_force(conn, fixture_id)


def group_key(q: CurrentQuote) -> Decimal:
    """The line a price belongs to among its house's prices: an Asian handicap's away row carries the negated home line."""
    return -q.line if q.kind == "asian_handicap" and q.selection == "Away" else q.line


def implied(quotes: Sequence[CurrentQuote]) -> dict[tuple[str, Decimal], tuple[float, int, datetime]]:
    """Per (selection, line) of ONE market: the houses' consensus without the margin, the houses it is made of and the newest price's time.
    Each house's prices of a whole line are de-vigged by Shin's method and the houses averaged, as ``fbi.market.consensus`` does for the five
    core markets: a house that does not price every selection of the line, one whose prices carry no margin and a two-way book above
    ``MAX_TWO_WAY_BOOK`` are left out, never guessed at. A double chance is three outcomes that add up to two, not an exclusive set: each
    house's prices keep their proportional share of two. A market no house lists whole (``coherence.OPEN_KINDS``) implies nothing."""
    by_line: dict[Decimal, dict[int, dict[str, CurrentQuote]]] = defaultdict(lambda: defaultdict(dict))
    for q in quotes:
        if q.kind not in OPEN_KINDS:
            by_line[group_key(q)][q.bookmaker_id][q.selection] = q
    out: dict[tuple[str, Decimal], tuple[float, int, datetime]] = {}
    for books in by_line.values():
        names = sorted(set().union(*(set(b) for b in books.values())))
        if len(names) < 2:
            continue
        sums: dict[str, float] = defaultdict(float)
        newest: dict[str, datetime] = {}
        lines: dict[str, Decimal] = {}
        n = 0
        for prices in books.values():
            if sorted(prices) != names:
                continue
            if next(iter(prices.values())).kind == "double_chance":
                inv = {name: 1.0 / float(q.odds) for name, q in prices.items()}
                fair = {name: 2.0 * v / sum(inv.values()) for name, v in inv.items()}
            else:
                try:
                    found = devig({name: DecimalOdds(prices[name].odds) for name in names}, DevigMethod.SHIN)
                except (InvalidOddsError, InvalidDistributionError):
                    continue
                if len(names) == 2 and found[names[0]].overround > MAX_TWO_WAY_BOOK:
                    continue
                fair = {name: float(found[name].probability.value) for name in names}
            n += 1
            for name, q in prices.items():
                sums[name] += fair[name]
                newest[name] = max(newest.get(name, q.since), q.since)
                lines[name] = q.line
        if n:
            for name in names:
                out[(name, lines[name])] = (min(1.0, sums[name] / n), n, newest[name])
    return out
