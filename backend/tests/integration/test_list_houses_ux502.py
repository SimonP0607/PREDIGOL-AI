"""UX-502: the list of matches counts the houses that price each one now, as the match's page and Cuotas do. It counted the ones of the capture's six
windows, up to a day old: on 25 Dec 2026, 10 of 24 matches said fewer in the list than inside."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import psycopg
import pytest

from fbi.api.repositories import fixtures as repo
from fbi.api.services.matches import summary
from tests.integration.conftest import Seed
from tests.integration.test_odds_book import KO, T2, do_build, rows, seeded

pytestmark = pytest.mark.integration


def test_the_list_says_the_houses_that_price_a_match_now(db: psycopg.Connection[Any], seed: Seed, tmp_path: Path) -> None:
    fixture_id, _ = seeded(db, seed, tmp_path, 872_501)
    before = repo.get_fixture(db, fixture_id)
    assert before is not None and before["odds_books_now"] is None and before["odds_bookmakers"] == 0, "nothing captured, nothing in the book"
    do_build(db, tmp_path, [fixture_id])
    held = rows(db, fixture_id)
    after = repo.get_fixture(db, fixture_id)
    assert after is not None
    odds = summary(after, T2, healthy=True).odds
    assert odds.books_now == max(held[bet]["books"] for bet in (1, 4, 5, 8, 12) if bet in held) > 5
    assert odds.bookmakers == 0, "what the console calls captured counts the captures alone"
    db.execute("DELETE FROM market.book_current WHERE fixture_id = %s", (fixture_id,))
    db.execute("INSERT INTO market.odds_snapshots (fixture_id, bookmaker_id, market_key, selection, line, odds_decimal, captured_at, minutes_to_ko, source, "
               "payload_hash) VALUES (%s, %s, '1X2', 'Home', 0, 2.1, %s, %s, 'prematch', %s)",
               (fixture_id, seed.bookmaker_id, T2, int((KO - T2).total_seconds() // 60), seed.payload_hash))
    gone = repo.get_fixture(db, fixture_id)
    assert gone is not None and (gone["odds_books_now"], gone["odds_bookmakers"]) == (None, 1), "once the book lets it go, the captures' are what there is"
