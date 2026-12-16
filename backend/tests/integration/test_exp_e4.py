"""IA-234 (RP-9.4, EXP-E4) on a real database: the light count of matches by competition, the population the launcher's gate counts, the run on a database
with no history (nothing is looked at, nothing is declared), the registration by the launcher script, and the rule that the test is looked at once."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from scripts import exp_run

from fbi.families import exp_e4, history
from fbi.families.fit import OUTCOME_KNOWN_AFTER
from fbi.research import exp_conditions, exp_protocol, verdicts
from fbi.research.protocol import fingerprint

from .knowledge_world import KICKOFF
from .test_market_catalogue import w, world  # noqa: F401  (the hand-built world and its ids)

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 20, 12, tzinfo=UTC)
KEYS = ("EXP-E1", "EXP-E2", "EXP-E3", "EXP-E4", "EXP-E6", "EXP-E7", "EXP-E8", "EXP-E9", "EXP-E10", "EXP-E11")


def test_the_count_by_competition_is_the_number_of_matches_the_door_lets_through(db: psycopg.Connection[Any], world: dict[str, int]) -> None:  # noqa: F811
    since, cutoff = KICKOFF - timedelta(days=1), KICKOFF + timedelta(days=30)
    for measure in ("cards_lines_ft", "yellow_ft", "corners_ft", "goals_1h"):
        loaded = history.load(db, measure, since=since, cutoff=cutoff)
        assert loaded and history.counts(db, measure, since=since, cutoff=cutoff) == {c: len(matches) for c, matches in loaded.items()}, measure
    cards = history.counts(db, "cards_lines_ft", since=since, cutoff=cutoff)
    assert sum(cards.values()) == 3, "the match decided in extra time and the two without statistics have no complete count of cards"
    assert history.counts(db, "cards_lines_ft", since=since, cutoff=KICKOFF + OUTCOME_KNOWN_AFTER - timedelta(minutes=1)) == {}, (
        "a match whose result is not known yet is not counted either")


def test_the_population_the_gate_counts_needs_history_in_the_three_years_and_matches_in_the_judging_window(
        db: psycopg.Connection[Any], world: dict[str, int], monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    assert exp_e4.count(db, date(2026, 11, 26)) == 0, "the matches of the hand-built world are of 2034: outside the windows of the experiment"
    monkeypatch.setattr(exp_e4, "JUDGE_UNTIL", KICKOFF + timedelta(days=30))
    monkeypatch.setattr(exp_e4, "JUDGE_FROM", KICKOFF - timedelta(days=1))
    monkeypatch.setattr(exp_e4, "ELIGIBLE_MATCHES", 3)
    monkeypatch.setattr(exp_e4, "MIN_TEST_ROWS", 3)
    assert exp_e4.count(db, date(2026, 11, 26)) == 1, "one competition with three matches with complete cards, the three in the judging window"
    monkeypatch.setattr(exp_e4, "MIN_TEST_ROWS", 4)
    assert exp_e4.count(db, date(2026, 11, 26)) == 0
    monkeypatch.setattr(exp_e4, "MIN_TEST_ROWS", 3)
    monkeypatch.setattr(exp_e4, "ELIGIBLE_MATCHES", 4)
    assert exp_e4.count(db, date(2026, 11, 26)) == 0
    monkeypatch.setattr(exp_e4, "ELIGIBLE_MATCHES", 3)
    monkeypatch.setattr(exp_e4, "JUDGE_FROM", KICKOFF + timedelta(days=1))
    assert exp_e4.count(db, date(2026, 11, 26)) == 0, "history enough, but no match to judge on"


def test_with_no_history_nothing_is_looked_at_and_nothing_is_declared(db: psycopg.Connection[Any], world: dict[str, int]) -> None:  # noqa: F811
    assert set(exp_e4.competition_types(db).values()) <= {"domestic_league", "domestic_cup", "continental", "international"}
    assert exp_e4.competition_types(db), "the types come from the catalogue of competitions"
    judgement, population = exp_e4.run(db, AT)
    assert judgement.verdict == "insuficiente" and judgement.n == 0 and "no se mira la prueba" in judgement.reason
    assert (population["eligible"], population["with_test"], population["test_looked"]) == (0, 0, False)
    assert exp_e4.looked(db) is None


def test_the_experiment_registers_from_the_launcher_script_and_waits_for_its_population(db: psycopg.Connection[Any]) -> None:
    exp_conditions.unregister("EXP-E4")
    try:
        exp_run.load_plugins()
        state = exp_conditions.check(db, "EXP-E4", at=AT, model_code="code")
        assert (state.due, state.code, state.sample, state.required) == (False, "sample", 0, exp_e4.MIN_COMPETITIONS)
        assert "EXP-E4" in "\n".join(exp_run.status_lines(exp_conditions.survey(db, at=AT, model_code="code")))
    finally:
        for key in KEYS:
            exp_conditions.unregister(key)


def test_the_test_is_looked_at_once_a_later_launch_repeats_the_verdict_without_reading_a_match(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    looked_on = AT - timedelta(days=5)
    first = verdicts.record(
        db, "EXP-E4", exp_protocol.Judgement("insuficiente", "la diferencia media queda por debajo de cero con su intervalo, pero solo mejora en 30 de 78", -0.001, -0.002,
                                             -0.0001, 15000),
        claimed_fingerprint=fingerprint(exp_protocol.E4), computed_at=looked_on,
        population={"definition_fingerprint": exp_e4.DEFINITION_FINGERPRINT, "test_looked": True, "spec": "S2", "eligible": 81, "evaluated": 78, "improved": 30,
                    "model_code": "old"})
    seen = exp_e4.looked(db)
    assert seen is not None and seen.id == first.id
    monkeypatch.setattr(history, "load", lambda *a, **k: pytest.fail("no match may be read: the test was already looked at"))
    exp_conditions.register("EXP-E4", count=lambda conn, since: 60, required=exp_e4.MIN_COMPETITIONS, run=exp_e4.run)
    try:
        state = exp_conditions.check(db, "EXP-E4", at=AT, model_code="new")
        assert (state.due, state.code) == (True, "model_code_changed"), "the common condition: an «insufficient» is launched again when the code of the models changes"
        stored = exp_conditions.run(db, "EXP-E4", at=AT, due=state, model_code="new")
        assert (stored.verdict, stored.n, stored.mean, stored.low, stored.high) == ("insuficiente", 15000, -0.001, -0.002, -0.0001), "the same verdict, said again"
        assert stored.population["repeats"] == first.id and stored.population["test_looked"] is True and "sin recalcular" in stored.reason
        assert stored.population["model_code"] == "new" and stored.population["spec"] == "S2"
        after = exp_conditions.check(db, "EXP-E4", at=AT + timedelta(days=40), model_code="new")
        assert (after.due, after.code) == (False, "waiting"), "and it is not due again: the historical test does not grow"
    finally:
        exp_conditions.unregister("EXP-E4")


def test_a_verdict_of_another_definition_or_one_that_never_looked_does_not_count_as_a_look(db: psycopg.Connection[Any]) -> None:
    for population in ({"definition_fingerprint": "0" * 64, "test_looked": True}, {"definition_fingerprint": exp_e4.DEFINITION_FINGERPRINT, "test_looked": False}):
        verdicts.record(db, "EXP-E4", exp_protocol.Judgement("insuficiente", "población: 0 competiciones con partidos de prueba", float("nan"), float("nan"), float("nan"), 0),
                        claimed_fingerprint=fingerprint(exp_protocol.E4), computed_at=AT, population=population)
    assert exp_e4.looked(db) is None
