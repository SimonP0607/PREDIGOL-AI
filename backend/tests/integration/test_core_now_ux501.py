"""UX-501 on a real database: the five markets cost the same on every screen of a reader.

A match is captured at T1 (the answer the models read) and the book of current prices asks again at T2, where the 1X2 and the goals moved. The match's own
page, «Comparar casas», the price kept with a saved pick, Mi parlay's leg, the matrix and the «ahora» of a pick say what Cuotas and the categories of
Mercados say: the T2 price. With the refreshes off, or once a capture is newer than the book, each says the capture's, as before - and nothing the
models read is written.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import pytest

import fbi.coverage.resolve as resolve
from fbi.api import cache
from fbi.api.contracts.profile import BookQuote
from fbi.api.services import matches, price_now, profile
from fbi.api.services.market_catalog import match_market_catalog
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config import settings
from fbi.odds.book import build as build_book
from fbi.storage.payload_store import PayloadStore
from fbi.userdata import records
from tests.integration.conftest import Seed
from tests.integration.test_coverage_resolve import parlay_rules
from tests.integration.test_decision_v2_book_price import book_ask, captured
from tests.integration.test_odds_book import KO, T1, T2, T3, extract, fingerprint, real_body
from tests.integration.test_odds_book_refresh import MODEL_TABLES
from tests.integration.test_odds_quotes_extract import add_fixture, add_payload

pytestmark = pytest.mark.integration

NOW = T2 + timedelta(minutes=30)
PIDS = (871_501, 871_502)
MOVE = Decimal("0.02")
FIVE = {"1X2", "OU", "BTTS", "AH", "DC"}
ZERO = Decimal(0)


def refreshes(monkeypatch: pytest.MonkeyPatch, on: bool) -> None:
    monkeypatch.setattr(settings.odds, "odds_book", "1" if on else "0")
    monkeypatch.setattr(settings.odds, "odds_book_refresh", "1" if on else "0")
    cache.clear()


def refreshed(db: psycopg.Connection[Any], seed: Seed, root: Path, fixture_id: int, pid: int, at: datetime, *, bump: str) -> None:
    """The book asks at ``at`` and gets the 1X2 and the goals ``bump`` higher; its row is rebuilt from that answer."""
    h = add_payload(db, seed, PayloadStore(root), real_body(pid, bump=bump), fixture=pid, fetched_at=at)
    book_ask(db, pid, at, h)
    build_book(db, root, [fixture_id], commit=False, apply=True, now=at + timedelta(minutes=1))


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[psycopg.Connection[Any], list[int]]]:
    set_clock(FrozenClock(NOW))
    fixtures = []
    for pid in PIDS:
        fixture_id = add_fixture(db, seed, pid, KO)
        captured(db, seed, tmp_path, pid, real_body(pid), T1)
        extract(db, tmp_path)
        refreshed(db, seed, tmp_path, fixture_id, pid, T2, bump=str(MOVE))
        fixtures.append(fixture_id)
    refreshes(monkeypatch, True)
    yield db, fixtures
    cache.clear()
    set_clock(SystemClock())


def page(db: psycopg.Connection[Any], fixture_id: int) -> dict[tuple[str, str, Decimal, str], tuple[Decimal, datetime]]:
    """The match's own page: (market, selection, line, house) -> (odds, when it was read)."""
    view = matches.match_view(db, fixture_id).data
    assert view is not None and view.markets.data
    return {(q.market_key, q.selection, q.line, q.bookmaker): (q.odds_decimal, q.captured_at) for q in view.markets.data}


def compared(db: psycopg.Connection[Any], fixture_id: int) -> list[tuple[str, str, Decimal, BookQuote]]:
    """«Comparar casas»: each selection of the five with each house's price."""
    data = profile.match_markets(db, fixture_id).data
    assert data is not None
    return [(s.market_key, s.selection, s.line, b) for s in data.selections for b in s.books]


def catalogue(db: psycopg.Connection[Any], fixture_id: int) -> dict[tuple[str, str, Decimal, str], Decimal]:
    """The same markets in the categories of Mercados, which read what Cuotas reads."""
    out = {}
    for category in ("result", "goals"):
        for m in match_market_catalog(db, fixture_id, category).data.markets:
            if m.market_key:
                out.update({(m.market_key, s.selection, s.line, b.bookmaker): b.odds for s in m.selections for b in s.books})
    return out


def test_the_matchs_page_and_mercados_say_the_same_price_house_and_line(world, monkeypatch: pytest.MonkeyPatch) -> None:
    db, (fixture_id, _) = world
    refreshes(monkeypatch, False)
    before = page(db, fixture_id)
    assert {k[0] for k in before} == FIVE and {at for _, at in before.values()} == {T1}, "without the refreshes, the capture's"
    refreshes(monkeypatch, True)
    after = page(db, fixture_id)
    assert {k: odds for k, (odds, _) in after.items()} == catalogue(db, fixture_id)
    assert {at for _, at in after.values()} == {T2}, "each price with the hour it was read"
    home = next(k for k in before if k[:2] == ("1X2", "Home"))
    assert after[home][0] == before[home][0] + MOVE
    view = matches.match_view(db, fixture_id).data
    assert view is not None and {q.minutes_to_ko for q in view.markets.data} == {20 * 60}


def test_every_houses_price_moves_and_keeps_where_it_opened(world) -> None:
    db, (fixture_id, _) = world
    now_ = {k: odds for k, (odds, _) in page(db, fixture_id).items()}
    books = compared(db, fixture_id)
    assert {(m, sel, line, b.bookmaker): b.odds for m, sel, line, b in books} == now_ and {b.captured_at for *_, b in books} == {T2}
    moved = [b for m, *_, b in books if m in ("1X2", "OU") and b.captures]
    assert len(moved) > 50 and {(b.odds - b.opening_odds, b.opening_at) for b in moved} == {(MOVE, T1)}
    unseen = [b for *_, b in books if not b.captures]  # the capture took them for 1.00, which is not a price
    assert all(b.opening_odds == b.odds and b.opening_at == T2 for b in unseen)


def reader(db: psycopg.Connection[Any]) -> int:
    row = db.execute("INSERT INTO auth.users (email, display_name, password_hash) VALUES ('ux501@test.local', 'UX', '$argon2id$x') RETURNING id"
                     ).fetchone()
    assert row is not None
    return int(row[0])


def test_a_saved_pick_keeps_the_price_the_reader_saw(world) -> None:
    db, (fixture_id, _) = world
    user_id = reader(db)
    shown = page(db, fixture_id)
    records.save_pick(db, user_id=user_id, fixture_id=fixture_id, market_key="1X2", selection="Home", line=ZERO, at=NOW)
    row = db.execute("SELECT odds, bookmaker, price_at, snapshot->'price'->>'p_fair' FROM picks.user_picks WHERE user_id = %s", (user_id,)).fetchone()
    assert row is not None
    assert row[0] == max(odds for k, (odds, _) in shown.items() if k[:2] == ("1X2", "Home"))
    assert shown[("1X2", "Home", ZERO, row[1])] == (row[0], T2) and row[2] == T2 and 0 < Decimal(row[3]) < 1


def test_a_leg_of_mi_parlay_is_measured_on_the_same_reading(world, monkeypatch: pytest.MonkeyPatch) -> None:
    db, fixtures = world
    legs = [records.LegIn(f, "1X2", "Home", ZERO) for f in fixtures]
    refreshes(monkeypatch, False)
    old = records.validate_parlay(db, legs, at=NOW)
    refreshes(monkeypatch, True)
    new = records.validate_parlay(db, legs, at=NOW)
    assert old.ok and new.ok
    assert [{datetime.fromisoformat(leg["price"]["as_of"]) for leg in v.legs} for v in (old, new)] == [{T1}, {T2}]
    assert Decimal(new.legs[0]["price"]["odds"]) == Decimal(old.legs[0]["price"]["odds"]) + MOVE
    assert new.legs[0]["p_fair"] != old.legs[0]["p_fair"], "its probability is of the moved price, not of the old one"


def test_without_a_fair_probability_of_its_own_a_price_is_not_measured_with_an_old_one(world, seed: Seed, tmp_path: Path) -> None:
    """Every house 0.40 higher leaves no house with a margin, so the book has no fair price. What the reader saves is what they saw; a leg
    keeps the capture's price AND probability - the new price with the old probability would read as value."""
    db, (fixture_id, _) = world
    refreshed(db, seed, tmp_path, fixture_id, PIDS[0], T2 + timedelta(minutes=10), bump="0.40")
    asked: dict[str, Any] = {"fixture_id": fixture_id, "market_key": "1X2", "selection": "Home", "line": ZERO, "at": NOW}
    seen, measured = records._snapshot(db, **asked), records._snapshot(db, **asked, measured=True)
    assert seen is not None and measured is not None
    assert (seen["as_of"], seen["p_fair"]) == (T2 + timedelta(minutes=10), None)
    assert measured["as_of"] == T1 and measured["p_fair"] > 0 and measured["best_odds"] == seen["best_odds"] - Decimal("0.40")
    assert records.save_pick(db, user_id=reader(db), fixture_id=fixture_id, market_key="1X2", selection="Home", line=ZERO, at=NOW)["snapshot"][
        "price"]["p_fair"] is None


def test_the_matrix_gives_mi_parlays_verdict_on_the_book(world) -> None:
    db, (fixture_id, _) = world
    inputs = resolve.load(db, fixture_id, at=NOW, rules=parlay_rules())
    assert inputs is not None
    keys = sorted({k[:3] for k in page(db, fixture_id)})
    for market_key, selection, line in keys:
        got = records.validate_parlay(db, [records.LegIn(fixture_id, market_key, selection, line)], at=NOW)
        want = tuple(e["code"] for e in got.errors if e.get("leg") == 1)
        assert resolve.parlay_leg(inputs, market_key, selection, line) == want, (market_key, selection, line)
    assert len(keys) > 40


def test_the_price_now_beside_a_pick_is_the_books(world) -> None:
    db, (fixture_id, _) = world
    asked = {0: ((fixture_id, "1X2", "Home", ZERO), Decimal("2.00")), 1: ((fixture_id, "OU", "Over", Decimal("2.5")), None)}
    got = price_now.read(db, asked, at=NOW)
    best = max(odds for k, (odds, _) in page(db, fixture_id).items() if k[:2] == ("1X2", "Home"))
    assert (got[0].odds, got[0].as_of, got[0].freshness) == (best, T2, "fresh")
    assert got[1].as_of == T2 and got[1].change is None


def test_a_capture_newer_than_the_book_is_the_price_now(world, seed: Seed, tmp_path: Path) -> None:
    db, (fixture_id, _) = world
    captured(db, seed, tmp_path, PIDS[0], real_body(PIDS[0], bump="0.10"), T3)
    set_clock(FrozenClock(T3 + timedelta(minutes=2)))
    cache.clear()
    assert {at for _, at in page(db, fixture_id).values()} == {T3}, "the book has not read the capture's answer yet"
    assert {b.captured_at for *_, b in compared(db, fixture_id)} == {T3}
    got = price_now.read(db, {0: ((fixture_id, "1X2", "Home", ZERO), None)}, at=T3 + timedelta(minutes=2))
    assert got[0].as_of == T3


def test_nothing_the_models_read_is_written(world) -> None:
    db, fixtures = world
    before = {t: fingerprint(db, t, order) for t, order in MODEL_TABLES.items()}
    page(db, fixtures[0])
    records.validate_parlay(db, [records.LegIn(f, "1X2", "Home", ZERO) for f in fixtures], at=NOW)
    profile.match_markets(db, fixtures[0])
    assert {t: fingerprint(db, t, order) for t, order in MODEL_TABLES.items()} == before
