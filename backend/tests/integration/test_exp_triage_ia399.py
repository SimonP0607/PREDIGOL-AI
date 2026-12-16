"""IA-399 on a real database: the counters of the three protocols of the owner's triage of 15-dec-2026 (EXP-E9 to EXP-E11) count from THEIR signature,
only what their protocol names, and none is ever due or launched without a runner; the cycle's monitor stops calling «without experiment» an accepted
hypothesis whose protocol is registered."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from scripts import exp_run

from fbi.ops import freshness
from fbi.research import exp_conditions, exp_e9, exp_e10, exp_e11, exp_protocol

from .conftest import Seed
from .knowledge_world import World

pytestmark = pytest.mark.integration

SIGNED = date.fromisoformat(exp_protocol.SIGNATURE_TRIAGE)
DAY1 = datetime(2026, 12, 17, 20, 0, tzinfo=UTC)
DAY2 = datetime(2026, 12, 19, 3, 0, tzinfo=UTC)  # 18-dec in Bogotá
BEFORE = datetime(2026, 12, 16, 3, 0, tzinfo=UTC)  # 15-dec in Bogotá: before the signature
FAR = datetime(2027, 3, 1, tzinfo=UTC)
KEYS = ("EXP-E1", "EXP-E2", "EXP-E3", "EXP-E4", "EXP-E6", "EXP-E7", "EXP-E8", "EXP-E9", "EXP-E10", "EXP-E11")

EVAL = ("INSERT INTO intel.selection_evaluations (version, layer, decision_source, decision_id, fixture_id, family, taken, market_key, "
        "selection, line, kickoff_at, decided_at, settled_at, result, p_judged, seal, p_market, odds, p_close, clv, hit, log_loss, brier, "
        "market_log_loss, market_brier, price_quality, verdict, evidence_held, evidence_contradicted, evidence_unevaluable, parity, "
        "detail, input_hash) VALUES ('eval-sel-v1', %(layer)s, 'intel.decisions_v2', %(decision)s, %(fixture)s, 'core', false, 'OU', "
        "'Over', %(line)s, %(kickoff)s, %(decided)s, %(settled)s, 'win', 0.55, 'calibrada', 0.5, 2.000, %(close)s, %(clv)s, 1, 0.597837, "
        "0.2025, 0.693147, 0.25, %(quality)s, %(verdict)s, 0, 0, 0, 'igual', '{}', repeat('a', 64))")
REVIEW = ("INSERT INTO ai.pick_reviews (reviewed_at, fixture_id, market_key, selection, line, engine, engine_version, input_hash, decision, "
          "confidence, output, mode, status) VALUES (%s, %s, 'OU', 'Over', %s, %s, 'review-v2', repeat('b', 64), 'REJECT', 0.5, '{}', 'shadow', 'ok')")
FORECAST = ("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
            "data_cutoff_ts, p_model, p, calibration, basis, input_hash, code_version, p_market_used) "
            "VALUES (%s, %s, %s, 'GOALS', %s, %s, %s, 'dixon_coles', %s, %s, %s, %s, 'UNCALIBRATED', 'no_champion', 'ia399', 'ia399', %s)")

_ids = iter(range(990_000, 999_000))


@pytest.fixture
def plugins() -> Any:
    for key in KEYS:
        exp_conditions.unregister(key)
    exp_run.load_plugins()
    yield
    for key in KEYS:
        exp_conditions.unregister(key)


def selection(db: psycopg.Connection, seed: Seed, *, line: str, kickoff: datetime, review: datetime | None, layer: str = "decision-v2",
              clv: float | None = 0.01, engine: str = "rules") -> None:
    """One selection evaluated by ``layer`` and, when ``review`` is given, one review of ``engine`` at that moment."""
    db.execute(EVAL, {"layer": layer, "decision": next(_ids), "fixture": seed.fixture_id, "line": Decimal(line), "kickoff": kickoff,
                      "decided": kickoff - timedelta(hours=2), "settled": kickoff + timedelta(hours=2),
                      "close": None if clv is None else Decimal(str(round((1 + clv) / 2, 6))), "clv": None if clv is None else Decimal(str(clv)),
                      "quality": "UNKNOWN" if clv is None else "GOOD", "verdict": "SIN_DATOS" if clv is None else "MERECIDO"})
    if review is not None:
        db.execute(REVIEW, (review, seed.fixture_id, Decimal(line), engine))


def test_on_an_empty_database_the_three_count_zero_and_are_never_due_or_launched(db: psycopg.Connection[Any], plugins: Any) -> None:
    for key, required in (("EXP-E9", 56), ("EXP-E10", 1500), ("EXP-E11", 150)):
        state = exp_conditions.check(db, key, at=FAR, model_code="code")
        assert (state.due, state.code, state.sample, state.required) == (False, "sample", 0, required), key
        assert exp_conditions.signed_on(key) == SIGNED and exp_conditions.registered()[key].run is None
    assert exp_conditions.signed_on("EXP-E1") == date.fromisoformat(exp_protocol.SIGNATURE), "the plan's eight keep their own signature"
    assert not {"EXP-E9", "EXP-E10", "EXP-E11"} & {d.experiment for d in exp_conditions.due_now(db, at=FAR, model_code="code")}


def test_e9_counts_the_bogota_days_with_a_selection_of_its_population_from_its_signature(db: psycopg.Connection[Any], seed: Seed) -> None:
    selection(db, seed, line="0.5", kickoff=DAY1, review=DAY1 - timedelta(hours=3))
    selection(db, seed, line="1.5", kickoff=DAY1 + timedelta(hours=1), review=DAY1 - timedelta(hours=3))  # the same day: one day
    selection(db, seed, line="2.5", kickoff=DAY2, review=DAY2 - timedelta(hours=5))
    assert exp_e9.count(db, SIGNED) == 2
    late = datetime(2026, 12, 21, 18, tzinfo=UTC)
    selection(db, seed, line="3.5", kickoff=BEFORE, review=BEFORE - timedelta(hours=3))  # before the signature
    selection(db, seed, line="4.5", kickoff=late, review=None)  # no review by the rules
    selection(db, seed, line="5.5", kickoff=late, review=late - timedelta(hours=3), engine="combined")  # another engine
    selection(db, seed, line="6.5", kickoff=late, review=late + timedelta(minutes=5))  # reviewed after the kick-off
    selection(db, seed, line="7.5", kickoff=late, review=late - timedelta(hours=3), layer="decision-v1")  # another layer
    selection(db, seed, line="8.5", kickoff=late, review=late - timedelta(hours=3), clv=None)  # no closing price
    assert exp_e9.count(db, SIGNED) == 2, "none of the six is of the population"
    selection(db, seed, line="9.5", kickoff=late, review=late - timedelta(hours=3))
    assert exp_e9.count(db, SIGNED) == 3


def forecast(w: World, fid: int, *, market: str, selection: str, line: float, at: datetime, p_model: float, p_market: float | None,
             version: str = exp_e11.FORECAST) -> None:
    w.db.execute(FORECAST, (version, at, fid, market, selection, Decimal(str(line)), w.seed.model_version_id, at - timedelta(days=1),
                            Decimal(str(p_model)), Decimal(str(p_model)), None if p_market is None else Decimal(str(p_market))))


def test_e10_counts_finished_matches_with_the_line_up_and_a_forecast_both_before_the_kick_off(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db, seed)
    kick = datetime(2026, 12, 20, 18, tzinfo=UTC)
    ok = w.match(kick)
    w.sheet(ok, "home", "4-4-2", [1, 2, 3], fetched=kick - timedelta(hours=1))
    forecast(w, ok, market="1X2", selection="Home", line=0, at=kick - timedelta(hours=6), p_model=0.5, p_market=0.5)
    late_sheet = w.match(kick)
    w.sheet(late_sheet, "home", "4-4-2", [1, 2, 3], fetched=kick + timedelta(minutes=10))
    forecast(w, late_sheet, market="1X2", selection="Home", line=0, at=kick - timedelta(hours=6), p_model=0.5, p_market=0.5)
    no_forecast = w.match(kick)
    w.sheet(no_forecast, "home", "4-4-2", [1, 2, 3], fetched=kick - timedelta(hours=1))
    unplayed = w.match(kick, goals=None, status="NS", group="scheduled")
    w.sheet(unplayed, "home", "4-4-2", [1, 2, 3], fetched=kick - timedelta(hours=1))
    forecast(w, unplayed, market="1X2", selection="Home", line=0, at=kick - timedelta(hours=6), p_model=0.5, p_market=0.5)
    early = w.match(BEFORE)
    w.sheet(early, "home", "4-4-2", [1, 2, 3], fetched=BEFORE - timedelta(hours=1))
    forecast(w, early, market="1X2", selection="Home", line=0, at=BEFORE - timedelta(hours=6), p_model=0.5, p_market=0.5)
    assert exp_e10.count(db, SIGNED) == 1


def test_e11_counts_the_last_forecast_before_the_kick_off_that_strays_more_than_the_gap(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db, seed)
    kick = datetime(2026, 12, 20, 18, tzinfo=UTC)
    fid = w.match(kick)
    forecast(w, fid, market="OU", selection="Under", line=2.5, at=kick - timedelta(hours=6), p_model=0.80, p_market=0.50)  # in
    forecast(w, fid, market="BTTS", selection="No", line=0, at=kick - timedelta(hours=9), p_model=0.85, p_market=0.50)  # an older one strays...
    forecast(w, fid, market="BTTS", selection="No", line=0, at=kick - timedelta(hours=2), p_model=0.60, p_market=0.50)  # ...the last does not
    forecast(w, fid, market="OU", selection="Over", line=2.5, at=kick - timedelta(hours=6), p_model=0.80, p_market=0.40)  # not Under
    forecast(w, fid, market="OU", selection="Under", line=3.5, at=kick - timedelta(hours=6), p_model=0.74, p_market=0.50)  # 0,24: not enough
    forecast(w, fid, market="OU", selection="Under", line=1.5, at=kick + timedelta(minutes=1), p_model=0.90, p_market=0.30)  # after the kick-off
    forecast(w, fid, market="OU", selection="Under", line=4.5, at=kick - timedelta(hours=6), p_model=0.90, p_market=None)  # no market
    forecast(w, fid, market="OU", selection="Under", line=0.5, at=kick - timedelta(hours=6), p_model=0.90, p_market=0.30, version="other-v9")
    early = w.match(BEFORE)
    forecast(w, early, market="OU", selection="Under", line=2.5, at=BEFORE - timedelta(hours=6), p_model=0.90, p_market=0.30)
    assert exp_e11.count(db, SIGNED) == 1


def hypothesis(db: psycopg.Connection[Any], key: str, *, decided: datetime) -> None:
    db.execute("INSERT INTO analytics.research_hypotheses (proposed_by, title, hypothesis, rationale, status, dedup_key, created_at, decided_at) "
               "VALUES ('system', %s, 'h', 'r', 'ACCEPTED', %s, %s, %s)", (f"hipótesis {key}", key, decided, decided))


def test_an_accepted_hypothesis_with_its_protocol_registered_is_not_without_experiment(db: psycopg.Connection[Any]) -> None:
    at = datetime(2026, 12, 20, 12, tzinfo=UTC)
    stage = next(s for s in freshness.STAGES if s.number == 5)
    db.execute("UPDATE analytics.research_hypotheses SET status = 'REJECTED' WHERE status = 'ACCEPTED'")
    for key in ("pattern:signal:rumour_against", "ai:485bcb5f89c0c1013829f3b2", "ai:442fea6041495ecbffadd429"):
        hypothesis(db, key, decided=at - timedelta(days=5))
    assert freshness.read_experiment(db, at, stage).status == "al_dia"
    hypothesis(db, "pattern:signal:kickoff_changed", decided=at - timedelta(days=5))
    got = freshness.read_experiment(db, at, stage)
    assert got.status == "parada" and got.value == 1.0, "only the one no protocol answers"
