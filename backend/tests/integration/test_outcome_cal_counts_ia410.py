"""IA-410 on the real schema: AD-B14 settles the corners and yellow cards of ``family-v1`` from the counts that come through the families'
door (``scripts.ia_outcome_cal.read_counts``, ``fbi.families.history``), joined to the reading in force 12 hours before the kick-off.

The hand-built world of the catalogue's tests: ``plain`` has 7-4 corners and 2-1 yellow cards; ``dismissals`` 5-6 corners; ``stats_only``
has cards but no corners (a statistic nobody gave is unknown, never zero); ``extra_time`` has no count at all. Readings:

    plain       CORNERS_OU 10.5 written 30 h and 14 h before (the 14 h one is in force at 12 h); YELLOW_OU 2.5 written 14 h before
    stats_only  CORNERS_OU 10.5 written 14 h before: no corners, so no observation

One transaction, rolled back.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from scripts import ia_outcome_cal as outcomes

from fbi.research import outcome_cal as oc

from .conftest import Seed
from .knowledge_world import KICKOFF
from .test_market_catalogue import w, world  # noqa: F401  (the hand-built world and its ids)

pytestmark = pytest.mark.integration
EARLIER = KICKOFF - timedelta(days=1)
LATER = KICKOFF + timedelta(days=30)
FORECAST = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
            "data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'UNCALIBRATED', 'not_applicable', 'ia410', 'ia410')")


def write(db: psycopg.Connection[Any], seed: Seed, fid: int, market: str, line: str, *, hours: float, over: float) -> None:
    known = KICKOFF - timedelta(hours=hours)
    family = market.split("_")[0]
    for sel, p in (("Over", over), ("Under", 1 - over)):
        q = Decimal(str(round(p, 6)))
        db.execute(FORECAST, (oc.FAMILY, known, fid, family, market, sel, Decimal(line), f"family-{oc.measure_of(market)}",
                              seed.model_version_id, known - timedelta(hours=1), q, q))


def test_the_counts_come_through_the_families_door_and_settle_the_reading_in_force(
        db: psycopg.Connection[Any], seed: Seed, world: dict[str, int]) -> None:  # noqa: F811
    corners = outcomes.read_counts(db, "corners_ft", since=EARLIER, until=LATER)
    assert corners == {world["plain"]: oc.Counts(7, 4), world["dismissals"]: oc.Counts(5, 6)}, (
        "extra time and the matches with no corners are not counts: they are left out, never read as zero")
    yellow = outcomes.read_counts(db, "yellow_ft", since=EARLIER, until=LATER)
    assert yellow[world["plain"]] == oc.Counts(2, 1) and world["extra_time"] not in yellow
    assert outcomes.read_counts(db, "corners_ft", since=EARLIER, until=KICKOFF + timedelta(hours=5)) == {}, "the result is not known yet"

    db.execute("INSERT INTO market.markets (key, name, n_outcomes, has_line, is_exclusive) VALUES ('CORNERS_OU', 'CORNERS_OU', 2, true, true), "
               "('YELLOW_OU', 'YELLOW_OU', 2, true, true) ON CONFLICT (key) DO NOTHING")
    write(db, seed, world["plain"], "CORNERS_OU", "10.5", hours=30, over=0.6)
    write(db, seed, world["plain"], "CORNERS_OU", "10.5", hours=14, over=0.55)
    write(db, seed, world["plain"], "YELLOW_OU", "2.5", hours=14, over=0.7)
    write(db, seed, world["stats_only"], "CORNERS_OU", "10.5", hours=14, over=0.5)

    rows = oc.read_readings(db, version=oc.FAMILY, market="CORNERS_OU", hours=12, since=EARLIER, until=LATER)
    assert [(r["fixture_id"], r["line"], r["p_model"]) for r in rows] == sorted(
        [(world["plain"], 10.5, [0.55, 0.45]), (world["stats_only"], 10.5, [0.5, 0.5])])
    (o,) = oc.from_readings(rows, oc.BRANCH_D["CORNERS_OU"], hours=12, counts=corners)
    assert (o.fixture_id, o.outcome, o.model) == (world["plain"], "Over", "family-corners_ft"), "11 corners against 10.5"

    ys = oc.read_readings(db, version=oc.FAMILY, market="YELLOW_OU", hours=12, since=EARLIER, until=LATER)
    (y,) = oc.from_readings(ys, oc.BRANCH_D["YELLOW_OU"], hours=12, counts=yellow)
    assert (y.fixture_id, y.outcome, y.p_model) == (world["plain"], "Over", {"Over": 0.7, "Under": 0.3})

    out = outcomes.measure_counts(db, until=LATER, markets=["CORNERS_OU"])
    assert out["stamp"]["protocol"] == "AD-B14" and out["verdicts"] == {"CORNERS_OU@10.5": "PENDIENTE"}, (
        "the counts read here reach the measurement: one match is far below the sample")
    assert out["D"]["CORNERS_OU@10.5"]["without_fit"] == 1 and out["E"] == {}
