"""IA-727 on a real database: which settled combinations the questions of the laboratory are asked of, which of them could only be won or lost, and that the Monday job asks them with a connection
of its own and keeps what they came to."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from scripts import lab_answers, learning_report

from fbi.chronicle import learning_job as job
from fbi.parlaylab import answers
from fbi.parlaylab.preregistered import PREREGISTERED
from fbi.picks import parlay_lab_report as report
from fbi.picks import parlay_lab_store as store
from tests.integration.test_pick_risks_db_ia724 import (  # noqa: F401  (the fixture)
    one_connection,
)
from tests.integration.test_pick_states import NOW, World
from tests.integration.test_pick_states import world as world

pytestmark = pytest.mark.integration

Leg = tuple[str, str, str]
FAR = datetime(2031, 12, 1, tzinfo=UTC)


def drawn(w: World, n: int, legs: tuple[Leg, ...], *, result: str | None = "lost", void: int = 0, first: datetime = NOW + timedelta(hours=3), known: datetime = NOW) -> int:
    """A combination of the laboratory, and how it ended when ``result`` says it."""
    wave = w.db.execute("INSERT INTO ai.parlay_lab_waves (rule_version, day, slot, generated_at, window_from, window_to, pool_size, pool_used, fixtures, attempts, n_combos, n_eligible, seconds, stopped_by, budgets, by_stratum) "
                        "VALUES ('parlay-lab-v2', %s, 1, %s, %s, %s, 2, 2, 2, 1, 1, 0, 1, 'quota', '{}', '{}') ON CONFLICT (rule_version, day, slot) DO UPDATE SET slot = 1 RETURNING id",
                        (date(2031, 1, 1) + timedelta(days=n), known, known, known + timedelta(hours=48))).fetchone()
    assert wave is not None
    combo = w.db.execute("INSERT INTO ai.parlay_lab_combos (wave_id, rule_version, combo_key, n_legs, structure, scope, band, stratum, combined_odds, p_joint, p_joint_method, eligible, first_kickoff, "
                         "last_kickoff, known_at) VALUES (%s, 'parlay-lab-v2', %s, %s, 'distinct', 'same_day', '2_5_to_5', 'd:test', 4, 0.3, 'product_independent', false, %s, %s, %s) RETURNING id",
                         (wave[0], f"{n:040x}", len(legs), first, first, known)).fetchone()
    assert combo is not None
    for i, (name, market, line) in enumerate(legs, 1):
        w.db.execute("INSERT INTO ai.parlay_lab_legs (combo_id, leg_no, pick_id, fixture_id, kickoff_at, market_key, selection, line, odds, p_model, p_market, known_at) "
                     "VALUES (%s, %s, %s, %s, %s, %s, 'Home', %s, 2, 0.5, 0.45, %s)", (combo[0], i, w.picks[name], w.fixtures[name], first, market, line, known))
    if result is not None:
        w.db.execute("INSERT INTO ai.parlay_lab_settlements (combo_id, result, n_won, n_lost, n_void, profit_units, leg_results, settle_version, known_at) "
                     "VALUES (%s, %s, 1, 1, %s, %s, '[]', 'parlay-lab-settle-v1', %s)", (combo[0], result, void, 3 if result == "won" else -1, first + timedelta(hours=3)))
    return int(combo[0])


def names(w: World) -> tuple[str, str]:
    one, other, *_ = sorted(w.picks)
    return one, other


def test_the_settled_ones_are_read_with_their_day_and_whether_they_could_only_be_won_or_lost(world: World) -> None:
    a, b = names(world)
    whole = drawn(world, 1, ((a, "1X2", "0"), (b, "OU", "2.5")), result="won")
    minus = drawn(world, 2, ((a, "AH", "-1.5"), (b, "BTTS", "0")))
    gives_back = {drawn(world, 3, ((a, "AH", "-1"), (b, "1X2", "0"))), drawn(world, 4, ((a, "OU", "2.25"), (b, "1X2", "0"))), drawn(world, 5, ((a, "1X2", "0"), (b, "1X2", "0")), void=1)}
    drawn(world, 6, ((a, "1X2", "0"), (b, "1X2", "0")), result=None)
    drawn(world, 7, ((a, "1X2", "0"), (b, "1X2", "0")), known=NOW - timedelta(days=2))
    drawn(world, 8, ((a, "1X2", "0"), (b, "1X2", "0")), first=NOW + timedelta(days=5))
    day = (NOW + timedelta(hours=3) - timedelta(hours=5)).date()
    rows = {r["id"]: r for r in store.load_settled(world.db, since=NOW - timedelta(hours=1), until=day)}
    assert set(rows) == {whole, minus, *gives_back} and {i for i, r in rows.items() if r["plain"]} == {whole, minus}
    first = rows[whole]
    assert first["day"] == day and first["fixture_ids"] == sorted((world.fixtures[a], world.fixtures[b])) and sorted(first["markets"]) == ["1X2", "OU"] and first["p_market_joint"] == pytest.approx(0.45**2)


def test_every_question_stands_somewhere_and_one_that_was_answered_stays_as_it_was(world: World) -> None:
    report.run(world.db, at=NOW - timedelta(hours=1), code_version="t")
    a, b = names(world)
    drawn(world, 1, ((a, "1X2", "0"), (b, "OU", "2.5")), result="won")
    look = lab_answers.asked(world.db, NOW + timedelta(days=10), [])
    assert look is not None and [q["key"] for q in look["questions"]] == [str(q["key"]) for q in PREREGISTERED] and {q["state"] for q in look["questions"]} == {"en_marcha"}
    assert (look["version"], look["until"]) == (answers.VERSION, str((NOW + timedelta(days=4) - timedelta(hours=5)).date()))
    assert {(r["by"], r["kind"], r["combinations"], r["enough"]) for r in look["table"]} == {("selecciones", "2", 1, False), ("cuota", "2_5_to_5", 1, False), ("mercado", "1X2", 1, False), ("mercado", "OU", 1, False),
                                                                                             ("dias", "same_day", 1, False)}
    answered = {**look["questions"][0], "state": "sustentada", "group": 201}
    told = lab_answers.asked(world.db, NOW + timedelta(days=17), [{"lab": look}, {"lab": {**look, "questions": [answered, *look["questions"][1:]]}}, {"conclusions": []}])
    assert told is not None and told["questions"][0] == answered and told["questions"][1]["state"] == "en_marcha"


def test_the_monday_job_asks_them_and_keeps_what_they_came_to(world: World, one_connection: psycopg.Connection[Any], capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    assert learning_report.asked(NOW)[0].lab is None, "no question registered: the report says nothing of it"
    report.run(one_connection, at=NOW - timedelta(hours=1), code_version="t")
    measured, failed = learning_report.asked(NOW)
    assert failed == [] and measured.lab is not None and len(measured.lab["questions"]) == 16 and measured.lab["table"] == []
    made = job.make(one_connection, at=NOW, code_version="test", measured=measured)
    assert made.content["lab"] == measured.lab and not [c for c in made.content["conclusions"] if c["key"].startswith("laboratorio")], "nothing was answered: there is nothing to tell"
    assert lab_answers.main([]) == 0
    out = capsys.readouterr().out
    assert "0 combinations settled" in out and out.count(" of 200, in 0 of 28 days") == 16


def test_what_cannot_be_read_of_it_is_named_and_the_report_is_made_all_the_same(one_connection: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    def broken(*_: Any, **__: Any) -> Any:
        raise psycopg.errors.QueryCanceled("too long")

    monkeypatch.setattr(lab_answers, "asked", broken)
    measured, failed = learning_report.asked(NOW)
    assert failed == ["LABORATORIO: QueryCanceled"] and measured.lab is None and "lab" not in job.make(one_connection, at=NOW, code_version="test", measured=measured).content
