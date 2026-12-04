"""The parlay laboratory against a real database (``parlay-lab-v1``, migration 0189): off writes nothing; a wave registers combinations as they were,
before their matches, once; a registered row cannot be changed; combinations are settled from final results with their own frozen odds."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import psycopg
import pytest

from fbi.parlaylab import generator as g
from fbi.picks import parlay_lab_job as job
from fbi.picks import parlay_lab_store as store
from tests.integration.helpers import scalar
from tests.integration.test_pick_states import NOW, World
from tests.integration.test_pick_states import world as world

BUDGET = g.Budget(max_combos=60, max_pool=50, max_seconds=10)


def count(w: World, table: str) -> int:
    return int(scalar(w.db.execute(f"SELECT count(*) FROM ai.{table}")))


def test_with_the_switch_off_nothing_is_read_or_written(world: World) -> None:
    r = job.run(world.db, at=NOW, mode_word="off")
    assert r.mode == "off" and r.combos == 0 and count(world, "parlay_lab_waves") == 0


def test_the_pool_holds_the_selections_with_price_and_probability_and_not_the_match_that_started(world: World) -> None:
    pool = store.load_pool(world.db, at=NOW, until=NOW + timedelta(hours=48))
    by_pick = {x.pick_id: x for x in pool}
    assert world.picks["S"] in by_pick, "a shadow pick is part of the laboratory's pool"
    assert world.picks["K"] not in by_pick, "K kicked off an hour before"
    assert all(x.kickoff_at >= NOW + timedelta(minutes=store.MIN_MINUTES_TO_KICKOFF) and x.odds > 1 and 0 < x.p_model < 1 for x in pool)


def test_a_wave_registers_combinations_once_before_their_matches_and_they_cannot_be_changed(world: World) -> None:
    r = job.run(world.db, at=NOW, mode_word="shadow", budget=BUDGET, code_version="test")
    assert r.wave is not None and r.combos > 0 and r.pool >= 5
    assert count(world, "parlay_lab_combos") == r.combos and count(world, "parlay_lab_waves") == 1
    rows = world.db.execute("SELECT c.known_at, c.first_kickoff, c.p_joint_method, c.eligible, c.p_joint FROM ai.parlay_lab_combos c").fetchall()
    assert all(known < first for known, first, *_ in rows)
    assert all((method == "not_computed") == (p is None) for _, _, method, _, p in rows)
    legs = world.db.execute("SELECT count(*), min(leg_no) FROM ai.parlay_lab_legs").fetchone()
    assert legs is not None and legs[0] >= 2 * r.combos and legs[1] == 1
    again = job.run(world.db, at=NOW + timedelta(minutes=30), mode_word="shadow", budget=BUDGET)
    assert again.wave is None and again.combos == 0 and count(world, "parlay_lab_waves") == 1, "the same slot is not drawn twice"
    for table in ("parlay_lab_waves", "parlay_lab_combos", "parlay_lab_legs"):
        with pytest.raises(psycopg.errors.Error):
            world.db.execute(f"UPDATE ai.{table} SET id = id")


def test_a_new_slot_adds_only_combinations_not_yet_registered(world: World) -> None:
    first = job.run(world.db, at=NOW, mode_word="shadow", budget=BUDGET)
    n = count(world, "parlay_lab_combos")
    nxt = job.run(world.db, at=NOW + timedelta(hours=job.SLOT_HOURS), mode_word="shadow", budget=BUDGET)
    keys = world.db.execute("SELECT combo_key, count(*) FROM ai.parlay_lab_combos GROUP BY 1 HAVING count(*) > 1").fetchall()
    assert keys == [] and count(world, "parlay_lab_combos") == n + nxt.combos and first.combos > 0


def test_a_combination_is_settled_from_final_results_with_its_own_frozen_odds(world: World) -> None:
    job.run(world.db, at=NOW, mode_word="shadow", budget=BUDGET)
    combo = world.db.execute("SELECT id, combined_odds, n_legs FROM ai.parlay_lab_combos WHERE n_legs = 2 AND structure = 'distinct' LIMIT 1").fetchone()
    assert combo is not None
    cid, odds, _ = combo
    picks = [int(r[0]) for r in world.db.execute("SELECT pick_id FROM ai.parlay_lab_legs WHERE combo_id = %s ORDER BY leg_no", (cid,)).fetchall()]
    later = NOW + timedelta(days=2)
    pending = store.settle(world.db, at=later, before=later)
    assert pending["settled"] == 0 and pending["waiting"] > 0, "no result yet: nothing is guessed"
    for pick in picks:
        world.db.execute("INSERT INTO picks.pick_results (pick_id, result_status, profit_units, settled_at, settlement_basis, rule_version) "
                         "VALUES (%s, 'win', 1.3, %s, 'regulation', 'settle-v4') ON CONFLICT (pick_id) DO UPDATE SET result_status = 'win', "
                         "profit_units = 1.3, settled_at = %s, settlement_basis = 'regulation', rule_version = 'settle-v4'", (pick, later, later))
    done = store.settle(world.db, at=later, before=later)
    assert done["won"] >= 1
    row = world.db.execute("SELECT result, profit_units, n_won, n_lost, n_void FROM ai.parlay_lab_settlements WHERE combo_id = %s", (cid,)).fetchone()
    assert row is not None and row[0] == "won" and row[1] == Decimal(odds) - 1 and (row[2], row[3], row[4]) == (2, 0, 0)
    assert store.settle(world.db, at=later, before=later)["settled"] == 0, "a settled combination is not settled again"


def test_ia272_the_long_draw_writes_one_to_many_legs_under_its_own_version(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_PARLAY_LAB_LEGS", "shadow")
    r = job.run(world.db, at=NOW, mode_word="shadow", budget=BUDGET, code_version="test")
    assert r.wave is not None and r.combos > 0
    versions = {v for (v,) in world.db.execute("SELECT DISTINCT rule_version FROM ai.parlay_lab_combos")}
    assert versions == {g.VERSION_LONG}
    legs = {n for (n,) in world.db.execute("SELECT DISTINCT n_legs FROM ai.parlay_lab_combos")}
    assert 1 in legs, "the selections alone are the reference"
    assert scalar(world.db.execute("SELECT count(*) FROM ai.parlay_lab_waves WHERE rule_version = %s", (g.VERSION_LONG,))) == 1
