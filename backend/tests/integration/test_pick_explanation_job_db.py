"""The job that keeps the explanation of a pick before kick-off, against a real database (``pick-explanation-job-v1``, migration 0188): one row per
pick, built before the match, never rewritten, nothing with the switch off."""

from __future__ import annotations

from datetime import UTC, datetime

import psycopg
import pytest

from fbi.chronicle import pick_explanation_job as job
from tests.integration.helpers import scalar
from tests.integration.test_pick_states import World, stored_parlay
from tests.integration.test_pick_states import world as world

SHADOW = {"decision": None, "enforced": False, "mode": "shadow"}


def parlay(world: World) -> None:
    stored_parlay(world, "daily", {"S": SHADOW, "D": SHADOW})


def kept(world: World) -> int:
    return int(scalar(world.db.execute("SELECT count(*) FROM ai.pick_explanations")))


def test_with_the_switch_off_nothing_is_kept(world: World) -> None:
    parlay(world)
    r = job.run(world.db, at=datetime.now(UTC), mode_word="off")
    assert r.mode == "off" and r.seen == 0 and kept(world) == 0


def test_each_pick_of_the_parlay_is_kept_once_before_its_match_with_the_basic_chronicle(world: World) -> None:
    parlay(world)
    r = job.run(world.db, at=datetime.now(UTC), mode_word="shadow", code_version="test")
    assert r.seen == r.kept == r.not_rebuildable and r.failed == 0 and r.seen >= 2, r
    rows = world.db.execute("SELECT pick_id, verdict, rebuildable, built_at, kickoff_at, decided_at, explanation, basic, version, basic_version "
                            "FROM ai.pick_explanations ORDER BY pick_id").fetchall()
    ids = [row[0] for row in rows]
    assert world.picks["S"] in ids, "S is a shadow pick, kept because it entered a parlay"
    assert world.picks["D"] in ids, "D is qualified"
    for pick_id, verdict, rebuildable, built, kickoff, decided, explanation, basic, version, basic_version in rows:
        assert built < kickoff and decided <= built
        assert verdict == explanation["verdict"] and explanation["pick_id"] == pick_id and rebuildable is False, "a world with no statistics"
        assert version == "pick-explanation-v1" and basic_version == "basic-chronicle-v1"
        assert set(basic) == {"es", "en", "hash"} and len(basic["es"]["sections"]) == 11


def test_a_kept_pick_is_never_rebuilt_and_the_row_cannot_be_changed(world: World) -> None:
    parlay(world)
    job.run(world.db, at=datetime.now(UTC), mode_word="shadow")
    first = kept(world)
    again = job.run(world.db, at=datetime.now(UTC), mode_word="shadow")
    assert again.seen == 0 and again.kept == 0 and kept(world) == first > 0
    with pytest.raises(psycopg.errors.Error):
        world.db.execute("UPDATE ai.pick_explanations SET verdict = 'explicable'")


def test_a_pick_of_a_match_that_already_started_is_not_taken(world: World) -> None:
    stored_parlay(world, "daily", {"K": SHADOW, "D": SHADOW})
    job.run(world.db, at=datetime(2031, 6, 16, 12, 0, tzinfo=UTC), mode_word="shadow")
    ids = {row[0] for row in world.db.execute("SELECT pick_id FROM ai.pick_explanations").fetchall()}
    assert world.picks["K"] not in ids, "K kicked off an hour before that moment"
    assert world.picks["D"] in ids


def test_a_pick_outside_a_parlay_that_is_not_qualified_is_not_taken(world: World) -> None:
    r = job.run(world.db, at=datetime.now(UTC), mode_word="shadow")
    ids = {row[0] for row in world.db.execute("SELECT pick_id FROM ai.pick_explanations").fetchall()}
    assert world.picks["S"] not in ids, "S is a shadow pick that is in no parlay"
    assert world.picks["D"] in ids and r.failed == 0
