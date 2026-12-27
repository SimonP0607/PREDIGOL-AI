"""IA-603 in a real database and over the real application: a pass keeps the prices of the three exchanges on the match of ours they are of, reads again only what is
due, writes a movement and not a repetition, leaves alone what has started and what does not answer, and writes down what it could not place; a reader gets them only
with the switch on, never from an exchange whose result is far from the houses'. No network: the exchanges are the test's.

The transaction is rolled back."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from psycopg.types.json import Json
from scripts import ia_exchanges as tool

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.ingestion import exchanges as job
from fbi.odds.quote_taxonomy import sync_definitions
from fbi.providers.exchanges.base import (
    AWAY,
    DRAW,
    HOME,
    OVER,
    RESULT,
    TOTAL,
    UNDER,
    Exchange,
    ExchangeError,
    ExchangeMatch,
    ExchangeRefusedError,
    Price,
)
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_prediction_markets_ia591 import match

pytestmark = pytest.mark.integration

AT = datetime(2031, 5, 4, 10, 0, tzinfo=UTC)
LEAGUE, OTHER = 995920, 995921
CFG = job.ConfigOf.model_validate({"version": "exchanges/1", "ahead_days": 8, "exchanges": {
    "kalshi": {"SPL": [LEAGUE]}, "polymarket": {"77": [LEAGUE, OTHER]}, "smarkets": {"scotland-premiership": [LEAGUE]}}})
ROUTE = "/api/v1/matches/{f}/exchanges"


@pytest.fixture(autouse=True)
def clock() -> Iterator[None]:
    set_clock(FrozenClock(AT))
    yield
    set_clock(SystemClock())


def result(home: str, draw: str, away: str, *, over: str = "0.55") -> list[Price]:
    def p(market: str, selection: str, ask: str, line: Decimal | None = None) -> Price:
        return Price(market, "FT", selection, Decimal(ask), Decimal(ask) - Decimal("0.01"), line, size=Decimal(900), volume=Decimal(5000))

    return [p(RESULT, HOME, home), p(RESULT, DRAW, draw), p(RESULT, AWAY, away), p(TOTAL, OVER, over, Decimal("2.5")), p(TOTAL, UNDER, str(Decimal("1.01") - Decimal(over)), Decimal("2.5"))]


class Theirs:
    """An exchange of the test's: its matches, their prices, and what it was asked."""

    def __init__(self, exchange: Exchange, matches: Sequence[ExchangeMatch] = (), prices: dict[str, list[Price]] | None = None, *, broken: ExchangeError | None = None) -> None:
        self.exchange, self.has, self.prices, self.broken = exchange, list(matches), prices or {}, broken
        self.looked, self.asked = 0, []  # type: ignore[var-annotated]

    async def matches(self, *, since: datetime, until: datetime) -> list[ExchangeMatch]:
        self.looked += 1
        if self.broken is not None:
            raise self.broken
        return [m for m in self.has if since <= m.starts_at <= until]

    async def read(self, wanted: Sequence[ExchangeMatch]) -> dict[str, list[Price]]:
        self.asked.append([m.ref for m in wanted])
        return {m.ref: self.prices[m.ref] for m in wanted if m.ref in self.prices}


def three(**theirs: Theirs) -> Any:
    @asynccontextmanager
    async def opened(exchange: Exchange) -> AsyncIterator[Theirs]:
        yield theirs.get(exchange) or Theirs(exchange)

    return opened


def of(exchange: Exchange, ref: str, home: str, away: str, at: datetime, competition: str = "SPL") -> ExchangeMatch:
    return ExchangeMatch(exchange, ref, competition, home, away, at, asks={"events": [ref]})


def rows(db: psycopg.Connection[Any], sql: str, *args: Any) -> list[dict[str, Any]]:
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql, args).fetchall()


async def test_a_pass_keeps_the_prices_beside_our_match(db: psycopg.Connection[Any], seed: Seed) -> None:
    ko = AT + timedelta(hours=3)
    hearts = match(db, LEAGUE, "Heart of Midlothian", "Hibernian", ko)
    motherwell = match(db, LEAGUE, "Motherwell", "Dundee", ko + timedelta(days=2))
    kalshi = Theirs("kalshi", [of("kalshi", "K1", "Heart of Midlothian FC", "Hibernian FC", ko), of("kalshi", "K2", "Motherwell", "Dundee FC", ko + timedelta(days=2)),
                               of("kalshi", "K3", "Celtic", "Rangers", ko), of("kalshi", "K4", "Ajax", "PSV", ko, "KXNEW")],
                    {"K1": result("0.50", "0.27", "0.26"), "K2": result("0.40", "0.30", "0.33")})
    done = await job.run_pass(db, three(kalshi=kalshi), at=AT, cfg=CFG)
    assert done.by["kalshi"]["found"] == 4 and done.by["kalshi"]["placed"] == 2 and done.by["kalshi"]["read"] == 2 and done.prices == 10 and done.failed == []
    kept = rows(db, "SELECT fixture_id, exchange, ref, prices, apart, main, read_at FROM market.exchange_book ORDER BY fixture_id")
    assert [(r["fixture_id"], r["ref"], r["prices"], r["apart"]) for r in kept] == [(hearts, "K1", 5, None), (motherwell, "K2", 5, None)]
    assert kept[0]["main"]["result.1x2||Home"] == ["0.50", "0.49"] and kept[0]["read_at"] == AT
    seen = rows(db, "SELECT ref, fixture_id, how, competition FROM market.exchange_matches ORDER BY ref")
    assert [(r["ref"], r["fixture_id"], r["how"]) for r in seen] == [("K1", hearts, "names"), ("K2", motherwell, "names"), ("K3", None, None), ("K4", None, None)]
    (read,) = rows(db, "SELECT * FROM market.exchange_reads WHERE exchange = 'kalshi'")
    assert (read["status"], read["looked"], read["unknown"]) == ("ok", True, {"KXNEW": 1}) and len(read["unplaced"]) == 1 and "Celtic - Rangers" in read["unplaced"][0]
    assert scalar(db.execute("SELECT count(*) FROM market.exchange_reads")) == 3, "a row an exchange, also of the ones with nothing"
    assert scalar(db.execute("SELECT count(*) FROM market.odds_snapshots WHERE fixture_id = ANY(%s)", ([hearts, motherwell],))) == 0, "it is not a house"


async def test_it_reads_again_what_is_due_and_writes_what_moved(db: psycopg.Connection[Any], seed: Seed) -> None:
    ko = AT + timedelta(hours=3)
    near = match(db, LEAGUE, "Hearts", "Hibernian", ko)
    match(db, LEAGUE, "Motherwell", "Dundee", ko + timedelta(days=4))
    kalshi = Theirs("kalshi", [of("kalshi", "K1", "Hearts", "Hibernian", ko), of("kalshi", "K2", "Motherwell", "Dundee", ko + timedelta(days=4))],
                    {"K1": result("0.50", "0.27", "0.26"), "K2": result("0.40", "0.30", "0.33")})
    await job.run_pass(db, three(kalshi=kalshi), at=AT, cfg=CFG, only=("kalshi",))
    await job.run_pass(db, three(kalshi=kalshi), at=AT + timedelta(minutes=15), cfg=CFG, only=("kalshi",))
    assert kalshi.looked == 1 and kalshi.asked == [["K1", "K2"]], "nothing was due a quarter of an hour later"
    await job.run_pass(db, three(kalshi=kalshi), at=AT + timedelta(hours=1), cfg=CFG, only=("kalshi",))
    assert kalshi.asked[1:] == [["K1"]] and scalar(db.execute("SELECT count(*) FROM market.exchange_prices WHERE fixture_id = %s", (near,))) == 1, "it said the same"
    kalshi.prices["K1"] = result("0.53", "0.26", "0.24")
    await job.run_pass(db, three(kalshi=kalshi), at=AT + timedelta(hours=2), cfg=CFG, only=("kalshi",))
    history = rows(db, "SELECT read_at, main FROM market.exchange_prices WHERE fixture_id = %s ORDER BY read_at", near)
    assert [(r["read_at"], r["main"]["result.1x2||Home"][0]) for r in history] == [(AT, "0.50"), (AT + timedelta(hours=2), "0.53")]
    assert rows(db, "SELECT read_at FROM market.exchange_book WHERE fixture_id = %s", near) == [{"read_at": AT + timedelta(hours=2)}]
    await job.run_pass(db, three(kalshi=kalshi), at=ko + timedelta(minutes=10), cfg=CFG, only=("kalshi",))
    assert all("K1" not in asked for asked in kalshi.asked[3:]), "it has started: the last price before it stands"


async def test_polymarket_says_match_and_prices_at_once_and_one_that_fails_does_not_stop_the_others(db: psycopg.Connection[Any], seed: Seed) -> None:
    ko = AT + timedelta(hours=3)
    fid = match(db, OTHER, "Celtic", "Rangers", ko)

    class Everything(Theirs):
        async def everything(self, *, since: datetime, until: datetime) -> dict[str, tuple[ExchangeMatch, list[Price]]]:
            return {m.ref: (m, self.prices[m.ref]) for m in self.has}

    poly = Everything("polymarket", [of("polymarket", "P1", "Celtic FC", "Rangers FC", ko, "77")], {"P1": result("0.60", "0.22", "0.20")})
    done = await job.run_pass(db, three(kalshi=Theirs("kalshi", broken=ExchangeError("no answer (503)")), polymarket=poly,
                                        smarkets=Theirs("smarkets", broken=ExchangeRefusedError("refused (403)"))), at=AT, cfg=CFG)
    assert done.failed == ["kalshi", "smarkets"] and poly.asked == [], "its prices had come with the match"
    assert rows(db, "SELECT fixture_id, exchange FROM market.exchange_book") == [{"fixture_id": fid, "exchange": "polymarket"}]
    assert [(r["exchange"], r["status"], r["error"]) for r in rows(db, "SELECT exchange, status, error FROM market.exchange_reads ORDER BY exchange")] == [
        ("kalshi", "failed", "no answer (503)"), ("polymarket", "ok", None), ("smarkets", "refused", "refused (403)")]


async def test_the_history_takes_no_change(db: psycopg.Connection[Any], seed: Seed) -> None:
    ko = AT + timedelta(hours=3)
    match(db, LEAGUE, "Hearts", "Hibernian", ko)
    await job.run_pass(db, three(kalshi=Theirs("kalshi", [of("kalshi", "K1", "Hearts", "Hibernian", ko)], {"K1": result("0.50", "0.27", "0.26")})), at=AT, cfg=CFG)
    for sql in ("UPDATE market.exchange_prices SET main = '{}'", "DELETE FROM market.exchange_prices", "UPDATE market.exchange_reads SET calls = 0",
                "DELETE FROM market.exchange_reads"):
        with pytest.raises(psycopg.errors.CheckViolation, match="append-only"), db.transaction():
            db.execute(sql)


def client(db: psycopg.Connection[Any]) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    clear_cache()
    return TestClient(app, headers=SAME_SITE)


def houses(db: psycopg.Connection[Any], seed: Seed, fixture: int, kickoff: datetime, home: float, draw: float, away: float) -> None:
    """The houses' result of the match, as the book of prices keeps it."""
    sync_definitions(db, names={})
    definition = scalar(db.execute("SELECT id FROM market.market_definitions WHERE provider = 'api-football' AND scope = 'prematch' AND provider_bet_id = 1"))
    sels = [{"sel": s, "odds": {"8": round(1 / p, 2)}, "best": round(1 / p, 2), "best_bk": 8, "n": 3, "p": p, "fair": round(1 / p, 3)} for s, p in (
        ("Home", home), ("Draw", draw), ("Away", away))]
    db.execute("INSERT INTO market.book_current (fixture_id, definition_id, kickoff_at, captured_at, checked_at, in_force_since, payload_hash, builder_version, summary) "
               "VALUES (%s, %s, %s, %s, %s, %s, %s, 'test', %s) ON CONFLICT (fixture_id, definition_id) DO UPDATE SET summary = excluded.summary",
               (fixture, definition, kickoff, AT - timedelta(hours=1), AT, AT, seed.payload_hash, Json({"v": 1, "books": 3, "main": None, "lines": [{"line": None, "sels": sels}]})))


async def test_a_reader_gets_them_only_with_the_switch_on(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    ko = AT + timedelta(hours=3)
    fid = match(db, LEAGUE, "Hearts", "Hibernian", ko)
    for said in (None, "shadow"):
        monkeypatch.delenv("FBI_EXCHANGES", raising=False) if said is None else monkeypatch.setenv("FBI_EXCHANGES", said)
        assert client(db).get(ROUTE.format(f=fid)).status_code == 404
        assert client(db).get("/api/v1/auth/me").json()["exchanges"] is False
    monkeypatch.setenv("FBI_EXCHANGES", "on")
    assert client(db).get("/api/v1/auth/me").json()["exchanges"] is True
    empty = client(db).get(ROUTE.format(f=fid)).json()
    assert (empty["status"], empty["reason"], empty["data"]["markets"]) == ("empty", "sin_cuotas_de_mercados", [])
    assert client(db).get(ROUTE.format(f=999_999_999)).status_code == 404

    houses(db, seed, fid, ko, 0.50, 0.26, 0.24)
    kalshi = Theirs("kalshi", [of("kalshi", "K1", "Hearts", "Hibernian", ko)], {"K1": result("0.50", "0.27", "0.26")})
    smarkets = Theirs("smarkets", [of("smarkets", "S1", "Hearts", "Hibernian", ko, "scotland-premiership")], {"S1": result("0.24", "0.27", "0.52")})
    await job.run_pass(db, three(kalshi=kalshi, smarkets=smarkets), at=AT, cfg=CFG)
    apart = {r["exchange"]: r["apart"] for r in rows(db, "SELECT exchange, apart FROM market.exchange_book")}
    assert apart["kalshi"] < job.APART < apart["smarkets"]
    body = client(db).get(ROUTE.format(f=fid)).json()
    assert body["status"] == "ok" and [(e["key"], e["name"], e["kind"], e["state"], e["prices"]) for e in body["data"]["exchanges"]] == [
        ("kalshi", "Kalshi", "prediction", "current", 5)], "the one with the sides the wrong way round is not told"
    result_, goals = body["data"]["markets"]
    assert (result_["key"], result_["period"], result_["family"], result_["lines"][0]["line"]) == ("result.1x2", "FT", "result", None)
    assert result_["lines"][0]["exchanges"] == [{"exchange": "kalshi", "odds": ["1.93", "3.52", "3.65"], "asked": ["2.00", "3.70", "3.84"]}]
    assert goals["key"] == "goals.total" and goals["lines"][0]["line"] == "2.5" and [s["selection"] for s in goals["lines"][0]["selections"]] == ["Over", "Under"]


async def test_one_of_the_three_can_be_left_out_and_nothing_else_moves(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-609 (asked by UX): the owner may leave one out without touching the other two."""
    ko = AT + timedelta(hours=3)
    fid = match(db, LEAGUE, "Hearts", "Hibernian", ko)
    kalshi = Theirs("kalshi", [of("kalshi", "K1", "Hearts", "Hibernian", ko)], {"K1": result("0.50", "0.27", "0.26")})
    smarkets = Theirs("smarkets", [of("smarkets", "S1", "Hearts", "Hibernian", ko, "scotland-premiership")], {"S1": result("0.50", "0.27", "0.26")})
    await job.run_pass(db, three(kalshi=kalshi, smarkets=smarkets), at=AT, cfg=CFG)
    monkeypatch.setenv("FBI_EXCHANGES", "on")

    def told() -> list[str]:
        clear_shared()
        return [e["key"] for e in client(db).get(ROUTE.format(f=fid)).json()["data"]["exchanges"]]

    assert told() == ["kalshi", "smarkets"], "the three by default"
    monkeypatch.setenv("FBI_EXCHANGE_KALSHI", "off")
    assert told() == ["smarkets"] and len(rows(db, "SELECT 1 FROM market.exchange_book")) == 2, "left out of the page, and still kept"
    monkeypatch.setenv("FBI_EXCHANGE_KALSHI", "on")
    monkeypatch.setenv("FBI_EXCHANGE_POLYMARKET", "off")
    assert told() == ["kalshi", "smarkets"]


async def test_what_the_passes_brought_and_who_was_nearer(db: psycopg.Connection[Any], seed: Seed) -> None:
    ko = AT + timedelta(hours=1)
    fid = match(db, LEAGUE, "Hearts", "Hibernian", ko)
    kalshi = Theirs("kalshi", [of("kalshi", "K1", "Hearts", "Hibernian", ko), of("kalshi", "K4", "Ajax", "PSV", ko, "KXNEW")], {"K1": result("0.50", "0.27", "0.26")})
    await job.run_pass(db, three(kalshi=kalshi), at=AT, cfg=CFG, only=("kalshi",))
    db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (fid,))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away) VALUES (%s, 2, 1, 2, 1)", (fid,))
    before: Any = db.row_factory
    db.row_factory = dict_row
    try:
        said = tool._coverage(db, AT - timedelta(days=1))
        score = tool._score(db, AT - timedelta(days=1), AT + timedelta(days=1))
    finally:
        db.row_factory = before
    (passes,), (book,) = said["passes"], said["book"]
    assert (passes["exchange"], passes["found"], passes["placed"], passes["unknown"]) == ("kalshi", 2, 1, {"KXNEW": 1})
    assert (book["exchange"], book["matches"], book["with_houses"], book["far"]) == ("kalshi", 1, 0, 0)
    assert score["matches"] == 1 and [s["told"] for s in score["against_the_houses"]] == [False], "one match says nothing"
    even = tool.three({k: ["0.40", "0.38"] for k in tool.SELECTIONS.values()})
    assert even is not None and {round(p, 4) for p in even.values()} == {0.3333} and tool.three({}) is None
