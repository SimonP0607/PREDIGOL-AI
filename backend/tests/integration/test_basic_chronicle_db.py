"""The basic chronicle of a match against a real database (``basic-chronicle-inputs-v1``): read as of a moment, in a read-only transaction,
never filling what is not stored."""

from __future__ import annotations

from datetime import UTC, datetime

from scripts import ia_basic_chronicle as script

from fbi.chronicle import basic_chronicle as bc
from fbi.chronicle import basic_chronicle_inputs as inputs
from tests.integration.test_pick_states import World
from tests.integration.test_pick_states import world as world


def test_a_world_with_no_statistics_says_sin_dato_and_passes_its_own_check(world: World) -> None:
    got = inputs.load(world.db, world.fixtures["D"], at=datetime.now(UTC))
    assert got is not None and got.fixture_id == world.fixtures["D"]
    for lang in bc.LANGS:
        chron = bc.build(got, lang)
        assert bc.check(chron) == [], bc.check(chron)
        told = {s.key for s in chron.sections if not s.empty}
        assert told <= {"alineaciones", "mercado"}, "nothing is told from statistics that are not stored"
        for key in ("ataque", "defensa", "forma", "localia", "goles", "corners", "tarjetas", "calendario", "rival"):
            assert chron.by_key()[key].omitted, f"{key} says why it is empty"


def test_a_match_that_does_not_exist_has_no_chronicle(world: World) -> None:
    assert inputs.load(world.db, 987_654_321, at=datetime.now(UTC)) is None


def test_the_script_runs_on_one_match_and_on_a_sample(world: World) -> None:
    at = datetime.now(UTC)
    one = script.one(world.db, world.fixtures["D"], "es", at)
    assert one["problems"] == [] and one["chronicle"]["version"] == bc.VERSION
    text = script.render(one)
    assert "Control: pasa" in text and "sin dato" in text
    many = script.sample(world.db, days=3650, limit=10, lang="es", at=at)
    assert many["fixtures"] >= 1 and many["failed_the_check"] == []
    assert "Partidos de la muestra" in script.render(many)
