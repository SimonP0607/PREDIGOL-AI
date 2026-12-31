"""IA-399 on a real database: the counters of the three protocols of the owner's triage of 15-dec-2026 (EXP-E9 to EXP-E11) count from THEIR signature,
only what their protocol names, and none is due before its sample is there; what each runner reads (IA-688) is what its protocol says; the cycle's monitor stops
calling «without experiment» an accepted hypothesis whose protocol is registered."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from scripts import exp_run

from fbi.ai import exp_e10
from fbi.ai.evidence import EvidenceIn, store
from fbi.ops import freshness
from fbi.research import exp_conditions, exp_e9, exp_e11, exp_protocol, verdicts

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


def test_on_an_empty_database_the_three_count_zero_and_are_not_due(db: psycopg.Connection[Any], plugins: Any) -> None:
    for key, required in (("EXP-E9", 56), ("EXP-E10", 1500), ("EXP-E11", 150)):
        state = exp_conditions.check(db, key, at=FAR, model_code="code")
        assert (state.due, state.code, state.sample, state.required) == (False, "sample", 0, required), key
        spec = exp_conditions.registered()[key]
        assert exp_conditions.signed_on(key) == SIGNED and spec.run is not None and spec.one_look, "each has its runner and is looked at once (IA-688)"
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


# ── what each runner reads (IA-688) ──────────────────────────────────────────────────────────────────────────

KICK = datetime(2026, 12, 20, 18, tzinfo=UTC)
WEEK = timedelta(days=7)
XI, BENCH = list(range(101, 112)), list(range(112, 121))
RIVALS = list(range(201, 221))


def squad(w: World, fid: int, side: str, men: list[int], *, seen: datetime, starters: int = 11, names: dict[int, str] | None = None) -> None:
    """The official list of a side, seen at ``seen``."""
    w.sheet(fid, side, "4-4-2", men, fetched=seen)
    w.db.execute("UPDATE core.fixture_lineups SET first_seen_at = %s WHERE fixture_id = %s AND team_side = %s", (seen, fid, side))
    for i, man in enumerate(men):
        w.db.execute("UPDATE core.fixture_lineup_players SET is_starter = %s, player_name = %s WHERE fixture_id = %s AND team_side = %s AND provider_player_id = %s",
                     (i < starters, (names or {}).get(man, f"Hombre {chr(65 + man % 26)}{chr(97 + man // 26)}ez"), fid, side, man))


def one_x_two(w: World, fid: int, at: datetime, p: tuple[float, float, float]) -> None:
    for name, value in zip(("Home", "Draw", "Away"), p, strict=True):
        forecast(w, fid, market="1X2", selection=name, line=0, at=at, p_model=value, p_market=None)


def absence(w: World, fid: int, man: int, at: datetime, *, team: int = 0, name: str | None = None) -> None:
    w.db.execute("INSERT INTO core.player_availability_obs (fixture_id, source, provider_player_id, observed_at, status, provider_fixture_id, provider_team_id, player_name, absence_type, "
                 "payload_hash, origin, normalizer_version) VALUES (%s, 'api-football', %s, %s, 'LISTED', 1, %s, %s, 'Missing Fixture', %s, 'answer', 'test')",
                 (fid, man, at, 989710 + team, name, w.hash))


def test_e10_reads_who_was_missing_without_anybody_having_said_so(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The eleven of always play three league matches. In the fourth 101 to 105 are not in the list: the provider had said it of 102, the press of 103 by his name and of 104 when the list
    was already out, and 105 is in it under another number."""
    w = World(db, seed)
    before = [w.match(KICK - i * WEEK) for i in (3, 2, 1)]
    for fid, i in zip(before, (3, 2, 1), strict=True):
        for side, men in (("home", XI + BENCH), ("away", RIVALS)):
            squad(w, fid, side, men, seen=KICK - i * WEEK - timedelta(hours=1), names={105: "David Kamara", 103: "Pedro Rojas", 104: "Juan Mata"})
    absence(w, before[0], 999, KICK - 4 * WEEK)  # since when the absences are kept with their hour
    fid, seen = w.match(KICK, goals=(0, 1)), KICK - timedelta(minutes=50)
    squad(w, fid, "home", [*XI[5:], *BENCH, 131, 132, 133, 134, 505], seen=seen, names={505: "D. Kamara"})
    squad(w, fid, "away", RIVALS, seen=seen)
    absence(w, fid, 102, KICK - timedelta(days=1))
    team = w.team[0]
    for name, at in (("P. Rojas", KICK - timedelta(hours=9)), ("Juan Mata", seen + timedelta(minutes=5))):
        store(db, EvidenceIn(fixture_id=fid, team_id=team, kind="injury", claim=f"{name} se pierde el partido.", origin="web", source_name="Diario", retrieved_at=at,
                             source_url="https://diario.ejemplo.invalid/nota", story_key=f"web:{fid}:{name}", assertion="out", attributes={"player_name": name}), at=at)
    one_x_two(w, fid, KICK - timedelta(hours=9), (0.9, 0.05, 0.05))
    one_x_two(w, fid, KICK - timedelta(hours=6), (0.5, 0.3, 0.2))  # the last one before the kick-off
    one_x_two(w, fid, KICK + timedelta(minutes=1), (0.1, 0.1, 0.8))
    for name, value in (("Home", 0.4), ("Draw", 0.3), ("Away", 0.3)):
        w.quote(fid, "1X2", name, 0, value, KICK - timedelta(hours=3))
        w.quote(fid, "1X2", name, 0, 0.333, KICK - timedelta(minutes=30))  # the price that already knew the line-up
    found = {m.fixture: m for m in exp_e10.load(db, until=KICK + WEEK)}
    m = found[fid]
    assert set(found) == {fid}, "the ones without a forecast are not of the experiment"
    assert m.missing == (2, 0), "101, of whom nobody said anything, and 104, of whom it was said too late"
    assert (m.outcome, m.named, m.known, m.day) == (exp_e10.AWAY, "dixon_coles", (True, True), date(2026, 12, 20))
    assert m.model == pytest.approx((0.5, 0.3, 0.2)) and m.before == pytest.approx((0.4, 0.3, 0.3)) and m.close is None and m.variable == -2


def test_e10_says_nothing_of_a_short_list_or_of_one_seen_late(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db, seed)
    for i in (3, 2, 1):
        fid = w.match(KICK - i * WEEK)
        for side, men in (("home", XI + BENCH), ("away", RIVALS)):
            squad(w, fid, side, men, seen=KICK - i * WEEK - timedelta(hours=1))
    absence(w, fid, 999, KICK - 4 * WEEK)
    late = w.match(KICK)
    squad(w, late, "home", XI[1:] + BENCH[:3], seen=KICK - timedelta(hours=1), starters=10)  # thirteen men
    squad(w, late, "away", list(range(301, 321)), seen=KICK + timedelta(minutes=3))
    one_x_two(w, late, KICK - timedelta(hours=6), (0.5, 0.3, 0.2))
    m = {x.fixture: x for x in exp_e10.load(db, until=KICK + WEEK)}[late]
    assert m.missing == (0, 0) and m.known == (False, False) and not m.absence


def test_e10_without_its_sample_leaves_a_verdict_that_does_not_close_it(db: psycopg.Connection[Any], seed: Seed, plugins: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(exp_e10, "count", lambda *_: 1500)
    exp_conditions.unregister("EXP-E10")
    exp_e10.register()
    due = exp_conditions.check(db, "EXP-E10", at=FAR, model_code="code")
    assert due.due and due.code == "sample_reached"
    kept = exp_conditions.run(db, "EXP-E10", at=FAR, due=due, model_code="code")
    assert (kept.verdict, kept.n, kept.mean) == ("insuficiente", 0, None) and kept.population["looked"] is False and verdicts.history(db, "EXP-E10")[0] == kept
    assert exp_conditions.check(db, "EXP-E10", at=FAR, model_code="code").due, "its sample was not whole: it was not a look"


def test_e11_scores_the_last_forecast_on_the_ninety_minutes(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db, seed)
    fid = w.match(KICK, goals=(2, 1), ft=(1, 1), et=(1, 0))
    forecast(w, fid, market="OU", selection="Under", line=2.5, at=KICK - timedelta(hours=6), p_model=0.80, p_market=0.50)
    forecast(w, fid, market="BTTS", selection="No", line=0, at=KICK - timedelta(hours=6), p_model=0.85, p_market=0.50)
    forecast(w, fid, market="OU", selection="Under", line=2.0, at=KICK - timedelta(hours=6), p_model=0.80, p_market=0.50)  # the goals land on the line
    found = exp_e11.load(db, since=SIGNED, until=KICK + WEEK)
    assert [(m.market_key, m.raw, m.published, m.market, m.happened, m.day) for m in found] == [("BTTS", 0.85, 0.85, 0.5, False, date(2026, 12, 20)), ("OU", 0.8, 0.8, 0.5, True, date(2026, 12, 20))]
    assert exp_e11.load(db, since=SIGNED, until=KICK) == []
    db.execute("INSERT INTO analytics.fixture_validation (fixture_id, state, rule_version, validated_at) VALUES (%s, 'QUARANTINED', 'test', now())", (fid,))
    assert exp_e11.load(db, since=SIGNED, until=KICK + WEEK) == [], "a match the validation set apart"


def test_e9_reads_the_signals_of_the_last_review_of_the_rules(db: psycopg.Connection[Any], seed: Seed) -> None:
    selection(db, seed, line="0.5", kickoff=DAY1, review=DAY1 - timedelta(hours=9), clv=-0.02)
    selection(db, seed, line="1.5", kickoff=DAY1, review=DAY1 - timedelta(hours=9), clv=0.03)
    given = ('{"negative_evidence": [{"code": "rotation_risk"}], "uncertainties": [{"code": "rumour_against"}], "positive_evidence": [{"code": "market_dispersion"}]}')
    db.execute("INSERT INTO ai.pick_reviews (reviewed_at, fixture_id, market_key, selection, line, engine, engine_version, input_hash, decision, confidence, output, mode, status) "
               "VALUES (%s, %s, 'OU', 'Over', 0.5, 'rules', 'review-v2', repeat('c', 64), 'REJECT', 0.5, %s, 'shadow', 'ok'), (%s, %s, 'OU', 'Over', 0.5, 'combined', 'review-v2', "
               "repeat('d', 64), 'DOWNGRADE', 0.5, '{}', 'shadow', 'ok')", (DAY1 - timedelta(hours=2), seed.fixture_id, given, DAY1 - timedelta(hours=2), seed.fixture_id))
    found = exp_e9.load(db, since=SIGNED, until=FAR)
    assert [(s.clv, sorted(s.signals), s.decision, s.result, s.odds) for s in found] == [(-0.02, ["rotation_risk", "rumour_against"], "DOWNGRADE", "win", 2.0), (0.03, [], None, "win", 2.0)]
    values, days = exp_e9.differences(found, "rotation_risk")
    assert values == pytest.approx([-0.05]) and days == [date(2026, 12, 17)]
    assert exp_e9.load(db, since=SIGNED, until=DAY1) == []
