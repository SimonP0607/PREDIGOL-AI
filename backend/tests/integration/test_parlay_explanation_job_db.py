"""The job that keeps the explanation of a parlay before its first match, against a real database (``parlay-explanation-job-v1``, migration 0190):
one row per parlay, built before the first match, never rewritten, nothing with the switch off."""

from __future__ import annotations

from datetime import UTC, datetime

import psycopg
import pytest

from fbi.chronicle import parlay_explanation_job as job
from tests.integration.helpers import scalar
from tests.integration.test_pick_states import World, stored_parlay
from tests.integration.test_pick_states import world as world

SHADOW = {"decision": None, "enforced": False, "mode": "shadow"}


def kept(world: World) -> int:
    return int(scalar(world.db.execute("SELECT count(*) FROM ai.parlay_explanations")))


def test_with_the_switch_off_nothing_is_kept(world: World) -> None:
    stored_parlay(world, "daily", {"S": SHADOW, "D": SHADOW})
    r = job.run(world.db, at=datetime.now(UTC), mode_word="off")
    assert r.mode == "off" and r.seen == 0 and kept(world) == 0


def test_a_ready_parlay_is_kept_once_before_its_first_match_with_its_selections(world: World) -> None:
    stored_parlay(world, "daily", {"S": SHADOW, "D": SHADOW})
    r = job.run(world.db, at=datetime.now(UTC), mode_word="shadow", code_version="test")
    assert r.seen == r.kept == 1 and r.failed == 0, r
    row = world.db.execute(
        "SELECT parlay_id, kind, source, ready_at, built_at, first_kickoff_at, version, verdict, n_legs, one_in, legs, explanation "
        "FROM ai.parlay_explanations").fetchone()
    assert row is not None
    (parlay_id, kind, source, ready, built, first, version, verdict, n, one_in, legs, explanation) = row
    assert kind == "daily" and source == "qualified" and n == 2 and len(legs) == 2
    assert ready <= built < first and version == "parlay-explanation-v1"
    assert verdict == explanation["verdict"] and explanation["parlay_id"] == parlay_id and one_in == explanation["one_in"]
    assert [leg["pick_id"] for leg in legs] == [world.picks["S"], world.picks["D"]]
    assert {"leg_no", "fixture_id", "market_key", "selection", "odds", "p_low", "kickoff_at", "pick_verdict"} <= set(legs[0])


def test_a_kept_parlay_is_never_rebuilt_and_the_row_cannot_be_changed(world: World) -> None:
    stored_parlay(world, "daily", {"S": SHADOW, "D": SHADOW})
    job.run(world.db, at=datetime.now(UTC), mode_word="shadow")
    again = job.run(world.db, at=datetime.now(UTC), mode_word="shadow")
    assert again.seen == 0 and again.kept == 0 and kept(world) == 1
    with pytest.raises(psycopg.errors.Error):
        world.db.execute("UPDATE ai.parlay_explanations SET verdict = 'combinable'")


def test_a_parlay_with_a_match_already_started_is_not_taken(world: World) -> None:
    stored_parlay(world, "daily", {"K": SHADOW, "D": SHADOW})
    r = job.run(world.db, at=datetime(2031, 6, 16, 12, 0, tzinfo=UTC), mode_word="shadow")
    assert r.seen == 0 and kept(world) == 0, "K kicked off an hour before that moment"


def test_the_table_refuses_a_row_built_after_the_first_match(world: World) -> None:
    stored_parlay(world, "daily", {"S": SHADOW, "D": SHADOW})
    pid = scalar(world.db.execute("SELECT id FROM picks.parlays"))
    with pytest.raises(psycopg.errors.CheckViolation):
        world.db.execute(
            "INSERT INTO ai.parlay_explanations (parlay_id, kind, source, ready_at, built_at, first_kickoff_at, version, verdict, n_legs, legs, explanation) "
            "VALUES (%s, 'daily', 'qualified', now() - interval '3 hours', now(), now() - interval '1 hour', 'parlay-explanation-v1', 'combinable', 2, '[]', '{}')",
            (pid,))
