"""IA-475 on the real schema (revision 0195): the daily fit of the two lines AD-B14 passed with the calibrator (branch D), settled by the
counts that come through the families' door (``scripts.ia_outcome_cal_fit.day_counts``), and the owner's signature.

The hand-built world of the catalogue's tests: ``plain`` has 7-4 corners and 2-1 yellow cards; ``stats_only`` has cards but no corners
(unknown, never zero). One transaction, rolled back.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from scripts import ia_outcome_cal_fit as fit_script

from fbi.outcomecal import store
from fbi.research import outcome_cal as oc

from .conftest import Seed
from .knowledge_world import KICKOFF
from .test_market_catalogue import w, world  # noqa: F401  (the hand-built world and its ids)
from .test_outcome_cal_counts_ia410 import write

pytestmark = pytest.mark.integration
AT = KICKOFF + timedelta(days=1)
DAY = datetime(2026, 12, 18, 5, 0, tzinfo=UTC)


def markets(db: psycopg.Connection[Any]) -> None:
    db.execute("INSERT INTO market.markets (key, name, n_outcomes, has_line, is_exclusive) VALUES ('CORNERS_OU', 'CORNERS_OU', 2, true, true), "
               "('YELLOW_OU_AWAY', 'YELLOW_OU_AWAY', 2, true, true) ON CONFLICT (key) DO NOTHING")


def test_branch_d_trains_on_the_reading_in_force_settled_by_the_count_known_when_the_day_began(
        db: psycopg.Connection[Any], seed: Seed, world: dict[str, int]) -> None:  # noqa: F811
    markets(db)
    write(db, seed, world["plain"], "CORNERS_OU", "9.5", hours=14, over=0.58)
    write(db, seed, world["plain"], "CORNERS_OU", "10.5", hours=14, over=0.51)
    write(db, seed, world["stats_only"], "CORNERS_OU", "9.5", hours=14, over=0.5)
    known_at = store.known_at_of(AT)
    assert known_at - timedelta(hours=3) > KICKOFF, "the world's match ended before the day began"
    counts = fit_script.day_counts(db, at=AT)
    assert set(counts) == {"corners_ft", "yellow_ft"} and counts["corners_ft"][world["plain"]] == oc.Counts(7, 4)
    got = store.training(db, store.target("CORNERS_OU", 9.5), known_at=known_at, counts=counts["corners_ft"])
    assert [(o.fixture_id, o.line, o.outcome, o.p_model) for o in got] == [(world["plain"], 9.5, "Over", {"Over": 0.58, "Under": 0.42})], (
        "only its line; a match with no corners does not count")
    fitted = store.fit_day(db, at=AT, counts=counts)
    assert [f"{f.target.branch}:{f.target.market}@{f.target.line:g}" for f in fitted][-2:] == ["D:CORNERS_OU@9.5", "D:YELLOW_OU_AWAY@2.5"]
    assert all(f.fit is None for f in fitted), "one match is far below the protocol's minimum: nothing to write"
    assert store.save(db, fitted, fitted_at=AT, code_version="ia475") == 0


def d_fit(known_at: datetime, a: float = -0.2, b: float = 0.8) -> store.Fitted:
    return store.Fitted(store.target("CORNERS_OU", 9.5), known_at, oc.Fit({"Over": (a, b)}, 1700, 28),
                        known_at.date() - timedelta(days=28), known_at.date() - timedelta(days=1), "c" * 64)


def test_a_fit_of_branch_d_is_written_with_ad_b14_and_becomes_champion_only_when_signed(db: psycopg.Connection[Any]) -> None:
    markets(db)
    assert store.save(db, [d_fit(DAY)], fitted_at=DAY + timedelta(minutes=15), code_version="ia475") == 1
    row = db.execute("SELECT branch, source_version, method, params, verdict, protocol->>'protocol', protocol->>'verdict', "
                     "protocol->>'measured_at' FROM intel.outcome_calibrators WHERE market_key = 'CORNERS_OU'").fetchone()
    assert row is not None and row[:5] == ("D", "family-v1", "platt", {"Over": {"a": -0.2, "b": 0.8}}, "PASA")
    assert row[5:] == ("AD-B14", "PASA (calibrada)", "2026-12-16T05:04:06+00:00")
    assert store.champion(db, market="CORNERS_OU", line=9.5, at=DAY + timedelta(hours=1)) is None, "no signature yet"
    store.sign(db, market="CORNERS_OU", line=9.5, role=store.CHAMPION, signed_by="Simon",
               signature="«Firmo AD-B14» — SI ACEPTO Y FIRMO (el dueño, 17-dic-2026)", at=DAY + timedelta(hours=1))
    signed = db.execute("SELECT protocol->>'protocol', protocol->>'verdict' FROM intel.outcome_calibrator_signatures "
                        "WHERE market_key = 'CORNERS_OU'").fetchone()
    assert signed == ("AD-B14", "PASA (calibrada)")
    champ = store.champion(db, market="CORNERS_OU", line=9.5, at=DAY + timedelta(hours=2))
    assert champ is not None and champ.params == {"Over": (-0.2, 0.8)} and champ.selections() == ("Over", "Under")
    with pytest.raises(store.NotPassedError):
        store.sign(db, market="YELLOW_OU_AWAY", line=2.5, role=store.CHAMPION, signed_by="Simon",
                   signature="«Firmo AD-B14» sin ningún ajuste escrito", at=DAY + timedelta(hours=2))
    status = {s["target"]: s for s in store.status(db)}
    assert status["D:CORNERS_OU@9.5"]["role"] == store.CHAMPION and status["D:YELLOW_OU_AWAY@2.5"]["last_fit"] is None


def test_the_column_takes_branch_d_and_still_refuses_any_other(db: psycopg.Connection[Any]) -> None:
    markets(db)
    check = db.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'outcome_calibrators_branch_check'").fetchone()
    assert check is not None and "'D'" in check[0] and "'C'" not in check[0]
    insert = ("INSERT INTO intel.outcome_calibrators (version, branch, source_version, market_key, line, method, params, known_at, fitted_at, "
              "train_from, train_to, n_train, days_train, train_hash, verdict, protocol) VALUES ('outcome-cal-v1', %s, 'family-v1', "
              "'CORNERS_OU', %s, 'platt', '{}', %s, %s, NULL, NULL, 0, 0, 'x', 'PASA', '{\"fingerprint\": \"x\"}')")
    db.execute(insert, ("D", Decimal("9.5"), DAY, DAY))
    with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
        db.execute(insert, ("C", Decimal("8.5"), DAY, DAY))
