"""The prices of a match at Kalshi, Polymarket and Smarkets, served (IA-603): the last reading of each (``market.exchange_book``), the prices worth telling
(``fbi.providers.exchanges.base.told``), after the exchange's fee, under the names of the book of prices. Read only: nobody asks an exchange anything from here.

An exchange whose result is far from the houses' (``APART``) is left out whole: that is another match, or its sides the wrong way round, and not a better price. IA-609: and so is one the owner leaves out
(``fbi.api.switches.exchange_shown``)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from decimal import ROUND_DOWN, Decimal
from typing import Any, Final, cast

from fbi.api.cache import shared
from fbi.api.contracts.exchanges import (
    ExchangeLine,
    ExchangeMarket,
    ExchangePrices,
    ExchangeSeen,
    ExchangeSelection,
    MatchExchanges,
)
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.switches import exchange_shown, exchanges_on
from fbi.core.clock import now as clock_now
from fbi.odds.book_markets import PLAYER_SELECTION, Market, index
from fbi.odds.book_parse import band
from fbi.odds.book_taxonomy import PERIODS
from fbi.people.identity.names import alias_key
from fbi.providers.exchanges.base import (
    EXCHANGES,
    KNOWN_AS,
    ONE,
    Exchange,
    Price,
    net_odds,
    told,
    unpacked,
)

CACHE_SECONDS: Final = 60
APART: Final = Decimal("0.12")
"""``fbi.ingestion.exchanges.APART``: a test holds the two together."""
MISSED: Final[tuple[tuple[timedelta, timedelta], ...]] = (
    (timedelta(hours=1), timedelta(minutes=45)), (timedelta(hours=6), timedelta(hours=2)), (timedelta(hours=24), timedelta(hours=6)), (timedelta(hours=72), timedelta(hours=12)))
"""(so long before the kick-off, a reading older than this missed one): twice what the pass waits, and a quarter of an hour."""
FAR: Final = timedelta(hours=24)
CENT: Final = Decimal("0.01")

FIXTURE_SQL: Final = "SELECT id, kickoff_at FROM core.fixtures WHERE id = %(f)s"
BOOK_SQL: Final = "SELECT exchange, read_at, apart, body FROM market.exchange_book WHERE fixture_id = %(f)s AND prices > 0"
PART_SQL: Final = """
SELECT fixture_id, exchange, read_at, kickoff_at,
       jsonb_build_object('shape', body -> 'shape', 'rows', jsonb_path_query_array(
           body -> 'rows', 'strict $[*] ? (@[0] == $market && @[1] == $period)',
           jsonb_build_object('market', %(market)s::text, 'period', %(period)s::text))) AS body
  FROM market.exchange_book
 WHERE prices > 0 AND (apart IS NULL OR apart <= %(apart)s) AND kickoff_at > %(at)s AND kickoff_at >= %(after)s AND kickoff_at <= %(until)s
   AND (%(fixtures)s::bigint[] IS NULL OR fixture_id = ANY(%(fixtures)s::bigint[]))
"""
"""One market of many matches (UX-568): only its rows leave the database, not each whole reading."""


def match(conn: Conn, fixture_id: int) -> Envelope[MatchExchanges]:
    if not exchanges_on():
        raise ApiError(404, "not_found", "not found")
    return _cached(conn, fixture_id)


@shared(CACHE_SECONDS)
def _cached(conn: Conn, fixture_id: int) -> Envelope[MatchExchanges]:
    fixture = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fixture is None:
        raise ApiError(404, "not_found", "not found")
    rows = {str(r["exchange"]): r for r in fetch_all(conn, BOOK_SQL, {"f": fixture_id})}
    kept = {e: told(e, unpacked(rows[e]["body"])) for e in EXCHANGES
            if e in rows and exchange_shown(e) and (rows[e]["apart"] is None or rows[e]["apart"] <= APART)}
    kept = {e: prices for e, prices in kept.items() if prices}
    kickoff_at: datetime = fixture["kickoff_at"]
    body = MatchExchanges(fixture_id=fixture_id, kickoff_at=kickoff_at, markets=markets_of(kept), exchanges=[
        ExchangeSeen(key=e, name=KNOWN_AS[e][0], kind=KNOWN_AS[e][1], read_at=rows[e]["read_at"], prices=len(prices),
                     state="stale" if missed(rows[e]["read_at"], kickoff_at, clock_now()) else "current") for e, prices in kept.items()])
    if not body.markets:
        return unavailable(MatchExchanges(fixture_id=fixture_id, kickoff_at=kickoff_at), "sin_cuotas_de_mercados", status=DataStatus.EMPTY, count=0)
    return ok(body, count=len(body.markets), data_as_of=min(s.read_at for s in body.exchanges))


Told = dict[Exchange, list[Price]]
"""The prices of one market of a match worth telling, exchange by exchange."""


def of_market(conn: Conn, market: str, period: str, *, at: datetime, until: datetime, after: datetime | None = None,
              fixtures: Sequence[int] | None = None) -> dict[int, Told]:
    """One market of the matches still to start at ``at`` - from ``after`` on when it is given - and up to ``until`` (or of ``fixtures`` among them) at the
    exchanges that are shown (UX-568): the same prices as the match's page, but for a reading that is late, which is left out: here nothing says its hour.
    Empty while they are off."""
    if not exchanges_on():
        return {}
    out: dict[int, Told] = defaultdict(dict)
    for r in fetch_all(conn, PART_SQL, {"market": market, "period": period, "apart": APART, "at": at, "after": after or at, "until": until,
                                        "fixtures": None if fixtures is None else list(fixtures)}):
        exchange = cast(Exchange, r["exchange"])
        if not exchange_shown(exchange) or missed(r["read_at"], r["kickoff_at"], at):
            continue
        if prices := told(exchange, unpacked(r["body"])):
            out[int(r["fixture_id"])][exchange] = prices
    return {fixture: {e: by[e] for e in EXCHANGES if e in by} for fixture, by in out.items()}


def beside(prices: Told, line: Decimal | None, selections: Sequence[tuple[str, str | None]]) -> dict[Exchange, list[Decimal | None]]:
    """What each selection of a line of the book pays at each exchange that has one of them, after its fee. A selection is its word and its player. Pure."""
    keys = [(s, "" if player is None else alias_key(player)) for s, player in selections]
    out: dict[Exchange, list[Decimal | None]] = {}
    for exchange, mine in prices.items():
        by = {(p.selection if p.player is None else PLAYER_SELECTION, "" if p.player is None else alias_key(p.player)): p for p in reversed(mine) if p.line == line}
        odds = [_odds(exchange, by.get(k), fee=True) for k in keys]
        if any(o is not None for o in odds):
            out[exchange] = odds
    return out


def missed(read_at: datetime, kickoff_at: datetime, at: datetime) -> bool:
    """Whether a reading was missed since. A match that has started is not read any more: its last one stands. Pure."""
    if at >= kickoff_at:
        return False
    left = kickoff_at - at
    return at - read_at > next((old for ahead, old in MISSED if left <= ahead), FAR)


def markets_of(kept: Mapping[Exchange, Sequence[Price]]) -> list[ExchangeMarket]:
    """The prices of every exchange by market, period and line, in the order of the book of prices. A market the book does not have is not told. Pure."""
    by: dict[tuple[str, str], dict[Decimal | None, dict[tuple[str, str], dict[str, Price]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    names: dict[tuple[str, str], str] = {}
    for exchange, prices in kept.items():
        for p in prices:
            who = "" if p.player is None else alias_key(p.player)
            selection = p.selection if p.player is None else PLAYER_SELECTION
            names.setdefault((selection, who), p.player or "")
            by[(p.market, p.period)][p.line][(selection, who)].setdefault(exchange, p)
    known = [(m, period) for m in index().markets for period in m.periods if (m.key, period) in by]
    known.sort(key=lambda mp: (index().rank[(mp[0].family, mp[0].key)], PERIODS.index(mp[1])))
    out: list[ExchangeMarket] = []
    for market, period in known:
        lines = [_line(market, line, cells, names) for line, cells in sorted(by[(market.key, period)].items(), key=lambda kv: (kv[0] is not None, kv[0] or Decimal(0)))]
        out.append(ExchangeMarket(key=market.key, family=market.family, period=cast(Any, period), lines=lines))
    return out


def _line(market: Market, line: Decimal | None, cells: Mapping[tuple[str, str], Mapping[str, Price]], names: Mapping[tuple[str, str], str]) -> ExchangeLine:
    keys = sorted(cells, key=lambda k: _rank(market, k, cells[k]))
    asked = [e for e in EXCHANGES if any(e in cells[k] for k in keys)]
    return ExchangeLine(line=line, selections=[ExchangeSelection(selection=s, player=names[(s, who)] or None) for s, who in keys], exchanges=[
        ExchangePrices(exchange=e, odds=[_odds(e, cells[k].get(e), fee=True) for k in keys], asked=[_odds(e, cells[k].get(e), fee=False) for k in keys])
        for e in asked])


def _rank(market: Market, key: tuple[str, str], cell: Mapping[str, Price]) -> tuple[Any, ...]:
    """The order of the selections of a line: the market's own; the scores and the bands by their numbers; the players, the likeliest first."""
    selection, who = key
    outcomes = market.lead.outcomes
    if who:
        return (1, -max(p.ask for p in cell.values() if p.ask is not None), who)
    if selection in outcomes:
        return (0, outcomes.index(selection), "")
    numbers = band(selection)
    if numbers is not None:
        return (0, numbers[0], "")
    home, sep, away = selection.partition(":")
    return (0, int(home) * 100 + int(away), "") if sep and home.isdigit() and away.isdigit() else (2, 0, selection)


def _odds(exchange: str, price: Price | None, *, fee: bool) -> Decimal | None:
    if price is None or price.ask is None:
        return None
    return (net_odds(exchange, price.ask, price.fee) if fee else ONE / price.ask).quantize(CENT, rounding=ROUND_DOWN)
