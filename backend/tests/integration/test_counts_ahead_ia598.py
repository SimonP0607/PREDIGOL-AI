"""The prices of the counts chosen a day before a match, on a real database (IA-598): the queries of the tool read the figure stated before the price came,
only the lines of each answer of the provider, and what the match gave."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row
from scripts import ia_counts_ahead as tool

from fbi.families import forecast
from fbi.odds.quote_taxonomy import sync_definitions
from fbi.picks import counts_ahead as rule
from tests.integration.conftest import Seed

from .knowledge_world import World
from .test_families_forecast import AT, catalogue, played, run, upcoming
from .test_families_score import play, price

pytestmark = pytest.mark.integration
D = Decimal
KICKOFF = AT + timedelta(days=1)


def state(db: psycopg.Connection[Any], fixture_id: int, over: str, known_at: datetime) -> None:
    """What PrediGol said of over and under 10.5 corners at a moment, as ``family-match-v1`` leaves it."""
    for selection, p in (("Over", D(over)), ("Under", 1 - D(over))):
        db.execute("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, data_cutoff_ts, p_model, p, "
                   "p_push, calibration, basis, input_hash, code_version) SELECT %s, %s, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
                   "%s, %s, %s, p_push, calibration, basis, input_hash, code_version FROM models.match_forecasts WHERE fixture_id = %s AND version = %s "
                   "AND market_key = 'CORNERS_OU' AND line = 10.5 AND selection = %s", (rule.FIGURES, known_at, known_at, p, p, fixture_id, forecast.VERSION, selection))


def test_the_price_of_two_days_before_is_weighed_with_what_was_said_then_and_graded_on_the_match(db: psycopg.Connection[Any], seed: Seed,
                                                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(forecast, "MIN_DISPERSION_MATCHES", 40)
    w = World(db, seed)
    catalogue(db)
    played(w)
    fid = upcoming(w)
    run(db, [fid])
    db.execute("UPDATE core.competitions SET is_tracked = true")
    sync_definitions(db, names={})
    db.execute("UPDATE market.market_definitions SET market_key = 'CORNERS_OU' WHERE provider_bet_id = 45 AND scope = 'prematch'")
    came, later = KICKOFF - timedelta(hours=48), KICKOFF - timedelta(hours=24)
    extraction = db.execute("INSERT INTO market.odds_extractions (payload_hash, extractor_version, provider_fixture_id, fetched_at, stamped_by, status) "
                            "VALUES (%s, 'qx-test', 1, %s, 'fetch', 'ok') RETURNING id", (w.hash, came)).fetchall()[0][0]
    state(db, fid, "0.62", came - timedelta(hours=2))
    state(db, fid, "0.40", came + timedelta(hours=1))
    for book in w.books(3):
        price(db, extraction, fid, book, "1.95", "1.85", "10.5", came)
        price(db, extraction, fid, book, "1.70", "2.10", "10.5", later)
        price(db, extraction, fid, book, "1.60", "2.30", "10.5", KICKOFF - timedelta(minutes=50))
        price(db, extraction, fid, book, "3.00", "1.30", "13.5", KICKOFF - timedelta(hours=14))  # too late for the rule

    with db.cursor(row_factory=dict_row) as cur:
        conn: Any = _Rows(cur)
        read, picks = tool.chosen(conn, status="scheduled", since=KICKOFF - timedelta(hours=1), until=KICKOFF + timedelta(hours=1))
        assert read == 1 and len(picks) == 1
        o = picks[0].offer
        assert (o.unit, o.selection, o.line, o.odds, o.houses, o.captured_at) == ("CORNERS_OU", "Over", D("10.5"), 1.95, 3, came)
        assert o.ours == pytest.approx(0.62), "what was said an hour later is not known yet"
        play(w, fid)  # 11 corners: the over of 10.5 won
        read, picks = tool.chosen(conn, status="finished", since=KICKOFF - timedelta(hours=1), until=KICKOFF + timedelta(hours=1))
        (r,) = tool.graded(conn, picks)
    assert read == 1 and r.won and r.odds == 1.95 and r.close is not None and r.close > r.theirs, "by the close the houses had moved to where it was"
    assert r.odds * r.close > 1.0


class _Rows:
    """The connection the tool opens gives rows by name; the one of the tests, by position."""

    def __init__(self, cur: psycopg.Cursor[dict[str, Any]]) -> None:
        self.cur = cur

    def execute(self, sql: str, params: Any = None) -> psycopg.Cursor[dict[str, Any]]:
        return self.cur.execute(sql, params)
