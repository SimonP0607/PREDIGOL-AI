"""The reader's own odds against the consensus of the board of prices, served (plan RP-10.2; IA-236). READ ONLY; nothing of the reader is kept.

The calculation is ``fbi.market.reader_odds`` (pure). This module gives it the reference: the consensus without margin of the selection, read with
the board's own functions - the match's prices in force (``fbi.market.in_force.book``), one price per house and selection (``unify``), the
mean over the houses that price the whole line, each without its margin (``implied``) - so the fair odds a reader is compared with is, figure by figure, the one
the board of prices shows (C-14's ``implied.fair_odds``; ``tests/integration/test_reader_odds_api.py`` compares every selection of a board).

What is kept and what is not:

* the consensus of a match is the same for every reader and is kept ``CACHE_SECONDS`` per process (``fbi.api.cache``, the board's own interval);
* the reader's odds and house enter one call of a pure function and leave in its answer. No statement here writes, no log line carries them, and
  they are no part of what is kept: the cache's key is the match alone.

After the kick-off, or for a match that is not scheduled, nothing is compared (``fuera_de_plazo``): the prices in force are the ones from before the
match, and odds found once it is under way would read as a bargain against them.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Final

from fbi.api.cache import shared
from fbi.api.contracts.reader_odds import ReaderOddsComparison, ReaderOddsIn
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_one
from fbi.api.switches import reader_odds_on
from fbi.core.clock import now
from fbi.market import reader_odds
from fbi.market.in_force import book as book_in_force
from fbi.market.in_force import implied, key_of, unify
from fbi.odds.quote_current import CurrentQuote
from fbi.statmath import formulas as fx

CACHE_SECONDS: Final = 60
"""How long a match's consensus is kept: the interval of the board of prices (``fbi.api.services.market_probs.CACHE_SECONDS``)."""
FIXTURE_SQL: Final = "SELECT kickoff_at, status_group FROM core.fixtures WHERE id = %(f)s"
SCHEDULED: Final = "scheduled"
GIVEN: Final = ("suficiente", "insuficiente")
"""The states in which the answer says which reference it read (its houses and its age)."""

Key = tuple[str, str, Decimal]
"""A selection of the board: the market's key, the selection and its line."""


@dataclass(frozen=True, slots=True)
class Priced:
    """One selection as the houses price it now: who prices it and, where a consensus exists, its fair probability, its houses and its time."""

    houses: tuple[str, ...]
    fair_probability: float | None = None
    books: int = 0
    as_of: datetime | None = None


@dataclass(frozen=True, slots=True)
class Board:
    kickoff_at: datetime
    scheduled: bool
    selections: Mapping[Key, Priced]


def consensus(quotes: list[CurrentQuote]) -> dict[Key, Priced]:
    """Every selection the unified prices hold, with the consensus of its line where the houses make one (pure)."""
    by_market: dict[str, list[CurrentQuote]] = defaultdict(list)
    for q in quotes:
        by_market[key_of(q)].append(q)
    out: dict[Key, Priced] = {}
    for market, rows in by_market.items():
        fair = implied(rows)
        houses: dict[tuple[str, Decimal], set[str]] = defaultdict(set)
        for q in rows:
            houses[(q.selection, q.line)].add(q.bookmaker)
        for (selection, line), names in houses.items():
            found = fair.get((selection, line))
            out[(market, selection, line)] = Priced(
                houses=tuple(sorted(names)), fair_probability=None if found is None else float(found[0]),
                books=0 if found is None else int(found[1]), as_of=None if found is None else found[2])
    return out


@shared(CACHE_SECONDS)
def board(conn: Conn, fixture_id: int) -> Board:
    """The match's kick-off and the consensus of each of its selections. Nothing of a reader enters it. 404 for a match that does not exist."""
    row = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if row is None:
        raise ApiError(404, "not_found", "not found")
    book = book_in_force(conn, fixture_id)
    return Board(kickoff_at=row["kickoff_at"], scheduled=row["status_group"] == SCHEDULED,
                 selections=consensus(unify(book.quotes)) if book is not None else {})


def compare(conn: Conn, fixture_id: int, body: ReaderOddsIn, *, at: datetime | None = None) -> Envelope[ReaderOddsComparison]:
    """The comparison of the odds a reader found with the consensus of the selection. Stores nothing."""
    if not reader_odds_on():
        raise ApiError(404, "not_found", "not found")
    moment = at or now()
    b = board(conn, fixture_id)
    priced = b.selections.get((body.market, body.selection, Decimal(str(body.line))))
    found = reader_odds.compare(
        body.odds, None if priced is None else priced.fair_probability, books=0 if priced is None else priced.books, brand=body.house,
        provider_names=dict(enumerate(priced.houses)) if priced is not None else {}, before_kickoff=b.scheduled and moment < b.kickoff_at)
    read = priced if priced is not None and priced.as_of is not None and found.reference in GIVEN else None
    fair = read.fair_probability if read is not None and found.reference == "suficiente" else None
    return ok(ReaderOddsComparison(
        version=reader_odds.VERSION, status=found.status, reference=found.reference, house=found.house,
        implied_probability=found.implied_probability, fair_probability=None if fair is None else fx.half_up(fair, 4),
        fair_odds=found.fair_odds, distance_pct=found.distance_pct, margin_points=found.margin_points, atypical=found.atypical,
        books=0 if read is None else read.books, reference_as_of=None if read is None else read.as_of,
        reference_age_minutes=None if read is None or read.as_of is None else max(0, int((moment - read.as_of).total_seconds() // 60)),
        note_es=found.note_es, note_en=found.note_en))


__all__ = ["CACHE_SECONDS", "Board", "Priced", "board", "compare", "consensus"]
