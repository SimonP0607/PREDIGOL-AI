"""The five settled markets at the price a reader is shown NOW (UX-501): the Resumen and «Populares» of a match, the price kept with a saved
pick, the price and the fair probability of a leg of Mi parlay, and the «ahora» beside a pick.

Two readings say what a bet costs:

* the capture's six windows (``market.odds_snapshots`` and its consensus), from 72 to 3 hours before kick-off. The models, the picks, the
  decision and the closing price rest on them, so they do not move;
* the book of current prices (``market.book_current``; BE-010, BE-011), asked again every three hours, then every hour, then half an hour and ten
  minutes before kick-off. Cuotas, the categories of Mercados (BE-020) and the legs of Mi parlay on the catalogue read it.

The screens named above read the first, so one bet had two prices on two screens: on 25 Dec 2026, in 24 of the next 50 matches, and in one of them
9.00 where every house paid 4.10 or less. This module gives them the book's, for the caller to keep the NEWEST of the two. Nothing while the refreshes
are off or the book holds none of the five for the match: the caller then keeps the capture's, as before.

A price's time is when it was last READ (``checked_at``: the ask whose answer is in force). That answer may have been the same for hours
(``in_force_since``), and an age counted from there calls old a price asked again a moment ago.

Read only: nothing here reaches a model, a pick or the consensus.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from itertools import groupby
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.core.config import settings
from fbi.odds.book_catalog import (
    BOOKMAKERS_SQL,
    Bookmaker,
    line_of,
    provider_bookmakers,
    quotes_of,
    structured_specs,
)
from fbi.odds.quote_current import CurrentQuote
from fbi.odds.quote_taxonomy import BetSpec

ROWS_SQL: Final = """
SELECT b.fixture_id, d.provider_bet_id AS bet_id, b.kickoff_at, b.checked_at AS read_at, b.payload_hash, b.summary
  FROM market.book_current b JOIN market.market_definitions d ON d.id = b.definition_id
 WHERE b.fixture_id = ANY(%(fixtures)s) AND d.provider_bet_id = ANY(%(bets)s)
 ORDER BY b.fixture_id, d.provider_bet_id
"""

Key = tuple[int, str, str, Decimal]
"""fixture, market key, selection, line (a handicap's own, 0 without one): as ``market.odds_snapshots`` names a price."""


@dataclass(frozen=True, slots=True)
class HousePrice:
    """One house's price of a selection, and what the answer that carries it says of itself."""

    quote: CurrentQuote
    read_at: datetime
    minutes_to_ko: int
    payload_hash: str


@dataclass(frozen=True, slots=True)
class BestNow:
    """The best price of a selection among the houses, with the market's fair probability of the same reading (Shin, as the consensus:
    ``fbi.odds.book``); None with fewer than three houses that price the whole line."""

    odds: Decimal
    bookmaker: str
    read_at: datetime
    p_fair: Decimal | None
    books: int


@lru_cache(maxsize=1)
def core_specs() -> Mapping[int, BetSpec]:
    """The five by provider bet id: the structured bets that carry a market key."""
    return {bet: s for bet, s in structured_specs().items() if s.market_key}


def _rows(conn: psycopg.Connection[Any], fixture_ids: Collection[int], markets: Collection[str] | None = None) -> list[dict[str, Any]]:
    bets = [bet for bet, s in core_specs().items() if markets is None or s.market_key in markets]
    if not settings.odds.book_refresh_enabled or not fixture_ids or not bets:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"fixtures": sorted(set(fixture_ids)), "bets": bets})
        return cur.fetchall()


def _houses(conn: psycopg.Connection[Any], rows: Sequence[Mapping[str, Any]]) -> dict[int, Bookmaker]:
    ids = sorted({p for r in rows for p in provider_bookmakers(r["summary"])})
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(BOOKMAKERS_SQL, {"ids": ids})
        return {int(b["provider_bookmaker_id"]): Bookmaker(int(b["id"]), str(b["name"])) for b in cur.fetchall()}


def _quotes(row: Mapping[str, Any], houses: Mapping[int, Bookmaker]) -> list[CurrentQuote]:
    found = quotes_of(core_specs()[int(row["bet_id"])], row["summary"], houses, captured_at=row["read_at"], since=row["read_at"])
    return sorted(found, key=lambda q: (q.line, q.selection, -q.odds, q.bookmaker, q.bookmaker_id))


def houses_now(conn: psycopg.Connection[Any], fixture_id: int, *, captured_at: datetime | None) -> list[HousePrice]:
    """Every house's price of the five for a match, the best of each selection first and, between equals, the house Mercados names.
    ``captured_at`` is the caller's newest capture: a book read before it says nothing. Empty: the caller keeps the capture's."""
    rows = _rows(conn, [fixture_id])
    if not rows or (captured_at is not None and captured_at > max(r["read_at"] for r in rows)):
        return []
    houses = _houses(conn, rows)
    return [HousePrice(q, r["read_at"], int((r["kickoff_at"] - r["read_at"]).total_seconds() // 60), str(r["payload_hash"]))
            for r in rows for q in _quotes(r, houses)]


def best_now(conn: psycopg.Connection[Any], asked: Collection[tuple[int, str]]) -> dict[Key, BestNow]:
    """The best price of every selection of the markets asked, each as (match, market key)."""
    wanted = {(f, m) for f, m in asked}
    rows = [r for r in _rows(conn, {f for f, _ in wanted}, {m for _, m in wanted})
            if (int(r["fixture_id"]), core_specs()[int(r["bet_id"])].market_key) in wanted]
    if not rows:
        return {}
    houses = _houses(conn, rows)
    out: dict[Key, BestNow] = {}
    for r in rows:
        market_key = str(core_specs()[int(r["bet_id"])].market_key)
        fair = {(str(s["sel"]), line_of(s.get("line", g.get("line")))): s.get("p")
                for g in r["summary"].get("lines", ()) for s in g.get("sels", ())}
        for (line, selection), prices in groupby(_quotes(r, houses), key=lambda q: (q.line, q.selection)):
            best, *others = prices  # the best first (``_quotes``)
            p = fair.get((selection, line))
            out[(int(r["fixture_id"]), market_key, selection, line)] = BestNow(
                best.odds, best.bookmaker, r["read_at"], None if p is None else Decimal(str(p)), 1 + len(others))
    return out


def every_house(conn: psycopg.Connection[Any], asked: Collection[Key]) -> dict[Key, dict[int, tuple[str, Decimal]]]:
    """What every house pays for these selections of the five, by PrediGol's id of the house (UX-568: in which of the reader's houses a parlay can be put
    together). Nothing for one the book does not hold."""
    wanted = set(asked)
    rows = _rows(conn, {fixture for fixture, *_ in wanted}, {market for _, market, *_ in wanted})
    if not rows:
        return {}
    houses = _houses(conn, rows)
    out: dict[Key, dict[int, tuple[str, Decimal]]] = {}
    for r in rows:
        market_key = str(core_specs()[int(r["bet_id"])].market_key)
        for q in _quotes(r, houses):
            key = (int(r["fixture_id"]), market_key, q.selection, q.line)
            if key in wanted:
                out.setdefault(key, {})[q.bookmaker_id] = (q.bookmaker, q.odds)
    return out
