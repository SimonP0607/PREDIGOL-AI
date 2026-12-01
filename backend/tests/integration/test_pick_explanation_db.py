"""The explanation of a pick against a real database (``pick-explanation-inputs-v1``): the pick is read as it was stored, the plan is built
as of the pick's own moment, the reviews are the pick's, a kick-off change observed after it was chosen is counted, and the whole thing
runs in a read-only transaction and writes nothing."""

from __future__ import annotations

from datetime import timedelta

import psycopg
from scripts import ia_pick_explanations as script

from fbi.chronicle import parlay_explanation as px
from fbi.chronicle import parlay_explanation_inputs as parlay_inputs
from fbi.chronicle import pick_explanation as pe
from fbi.chronicle import pick_explanation_inputs as inputs
from tests.integration.helpers import scalar
from tests.integration.test_pick_states import World, stored_parlay
from tests.integration.test_pick_states import world as world


def row(world: World, name: str) -> dict[str, object]:
    cur = world.db.cursor(row_factory=psycopg.rows.dict_row)
    cur.execute(inputs.PICK_SQL, {"id": world.picks[name]})
    got = cur.fetchone()
    assert got is not None
    return got


def test_the_pick_is_read_as_it_was_stored(world: World) -> None:
    pick = inputs.pick_of(row(world, "D"))
    assert pick.pick_id == world.picks["D"] and pick.fixture_id == world.fixtures["D"]
    assert pick.odds > 1 and pick.decided_at is not None


def test_the_explanation_is_built_as_of_the_picks_moment_and_says_what_it_cannot(world: World) -> None:
    got = inputs.explain(world.db, world.picks["D"])
    assert got is not None
    explanation, loaded = got
    assert loaded.plan.at == loaded.pick.decided_at, "the plan is the one of the moment of the pick, never of now"
    assert tuple(p.code for p in explanation.parts) == pe.PARTS and explanation.verdict in pe.VERDICTS
    assert explanation.verdict == pe.SIN_RESPALDO, "a world with no statistics has nothing in favour of the selection, and says so"
    assert "no se inventa" in explanation.part("fundamento").statements[0].es


def test_a_kickoff_change_after_the_pick_is_counted_and_goes_to_the_audit(world: World) -> None:
    decided = scalar(world.db.execute("SELECT created_at FROM picks.picks WHERE id = %s", (world.picks["D"],)))
    kickoff = scalar(world.db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (world.fixtures["D"],)))
    for when in (decided - timedelta(minutes=5), decided + timedelta(minutes=5)):
        world.db.execute("INSERT INTO core.fixture_kickoff_changes (fixture_id, observed_at, before_kickoff, after_kickoff, payload_hash) "
                         "VALUES (%s, %s, %s, %s, %s)", (world.fixtures["D"], when, kickoff, kickoff + timedelta(hours=1), f"h{when.timestamp()}"))
    got = inputs.explain(world.db, world.picks["D"])
    assert got is not None
    explanation, loaded = got
    assert loaded.kickoff_changes == 1, "only the one observed after the pick was chosen"
    assert "cambio_de_horario" in explanation.codes("auditoria") and "cambio_de_horario" not in explanation.codes("fundamento")


def test_a_pick_that_does_not_exist_has_no_explanation(world: World) -> None:
    assert inputs.explain(world.db, 987_654_321) is None


def test_the_sample_takes_the_picks_of_the_parlays_and_counts_every_verdict(world: World) -> None:
    stored_parlay(world, "daily", {"D": {"decision": None, "enforced": False, "mode": "shadow"},
                                   "E": {"decision": None, "enforced": False, "mode": "shadow"}})
    out = script.sample(world.db, days=30, limit=10)
    assert out["version"] == pe.VERSION and out["picks"] == 2
    assert sum(out["verdicts"].values()) == out["picks"]
    text = script.render(out)
    assert "Explicaciones de picks" in text
    assert out["not_rebuildable"] == out["picks"], "a world with no statistics documents rebuilds nothing, and says so"
    assert "No reconstruibles" in text and "(no reconstruible)" in text
    assert script.render_one(out["rows"][0]) if out["rows"] else True


def test_a_stored_parlay_is_explained_from_its_legs_and_their_picks(world: World) -> None:
    stored_parlay(world, "daily", {"D": {"decision": None, "enforced": False, "mode": "shadow"},
                                   "E": {"decision": None, "enforced": False, "mode": "shadow"}})
    parlay_id = int(scalar(world.db.execute("SELECT max(id) FROM picks.parlays")))
    got = parlay_inputs.explain(world.db, parlay_id)
    assert got is not None
    explanation, loaded = got
    assert tuple(c.code for c in explanation.checks) == px.CHECKS and sorted(loaded.picks) == [1, 2]
    assert explanation.check("selecciones_explicables").state == px.NO_CUMPLE, "a world with no statistics backs no selection"
    out = script.parlay(world.db, parlay_id)
    assert out["parlay"]["parlay_id"] == parlay_id and set(out["picks"]) == {"1", "2"}
    assert "Parlay" in script.render_parlay(out)
    assert parlay_inputs.explain(world.db, 987_654_321) is None
