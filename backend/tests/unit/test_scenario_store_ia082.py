"""The shadow side of the scenarios engine (IA-082): the switch is off by default (and anything unknown is off), the goal model of the first
version is fitted only on results known three hours after kick-off inside the spec's window and leaves a team it does not know without a
distribution, a club new to a league comes from above or from below it (IA-696), the input hash changes with any input, the comparison with stakes-v5 says what it contradicts, and migration 0147 adds
one append-only table and nothing else. The database side is exercised in ``tests/integration/test_migration_0147_scenario_readings.py``."""

from __future__ import annotations

import contextlib
import importlib.util
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import numpy as np
import pytest

from fbi.competitions import rules as rl
from fbi.competitions import scenario_compare as cmp
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.competitions import season_strengths as ss
from fbi.competitions.season_tables import load_decisions

ROOT = Path(__file__).resolve().parents[2]
AT = datetime(2026, 11, 16, 12, tzinfo=UTC)
SPEC = store.GoalSpec(0.002, 1.0, 730)


@pytest.mark.parametrize(("value", "expected"), [(None, "off"), ("", "off"), ("shadow", "shadow"), (" SHADOW ", "shadow"),
                                                 ("on", "off"), ("1", "off")])
def test_the_switch_is_off_unless_it_says_shadow(monkeypatch: pytest.MonkeyPatch, value: str | None, expected: str) -> None:
    if value is None:
        monkeypatch.delenv(store.SWITCH, raising=False)
    else:
        monkeypatch.setenv(store.SWITCH, value)
    assert store.mode() == expected


def test_the_shadow_step_does_nothing_with_the_switch_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(store.SWITCH, raising=False)

    class Boom:
        def cursor(self, *_a: Any, **_k: Any) -> Any:
            raise AssertionError("the database is not touched with the switch off")

    assert store.run_shadow(Boom(), at=AT) == {"skipped": "switch_off"}  # type: ignore[arg-type]


def _history(n_rounds: int = 12) -> list[store.Played]:
    rng = np.random.default_rng(1)
    teams = list(range(1, 11))
    out: list[store.Played] = []
    day = AT - timedelta(days=400)
    for _ in range(n_rounds):
        for h in teams:
            for a in teams:
                if h != a and rng.random() < 0.2:
                    out.append(store.Played(day, h, a, int(rng.poisson(1.5)), int(rng.poisson(1.1))))
                    day += timedelta(hours=7)
    return out


def test_the_model_is_fitted_on_what_was_known_and_gives_a_distribution_per_match() -> None:
    history = _history()
    late = store.Played(AT - timedelta(hours=1), 1, 2, 9, 0)  # kicked off an hour ago: not known yet
    old = store.Played(AT - timedelta(days=800), 1, 2, 9, 0)  # outside the window
    targets = [store.Target(1, 1, 2), store.Target(2, 3, 99)]
    scores, info = store.fit_scores([*history, late, old], targets, at=AT, spec=SPEC)
    assert info["n_train"] == len(history)
    assert info["model"] == "dixon_coles" and info["spec"] == "xi=0.002,penalty=1,window=730d"
    assert set(scores) == {1} and info["uncovered"] == {"2": "a team has no result in the training window"}
    m = scores[1]
    assert m.shape[0] == m.shape[1] and math.isclose(float(m.sum()), 1.0, rel_tol=1e-3) and (m >= 0).all()


def test_too_little_history_gives_no_distribution() -> None:
    scores, info = store.fit_scores(_history(1)[:20], [store.Target(1, 1, 2)], at=AT, spec=SPEC)
    assert scores == {} and "fewer than" in info["error"]


def test_the_input_hash_changes_with_any_input() -> None:
    answer = rl.rules_for(39, 2025)
    fx = [sc.Fixture(1, "Regular Season - 1", 1, 2, 1, 0), sc.Fixture(2, "Regular Season - 2", 2, 1)]
    base = store.input_hash(answer, fx, {}, {"model": "dixon_coles"}, sims=100, seed=1, focus=[2])
    assert base == store.input_hash(answer, list(reversed(fx)), {}, {"model": "dixon_coles"}, sims=100, seed=1, focus=[2])
    changed = [
        store.input_hash(answer, [fx[0], sc.Fixture(2, "Regular Season - 2", 2, 1, 0, 0)], {}, {"model": "dixon_coles"},
                         sims=100, seed=1, focus=[2]),
        store.input_hash(answer, fx, {"T": [sc.ProviderRow(1, 3, 1)]}, {"model": "dixon_coles"}, sims=100, seed=1, focus=[2]),
        store.input_hash(answer, fx, {}, {"model": "dixon_coles", "n_train": 5}, sims=100, seed=1, focus=[2]),
        store.input_hash(answer, fx, {}, {"model": "dixon_coles"}, sims=200, seed=1, focus=[2]),
        store.input_hash(answer, fx, {}, {"model": "dixon_coles"}, sims=100, seed=2, focus=[2]),
        store.input_hash(answer, fx, {}, {"model": "dixon_coles"}, sims=100, seed=1, focus=[]),
    ]
    assert base not in changed and len(set(changed)) == len(changed)


def _season(monkeypatch: pytest.MonkeyPatch, *, results: int = 200) -> None:
    """Croatia's league 2026/27, ten clubs four times against each other, with its last round to play, read from no database."""
    fixtures: list[sc.Fixture] = []
    for rnd in range(36):
        order = [1, *(2 + (k + rnd) % 9 for k in range(9))]
        for i in range(5):
            h, a = order[i], order[9 - i]
            h, a = (h, a) if (rnd // 9 + i) % 2 == 0 else (a, h)
            n = len(fixtures) + 1
            fixtures.append(sc.Fixture(n, f"Regular Season - {rnd + 1}", h, a, *((n * 7 % 4, n * 5 % 3) if rnd < 35 else ())))
    kickoffs = {f.id: AT + timedelta(days=-7 if f.played else 3) for f in fixtures}
    monkeypatch.setattr(store, "season_inputs", lambda *_, **__: store.SeasonInputs(77, 5, fixtures, kickoffs, {}, "men"))
    late = store.Played(AT - timedelta(hours=1), 1, 2, 9, 0)
    monkeypatch.setattr(store, "history", lambda *_, **__: store.History((*_history()[:results], late), frozenset(range(1, 10))))
    monkeypatch.setattr(store, "arrivals", lambda *_, **__: {10: ss.Arrival.FROM_BELOW})
    monkeypatch.setattr(store, "sanctions", lambda *_: {"season.league": {3: -4}})


@pytest.mark.parametrize(("results", "simulate"), [(200, True), (50, True), (200, False)])
def test_the_hash_is_known_before_anything_is_computed(monkeypatch: pytest.MonkeyPatch, results: int, simulate: bool) -> None:
    """IA-501: the hash of what is read is the one the reading had when it was taken after the fit."""
    _season(monkeypatch, results=results)
    prepared = store.prepare(None, 210, 2026, at=AT, sims=20, simulate=simulate)  # type: ignore[arg-type]
    assert prepared is not None and len(prepared.focus) == 5
    reading = store.compute(prepared)
    assert (reading["model"]["model"], reading["competition_season_id"]) == (ss.VERSION if simulate else None, 77)
    assert ("error" in reading["model"]) == (simulate and results < ss.MIN_TRAIN), "a league with few results is read and not played out"
    if simulate:  # IA-696: who is new is part of what the strengths are made of; the match of an hour ago is not known yet
        assert reading["model"]["n_train"] == results and reading["model"]["new"] == {"10": "from_below"}
        [table] = reading["outlook"]["content"]["tables"] or [None]
        assert (table is None) == (results < ss.MIN_TRAIN) and (table is None or (table["left"], len(table["teams"])) == (5, 10))
    else:
        assert "outlook" not in reading
    assert reading["input_hash"] == prepared.hash == store.input_hash(
        prepared.answer, prepared.inputs.fixtures, {}, reading["model"], sims=20, seed=sc.DEFAULT_SEED, focus=prepared.focus,
        docked=prepared.docked)
    assert reading["input_hash"] == store.read_season(None, 210, 2026, at=AT, sims=20, simulate=simulate)["input_hash"]  # type: ignore[arg-type, index]


def test_a_club_new_to_a_league_comes_from_above_from_below_or_it_is_not_known() -> None:
    """IA-696: by the division of the newest league of the ladder it played in. Nobody comes from above a first division."""
    ladder = {39: 1, 40: 2, 41: 3, 140: 1}
    last = [AT - timedelta(days=n) for n in (60, 61, 300)]
    assert store.came_from(2, [(last[0], 39)], ladder) is ss.Arrival.FROM_ABOVE
    assert store.came_from(2, [(last[0], 41)], ladder) is ss.Arrival.FROM_BELOW
    assert store.came_from(2, [(last[2], 41), (last[1], 39)], ladder) is ss.Arrival.FROM_ABOVE, "the newest one"
    assert store.came_from(2, [], ladder) is ss.Arrival.UNKNOWN and store.came_from(None, [(last[0], 39)], ladder) is ss.Arrival.UNKNOWN
    assert store.came_from(1, [], ladder) is ss.Arrival.FROM_BELOW
    assert store.came_from(1, [(last[0], 140)], ladder) is ss.Arrival.FROM_BELOW, "another first division says nothing"


class _Conn:
    """A connection that only opens the transaction of a season."""

    def transaction(self) -> contextlib.AbstractContextManager[None]:
        return contextlib.nullcontext()


def test_a_season_whose_inputs_did_not_change_is_not_computed(monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-501: 86 of the 109 seasons of 22-dec-2026 were proved again to find that nothing had changed."""
    _season(monkeypatch)
    monkeypatch.setenv(store.SWITCH, "shadow")
    monkeypatch.setattr(store, "live_seasons", lambda *_: [(210, 2026)])
    kept: list[str] = []
    monkeypatch.setattr(store, "newest_hash", lambda *_: kept[-1] if kept else None)
    monkeypatch.setattr(store, "write", lambda _, reading, **__: kept.append(reading["input_hash"]))
    monkeypatch.setattr(store, "last_word", lambda *_, **__: {"seasons": 0, "errors": []})
    first = store.run_shadow(_Conn(), at=AT, sims=20)  # type: ignore[arg-type]
    assert (first["seasons"], first["written"], first["unchanged"], first["errors"]) == (1, 1, 0, [])

    def never(_: store.Prepared) -> dict[str, Any]:
        raise AssertionError("computed again")

    monkeypatch.setattr(store, "compute", never)
    again = store.run_shadow(_Conn(), at=AT, sims=20)  # type: ignore[arg-type]
    assert (again["seasons"], again["written"], again["unchanged"], again["errors"], len(kept)) == (1, 0, 1, [], 1)
    # IA-699: a season that is over and cannot be worked out is a failure of the step like any other
    monkeypatch.setattr(store, "last_word", lambda *_, **__: {"seasons": 1, "written": 0, "errors": ["210/2025: ValueError: x"]})
    failed = store.run_shadow(_Conn(), at=AT, sims=20)  # type: ignore[arg-type]
    assert (failed["errors"], failed["ended"]) == (["210/2025: ValueError: x"], {"seasons": 1, "written": 0})


# ── against stakes-v5 ─────────────────────────────────────────────────────────────────────────────────────────────────────────────


def _reading(objectives: list[dict[str, Any]], *, fact: bool = False, gaps: tuple[str, ...] = ()) -> dict[str, Any]:
    rows = [{"objetivo": o["objetivo"], "zona": o["zona"], "estado": o["estado"], "condicional": o.get("condicional", False),
             "probabilidad": o.get("probabilidad"), "decidido": {"demostrado": o["estado"] != "abierto" and not o.get("condicional")}}
            for o in objectives]
    return {"status": "ok", "rules": {"gaps": [{"topic": g} for g in gaps]}, "tables": [{"key": "t", "teams": [{"team": 7, "objetivos": rows}]}],
            "teams": {"7": {"demostrado": fact, "motivos": [] if fact else ["hueco_reglamento:continental"]}}}


def test_the_sanctions_read_in_the_decisions_reach_the_tables_by_our_team_id() -> None:
    """IA-492: Crystal Palace women, three points off since 23 November 2026 (decisions/2026.yaml of league 44)."""

    class Cursor:
        def __enter__(self) -> Cursor:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def execute(self, _sql: str, params: dict[str, object]) -> None:
            assert params == {"cs": 9, "teams": [15409]}

        def fetchall(self) -> list[tuple[int, int]]:
            return [(15409, 77)]

    class Connection:
        def cursor(self, **_: object) -> Cursor:
            return Cursor()

    conn = cast(Any, Connection())
    decided = min(a.decided_on for a in load_decisions(44)[2026].adjustments)
    after = datetime(decided.year, decided.month, decided.day, 12, tzinfo=UTC)
    assert store.sanctions(conn, 44, 2026, 9, after) == {"season.league": {77: -3}}
    assert store.sanctions(conn, 44, 2026, 9, after - timedelta(days=1)) == {}, "not known yet on the eve"
    assert store.sanctions(conn, 39, 2026, 9, after) == {}
    answer = rl.rules_for(44, 2026)
    plain = store.input_hash(answer, [], {}, {}, sims=1, seed=1, focus=())
    assert plain == store.input_hash(answer, [], {}, {}, sims=1, seed=1, focus=(), docked={})
    assert plain != store.input_hash(answer, [], {}, {}, sims=1, seed=1, focus=(), docked={"season.league": {77: -3}})


def test_only_a_table_still_being_played_needs_the_goal_model() -> None:
    """IA-492: a cup has no table to simulate, and fitting the model on the clubs of an FA Cup took minutes."""
    cup = [sc.Fixture(1, "1st Round Qualifying", 1, 2, 1, 0), sc.Fixture(2, "2nd Round Qualifying", 1, 3)]
    assert sc.to_simulate(rl.rules_for(45, 2026), cup) == {}
    clubs = range(1, 21)
    pairs = [(h, a) for h in clubs for a in clubs if h != a]
    league = [sc.Fixture(i, "Regular Season - 1", h, a, *((1, 0) if i < 370 else ())) for i, (h, a) in enumerate(pairs, start=1)]
    assert set(sc.to_simulate(rl.rules_for(39, 2026), league)) == set(range(370, 381))
    short = sc.to_simulate(rl.rules_for(39, 2026), league[:-1])
    [unlisted] = [m.fixture for i, m in short.items() if i < 0]
    assert len(short) == 11 and (unlisted.home, unlisted.away) == pairs[-1], "IA-696: a match missing from the calendar follows from the rest"
    assert sc.to_simulate(rl.rules_for(281, 2026), league) == {}


def test_settled_against_an_open_objective_is_a_contradiction() -> None:
    reading = _reading([{"objetivo": "clasificacion", "zona": "next_phase", "estado": "abierto", "probabilidad": 0.5}])
    out = cmp.compare_side({"pressure": "settled", "settled": True, "rule": "stakes-v5"}, reading, 7)
    assert out["contradice"] and out["contradicciones"][0]["tipo"] == "cerrado_pero_abierto"


def test_settled_with_only_a_conditional_zone_open_or_nothing_proved_is_said_apart() -> None:
    conditional = _reading([{"objetivo": "plaza_continental", "zona": "continental", "estado": "abierto", "condicional": True}])
    out = cmp.compare_side({"pressure": "settled"}, conditional, 7)
    assert not out["contradice"] and out["contradicciones"][0]["tipo"] == "cerrado_pero_condicional"
    decided = _reading([{"objetivo": "titulo", "zona": "champion", "estado": "descartado"}])
    out = cmp.compare_side({"pressure": "settled"}, decided, 7)
    assert not out["contradice"] and out["contradicciones"][0]["tipo"] == "cerrado_no_demostrable"
    proved = _reading([{"objetivo": "titulo", "zona": "champion", "estado": "descartado"}], fact=True)
    assert cmp.compare_side({"pressure": "settled"}, proved, 7)["contradicciones"] == []


def test_pressure_on_a_decided_zone_and_a_zone_the_rules_do_not_have() -> None:
    reading = _reading([{"objetivo": "evitar_descenso", "zona": "relegation", "estado": "conseguido"}])
    out = cmp.compare_side({"pressure": "relegation"}, reading, 7)
    assert out["contradicciones"][0]["tipo"] == "presion_sobre_decidido"
    out = cmp.compare_side({"pressure": "promotion"}, reading, 7)
    assert out["contradicciones"][0]["tipo"] == "zona_inexistente"
    gapped = _reading([{"objetivo": "evitar_descenso", "zona": "relegation", "estado": "abierto"}], gaps=("continental",))
    out = cmp.compare_side({"pressure": "europe"}, gapped, 7)
    assert out["contradicciones"][0]["tipo"] == "no_verificable" and not out["contradice"]


def test_nothing_to_compare_without_stakes_or_rules() -> None:
    assert cmp.compare_side(None, _reading([]), 7)["status"] == "sin_stakes"
    assert cmp.compare_side({"pressure": "settled"}, {"status": sc.NOT_CODED}, 7)["contradicciones"] == []


# ── migration 0147 ────────────────────────────────────────────────────────────────────────────────────────────────────────────────


MIGRATION = ROOT / "migrations" / "versions" / "0147_scenario_readings.py"


def load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0147", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Recorder:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, sql: str) -> None:
        self.statements.append(sql)


def render(direction: str) -> list[str]:
    module = load_migration()
    recorder = Recorder()
    vars(module)["op"] = recorder
    getattr(module, direction)()
    return recorder.statements


def test_0147_chains_on_the_rules_migration() -> None:
    m = load_migration()
    assert (m.revision, m.down_revision) == ("0147", "0146")


def test_0147_creates_one_append_only_table_and_writes_no_row() -> None:
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = "\n".join(statements)
    assert sql.count("CREATE TABLE") == 1 and "CREATE TABLE intel.scenario_readings" in sql
    assert "BEFORE UPDATE OR DELETE ON intel.scenario_readings" in sql and "EXECUTE FUNCTION ai.refuse_change()" in sql
    assert f"'{sc.NOT_CODED}'" in sql
    for verb in ("INSERT", "UPDATE intel.", "DELETE FROM", "TRUNCATE", "ALTER TABLE"):
        assert verb not in sql


def test_0147_downgrade_drops_only_what_it_created() -> None:
    assert render("downgrade") == ["SET LOCAL lock_timeout = '10s'", "DROP TABLE IF EXISTS intel.scenario_readings"]
