"""«Mercados» through the book (plan Cuotas, phase 6: BE-020) over a migrated database.

The seeded match is the one of the catalogue's own test (A -> B -> A, two bookmakers, corners under 307 and 339). With the book
refreshes OFF the route reads as it always did; with them ON and the book built it reads the book: the same match, the same
prices. A match the book holds nothing of keeps the reading it always had.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api import cache
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.services import market_probs, market_sheet
from fbi.core.config import settings
from fbi.odds.book import build as build_book
from fbi.odds.quote_extract import run_extraction
from fbi.storage.payload_store import PayloadStore
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_market_catalog_api import (  # noqa: F401  (the fixture `client`)
    KO,
    PID,
    T3,
    ask,
    body,
    client,
    seeded,
    url,
)
from tests.integration.test_odds_quotes_extract import add_fixture, add_payload, bet


def read(api: TestClient, fixture_id: int, *categories: str) -> list[Any]:
    cache.clear()  # the route keeps its answer for 60 s per process
    return [api.get(url(fixture_id, c or None)).json() for c in ("", *categories)]


def refreshes(monkeypatch: pytest.MonkeyPatch, on: bool) -> None:
    monkeypatch.setattr(settings.odds, "odds_book", "1" if on else "0")
    monkeypatch.setattr(settings.odds, "odds_book_refresh", "1" if on else "0")


def comparable(env: dict[str, Any]) -> Any:
    """What a reader sees of an envelope: the data, without the instants that belong to the answer in force."""
    data = env["data"]
    return {
        "categories": data["categories"],
        "markets": [
            {**m, "selections": [
                {k: v for k, v in s.items() if k not in {"captured_at"}} | {
                    "books": [{k: v for k, v in b.items() if k != "captured_at"} for b in s["books"]]}
                for s in m["selections"]]}
            for m in data["markets"]]}


def test_with_the_refreshes_on_the_book_gives_the_same_markets(db: psycopg.Connection, seed: Seed, tmp_path: Path,
                                                               client: TestClient,  # noqa: F811
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    fixture_id, _a, _b = seeded(db, seed, tmp_path)
    refreshes(monkeypatch, False)
    before = read(client, fixture_id, "result", "corners", "cards")
    build_book(db, tmp_path, [fixture_id], commit=False, apply=True, now=KO)
    refreshes(monkeypatch, True)
    after = read(client, fixture_id, "result", "corners", "cards")
    assert [comparable(e) for e in after] == [comparable(e) for e in before]
    assert after[2]["data"]["markets"], "the corners are there"


def test_with_the_refreshes_on_and_no_book_the_route_reads_as_always(db: psycopg.Connection, seed: Seed, tmp_path: Path,
                                                                     client: TestClient,  # noqa: F811
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    fixture_id, _a, _b = seeded(db, seed, tmp_path)
    refreshes(monkeypatch, False)
    before = read(client, fixture_id, "corners")
    refreshes(monkeypatch, True)  # the book was never built for this match
    after = read(client, fixture_id, "corners")
    assert [e["data"] for e in after] == [e["data"] for e in before]


def test_the_bets_on_the_score_are_read_off_the_book_with_their_switch_alone(db: psycopg.Connection, seed: Seed, tmp_path: Path,
                                                                             client: TestClient,  # noqa: F811
                                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-574: the European handicap, odd or even and the exact score, from the provider's body to the page. The extractor stores nothing of
    them; the tab and the probability beside each price have them only with ``FBI_SCORE_MARKETS``, and Mi parlay never takes one."""
    fixture_id = add_fixture(db, seed, PID, KO)
    answer = body("1.90", "1.95")
    answer["response"][0]["bookmakers"][0]["bets"] += [
        bet(9, "Handicap Result", ("Home -1", "3.90"), ("Draw -1", "3.70"), ("Away -1", "1.75")), bet(21, "Odd/Even", ("Odd", "1.95"), ("Even", "1.90")),
        bet(10, "Exact Score", ("1:0", "7.50"), ("1:1", "6.50"), ("2:1", "8.00"))]
    kept = add_payload(db, seed, PayloadStore(tmp_path), answer, fixture=PID, fetched_at=T3)
    run_extraction(db, tmp_path, commit=False, limit=50, since=T3 - (KO - T3), until=KO)
    ask(db, T3, kept)
    assert scalar(db.execute("SELECT count(*) FROM market.odds_quotes q JOIN market.market_definitions d ON d.id = q.definition_id "
                             "WHERE q.fixture_id = %s AND d.provider_bet_id IN (9, 10, 21)", (fixture_id,))) == 0, "their prices stay in RAW"
    build_book(db, tmp_path, [fixture_id], commit=False, apply=True, now=KO - (KO - T3) / 2)
    refreshes(monkeypatch, True)
    monkeypatch.setenv("FBI_MARKET_PROBS", "1")
    monkeypatch.setenv("FBI_PARLAY_MARKETS_V2", "1")
    ours = {"result_european_handicap.FT.match", "goals_odd_even.FT.match", "goals_exact_score.FT.match"}

    def keys() -> set[str]:
        return {m["key"] for env in read(client, fixture_id, "result", "goals")[1:] for m in env["data"]["markets"]}

    monkeypatch.delenv("FBI_SCORE_MARKETS", raising=False)
    before = keys()
    assert before and not before & ours and not {m.key for m in market_probs.build(db, fixture_id, at=T3).markets.items} & ours
    monkeypatch.setenv("FBI_SCORE_MARKETS", "on")
    assert keys() == before | ours
    board = {m.key: m for m in market_probs.build(db, fixture_id, at=T3).markets.items}
    european, parity, score = (board[k] for k in ("result_european_handicap.FT.match", "goals_odd_even.FT.match", "goals_exact_score.FT.match"))
    assert (european.unit, parity.unit, score.unit) == ("EH", "OE", "CS")
    assert [(s.selection, s.line, s.best_odds) for s in european.selections] == [("Away", -1.0, 1.75), ("Draw", -1.0, 3.7), ("Home", -1.0, 3.9)]
    assert {s.selection for s in score.selections} == {"1:0", "1:1", "2:1"} and all(isinstance(s.implied, Missing) for s in score.selections), (
        "no house lists every score")
    assert {s.parlay.reason for m in (european, parity, score) for s in m.selections} == {"interruptor_apagado"}, "Mi parlay does not take them yet"
    monkeypatch.delenv("FBI_SCORE_MARKETS")
    assert {"EH", "OE", "CS"} <= {r.unit for r in market_sheet.build(db, fixture_id, at=T3).rows if r.price is not None}, "the owner's sheet has them always"
