"""Smarkets (IA-603): an exchange, so its prices are what other people ask and bid, on nearly every market a house has. Four questions a match: its markets, their
contracts, what each contract is asked and bid at, and what has been traded.

A market says what it is by its type and, when it has a line or a team, by its ``param``; a contract by its ``contract_type``. ``TYPES`` is what each means in the
words of our book; what is not there is not read. ``offers`` is what a reader would pay (a price is the chance in hundredths of a percent: 5000 is even money) and
its ``quantity`` is the whole pot, stake and winnings, in ten-thousandths of a pound.

Its football markets are settled at ninety minutes and stoppage time, as a house's.

Without an account its prices may be a little late (two minutes, measured on 27-dic-2026) and it answers 20 questions of prices a minute: enough to put it beside the
houses before a match, not to follow one. The pace is what its answers say (``http``)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final
from urllib.parse import parse_qsl

from fbi.providers.exchanges.base import (
    AWAY,
    BTTS,
    CORNERS,
    DOUBLE,
    DRAW,
    FIRST,
    HANDICAP,
    HOME,
    NO,
    NO_GOAL,
    OVER,
    RESULT,
    SCORE,
    TOTAL,
    UNDER,
    YES,
    ExchangeError,
    ExchangeMatch,
    ExchangeRefusedError,
    Price,
    chance,
    number,
)
from fbi.providers.exchanges.http import ExchangeHttp

BASE_URL: Final = "https://api.smarkets.com/v3/"
PAUSE: Final = 0.5
MAX_CALLS: Final = 340
EVENTS_PAGE: Final = 50
MATCHES_AT_ONCE: Final = 5
CONTRACTS_AT_ONCE: Final = 100
"""Markets in one question about contracts."""
QUOTES_AT_ONCE: Final = 200
SHARE: Final = Decimal(10000)

HDA: Final = {"HOME": HOME, "DRAW": DRAW, "AWAY": AWAY}
OU: Final = {"OVER": OVER, "UNDER": UNDER}
YN: Final = {"YES": YES, "NO": NO}
OE: Final = {"ODD": "Odd", "EVEN": "Even"}
DC: Final = {"HOME_DRAW": "1X", "HOME_AWAY": "12", "DRAW_AWAY": "X2"}
HALF: Final = {"FIRST_HALF": "1st Half", "SECOND_HALF": "2nd Half", "EQUAL": "Draw"}
GOAL: Final = {"HOME": HOME, "AWAY": AWAY, "NO_GOAL": NO_GOAL}
HT_FT: Final = {f"{a}_{b}": f"{HDA[a]}/{HDA[b]}" for a in HDA for b in HDA}
RESULT_TOTAL: Final = {f"{a}_{b}": f"{HDA[a]}/{OU[b]}" for a in HDA for b in OU}
RESULT_BTTS: Final = {f"{a}_{b}": f"{HDA[a]}/{YN[b]}" for a in HDA for b in YN}
TOTAL_BTTS: Final = {f"{b}_{o}": f"{OU[o]}/{YN[b]}" for b in YN for o in OU}
FIRST_CARD: Final = {"HOME": HOME, "AWAY": AWAY, "NO_WINNER": DRAW}

Words = Mapping[str, str]


def _named(words: Words) -> Callable[[Mapping[str, Any]], str | None]:
    return lambda contract: words.get(str(contract.get("name")))


def _param(kind: str, shape: Callable[[str], str | None]) -> Callable[[Mapping[str, Any]], str | None]:
    return lambda contract: shape(str(contract.get("param") or "")) if contract.get("name") == kind else None


def _score(param: str) -> str | None:
    home, sep, away = param.partition("-")
    return f"{int(home)}:{int(away)}" if sep and home.isdigit() and away.isdigit() else None


def _band(param: str) -> str | None:
    low, sep, high = param.partition("-")
    if sep:
        return param if low.isdigit() and high.isdigit() and int(low) < int(high) else None
    return param if param.rstrip("+").isdigit() and param.count("+") <= 1 else None


def _by(contract: Mapping[str, Any]) -> str | None:
    """«Home by 2» in the book's words: «1 by 2». «By 3 or more» is not one of the houses' and is left out."""
    side, goals = {"HOME": "1", "AWAY": "2"}.get(str(contract.get("name"))), str(contract.get("param") or "")
    return f"{side} by {goals}" if side and goals.isdigit() else None


PLAYER: Final = "player"
"""The selection is a man: the contract's own name."""
MEN_APART: Final = {"NO_GOALSCORER": "No Goalscorer"}
TEAM: Final = "team"
"""The selection is the team the market is about, when it happens."""
Read = Callable[[Mapping[str, Any]], str | None]

TYPES: Final[Mapping[str, tuple[str, str, Read | str, bool]]] = {
    # the type of a market -> (market of our book, the part of the match, how a contract is read, whether its param is a line)
    "WINNER_3_WAY": (RESULT, "FT", _named(HDA), False), "HALF_TIME_WINNER_3_WAY": (RESULT, "1H", _named(HDA), False),
    "SECOND_HALF_WINNER_3_WAY": (RESULT, "2H", _named(HDA), False),
    "DOUBLE_CHANCE": (DOUBLE, "FT", _named(DC), False), "HALF_TIME_DOUBLE_CHANCE": (DOUBLE, "1H", _named(DC), False),
    "WINNER_DNB": ("result.draw_no_bet", "FT", _named(HDA), False),
    "ASIAN_HANDICAP": (HANDICAP, "FT", _named(HDA), True), "FIRST_HALF_ASIAN_HANDICAP": (HANDICAP, "1H", _named(HDA), True),
    "HANDICAP_3_WAY": ("result.european_handicap", "FT", _named(HDA), True), "FIRST_HALF_HANDICAP_3_WAY": ("result.european_handicap", "1H", _named(HDA), True),
    "OVER_UNDER": (TOTAL, "FT", _named(OU), True), "FIRST_HALF_OVER_UNDER": (TOTAL, "1H", _named(OU), True), "SECOND_HALF_OVER_UNDER": (TOTAL, "2H", _named(OU), True),
    "HOME_TEAM_OVER_UNDER": (f"{TOTAL}.home", "FT", _named(OU), True), "AWAY_TEAM_OVER_UNDER": (f"{TOTAL}.away", "FT", _named(OU), True),
    "FIRST_HALF_HOME_TEAM_OVER_UNDER": (f"{TOTAL}.home", "1H", _named(OU), True), "FIRST_HALF_AWAY_TEAM_OVER_UNDER": (f"{TOTAL}.away", "1H", _named(OU), True),
    "SECOND_HALF_HOME_TEAM_OVER_UNDER": (f"{TOTAL}.home", "2H", _named(OU), True), "SECOND_HALF_AWAY_TEAM_OVER_UNDER": (f"{TOTAL}.away", "2H", _named(OU), True),
    "BTTS": (BTTS, "FT", _named(YN), False), "BTTS_FIRST_HALF": (BTTS, "1H", _named(YN), False), "BTTS_SECOND_HALF": (BTTS, "2H", _named(YN), False),
    "BTTS_BOTH_HALVES": ("halves.btts_both", "FT", _named({"YES_YES": YES}), False),
    "CORRECT_SCORE": (SCORE, "FT", _param("SCORE", _score), False), "HALF_TIME_CORRECT_SCORE": (SCORE, "1H", _param("SCORE", _score), False),
    "HALF_FULL": ("halves.ht_ft", "FT", _named(HT_FT), False),
    "WINNER_AND_OVER": ("goals.result_total", "FT", _named(RESULT_TOTAL), True), "WINNER_AND_BTTS": ("goals.result_btts", "FT", _named(RESULT_BTTS), False),
    "BTTS_AND_OVER": ("goals.total_btts", "FT", _named(TOTAL_BTTS), True),
    "ODD_EVEN": ("goals.odd_even", "FT", _named(OE), False), "FIRST_HALF_ODD_EVEN": ("goals.odd_even", "1H", _named(OE), False),
    "SECOND_HALF_ODD_EVEN": ("goals.odd_even", "2H", _named(OE), False), "TEAM_ODD_EVEN": ("goals.odd_even.{side}", "FT", _named(OE), False),
    "EXACT_GOALS": ("goals.exact_total", "FT", _param("EXACT_GOALS", _band), False), "FIRST_HALF_EXACT_GOALS": ("goals.exact_total", "1H", _param("EXACT_GOALS", _band), False),
    "SECOND_HALF_EXACT_GOALS": ("goals.exact_total", "2H", _param("EXACT_GOALS", _band), False),
    "TEAM_EXACT_GOALS": ("goals.exact_total.{side}", "FT", _param("EXACT_GOALS", _band), False), "SCORE_RANGE": ("goals.total_bands", "FT", _param("RANGE", _band), False),
    "CLEAN_SHEET": ("goals.clean_sheet.{side}", "FT", _named(YN), False), "WIN_TO_NIL": ("goals.win_to_nil.{side}", "FT", _named(YN), False),
    "WIN_MARGIN": ("goals.winning_margin", "FT", _by, False),
    "NEXT_TEAM_TO_SCORE": (FIRST, "FT", _named(GOAL), False), "LAST_TEAM_TO_SCORE": ("goals.last_team_to_score", "FT", _named(GOAL), False),
    "WIN_BOTH_HALVES": ("halves.win_both.{side}", "FT", _named(YN), False), "SCORE_BOTH_HALVES": ("halves.score_both.{side}", "FT", _named(YN), False),
    "HIGHEST_SCORING_HALF": ("halves.highest_scoring", "FT", _named(HALF), False),
    "TEAM_HIGHEST_SCORING_HALF": ("halves.highest_scoring.{side}", "FT", _named(HALF), False),
    "CORNERS_OVER_UNDER": (CORNERS, "FT", _named(OU), True), "FIRST_HALF_CORNERS_OVER_UNDER": (CORNERS, "1H", _named(OU), True),
    "HOME_CORNERS_OVER_UNDER": (f"{CORNERS}.home", "FT", _named(OU), True), "AWAY_CORNERS_OVER_UNDER": (f"{CORNERS}.away", "FT", _named(OU), True),
    "CORNERS_HANDICAP": ("corners.asian_handicap", "FT", _named(HDA), True), "CORNERS_WINNER_THREE_WAY": ("corners.1x2", "FT", _named(HDA), False),
    "CORNER_RANGE": ("corners.total_bands", "FT", _param("RANGE", _band), False),
    "CARDS_OVER_UNDER": ("cards.total", "FT", _named(OU), True), "HOME_CARDS_OVER_UNDER": ("cards.total.home", "FT", _named(OU), True),
    "AWAY_CARDS_OVER_UNDER": ("cards.total.away", "FT", _named(OU), True), "CARDS_HANDICAP": ("cards.asian_handicap", "FT", _named(HDA), True),
    "NEXT_CARD": ("cards.first_card", "FT", _named(FIRST_CARD), False),
    "SHOTS_OVER_UNDER": ("shots.total", "FT", _named(OU), True), "SHOTS_ON_TARGET_OVER_UNDER": ("shots.on_target", "FT", _named(OU), True),
    "TACKLES_OVER_UNDER": ("tackles.total", "FT", _named(OU), True),
    "ANYTIME_GOALSCORER": ("player.anytime_scorer", "FT", PLAYER, False), "FIRST_GOALSCORER": ("player.first_scorer", "FT", PLAYER, False),
    "LAST_GOALSCORER": ("player.last_scorer", "FT", PLAYER, False), "PLAYER_SCORE_OR_ASSIST": ("player.score_or_assist", "FT", PLAYER, False),
    "PLAYER_FOULS": ("player.fouls", "FT", PLAYER, True), "PLAYER_SAVES": ("keeper.saves", "FT", PLAYER, True),
    "ANYTIME_GOALSCORER_BY_TYPE": ("player.outside_box_goal", "FT", PLAYER, False),
    "TEAM_WIN_EITHER_HALF": ("halves.win_either", "FT", TEAM, False), "WINNER_3_WAY_TIME_BRACKET": ("result.1x2.m0_10", "INTERVAL", _named(HDA), False),
}
ONLY: Final[Mapping[str, str]] = {"NEXT_TEAM_TO_SCORE": "1", "NEXT_CARD": "1", "ANYTIME_GOALSCORER_BY_TYPE": "outside_the_box", "WINNER_3_WAY_TIME_BRACKET": "1-10"}
"""The types that are one of ours only with this param: «team to score goal 1» is the first to score; goal 2 is another market."""


def match_of(event: Mapping[str, Any]) -> ExchangeMatch | None:
    """A match from its event, or None for one that cannot be read. Pure."""
    teams = str(event.get("name") or "").split(" vs ")
    place = [part for part in str(event.get("full_slug") or "").split("/") if part]
    if len(teams) != 2 or len(place) < 3 or place[:2] != ["sport", "football"] or not event.get("id"):
        return None
    try:
        starts_at = datetime.fromisoformat(str(event.get("start_datetime")).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None
    return ExchangeMatch("smarkets", str(event["id"]), place[2], teams[0].strip(), teams[1].strip(), starts_at, asks={"event": str(event["id"])})


def _params(kind: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """(the team, the line) a market's type is about, as it writes them."""
    many = kind.get("params") or {}
    param = str(kind.get("param") or "")
    side = str(many.get("SIDE") or (param if param in ("HOME", "AWAY") else "")).casefold() or None
    return side, str(many.get("TOTAL") or param) or None


def _best(quotes: Sequence[Mapping[str, Any]] | None) -> tuple[Decimal | None, Decimal | None]:
    """(the chance, what can be paid) of the first of its offers or bids."""
    if not quotes:
        return None, None
    price, pot = number(quotes[0].get("price")), number(quotes[0].get("quantity"))
    p = None if price is None else chance(price / SHARE)
    return p, None if p is None or pot is None else pot / SHARE * p


def prices_of(market: Mapping[str, Any], contracts: Iterable[Mapping[str, Any]], quotes: Mapping[str, Any], volume: Any = None) -> list[Price]:
    """What one of its markets says, in the words of our book; empty for what is not read. Pure."""
    kind = market.get("market_type") or {}
    name = str(kind.get("name"))
    known = TYPES.get(name)
    if known is None or market.get("state") != "open" or (name in ONLY and str(kind.get("param")) != ONLY[name]):
        return []
    key, period, how, lined = known
    side, said = _params(kind)
    line = number(said) if lined else None
    if (lined and line is None) or (("{side}" in key or how == TEAM) and side is None):
        return []
    key = key.replace("{side}", side or "")
    if how == PLAYER and line is not None:
        line += Decimal("0.5")
    out: list[Price] = []
    for contract in contracts:
        if contract.get("state_or_outcome") not in (None, "open"):
            continue
        shape = contract.get("contract_type") or {}
        player = str(contract.get("name") or "").strip() if how == PLAYER and shape.get("name") == "NAMED_COMPETITOR" else None
        if how == TEAM:
            selection = {"home": HOME, "away": AWAY}.get(side or "") if shape.get("name") == "YES" else None
        else:
            selection = (player or MEN_APART.get(str(shape.get("name")))) if isinstance(how, str) else how(shape)
        if selection is None:
            continue
        book = quotes.get(str(contract.get("id"))) or {}
        ask, size = _best(book.get("offers"))
        bid, _ = _best(book.get("bids"))
        out.append(Price(key, period, selection, ask, bid, line, player, size, number(volume)))
    return out


class Smarkets:
    """The two questions this module asks of Smarkets."""

    exchange: Final = "smarkets"

    def __init__(self, http: ExchangeHttp) -> None:
        self._http = http

    async def matches(self, *, since: datetime, until: datetime) -> list[ExchangeMatch]:
        out: list[ExchangeMatch] = []
        params: list[tuple[str, str | int]] = [("type", "football_match"), ("state", "upcoming"), ("sort", "start_datetime,id"), ("limit", EVENTS_PAGE),
                                               ("start_datetime_min", _stamp(since)), ("start_datetime_max", _stamp(until))]
        while True:
            answer = await self._http.get("events/", params)
            found = answer.get("events") if isinstance(answer, dict) else None
            if not isinstance(found, list):
                raise ExchangeError("an answer without its events")
            out += [m for m in map(match_of, found) if m is not None and since <= m.starts_at <= until]
            following = str((answer.get("pagination") or {}).get("next_page") or "")
            if not following or not found:
                return list({m.ref: m for m in out}.values())
            params = list(parse_qsl(following.lstrip("?")))

    async def read(self, wanted: Sequence[ExchangeMatch]) -> dict[str, list[Price]]:
        """The prices of those matches, by ``ref``, a few matches at a time. The ones whose questions were not all answered are left out."""
        prices: dict[str, list[Price]] = {}
        for i in range(0, len(wanted), MATCHES_AT_ONCE):
            lot = wanted[i:i + MATCHES_AT_ONCE]
            try:
                prices |= await self._lot([m.ref for m in lot])
            except ExchangeRefusedError:
                raise
            except ExchangeError:
                continue
        return prices

    async def _lot(self, refs: Sequence[str]) -> dict[str, list[Price]]:
        answer = await self._http.get(f"events/{','.join(refs)}/markets/")
        markets = [m for m in (answer.get("markets") or []) if (m.get("market_type") or {}).get("name") in TYPES and m.get("state") == "open"]
        ids = [str(m["id"]) for m in markets]
        contracts: dict[str, list[dict[str, Any]]] = defaultdict(list)
        quotes: dict[str, Any] = {}
        volumes: dict[str, Any] = {}
        for i in range(0, len(ids), CONTRACTS_AT_ONCE):
            for c in (await self._http.get(f"markets/{','.join(ids[i:i + CONTRACTS_AT_ONCE])}/contracts/")).get("contracts") or []:
                contracts[str(c.get("market_id"))].append(c)
        for i in range(0, len(ids), QUOTES_AT_ONCE):
            asked = ",".join(ids[i:i + QUOTES_AT_ONCE])
            quotes |= await self._http.get(f"markets/{asked}/quotes/")
            volumes |= {str(v.get("market_id")): v.get("volume") for v in (await self._http.get(f"markets/{asked}/volumes/")).get("volumes") or []}
        out: dict[str, list[Price]] = {ref: [] for ref in refs}
        for m in markets:
            out[str(m["event_id"])] += prices_of(m, contracts[str(m["id"])], quotes, volumes.get(str(m["id"])))
        return out


def _stamp(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = ["BASE_URL", "MAX_CALLS", "PAUSE", "TYPES", "Smarkets", "match_of", "prices_of"]
