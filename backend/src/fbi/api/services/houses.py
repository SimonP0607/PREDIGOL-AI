"""«Mis casas y mercados» in the whole page (UX-568; asked by the owner on 27 Dec 2026: «ver cuáles partidos están en sus casas de apuestas o mercados de predicción y
resaltarle las cuotas de estas mismas»): which houses and markets have each match, and what each one pays for the legs of a parlay.

Every answer here is the same for every reader and names all the houses: the page keeps the reader's own, so nothing of what they chose travels with a request and the
shared cache serves everybody. Read only, from the prices in force (``market.book_current``, ``market.exchange_book``); no request reaches a provider.

A house HAS a match when it prices who wins it: that is the first market it opens and the last it closes."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final

from fbi.api.cache import STALE_PRICE, shared
from fbi.api.contracts.houses import (
    DayHouses,
    ExchangePrice,
    HousePrice,
    MatchHouses,
    PickHouses,
)
from fbi.api.contracts.odds_explorer import OddsBookmaker
from fbi.api.contracts.records import ParlayExchange, ParlayHouse
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.repositories import Conn, fetch_all
from fbi.api.repositories import odds_explorer as repo
from fbi.api.services import exchanges, explanation
from fbi.api.services.odds_explorer import CLASSIC_MARKETS, known_exchanges
from fbi.core.clock import now as clock_now
from fbi.market import core_now, in_force
from fbi.market.eligibility import spec_for_key
from fbi.odds.book import definition_ids
from fbi.odds.book_markets import index
from fbi.providers.exchanges.base import EXCHANGES, KNOWN_AS, RESULT, Exchange
from fbi.userdata.records import MAX_LEGS, LegIn

CACHE_SECONDS: Final = 60
LONGEST: Final = timedelta(days=2)
"""The longest window asked for: a day of the reader is at most 25 hours, wherever they are."""
WINNER_BET: Final = 1
"""«Match Winner» in the provider's list of bets: who wins, the market every house opens first."""
FULL_TIME: Final = "FT"

WHO_HAS_SQL: Final = """
SELECT b.fixture_id, array_agg(DISTINCT k.key::int ORDER BY k.key::int) AS books
  FROM market.book_current b
  CROSS JOIN LATERAL jsonb_array_elements(b.summary -> 'lines') AS l(line)
  CROSS JOIN LATERAL jsonb_array_elements(l.line -> 'sels') AS s(sel)
  CROSS JOIN LATERAL jsonb_object_keys(s.sel -> 'odds') AS k(key)
 WHERE b.definition_id = %(definition)s AND b.kickoff_at > %(at)s AND b.kickoff_at >= %(after)s AND b.kickoff_at <= %(until)s
 GROUP BY b.fixture_id
"""


@shared(CACHE_SECONDS, stale=STALE_PRICE)
def of_day(conn: Conn, after: datetime, until: datetime, *, at: datetime | None = None) -> Envelope[DayHouses]:
    """The houses and the markets of each match still to start between two instants."""
    moment = at or clock_now()
    definition = definition_ids(conn).get(WINNER_BET)
    books: dict[int, list[int]] = {} if definition is None else {
        int(r["fixture_id"]): [int(b) for b in r["books"]]
        for r in fetch_all(conn, WHO_HAS_SQL, {"definition": definition, "at": moment, "after": after, "until": until})}
    traded = exchanges.of_market(conn, RESULT, FULL_TIME, at=moment, after=after, until=until)
    matches = [MatchHouses(fixture_id=f, bookmakers=books.get(f, []), exchanges=list(traded.get(f, {}))) for f in sorted({*books, *traded})]
    named = sorted({b for m in matches for b in m.bookmakers})
    body = DayHouses(matches=matches, bookmakers=[OddsBookmaker(id=int(r["id"]), name=str(r["name"])) for r in repo.bookmakers(conn, named)],
                     exchanges=known_exchanges({e for m in matches for e in m.exchanges}), generated_at=moment)
    if not matches:
        return unavailable(body, "no_rows_match", status=DataStatus.EMPTY, count=0)
    return ok(body, count=len(matches))


# ── a parlay: in which house can it be put together ─────────────────────────────────────────

FAR_AHEAD: Final = timedelta(days=60)
"""A leg is a match still to start: this only gives the exchanges' reading an end."""
BET_OF: Final = {market: bet for bet, market in CLASSIC_MARKETS.items()}


@dataclass
class Paid:
    houses: list[ParlayHouse] = field(default_factory=list)
    exchanges: list[ParlayExchange] = field(default_factory=list)


def whole(odds: Sequence[Decimal | None], together: Sequence[Mapping[str, Any]]) -> Decimal | None:
    """About what a house that prices every leg pays for all of them, when some are of one match (IA-726): its own prices, corrected by how those go together as
    ``fbi.parlays.together.pays`` does. Pure."""
    priced = [o for o in odds if o is not None]
    if not together or len(priced) != len(odds) or any(g["p"] is None for g in together):
        return None
    total = math.prod(priced, start=Decimal(1))
    for group in together:
        of_one = [priced[n - 1] for n in group["legs"]]
        product = math.prod(of_one, start=Decimal(1))
        total *= max(product * Decimal(group["multiplied_p"]) / Decimal(group["p"]), *of_one) / product
    return total.quantize(Decimal("0.01"), ROUND_HALF_UP)


def of_legs(conn: Conn, legs: Sequence[LegIn], *, at: datetime, together: Sequence[Mapping[str, Any]] = ()) -> Paid:
    """What every house and every market pays for each leg, in the order sent. A parlay is one bet at one house: the page multiplies the prices of a house
    that has them all, and says which one is missing in a house that does not. The prices are the ones in force, as Mi parlay reads them. ``together``: the legs
    of one match, as Mi parlay counted them; then each house says itself about what it pays for the whole."""
    legs = legs[:MAX_LEGS]
    by_house: dict[int, list[Decimal | None]] = {}
    names: dict[int, str] = {}
    core = core_now.every_house(conn, [(leg.fixture_id, leg.market_key, leg.selection, leg.line) for leg in legs if leg.market_key in BET_OF])
    for n, leg in enumerate(legs):
        found = (core.get((leg.fixture_id, leg.market_key, leg.selection, leg.line), {}) if leg.market_key in BET_OF else _catalogue(conn, leg))
        for house, (name, odds) in found.items():
            names[house] = name
            by_house.setdefault(house, [None] * len(legs))[n] = odds
    traded: dict[Exchange, list[Decimal | None]] = {}
    for n, leg in enumerate(legs):
        for exchange, price in _traded(conn, leg, at).items():
            traded.setdefault(exchange, [None] * len(legs))[n] = price
    return Paid(
        houses=[ParlayHouse(bookmaker_id=h, name=names[h], odds=odds, total=whole(odds, together)) for h, odds in sorted(by_house.items(), key=lambda kv: (names[kv[0]].lower(), kv[0]))],
        exchanges=[ParlayExchange(key=e, name=KNOWN_AS[e][0], odds=traded[e]) for e in EXCHANGES if e in traded])


@shared(CACHE_SECONDS)
def of_pick(conn: Conn, pick_id: int, *, preview: bool) -> Envelope[PickHouses]:
    """The same for the one selection of a pick. The pick is the one its explanation gives, by the same rule: what a reader may not see is not found."""
    pick = explanation.pick_explanation(conn, pick_id, preview=preview).data
    nothing = PickHouses(pick_id=pick_id, houses=[], exchanges=[])
    if pick is None or pick.started:
        return unavailable(nothing, "started", status=DataStatus.EMPTY, count=0)
    leg = LegIn(fixture_id=pick.match.fixture_id, market_key=pick.market_key, selection=pick.selection, line=pick.line)
    paid = of_legs(conn, [leg], at=clock_now())
    body = PickHouses(
        pick_id=pick_id,
        houses=[HousePrice(bookmaker_id=h.bookmaker_id, name=h.name, odds=o) for h in paid.houses for o in h.odds if o is not None],
        exchanges=[ExchangePrice(key=e.key, name=e.name, odds=o) for e in paid.exchanges for o in e.odds if o is not None])
    if not body.houses and not body.exchanges:
        return unavailable(nothing, "no_prices_in_force", status=DataStatus.EMPTY, count=0)
    return ok(body, count=len(body.houses) + len(body.exchanges))


def _catalogue(conn: Conn, leg: LegIn) -> dict[int, tuple[str, Decimal]]:
    """What every house pays for a leg on a market of the catalogue: the reading its own check takes the price from."""
    current = in_force.book(conn, leg.fixture_id)
    return {q.bookmaker_id: (q.bookmaker, q.odds) for q in in_force.unify(current.quotes if current else [])
            if in_force.key_of(q) == leg.market_key and q.selection == leg.selection and q.line == leg.line}


def _traded(conn: Conn, leg: LegIn, at: datetime) -> dict[Exchange, Decimal]:
    """What each market pays for a leg after its fee, by the words of the book of prices."""
    known = spec_for_key(leg.market_key)
    bet = BET_OF.get(leg.market_key) or (known.bet_id if known else None)
    market = index().by_bet.get(bet) if bet is not None else None
    if market is None:
        return {}
    period = next(s.period for s in market.specs if s.bet_id == bet)
    # the book groups a handicap under the home team's line; a leg carries its own
    line = (-leg.line if leg.selection == "Away" and market.lead.reader == "signed_line" else leg.line) if market.has_line else None
    prices = exchanges.of_market(conn, market.key, period, at=at, until=at + FAR_AHEAD, fixtures=[leg.fixture_id]).get(leg.fixture_id, {})
    return {e: odds[0] for e, odds in exchanges.beside(prices, line, [(leg.selection, None)]).items() if odds[0] is not None}
