"""Matches written by hand for the tests of the picks born from a reading (IA-635). The facts are not: they come out of ``fbi.api.services.story.story_facts``, the
function the chronicle is written from, over a packet with the shapes ``fbi.ai.packet`` and ``fbi.intel.dossier`` produce - so a fact that changes its name breaks
these tests and not a pick.

``league_match()`` is a plain match with nothing to say of anybody: two sides in the middle of a table, with their statistics. A test changes what it is about."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from fbi.ai import count_form, market_form
from fbi.api.services.story import NewsKey, Result, story_facts
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.sheet import Expected, NewsLine, Referee, Sheet
from fbi.statmath import formulas as fx

AT = datetime(2026, 12, 28, 14, 0, tzinfo=UTC)
KICKOFF = AT + timedelta(hours=8)
FIXTURE = 4242
HOME, AWAY = "Marítimo", "Braga"


def block(n: int = 10, **changes: Any) -> dict[str, Any]:
    """A side's last ten matches as the dossier counts them: nothing that stands out."""
    return {"n": n, "wins": 4, "draws": 2, "losses": 4, "goals_for": 1.3, "goals_against": 1.3, "n_stats": n, "xg_for": 1.3, "xg_against": 1.3, "shots": 12.0,
            "shots_against": 12.0, "sot": 4.2, "sot_against": 4.2, "corners": 5.0, "corners_against": 5.0, "cards": 2.0, "clean_sheets": 3, "failed_to_score": 3,
            "over_2_5": 5, "btts": 5} | changes


def league_match() -> dict[str, Any]:
    side = {"n": 10, "all": block(), "home": block(5), "away": block(5), "results": "WLDWLLWDLW", "streaks": {"unbeaten": 1, "winless": 0}}
    return {
        "fixture": {"id": FIXTURE, "competition": "Primeira Liga", "round": "Regular Season - 16", "neutral": False, "home": {"id": 11, "name": HOME},
                    "away": {"id": 22, "name": AWAY}},
        "phase": {}, "scenarios": {},
        "standings": {"home": {"rank": 9, "points": 20, "played": 15, "goals_diff": 0, "group": "Primeira Liga", "teams": 18, "home_record": [3, 2, 2],
                               "away_record": [2, 3, 3]},
                      "away": {"rank": 8, "points": 21, "played": 15, "goals_diff": 1, "group": "Primeira Liga", "teams": 18, "home_record": [4, 2, 2],
                               "away_record": [2, 1, 4]}},
        "stakes": {"home": {"rank": 9, "zone": None, "pressure": None, "remaining": 19}, "away": {"rank": 8, "zone": None, "pressure": None, "remaining": 19}},
        "form": {"home": {"n": 6, "sequence": "WLDWLL", "ppg": 1.17, "gf_pg": 1.2, "ga_pg": 1.3}, "away": {"n": 6, "sequence": "LWDLWL", "ppg": 1.17, "gf_pg": 1.2, "ga_pg": 1.2}},
        "stats": {"home": {"n": 10, "n_xg": 10}, "away": {"n": 10, "n_xg": 10}},
        "dossier": {"teams": {"home": copy.deepcopy(side), "away": copy.deepcopy(side)}, "players": {"home": [], "away": []}, "context": {}},
        "h2h": {"n": 0, "meetings": []},
        "absences": {"checked": True, "home": {"players": []}, "away": {"players": []}},
        "lineups": {"confirmed": False},
        "market_form": {"v": market_form.VERSION, "league": {"n": 300, "over_2_5": 150, "btts": 156}},
        "count_form": {"v": count_form.VERSION, "days": count_form.DAYS, "counts": {
            "corners": counted(9.5, (5, 96), (5, 95)), "cards": counted(4.5, (5, 46), (5, 45)), "shots": counted(24.5, (5, 246), (5, 244))}},
        "schedule": {"home": {"rest_days": 6.0}, "away": {"rest_days": 6.0}, "calendar": {"complete": True, "home": {"complete": True}, "away": {"complete": True}}, "flags": []},
        "calendar_notes": {"home": {"whole": True}, "away": {"whole": True}},
        "missing": [], "coverage": {"injuries": True}}


def counted(line: float, home: tuple[int, int], away: tuple[int, int], *, usual: int = 50) -> dict[str, Any]:
    """The corners, the cards or the shots of the last ten of each side - (over the line, all told) - beside what is usual in the competition."""
    return {"line": line, "league": {"n": 300, "over": 3 * usual}, **{side: {"n": 10, "over": over, "total": total, "last": True} for side, (over, total) in
                                                                      (("home", home), ("away", away))}}


def met(*goals: tuple[int, int]) -> dict[str, Any]:
    """Meetings of the two with the goals of today's home side first, the newest first, one every seven months."""
    listed = [{"days_ago": 210 * i, "goals_home_side": h, "goals_away_side": a, "home_side_was": "home" if i % 2 else "away", "competition": "Primeira Liga"}
              for i, (h, a) in enumerate(goals, start=1)]
    return {"n": len(goals), "meetings": listed, "record": {"n": len(goals), "home_side_wins": sum(h > a for h, a in goals), "draws": sum(h == a for h, a in goals),
                                                            "away_side_wins": sum(a > h for h, a in goals)}}


def better_away(c: dict[str, Any]) -> None:
    """The example of the owner's analysis: Braga arrive much better than Marítimo, make more chances and won most of the meetings."""
    c["form"]["home"] |= {"sequence": "LLDLLL", "ppg": 0.17}
    c["form"]["away"] |= {"sequence": "WWDWLW", "ppg": 2.17}
    c["standings"]["home"] |= {"rank": 17, "points": 9, "home_record": [1, 3, 3]}
    c["standings"]["away"] |= {"rank": 4, "points": 28, "away_record": [3, 2, 2]}
    c["stakes"]["home"] |= {"rank": 17, "zone": "relegation", "pressure": "relegation"}
    c["stakes"]["away"] |= {"rank": 4, "zone": "europe", "pressure": "europe"}
    c["dossier"]["teams"]["home"]["all"] |= {"xg_for": 0.98, "xg_against": 1.61, "goals_for": 0.8, "goals_against": 1.7}
    c["dossier"]["teams"]["home"]["streaks"] = {"unbeaten": 0, "winless": 7}
    c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 1.95, "xg_against": 0.9, "goals_for": 1.9, "goals_against": 1.1}
    c["dossier"]["players"]["away"] = [{"id": 7, "name": "Ricardo Horta", "goals": 6, "minutes": 860, "apps": 10}]
    c["h2h"] = met((0, 2), (1, 3), (1, 1), (0, 1), (2, 1), (0, 5), (1, 2), (0, 2))


def open_match(c: dict[str, Any]) -> None:
    """Two sides whose matches have goals: in the last ten of each, and in the chances they make and allow."""
    for side, over in (("home", 8), ("away", 7)):
        c["dossier"]["teams"][side]["all"] |= {"over_2_5": over, "btts": 6, "xg_for": 1.8, "xg_against": 1.7}


def tight_match(c: dict[str, Any]) -> None:
    for side, over in (("home", 2), ("away", 3)):
        c["dossier"]["teams"][side]["all"] |= {"over_2_5": over, "btts": 4, "xg_for": 0.9, "xg_against": 1.0}


def absent(name: str, *, player_id: int = 90, reason: str = "Injury", doubt: bool = False, **marks: Any) -> dict[str, Any]:
    return {"player_id": player_id, "name": name, "type": "Questionable" if doubt else "Missing Fixture", "reason": reason, "key": False, "first_choice_gk": False} | marks


def sheet_of(*changes: Callable[[dict[str, Any]], None], news: Sequence[NewsLine] = (), at: datetime = AT, kickoff: datetime = KICKOFF,
             names: tuple[str, str] = (HOME, AWAY), referee: Referee | None = None, expects: Mapping[str, Expected] | None = None) -> Sheet:
    """The sheet of a match: the plain one with each change made to its packet, and its facts as the chronicle reads them."""
    content = league_match()
    for change in changes:
        change(content)
    for side, name in zip(("home", "away"), names, strict=True):
        content["fixture"][side]["name"] = name
    results = [Result(side, name, "Otro", "home", 1, 1, "Primeira Liga") for side, name in zip(("home", "away"), names, strict=True) for _ in range(3)]
    told = story_facts(content, results, [NewsKey(i, n.status, n.kind, n.side, "0" * 32) for i, n in enumerate(news, start=1)])
    return Sheet(FIXTURE, kickoff, *names, "Primeira Liga", False, told.facts, content, tuple(news), 99, at - timedelta(minutes=40), at,
                 expects or {}, referee)


def news_item(key: str = "n1", **changes: Any) -> NewsLine:
    given: dict[str, Any] = {"id": key, "kind": "injury", "news_type": None, "status": "CONFIRMED", "confirmed_by": "official", "relevance": "high", "assertion": "out", "side": "home",
             "player": "Otro Jugador", "person": None, "es": "Otro Jugador se pierde el partido", "en": "Otro Jugador misses the match", "outlet": "CS Marítimo",
             "tier": "club", "seen_at": AT - timedelta(hours=3)} | changes
    return NewsLine(**given)


OF_THE_PRICES = {"CORNERS_OU": "corners_over_under.FT.match", "CORNERS_1X2": "corners_1x2.FT.match"}
"""The key by which the prices name a market of the counts: the one a page knows (IA-656)."""


def price(market: str, selection: str, line: float | str = 0, *, odds: float, page: float | None, houses: float | None = None, books: int = 8, state: str = "evaluable",
          asked: timedelta = timedelta(minutes=20), at: datetime = AT) -> Price:
    houses = page if houses is None else houses
    return Price(market, OF_THE_PRICES.get(market, f"{market}.FT.match"), selection, Decimal(str(line)), state, Decimal(str(odds)).quantize(Decimal("0.01")), 8, "Bet365", books, at - asked,
                 Decimal(str(odds)) - Decimal("0.03"), page, None if page is None else int(fx.half_up(page * 100)), None if page is None else at - timedelta(minutes=30),
                 "calibrated_with_market", "forecast-v1", houses, None if houses is None else int(fx.half_up(houses * 100)), books)


def board_of(*prices: Price) -> Board:
    return Board({p.ref: p for p in prices})


def result(home: float, draw: float, away: float, *, odds: tuple[float, float, float] = (3.6, 3.5, 2.0), **more: Any) -> tuple[Price, Price, Price]:
    return tuple(price("1X2", s, odds=o, page=p, **more) for s, o, p in zip(("Home", "Draw", "Away"), odds, (home, draw, away), strict=True))  # type: ignore[return-value]


def goals(over: float, line: float = 2.5, *, odds: tuple[float, float] = (1.9, 1.9), **more: Any) -> tuple[Price, Price]:
    return price("OU", "Over", line, odds=odds[0], page=over, **more), price("OU", "Under", line, odds=odds[1], page=round(1 - over, 6), **more)


def usual_board(*, away_odds: float = 1.86) -> Board:
    """The prices of the example: Braga at 55 %, with the handicap, the double chance and the goals."""
    return board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, away_odds)), price("DC", "X2", odds=1.2, page=0.79), price("AH", "Away", -1.5, odds=2.94, page=0.31),
                    *goals(0.51), *goals(0.76, 1.5, odds=(1.3, 3.4)), *goals(0.28, 3.5, odds=(3.4, 1.3)), price("BTTS", "Yes", odds=2.0, page=0.48),
                    price("BTTS", "No", odds=1.8, page=0.52))
