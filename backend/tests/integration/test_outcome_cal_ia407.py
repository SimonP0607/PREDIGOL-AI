"""IA-407 on the real schema: AD-B11 reads, per finished match and line, the reading of one market and version in force some hours before
the kick-off, with the regular-time and half-time scores (``fbi.research.outcome_cal.read_readings``).

    M1  family-v1 OU_1H at two lines written 30 h and 14 h before (the 14 h one is in force at 12 h); forecast-v1 OU 2.5 and 3.5
        written 50 h before; half-time 1-0, full time 2-1
    M2  family-v1 OU_1H written 10 h before only: nothing is in force 12 h before; no half-time score stored

One transaction, rolled back.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.research import outcome_cal as oc

from .conftest import Seed
from .helpers import scalar

pytestmark = pytest.mark.integration
KO = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)
UNTIL = datetime(2026, 12, 3, tzinfo=UTC)
FORECAST = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
            "data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'UNCALIBRATED', %s, 'ia407', 'ia407')")


def match(db: psycopg.Connection[Any], seed: Seed, n: int, ft: tuple[int, int], ht: tuple[int, int] | None) -> int:
    teams = [scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (9407000 + 2 * n + k, f"T{n}{k}")))
             for k in range(2)]
    fid = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
        "VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id", (9407100 + n, seed.season_id, teams[0], teams[1], KO))))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away) VALUES (%s, %s, %s, %s, %s)",
               (fid, *ft, *(ht or (None, None))))
    return fid


def write(db: psycopg.Connection[Any], seed: Seed, fid: int, version: str, family: str, market: str, line: str, *, hours: float, over: float,
          basis: str = "not_applicable") -> None:
    known = KO - timedelta(hours=hours)
    for sel, p in (("Over", over), ("Under", 1 - over)):
        q = Decimal(str(round(p, 6)))
        db.execute(FORECAST, (version, known, fid, family, market, sel, Decimal(line), "halves" if version == oc.FAMILY else "poisson",
                              seed.model_version_id, known - timedelta(hours=1), q, q, basis))


def test_the_reading_in_force_per_line_with_both_scores(db: psycopg.Connection[Any], seed: Seed) -> None:
    db.execute("INSERT INTO market.markets (key, name, n_outcomes, has_line, is_exclusive) VALUES ('OU_1H', 'OU_1H', 2, true, true) "
               "ON CONFLICT (key) DO NOTHING")
    m1, m2 = match(db, seed, 1, (2, 1), (1, 0)), match(db, seed, 2, (0, 0), None)
    write(db, seed, m1, oc.FAMILY, "GOALS_HALF", "OU_1H", "0.5", hours=30, over=0.7)
    write(db, seed, m1, oc.FAMILY, "GOALS_HALF", "OU_1H", "0.5", hours=14, over=0.66)
    write(db, seed, m1, oc.FAMILY, "GOALS_HALF", "OU_1H", "1.5", hours=14, over=0.3)
    write(db, seed, m2, oc.FAMILY, "GOALS_HALF", "OU_1H", "0.5", hours=10, over=0.6)
    write(db, seed, m1, oc.FORECAST, "TOTAL_GOALS", "OU", "2.5", hours=50, over=0.55, basis="needs_price")
    write(db, seed, m1, oc.FORECAST, "TOTAL_GOALS", "OU", "3.5", hours=50, over=0.35, basis="needs_price")

    rows = oc.read_readings(db, version=oc.FAMILY, market="OU_1H", hours=12, since=KO - timedelta(days=2), until=UNTIL)
    assert [(r["fixture_id"], r["line"], r["p_model"]) for r in rows] == [(m1, 0.5, [0.66, 0.34]), (m1, 1.5, [0.3, 0.7])]
    assert (rows[0]["ht_home"], rows[0]["ht_away"], rows[0]["ft_home"], rows[0]["selections"]) == (1, 0, 2, ["Over", "Under"])
    obs = oc.from_readings(rows, oc.BRANCH_B["OU_1H"], hours=12, priority={39})
    assert [(o.line, o.outcome, o.priority) for o in obs] == [(0.5, "Over", True), (1.5, "Under", True)]

    ou = oc.read_readings(db, version=oc.FORECAST, market="OU", hours=48, since=KO - timedelta(days=2), until=UNTIL, line=2.5)
    assert [(r["fixture_id"], r["line"]) for r in ou] == [(m1, 2.5)], "only the line of the view"
    (o,) = oc.from_readings(ou, oc.BRANCH_A["OU"], hours=48)
    assert (o.outcome, o.hours_before, o.model) == ("Over", 48, "poisson")
