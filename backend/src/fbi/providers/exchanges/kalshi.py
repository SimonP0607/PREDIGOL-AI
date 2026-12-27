"""Kalshi (IA-603): its matches from its ``milestones`` - one call brings every football match of the next days, with the two teams, the kick-off and the tickers
of all that is traded on it - and its prices a series at a time, all the matches of a competition together.

A series is a competition and a kind of market: ``KXEPLTOTAL`` is the Premier League's total goals. ``KINDS`` is what each ending means; what is not there is not
read. Everything it sells is «this happens»: «Over 2.5», «Arsenal wins by more than 1.5 goals». Its other side, «it does not», is also for sale, at what is left of
the bid: that is the under, the other team's handicap and the double chance.

NINETY MINUTES OR THE WHOLE GAME. Its result, its handicaps, its goals and its scores are of the ninety minutes; its corners, its first team to score and its players
count any extra time (its own rules say «regulation, stoppage and any extra time periods»). A house settles those at ninety. In a match that cannot have an extra
time the two are the same; in one that can (``is_ko``), they are not read.

Reading only. The base address is the public one its documentation gives; there is no account."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final

from fbi.providers.exchanges.base import (
    AWAY,
    BTTS,
    CORNERS,
    DRAW,
    FIRST,
    HOME,
    NO,
    NO_GOAL,
    OVER,
    SCORE,
    TOTAL,
    UNDER,
    YES,
    Asked,
    ExchangeError,
    ExchangeMatch,
    ExchangeRefusedError,
    Price,
    both,
    chance,
    number,
    result,
    wins_by,
)
from fbi.providers.exchanges.http import ExchangeHttp

BASE_URL: Final = "https://api.elections.kalshi.com/trade-api/v2/"
PAUSE: Final = 0.15
MAX_CALLS: Final = 500
MATCH: Final = "soccer_tournament_multi_leg"
"""The milestone of a football match: the only kind this module asks for."""
PAGE: Final = 500
MARKETS_PAGE: Final = 1000

KINDS: Final[Mapping[str, tuple[str, str]]] = {
    # the end of a series -> (what it prices, the part of the match)
    "GAME": ("result", "FT"), "1H": ("result", "1H"), "2H": ("result", "2H"),
    "SPREAD": ("handicap", "FT"), "1HSPREAD": ("handicap", "1H"), "2HSPREAD": ("handicap", "2H"),
    "TOTAL": ("total", "FT"), "1HTOTAL": ("total", "1H"), "2HTOTAL": ("total", "2H"),
    "BTTS": ("btts", "FT"), "1HBTTS": ("btts", "1H"), "2HBTTS": ("btts", "2H"),
    "TEAMTOTAL": ("team_total", "FT"),
    "SCORE": ("score", "FT"), "1HSCORE": ("score", "1H"),
    "FTTS": ("first", "FT"), "CORNERS": ("corners", "FT"), "TCORNERS": ("team_corners", "FT"),
    "GOAL": ("scorer", "FT"), "FIRSTGOAL": ("first_scorer", "FT"), "SOA": ("score_or_assist", "FT"),
}
WHOLE_GAME: Final = frozenset({"first", "corners", "team_corners", "scorer", "first_scorer", "score_or_assist"})
"""The kinds that count an extra time: only read where there cannot be one."""
SIDES: Final[Mapping[str, str]] = {HOME: "home", AWAY: "away"}


def series_of(ticker: str) -> str:
    return ticker.split("-", 1)[0]


def competition_of(main_ticker: str) -> str | None:
    """The competition of a match, from the ticker of its result: ``KXEPLGAME-26DEC27CRYARS`` is ``EPL``."""
    series = series_of(main_ticker)
    return series[2:-4] if series.startswith("KX") and series.endswith("GAME") and len(series) > 6 else None


def kind_of(series: str, competition: str) -> tuple[str, str] | None:
    head = f"KX{competition}"
    return KINDS.get(series[len(head):]) if series.startswith(head) else None


def match_of(milestone: Mapping[str, Any]) -> ExchangeMatch | None:
    """A match from its milestone, or None for one that cannot be read. Pure."""
    details = milestone.get("details") or {}
    named = [str(t) for t in (details.get("main_game_event_ticker"), *(milestone.get("related_event_tickers") or ())) if t]
    main = next((t for t in named if competition_of(t) is not None), "")
    competition = competition_of(main)
    teams = str(milestone.get("title") or "").split(" vs ")
    home_id, away_id = details.get("home_team_id"), details.get("away_team_id")
    if competition is None or len(teams) != 2 or not home_id or not away_id or home_id == away_id:
        return None
    try:
        starts_at = datetime.fromisoformat(str(milestone.get("start_date")).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None
    knockout = bool(details.get("is_ko"))
    events = [t for t in dict.fromkeys([main, *named])
              if (kind := kind_of(series_of(t), competition)) is not None and not (knockout and kind[0] in WHOLE_GAME)]
    return ExchangeMatch("kalshi", main, competition, teams[0].strip(), teams[1].strip(), starts_at,
                      asks={"events": events, "home": str(home_id), "away": str(away_id), "tie": str(details.get("tie_id") or "")})


def _asked(market: Mapping[str, Any]) -> Asked:
    ask, bid = chance(market.get("yes_ask_dollars")), chance(market.get("yes_bid_dollars"))
    ask_room, bid_room = number(market.get("yes_ask_size_fp")), number(market.get("yes_bid_size_fp"))
    return Asked(ask, bid, None if ask is None or ask_room is None else ask_room * ask, None if bid is None or bid_room is None else bid_room * (1 - bid),
                 number(market.get("volume_fp")))


def _over(market: Mapping[str, Any]) -> Decimal | None:
    """The half line a count has to pass: «more than 2.5» is 2.5, «7 or more» is 6.5."""
    strike = number(market.get("floor_strike"))
    if strike is None:
        return None
    kind = market.get("strike_type")
    if kind == "greater":
        return strike
    return strike - Decimal("0.5") if kind == "greater_or_equal" and strike % 1 == 0 and strike > 0 else None


def _player(market: Mapping[str, Any]) -> str:
    """«Bruno Fernandes: 1+» is Bruno Fernandes."""
    return str(market.get("yes_sub_title") or "").rsplit(":", 1)[0].strip()


def prices_of(asks: Mapping[str, Any], market: Mapping[str, Any]) -> list[Price]:
    """What one of its markets says of a match, in the words of our book; empty for what is not read. Pure."""
    main = str(asks["events"][0])
    competition = competition_of(main)
    kind = kind_of(series_of(str(market.get("event_ticker") or "")), competition) if competition else None
    if kind is None:
        return []
    what, period = kind
    asked = _asked(market)
    strike = market.get("custom_strike") or {}
    team = strike.get("soccer_team")
    side = HOME if team == asks["home"] else AWAY if team == asks["away"] else None
    if what == "result":
        side = side or (DRAW if team == asks.get("tie") else None)
        return [] if side is None else result(asked, period, side)
    if what == "score":
        if strike.get("home_team_id") != asks["home"] or strike.get("away_team_id") != asks["away"]:
            return []
        home, away = str(strike.get("home_score") or ""), str(strike.get("away_score") or "")
        return [asked.price(SCORE, period, f"{int(home)}:{int(away)}")] if home.isdigit() and away.isdigit() else []
    if what == "btts":
        return both(asked, BTTS, period, YES, NO)
    if what == "first":
        if side is None and str(market.get("yes_sub_title") or "").strip().casefold() == "no goal":
            side = NO_GOAL
        return [] if side is None else [asked.price(FIRST, period, side)]
    if what == "first_scorer":
        name = _player(market)
        return [asked.price("player.first_scorer", period, "No Goalscorer")] if name.casefold() == "no goal" else [
            asked.price("player.first_scorer", period, name, player=name)] if name else []
    if what == "score_or_assist":
        name = _player(market)
        return [asked.price("player.score_or_assist", period, name, player=name)] if name else []
    line = _over(market)
    if line is None:
        return []
    if what == "scorer":
        name = _player(market)
        return [asked.price("player.anytime_scorer", period, name, player=name)] if name and line == Decimal("0.5") else []
    if what == "handicap":
        return [] if side is None else wins_by(asked, period, side, line)
    if what in ("total", "corners"):
        return both(asked, TOTAL if what == "total" else CORNERS, period, OVER, UNDER, line=line)
    if side is None:
        return []
    return both(asked, f"{TOTAL if what == 'team_total' else CORNERS}.{SIDES[side]}", period, OVER, UNDER, line=line)


class Kalshi:
    """The two questions this module asks of Kalshi."""

    exchange: Final = "kalshi"

    def __init__(self, http: ExchangeHttp) -> None:
        self._http = http

    async def matches(self, *, since: datetime, until: datetime) -> list[ExchangeMatch]:
        out: list[ExchangeMatch] = []
        cursor = ""
        while True:
            params: list[tuple[str, str | int]] = [("limit", PAGE), ("category", "Sports"), ("type", MATCH),
                                                   ("minimum_start_date", since.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))]
            answer = await self._http.get("milestones", [*params, *([("cursor", cursor)] if cursor else [])])
            found = answer.get("milestones") if isinstance(answer, dict) else None
            if not isinstance(found, list):
                raise ExchangeError("an answer without its matches")
            out += [m for m in map(match_of, found) if m is not None and since <= m.starts_at <= until]
            cursor = str(answer.get("cursor") or "")
            if not cursor or not found:
                return list({m.ref: m for m in out}.values())

    async def read(self, wanted: Sequence[ExchangeMatch]) -> dict[str, list[Price]]:
        """The prices of those matches, by ``ref``: each series they are in is asked for once. A match with a series that did not answer is left for the next
        pass, whole: half of its prices would look like all of them."""
        whose = {event: m for m in wanted for event in m.asks["events"]}
        prices: dict[str, list[Price]] = {m.ref: [] for m in wanted}
        for series in dict.fromkeys(series_of(event) for event in whose):
            try:
                markets = await self._series(series)
            except ExchangeRefusedError:
                raise
            except ExchangeError:
                for event, match in whose.items():
                    if series_of(event) == series:
                        prices.pop(match.ref, None)
                continue
            for market in markets:
                found = whose.get(str(market.get("event_ticker")))
                if found is not None and found.ref in prices:
                    prices[found.ref] += prices_of(found.asks, market)
        return prices

    async def _series(self, series: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        cursor = ""
        while True:
            params: list[tuple[str, str | int]] = [("series_ticker", series), ("status", "open"), ("limit", MARKETS_PAGE)]
            answer = await self._http.get("markets", [*params, *([("cursor", cursor)] if cursor else [])])
            found = answer.get("markets") if isinstance(answer, dict) else None
            if not isinstance(found, list):
                raise ExchangeError("an answer without its markets")
            out += found
            cursor = str(answer.get("cursor") or "")
            if not cursor or not found:
                return out


__all__ = ["BASE_URL", "KINDS", "MAX_CALLS", "PAUSE", "Kalshi", "competition_of", "match_of", "prices_of"]
