"""Polymarket (IA-603): its matches and their prices come together, a page of events at a time (``/events/keyset``, football is the tag 100350), and a match
that is near is read again by itself, by the ids of its events.

A match is several events with the same ``gameId``: the result; «More Markets» (handicaps, goals, both teams to score, corners, each team's goals); the half-time
result; the exact score; the first team to score; the players. ``KINDS`` is what each ``sportsMarketType`` means; what is not there is not read. Every market has two
outcomes, and ``bestAsk`` and ``bestBid`` are the first one's: the second costs what is left of the bid.

It settles at ninety minutes and stoppage time, in its own rules, as a house does.

Reading only, and no account. It says no size at the ask: ``liquidity`` is what its book holds in all, and that is what is kept as ``size`` here."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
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

BASE_URL: Final = "https://gamma-api.polymarket.com/"
PAUSE: Final = 0.3
MAX_CALLS: Final = 160
FOOTBALL: Final = 100350
PAGE: Final = 50
"""Events a page: fifty of them are five megabytes."""
IDS_AT_ONCE: Final = 18
"""Events asked for by id in one call: three matches of a big league."""

KINDS: Final[Mapping[str, tuple[str, str]]] = {
    "moneyline": ("result", "FT"), "soccer_halftime_result": ("result", "1H"), "soccer_second_half_result": ("result", "2H"),
    "spreads": ("handicap", "FT"), "first_half_spreads": ("handicap", "1H"),
    "totals": ("total", "FT"), "first_half_totals": ("total", "1H"), "second_half_totals": ("total", "2H"),
    "both_teams_to_score": ("btts", "FT"), "both_teams_to_score_first_half": ("btts", "1H"), "both_teams_to_score_second_half": ("btts", "2H"),
    "soccer_team_totals": ("team_total", "FT"), "soccer_first_half_team_totals": ("team_total", "1H"), "soccer_second_half_team_totals": ("team_total", "2H"),
    "soccer_exact_score": ("score", "FT"), "soccer_first_to_score": ("first", "FT"),
    "total_corners": ("corners", "FT"), "soccer_first_half_total_corners": ("corners", "1H"), "soccer_team_total_corners": ("team_corners", "FT"),
    "soccer_game_corners_odd_even": ("corners_odd_even", "FT"),
    "soccer_anytime_goalscorer": ("scorer", "FT"), "soccer_player_goals_plus_assists": ("score_or_assist", "FT"), "soccer_player_goalkeeper_saves": ("saves", "FT"),
}
SIDES: Final[Mapping[str, str]] = {HOME: "home", AWAY: "away"}
_SCORE: Final = re.compile(r"^(?P<home>.+?) (?P<h>\d{1,2}) - (?P<a>\d{1,2}) (?P<away>.+?)$")
_KEPT: Final = ("sportsMarketType", "groupItemTitle", "line", "outcomes", "bestBid", "bestAsk", "liquidityNum", "volumeNum", "feesEnabled", "feeSchedule", "active",
                "closed", "acceptingOrders")


def _teams(event: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]] | None:
    by = {str(t.get("ordering") or "").casefold(): t for t in event.get("teams") or [] if isinstance(t, dict) and t.get("name")}
    return (by["home"], by["away"]) if len(by) == 2 and "home" in by and "away" in by else None


def match_of(events: Sequence[Mapping[str, Any]]) -> ExchangeMatch | None:
    """A match from its events - the same ``gameId`` - or None for what is not one. Pure."""
    first = next((e for e in events if _teams(e) is not None and e.get("startTime")), None)
    if first is None:
        return None
    teams = _teams(first)
    assert teams is not None
    home, away = teams
    series = next((str(s.get("id")) for e in events for s in e.get("series") or [] if isinstance(s, dict) and s.get("id")), "")
    try:
        starts_at = datetime.fromisoformat(str(first["startTime"]).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None
    short = tuple(str(t.get("alias") or t["name"]).strip() for t in (home, away))
    return ExchangeMatch("polymarket", str(first["gameId"]), series, str(home["name"]).strip(), str(away["name"]).strip(), starts_at,
                      asks={"events": sorted({str(e["id"]) for e in events}, key=int)}, also=short)


def _asked(market: Mapping[str, Any]) -> Asked:
    fee = number((market.get("feeSchedule") or {}).get("rate")) if market.get("feesEnabled") else Decimal(0)
    room = number(market.get("liquidityNum"))
    return Asked(chance(market.get("bestAsk")), chance(market.get("bestBid")), room, room, number(market.get("volumeNum")), fee)


def _outcomes(market: Mapping[str, Any]) -> list[str]:
    raw = market.get("outcomes")
    try:
        said = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return []
    return [str(o).strip() for o in said] if isinstance(said, list) and len(said) == 2 else []


def prices_of(match: ExchangeMatch, market: Mapping[str, Any]) -> list[Price]:
    """What one of its markets says of a match, in the words of our book; empty for what is not read. Pure."""
    kind = KINDS.get(str(market.get("sportsMarketType")))
    outcomes = _outcomes(market)
    if kind is None or not outcomes or not market.get("active") or market.get("closed") or not market.get("acceptingOrders"):
        return []
    what, period = kind
    asked = _asked(market)
    title = str(market.get("groupItemTitle") or "").strip()
    sides = {match.home: HOME, match.away: AWAY}
    line = number(market.get("line"))
    yes_no = [o.casefold() for o in outcomes] == ["yes", "no"]
    over_under = [o.casefold() for o in outcomes] == ["over", "under"]
    if what in ("result", "first") and yes_no:
        side = sides.get(title) or (DRAW if what == "result" and title.startswith("Draw") else NO_GOAL if what == "first" and title == "Neither" else None)
        if side is None:
            return []
        return result(asked, period, side) if what == "result" else [asked.price(FIRST, period, side)]
    if what == "btts" and yes_no:
        return both(asked, BTTS, period, YES, NO)
    if what == "score" and yes_no:
        said = _SCORE.match(title)
        if said is None or said["home"] != match.home or said["away"] != match.away:
            return []
        return [asked.price(SCORE, period, f"{int(said['h'])}:{int(said['a'])}")]
    if what == "corners_odd_even" and [o.casefold() for o in outcomes] == ["odd", "even"]:
        return both(asked, "corners.odd_even", period, "Odd", "Even")
    if what == "scorer" and yes_no:
        name = title.split(":", 1)[1].strip() if title.startswith("Goalscorer:") else ""
        return [asked.price("player.anytime_scorer", period, name, player=name)] if name else []
    if line is None:
        return []
    if what == "handicap":
        side, other = sides.get(outcomes[0]), sides.get(outcomes[1])
        return wins_by(asked, period, side, -line) if side is not None and other is not None and side != other else []
    if what in ("total", "corners") and over_under:
        return both(asked, TOTAL if what == "total" else CORNERS, period, OVER, UNDER, line=line)
    if what in ("team_total", "team_corners") and over_under:
        side = next((s for name, s in sides.items() if title.startswith(f"{name} ")), None)
        if side is None or all(title.startswith(f"{name} ") for name in sides):
            return []
        return both(asked, f"{TOTAL if what == 'team_total' else CORNERS}.{SIDES[side]}", period, OVER, UNDER, line=line)
    if what in ("score_or_assist", "saves") and yes_no:
        name = title.rsplit(":", 1)[0].strip()
        if not name or ":" not in title:
            return []
        if what == "saves":
            return [asked.price("keeper.saves", period, name, line=line + Decimal("0.5"), player=name)]
        return [asked.price("player.score_or_assist", period, name, player=name)] if line == Decimal("0.5") else []
    return []


def compact(event: Mapping[str, Any]) -> dict[str, Any]:
    """An event with what is read of it and nothing else: a page of them is five megabytes."""
    return {**{k: event.get(k) for k in ("id", "gameId", "startTime", "teams", "series")},
            "markets": [{k: m.get(k) for k in _KEPT} for m in event.get("markets") or [] if m.get("sportsMarketType") in KINDS]}


def together(events: Iterable[Mapping[str, Any]]) -> dict[str, tuple[ExchangeMatch, list[Price]]]:
    """The matches of those events with their prices, by ``ref``. Pure."""
    by: dict[str, list[Mapping[str, Any]]] = {}
    for e in events:
        if e.get("gameId"):
            by.setdefault(str(e["gameId"]), []).append(e)
    out: dict[str, tuple[ExchangeMatch, list[Price]]] = {}
    for ref, mine in by.items():
        match = match_of(mine)
        if match is not None:
            out[ref] = (match, [p for e in mine for m in e.get("markets") or [] for p in prices_of(match, m)])
    return out


class Polymarket:
    """The two questions this module asks of Polymarket."""

    exchange: Final = "polymarket"

    def __init__(self, http: ExchangeHttp) -> None:
        self._http = http

    async def matches(self, *, since: datetime, until: datetime) -> list[ExchangeMatch]:
        return [m for m, _ in (await self.everything(since=since, until=until)).values()]

    async def everything(self, *, since: datetime, until: datetime) -> dict[str, tuple[ExchangeMatch, list[Price]]]:
        """Every match between two moments, with its prices: they come in the same answer."""
        events: list[dict[str, Any]] = []
        cursor = ""
        while True:
            params: list[tuple[str, str | int]] = [("tag_id", FOOTBALL), ("closed", "false"), ("limit", PAGE), ("start_time_min", _stamp(since)),
                                                   ("start_time_max", _stamp(until))]
            answer = await self._http.get("events/keyset", [*params, *([("after_cursor", cursor)] if cursor else [])])
            found = answer.get("events") if isinstance(answer, dict) else None
            if not isinstance(found, list):
                raise ExchangeError("an answer without its events")
            events += [compact(e) for e in found]
            cursor = str(answer.get("next_cursor") or "")
            if not cursor or not found:
                break
        return {ref: both_ for ref, both_ in together(events).items() if since <= both_[0].starts_at <= until}

    async def read(self, wanted: Sequence[ExchangeMatch]) -> dict[str, list[Price]]:
        """The prices of those matches, by ``ref``, asked for by the ids of their events. The ones whose call did not answer are left out."""
        prices: dict[str, list[Price]] = {}
        for lot in _lots(wanted):
            try:
                found = await self._http.get("events/keyset", [("limit", PAGE), *(("id", i) for m in lot for i in m.asks["events"])])
            except ExchangeRefusedError:
                raise
            except ExchangeError:
                continue
            events = found.get("events") if isinstance(found, dict) else None
            read = together(compact(e) for e in events or [])
            prices |= {m.ref: read[m.ref][1] if m.ref in read else [] for m in lot}
        return prices


def _lots(wanted: Sequence[ExchangeMatch]) -> list[list[ExchangeMatch]]:
    lots: list[list[ExchangeMatch]] = []
    room = 0
    for m in wanted:
        n = len(m.asks["events"])
        if not lots or n > room:
            lots.append([])
            room = IDS_AT_ONCE
        lots[-1].append(m)
        room -= n
    return lots


def _stamp(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = ["BASE_URL", "KINDS", "MAX_CALLS", "PAUSE", "Polymarket", "compact", "match_of", "prices_of", "together"]
