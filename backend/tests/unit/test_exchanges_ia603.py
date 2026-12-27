"""IA-603: Kalshi, Polymarket and Smarkets, read straight from them. What each one's answer says in the words of our book of prices - with their real answers of
27-dic-2026 for Crystal Palace - Arsenal, cut to what is read -, which of our matches each of theirs is, which of its prices are worth telling and what is left after
its fee, how each one is asked, and what a reader is given. Pure: the exchanges are a transport of the test's, and there is no database."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest

from fbi.api.services import exchanges as api
from fbi.ingestion import exchanges as job
from fbi.odds.book_markets import index
from fbi.providers.exchanges import base, kalshi, polymarket, smarkets
from fbi.providers.exchanges.base import ExchangeError, ExchangeMatch, ExchangeRefusedError, Price
from fbi.providers.exchanges.http import AGENT, ExchangeHttp
from fbi.providers.exchanges.opened import OF, opened

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "exchanges"
KICKOFF = datetime(2026, 12, 27, 19, 0, tzinfo=UTC)
AT = datetime(2026, 12, 27, 17, 0, tzinfo=UTC)


def body(name: str) -> dict[str, Any]:
    out: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    return out


def at_kalshi(who: str = "Crystal Palace") -> ExchangeMatch:
    found = [m for m in map(kalshi.match_of, body("kalshi")["milestones"]) if m is not None and m.home == who]
    assert len(found) == 1
    return found[0]


def kalshi_prices(who: str = "Crystal Palace") -> list[Price]:
    match = at_kalshi(who)
    return [p for m in body("kalshi")["markets"] if m["event_ticker"] in match.asks["events"] for p in kalshi.prices_of(match.asks, m)]


def polymarket_prices() -> list[Price]:
    (_, prices), = polymarket.together(body("polymarket")["events"]).values()
    return prices


def smarkets_prices() -> list[Price]:
    b = body("smarkets")
    volumes = {v["market_id"]: v["volume"] for v in b["volumes"]}
    return [p for m in b["markets"] for p in smarkets.prices_of(m, [c for c in b["contracts"] if c["market_id"] == m["id"]], b["quotes"], volumes.get(m["id"]))]


ALL: dict[base.Exchange, Callable[[], list[Price]]] = {"kalshi": kalshi_prices, "polymarket": polymarket_prices, "smarkets": smarkets_prices}


def one(prices: Sequence[Price], market: str, selection: str, *, period: str = "FT", line: str | None = None) -> Price:
    found = [p for p in prices if (p.market, p.period, p.selection) == (market, period, selection) and base.line_text(p.line) == (line or "")]
    assert len(found) == 1, (market, period, selection, line, found)
    return found[0]


# ── what each one says, in the words of our book ────────────────────────────────────────────


@pytest.mark.parametrize("exchange", list(ALL))
def test_every_price_is_of_a_market_and_a_selection_of_our_book(exchange: base.Exchange) -> None:
    for p in ALL[exchange]():
        market = index().find(p.market, p.period)
        assert market is not None, (p.market, p.period)
        words = set(market.specs_of(p.period)[0].vocabulary.values())
        assert p.player is not None or not words or p.selection in words, p
        assert (p.line is not None) == market.has_line, p


@pytest.mark.parametrize("exchange", list(ALL))
def test_the_same_match_costs_the_same_at_the_three(exchange: base.Exchange) -> None:
    """Their real asks at the same quarter of an hour: the home team is the one that is hardly expected to win, everywhere."""
    prices = ALL[exchange]()
    asks = {s: one(prices, base.RESULT, s).ask or Decimal(0) for s in (base.HOME, base.DRAW, base.AWAY)}
    assert Decimal("0.10") <= asks[base.HOME] <= Decimal("0.12") and Decimal("0.18") <= asks[base.DRAW] <= Decimal("0.20") and Decimal("0.70") <= asks[base.AWAY] <= Decimal("0.73")
    over = one(prices, base.TOTAL, base.OVER, line="1.5" if exchange != "smarkets" else "0.5").ask
    assert over is not None and over > Decimal("0.80")
    assert one(prices, base.BTTS, base.YES).ask in (Decimal("0.53"), Decimal("0.5291"))


def test_a_handicap_is_under_the_home_teams_line_whoever_it_is_of() -> None:
    """«Arsenal wins by more than 1.5» is Arsenal -1,5: the home team's +1,5, as the book of prices groups it."""
    for prices in (kalshi_prices(), polymarket_prices()):
        away, home = one(prices, base.HANDICAP, base.AWAY, line="1.5"), one(prices, base.HANDICAP, base.HOME, line="1.5")
        assert away.ask is not None and home.ask is not None and Decimal("0.45") <= away.ask <= Decimal("0.48") and Decimal("0.53") <= home.ask <= Decimal("0.56")
        assert one(prices, base.HANDICAP, base.HOME, line="-1.5").ask in (Decimal("0.04"), Decimal("0.032"))
    (handicap,) = [m for m in body("smarkets")["markets"] if m["market_type"]["name"] == "ASIAN_HANDICAP"]
    assert handicap["market_type"]["param"] == "0.5"  # «Crystal Palace +0.5 / Arsenal -0.5»
    assert one(smarkets_prices(), base.HANDICAP, base.AWAY, line="0.5").ask == Decimal("0.7246")


def test_not_winning_is_a_double_chance() -> None:
    prices = kalshi_prices()
    away = one(prices, base.RESULT, base.AWAY)
    not_away = one(prices, base.DOUBLE, "1X")
    assert away.bid is not None and not_away.ask == 1 - away.bid == Decimal("0.29")
    assert {p.selection for p in prices if p.market == base.DOUBLE and p.period == "FT"} == {"1X", "12", "X2"}


def test_seven_or_more_is_over_six_and_a_half() -> None:
    prices = kalshi_prices()
    assert one(prices, base.CORNERS, base.OVER, line="6.5").ask == Decimal("0.87")
    assert one(prices, f"{base.CORNERS}.away", base.OVER, line="6.5").ask == Decimal("0.44")
    assert one(prices, f"{base.CORNERS}.home", base.UNDER, line="3.5").ask == Decimal("0.55")


def test_a_score_is_written_home_first() -> None:
    assert one(kalshi_prices(), base.SCORE, "0:1").ask == Decimal("0.11")
    assert one(polymarket_prices(), base.SCORE, "0:1").ask == Decimal("0.11")
    assert one(smarkets_prices(), base.SCORE, "0:1").ask == Decimal("0.1042")


def test_the_players_are_men_with_a_name() -> None:
    united = {(p.market, p.player) for p in kalshi_prices("Manchester United") if p.player}
    assert ("player.anytime_scorer", "Bruno Fernandes") in united and ("player.first_scorer", "Bruno Fernandes") in united
    assert not [p for p in kalshi_prices("Manchester United") if p.player and ":" in p.player]
    # two goals or more is not a market of the houses': it is not read as if it were one
    assert len([p for p in kalshi_prices("Manchester United") if p.market == "player.anytime_scorer" and p.player == "Bruno Fernandes"]) == 1
    fouls = [p for p in smarkets_prices() if p.market == "player.fouls"]
    assert fouls and {p.line for p in fouls} == {Decimal(1), Decimal(2)}  # «over 0.5 fouls» is one or more
    assert one(smarkets_prices(), "player.first_scorer", "No Goalscorer").player is None


def test_what_counts_an_extra_time_is_not_read_where_there_can_be_one() -> None:
    cup = at_kalshi("Felgueiras")
    assert cup.competition == "TACAPORT" and cup.asks["events"][0].startswith("KXTACAPORTGAME-")
    kinds = {kalshi.kind_of(kalshi.series_of(t), cup.competition) for t in cup.asks["events"]}
    assert ("result", "FT") in kinds and not [k for k in kinds if k and k[0] in kalshi.WHOLE_GAME]
    league = {kalshi.kind_of(kalshi.series_of(t), "EPL") for t in at_kalshi().asks["events"]}
    assert ("corners", "FT") in league and ("first", "FT") in league


def test_a_market_that_is_closed_or_is_not_known_is_not_read() -> None:
    (match, _), = polymarket.together(body("polymarket")["events"]).values()
    win = next(m for e in body("polymarket")["events"] for m in e["markets"] if m["sportsMarketType"] == "moneyline")
    assert polymarket.prices_of(match, win)
    for change in ({"closed": True}, {"active": False}, {"acceptingOrders": False}, {"sportsMarketType": "soccer_first_corner"}, {"outcomes": '["Yes"]'},
                   {"groupItemTitle": "Another Team FC"}):
        assert polymarket.prices_of(match, {**win, **change}) == []
    b = body("smarkets")
    goal = next(m for m in b["markets"] if m["market_type"]["name"] == "NEXT_TEAM_TO_SCORE")
    contracts = [c for c in b["contracts"] if c["market_id"] == goal["id"]]
    assert smarkets.prices_of(goal, contracts, b["quotes"])
    assert smarkets.prices_of({**goal, "state": "halted"}, contracts, b["quotes"]) == []
    assert smarkets.prices_of({**goal, "market_type": {"name": "NEXT_TEAM_TO_SCORE", "param": "2"}}, contracts, b["quotes"]) == []


@pytest.mark.parametrize("event", [{}, {"name": "Arsenal", "full_slug": "/sport/football/england-premier-league/x", "id": "1", "start_datetime": "2026-12-27T19:00:00Z"},
                                   {"name": "A vs B", "full_slug": "/sport/tennis/atp/x", "id": "1", "start_datetime": "2026-12-27T19:00:00Z"},
                                   {"name": "A vs B", "full_slug": "/sport/football/uefa/x", "id": "1", "start_datetime": "tomorrow"}])
def test_what_is_not_a_match_is_not_one(event: dict[str, Any]) -> None:
    assert smarkets.match_of(event) is None
    assert kalshi.match_of(event) is None
    assert polymarket.together([event]) == {}


# ── the fee, and which are told ─────────────────────────────────────────────────────────────


def test_what_is_left_after_the_fee() -> None:
    half = Decimal("0.5")
    assert base.net_odds("kalshi", half).quantize(Decimal("0.0001")) == Decimal("1.9324")  # 0,5 + 0,07 x 0,25
    assert base.net_odds("polymarket", half).quantize(Decimal("0.0001")) == Decimal("1.9512")  # 0,5 + 0,05 x 0,25
    assert base.net_odds("polymarket", half, Decimal(0)) == 2
    assert base.net_odds("smarkets", half) == Decimal("1.98")  # 2 % of the 1 that is won
    for exchange in base.EXCHANGES:
        assert all(base.net_odds(exchange, Decimal(p) / 100) < 100 / Decimal(p) for p in range(1, 100))


def price(ask: str | None, bid: str | None, *, size: str | None = "100", selection: str = base.HOME, market: str = base.SCORE, player: str | None = None) -> Price:
    return Price(market, "FT", selection, None if ask is None else Decimal(ask), None if bid is None else Decimal(bid), player=player, size=None if size is None else Decimal(size))


@pytest.mark.parametrize(("exchange", "p", "kept"), [
    ("kalshi", price("0.13", "0.12"), True),
    ("kalshi", price("0.78", "0.07"), False),  # a dollar of one person's
    ("kalshi", price("0.30", "0.21"), True),  # a third of the price
    ("kalshi", price("0.30", "0.19"), False),
    ("kalshi", price("0.23", "0.21", size="1.8"), False),  # eight contracts
    ("kalshi", price("0.03", "0.02", size="3"), True),  # three dollars that win a hundred
    ("kalshi", price("0.13", None, player="Bruno Fernandes"), False),
    ("smarkets", price("0.0435", None, size="3.1", player="Adam Wharton"), True),  # its makers ask, nobody bids
    ("smarkets", price("0.0435", None), False),
    ("polymarket", price("0.13", "0.12", size="100"), False),  # its whole book, not what is at the ask
    ("polymarket", price("0.13", "0.12", size="5000"), True),
    ("kalshi", price("0.98", "0.97"), False),
    ("kalshi", price(None, "0.97"), False),
])
def test_which_prices_are_worth_telling(exchange: str, p: Price, kept: bool) -> None:
    assert base.told(exchange, [p]) == ([p] if kept else [])


def test_a_market_whose_asks_do_not_add_up_is_not_told() -> None:
    def goals(over: str, under: str) -> list[Price]:
        return [Price(base.TOTAL, "FT", s, Decimal(a), Decimal(a) - Decimal("0.01"), Decimal("2.5"), size=Decimal(500)) for s, a in ((base.OVER, over), (base.UNDER, under))]

    assert len(base.told("kalshi", goals("0.61", "0.40"))) == 2
    assert base.told("kalshi", goals("0.45", "0.40")) == []  # 85 %: one of the two is old, or is another thing
    assert base.told("kalshi", goals("0.70", "0.60")) == []
    assert len(base.told("kalshi", goals("0.45", "0.40")[:1])) == 1  # with one side alone there is nothing to add up


@pytest.mark.parametrize("exchange", list(ALL))
def test_a_reading_comes_back_as_it_was_kept(exchange: base.Exchange) -> None:
    prices = [p for p in ALL[exchange]() if p.ask is not None]
    back = base.unpacked(json.loads(json.dumps(base.packed(prices))))
    assert [(p.market, p.period, base.line_text(p.line), p.selection, p.player) for p in back] == [(p.market, p.period, base.line_text(p.line), p.selection, p.player)
                                                                                                   for p in prices]
    assert all(a.ask is not None and b.ask is not None and abs(a.ask - b.ask) <= Decimal("0.0001") for a, b in zip(back, prices, strict=True))
    assert base.told(exchange, back)
    assert base.unpacked({"shape": 99, "rows": [["x"]]}) == [] and base.unpacked({}) == []


# ── which match of ours ─────────────────────────────────────────────────────────────────────


def ours(i: int, home: str, away: str, *, at: datetime = KICKOFF, league: int = 39, also: tuple[str, ...] = ()) -> job.Known:
    return job.Known(i, league, at, (home, *also), (away,))


def theirs(home: str, away: str, *, at: datetime = KICKOFF, competition: str = "EPL", ref: str = "r") -> ExchangeMatch:
    return ExchangeMatch("kalshi", ref, competition, home, away, at)


MATCHES = [ours(1, "Crystal Palace", "Arsenal"), ours(2, "Manchester United", "Nottingham Forest"), ours(3, "Hull City", "Leeds"),
           ours(4, "Crystal Palace", "Brentford", at=KICKOFF + timedelta(days=4))]


@pytest.mark.parametrize(("match", "found"), [
    (theirs("Crystal Palace FC", "Arsenal FC"), (1, "names")),
    (theirs("Arsenal", "Crystal Palace"), None),  # never the other way round
    (theirs("Crystal Palace", "Arsenal", at=KICKOFF + timedelta(hours=20)), (1, "moved")),
    (theirs("Crystal Palace", "Arsenal", at=KICKOFF + timedelta(days=2)), None),
    (theirs("Hull City", "Leeds Utd AFC"), (3, "names")),
    (theirs("Man Utd", "Notts Forest"), (2, "half")),
    (theirs("Fulham", "Everton"), None),
])
def test_which_match_of_ours_it_is(match: ExchangeMatch, found: tuple[int, str] | None) -> None:
    got = job.find(match, MATCHES)
    assert (None if got is None else (got[0].id, got[1])) == found


def test_a_team_is_known_by_any_of_its_names() -> None:
    by_one = job.find(theirs("Internazionale", "Milan"), [ours(9, "Inter", "AC Milan")])
    by_both = job.find(theirs("Internazionale", "Milan"), [ours(9, "Inter", "AC Milan", also=("FC Internazionale Milano",))])
    assert by_one is not None and by_one[1] == "half" and by_both is not None and by_both[1] == "names"


def test_two_of_theirs_for_one_of_ours_and_what_nobody_mapped() -> None:
    looked = job.place([theirs("Crystal Palace", "Arsenal", at=KICKOFF + timedelta(hours=20), ref="old"), theirs("Crystal Palace", "Arsenal", ref="new"),
                        theirs("Fulham", "Everton", ref="other"), theirs("A", "B", competition="KXNEW", ref="new league"),
                        theirs("Ajax", "PSV", competition="ERE", ref="not followed")], MATCHES, {"EPL": (39,), "ERE": (88,)})
    assert {ref: k.id for ref, (_, k, _) in looked.placed.items()} == {"new": 1}
    assert dict(looked.unknown) == {"KXNEW": 1}
    assert len(looked.unplaced) == 1 and "Fulham - Everton" in looked.unplaced[0]


def test_the_competitions_of_the_configuration() -> None:
    cfg = job.config()
    assert set(cfg.exchanges) == set(base.EXCHANGES)
    assert cfg.exchanges["kalshi"]["EPL"] == cfg.exchanges["polymarket"]["10188"] == cfg.exchanges["smarkets"]["england-premier-league"] == (39,)
    assert cfg.exchanges["kalshi"]["SERIEC"] == (138, 942, 943)
    for exchange, name in (("kalshi", at_kalshi().competition), ("kalshi", at_kalshi("Felgueiras").competition)):
        assert cfg.exchanges[exchange][name]  # type: ignore[index]
    with pytest.raises(ValueError):
        job.ConfigOf.model_validate({"version": "exchanges/1", "ahead_days": 8, "exchanges": {"betfair": {}}})


# ── when it is read, and what is kept apart ─────────────────────────────────────────────────


@pytest.mark.parametrize(("left", "old", "is_due"), [
    (timedelta(minutes=40), timedelta(minutes=15), True), (timedelta(minutes=40), timedelta(minutes=10), False),
    (timedelta(hours=3), timedelta(minutes=45), False), (timedelta(hours=3), timedelta(hours=1), True),
    (timedelta(hours=20), timedelta(hours=2), False), (timedelta(hours=20), timedelta(hours=3), True),
    (timedelta(days=6), timedelta(hours=8), False), (timedelta(days=6), timedelta(hours=12), True),
])
def test_the_nearer_the_match_the_sooner_it_is_read_again(left: timedelta, old: timedelta, is_due: bool) -> None:
    assert job.due(AT - old, AT + left, AT) is is_due
    assert job.due(None, AT + left, AT)


def test_what_a_reader_is_told_is_late_is_later_than_what_the_pass_waits() -> None:
    for (ahead, waits), (same, missed) in zip(job.STEPS, api.MISSED, strict=True):
        assert ahead == same and missed >= 2 * waits
    assert api.FAR >= 2 * job.FAR and api.APART == job.APART
    assert not api.missed(AT - timedelta(minutes=40), AT + timedelta(minutes=30), AT)
    assert api.missed(AT - timedelta(minutes=50), AT + timedelta(minutes=30), AT)
    assert not api.missed(AT - timedelta(days=3), AT - timedelta(hours=1), AT)  # it has started: its last price stands


def test_the_main_markets_and_when_they_moved() -> None:
    main = job.main_of(kalshi_prices())
    assert main[f"{base.RESULT}||{base.HOME}"] == ["0.1100", "0.1000"] and f"{base.TOTAL}|2.5|{base.OVER}" in main and f"{base.HANDICAP}|1.5|{base.AWAY}" in main
    assert not [k for k in main if k.startswith((base.CORNERS, base.SCORE, base.DOUBLE)) or "|0.5|" in k]
    assert job.moved(None, main) and not job.moved(None, {}) and not job.moved(main, main)
    assert not job.moved(main, {**main, f"{base.RESULT}||{base.HOME}": ["0.1150", "0.1000"]})  # half a cent
    assert job.moved(main, {**main, f"{base.RESULT}||{base.HOME}": ["0.1200", "0.1000"]})
    assert job.moved(main, {**main, f"{base.RESULT}||{base.HOME}": ["0.1100", None]})
    assert job.moved(main, {k: v for k, v in main.items() if "Home" not in k})


def test_how_far_it_is_from_the_houses() -> None:
    houses = {base.HOME: Decimal("0.107"), base.DRAW: Decimal("0.186"), base.AWAY: Decimal("0.707")}
    near = job.apart(kalshi_prices(), houses)
    assert near is not None and near < Decimal("0.02")
    wrong_way_round = job.apart(kalshi_prices(), {base.HOME: houses[base.AWAY], base.DRAW: houses[base.DRAW], base.AWAY: houses[base.HOME]})
    assert wrong_way_round is not None and wrong_way_round > job.APART
    assert job.apart(kalshi_prices(), {}) is None and job.apart([], houses) is None


@pytest.mark.parametrize(("said", "mode"), [("", "off"), ("off", "off"), ("shadow", "shadow"), ("ON", "on"), ("yes", "off")])
def test_the_switch(said: str, mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    assert job.mode({"FBI_EXCHANGES": said}) == mode
    from fbi.api.switches import exchanges_on

    monkeypatch.setenv("FBI_EXCHANGES", said)
    assert exchanges_on() is (mode == "on")


# ── how each one is asked ───────────────────────────────────────────────────────────────────


class Web:
    """An exchange of the test's: answers by path, and what was asked of it."""

    def __init__(self, answer: Callable[[httpx.Request], httpx.Response]) -> None:
        self.asked: list[httpx.Request] = []
        self._answer = answer

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            self.asked.append(request)
            return self._answer(request)

        return httpx.MockTransport(handle)


def ask(web: Web, *, max_calls: int = 20) -> tuple[Any, list[float]]:
    slept: list[float] = []
    now = [0.0]

    async def sleep(seconds: float) -> None:
        slept.append(round(seconds, 2))
        now[0] += seconds

    async def go() -> Any:
        async with ExchangeHttp("https://exchange.test/v3/", pause=0.5, max_calls=max_calls, transport=web.transport(), sleep=sleep, clock=lambda: now[0]) as http:
            first = await http.get("events/", [("id", "1"), ("id", "2")])
            await http.get("events/")
            return first

    return asyncio.run(go()), slept


def test_it_says_who_it_is_and_waits_between_two_calls() -> None:
    web = Web(lambda _: httpx.Response(200, json={"events": []}))
    answer, slept = ask(web)
    assert answer == {"events": []} and slept == [0.5]
    assert web.asked[0].headers["user-agent"] == AGENT and str(web.asked[0].url) == "https://exchange.test/v3/events/?id=1&id=2"


def test_it_waits_what_they_say() -> None:
    few = Web(lambda _: httpx.Response(200, json={}, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "41"}))
    assert ask(few)[1] == [42.0]
    answers = iter([httpx.Response(429, headers={"retry-after": "7"}), httpx.Response(503), httpx.Response(200, json={"ok": 1}), httpx.Response(200, json={})])
    answer, slept = ask(Web(lambda _: next(answers)))
    assert answer == {"ok": 1} and slept == [8.0, 6.0, 0.5]


@pytest.mark.parametrize("status", [401, 403, 451])
def test_a_no_is_a_no(status: int) -> None:
    web = Web(lambda _: httpx.Response(status, text="their words"))
    with pytest.raises(ExchangeRefusedError) as refused:
        ask(web)
    assert len(web.asked) == 1 and "their words" not in str(refused.value)


@pytest.mark.parametrize("answer", [httpx.Response(400, text="theirs"), httpx.Response(200, text="<html>")])
def test_what_cannot_be_read_is_said_in_our_words(answer: httpx.Response) -> None:
    with pytest.raises(ExchangeError) as failed:
        ask(Web(lambda _: answer))
    assert "theirs" not in str(failed.value) and "html" not in str(failed.value)


def test_a_pass_has_a_ceiling_of_calls() -> None:
    web = Web(lambda _: httpx.Response(200, json={}))
    with pytest.raises(ExchangeError):
        ask(web, max_calls=1)
    assert len(web.asked) == 1


def reads(exchange: base.Exchange, web: Web, wanted: list[ExchangeMatch] | None = None) -> tuple[list[ExchangeMatch], dict[str, list[Price]]]:
    async def go() -> tuple[list[ExchangeMatch], dict[str, list[Price]]]:
        async with opened(exchange, transport=web.transport(), pause=0.0) as reader:
            found = wanted if wanted is not None else await reader.matches(since=AT, until=AT + timedelta(days=8))
            return found, await reader.read(found)

    return asyncio.run(go())


def test_kalshi_is_asked_a_series_at_a_time() -> None:
    b = body("kalshi")

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/milestones"):
            return httpx.Response(200, json={"cursor": "", "milestones": b["milestones"]})
        series = request.url.params["series_ticker"]
        if series == "KXTACAPORTGAME":
            return httpx.Response(400)
        return httpx.Response(200, json={"cursor": "", "markets": [m for m in b["markets"] if m["event_ticker"].split("-")[0] == series]})

    web = Web(answer)
    found, prices = reads("kalshi", web)
    assert [m.home for m in found] == ["Crystal Palace", "Felgueiras"]  # the one that has started is not looked for
    assert set(prices) == {"KXEPLGAME-26DEC27CRYARS"}  # a match with a series that did not answer is left whole for the next pass
    assert len(prices["KXEPLGAME-26DEC27CRYARS"]) == len(kalshi_prices())
    asked = [r.url.params["series_ticker"] for r in web.asked if "series_ticker" in r.url.params]
    assert len(asked) == len(set(asked)) and "KXEPLGOAL" not in asked


def test_polymarket_says_the_match_and_its_prices_together() -> None:
    b = body("polymarket")
    pages = {"": {"events": b["events"][:2], "next_cursor": "two"}, "two": {"events": b["events"][2:], "next_cursor": ""}}

    def answer(request: httpx.Request) -> httpx.Response:
        if "id" in request.url.params:
            assert request.url.params.get_list("id") == sorted((e["id"] for e in b["events"]), key=int)
            return httpx.Response(200, json={"events": b["events"], "next_cursor": ""})
        assert request.url.params["start_time_min"] == "2026-12-27T17:00:00Z"
        return httpx.Response(200, json=pages[request.url.params.get("after_cursor", "")])

    found, prices = reads("polymarket", Web(answer))
    assert [(m.home, m.away, m.competition, m.also) for m in found] == [("Crystal Palace FC", "Arsenal FC", "10188", ("Palace", "Arsenal"))]
    assert len(prices[found[0].ref]) == len(polymarket_prices())


def test_smarkets_is_asked_four_things_of_a_match() -> None:
    b = body("smarkets")

    def answer(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/events/"):
            if "pagination_last_id" in request.url.params:
                return httpx.Response(200, json={"events": [], "pagination": {"next_page": None}})
            return httpx.Response(200, json={"events": [b["event"]], "pagination": {"next_page": "?type=football_match&pagination_last_id=45498988&limit=50"}})
        if "/events/" in path:
            return httpx.Response(200, json={"markets": b["markets"]})
        ids = set(path.split("/markets/")[1].split("/")[0].split(","))
        assert len(ids) <= 200
        if path.endswith("/contracts/"):
            return httpx.Response(200, json={"contracts": [c for c in b["contracts"] if c["market_id"] in ids]})
        if path.endswith("/quotes/"):
            return httpx.Response(200, json={c["id"]: b["quotes"][c["id"]] for c in b["contracts"] if c["market_id"] in ids})
        return httpx.Response(200, json={"volumes": [v for v in b["volumes"] if v["market_id"] in ids]})

    found, prices = reads("smarkets", Web(answer))
    assert [(m.home, m.away, m.competition, m.ref) for m in found] == [("Crystal Palace", "Arsenal", "england-premier-league", "45498988")]
    assert len(prices["45498988"]) == len(smarkets_prices())


def test_each_one_is_opened_at_its_public_address() -> None:
    assert {e: module.BASE_URL.split("/")[2] for e, (module, _) in OF.items()} == {
        "kalshi": "api.elections.kalshi.com", "polymarket": "gamma-api.polymarket.com", "smarkets": "api.smarkets.com"}


# ── what a reader is given ──────────────────────────────────────────────────────────────────


def test_a_reader_gets_them_under_the_names_of_the_book() -> None:
    markets = api.markets_of({e: base.told(e, prices()) for e, prices in ALL.items()})
    by = {(m.key, m.period): m for m in markets}
    result = by[(base.RESULT, "FT")].lines[0]
    assert [s.selection for s in result.selections] == ["Home", "Draw", "Away"] and [x.exchange for x in result.exchanges] == ["kalshi", "polymarket", "smarkets"]
    assert result.exchanges[0].odds == [Decimal("8.55"), Decimal("4.98"), Decimal("1.36")] and result.exchanges[0].asked == [Decimal("9.09"), Decimal("5.26"), Decimal("1.38")]
    assert result.exchanges[2].odds[0] == Decimal("9.03")
    goals = by[(base.TOTAL, "FT")]
    assert [str(line.line) for line in goals.lines] == sorted((str(line.line) for line in goals.lines), key=float)
    scores = [s.selection for s in by[(base.SCORE, "FT")].lines[0].selections]
    assert scores[:3] == ["0:0", "0:1", "0:2"]
    families = [m.family for m in markets]
    assert families.index("result") < families.index("goals") < families.index("corners")
    scorers = by[("player.anytime_scorer", "FT")].lines[0]
    assert {s.selection for s in scorers.selections} == {"Player"} and all(s.player for s in scorers.selections)
    assert api.markets_of({}) == []


def test_a_man_written_two_ways_is_one_row() -> None:
    def scorer(name: str) -> Price:
        return Price("player.anytime_scorer", "FT", name, Decimal("0.25"), Decimal("0.24"), player=name, size=Decimal(500))

    (market,) = api.markets_of({"kalshi": [scorer("Martin Ødegaard")], "smarkets": [scorer("Martin Odegaard")]})
    (line,) = market.lines
    assert [s.player for s in line.selections] == ["Martin Ødegaard"] and len(line.exchanges) == 2
