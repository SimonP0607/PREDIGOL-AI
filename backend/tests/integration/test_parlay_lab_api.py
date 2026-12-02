"""IA-258: the parlay laboratory (IA-257) read in the Admin Console. Reading only; SUPER_ADMIN only; every view says its sample and what is exploratory."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.parlaylab import generator as g
from fbi.picks import parlay_lab_job as job
from fbi.picks import parlay_lab_store as store
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_pick_states import NOW, World
from tests.integration.test_pick_states import world as world

pytestmark = pytest.mark.integration

BASE = "/api/v1/admin/intelligence/parlay-lab"
BUDGET = g.Budget(max_combos=60, max_pool=50, max_seconds=10)


def client(db: psycopg.Connection[Any], role: str = "SUPER_ADMIN") -> TestClient:
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE, raise_server_exceptions=False)


def draw(world: World) -> job.RunReport:
    return job.run(world.db, at=NOW, mode_word="shadow", budget=BUDGET, code_version="test")


def data(c: TestClient, path: str, **params: Any) -> Any:
    r = c.get(BASE + path, params=params)
    assert r.status_code == 200, (path, r.status_code, r.text[:300])
    return r.json()["data"]


def test_before_anything_is_drawn_every_view_says_sin_dato(world: World) -> None:
    c = client(world.db)
    s = data(c, "/summary")
    assert s["available"] is True and s["no_data"] == "sin dato" and s["reason"] == "aun_no_se_genera_nada" and s["state"]["mode"] == "off"
    assert data(c, "/generation")["waves"] == [] and data(c, "/combos")["items"] == []
    assert data(c, "/results")["evaluation"]["groups"] == [] and data(c, "/calibration")["no_data"] == "sin dato"
    assert data(c, "/health")["waves"]["waves_7d"] == 0


def test_the_summary_counts_what_was_drawn_and_keeps_exploratory_apart(world: World) -> None:
    r = draw(world)
    t = data(client(world.db), "/summary")["totals"]
    assert t["combos"] == r.combos > 0 and t["waves"] == 1 and t["settled"] == 0 and t["pending"] == t["combos"]
    assert t["eligible"] + t["exploratory"] == t["combos"] and t["without_joint_probability"] <= t["exploratory"]


def test_generation_shows_the_wave_with_its_budget_and_strata(world: World) -> None:
    draw(world)
    waves = data(client(world.db), "/generation")["waves"]
    assert len(waves) == 1 and waves[0]["budgets"]["max_combos"] == 60 and sum(waves[0]["by_stratum"].values()) == waves[0]["n_combos"]
    assert waves[0]["stopped_by"] in ("quota", "time")


def test_the_list_filters_and_pages_and_one_combination_is_shown_as_registered(world: World) -> None:
    draw(world)
    c = client(world.db)
    every = data(c, "/combos", limit=200)["items"]
    assert every and all(i["result"] is None for i in every)
    page = data(c, "/combos", limit=3)
    assert len(page["items"]) == 3 and page["next_cursor"] == page["items"][-1]["id"]
    # in this world every match has the same two teams: no combination is independent, so none has a joint probability and none is eligible
    exploratory = data(c, "/combos", eligible="false", limit=200)["items"]
    assert exploratory and len(exploratory) == len(every) and all(i["p_joint"] is None and not i["eligible"] for i in exploratory)
    assert data(c, "/combos", eligible="true")["items"] == []
    assert all(i["n_legs"] == 3 for i in data(c, "/combos", n_legs=3, limit=200)["items"])
    one = data(c, f"/combos/{exploratory[0]['id']}")
    assert one["registered_before_kickoff"] is True and one["reading"] == "sin_conjunta_por_dependencia" and one["settlement"] is None
    assert [x["leg_no"] for x in one["legs"]] == list(range(1, one["combo"]["n_legs"] + 1))
    assert {d["kind"] for d in one["combo"]["dependence"]} == {"shared_team"} and "equipo_repetido" in one["combo"]["exploratory_reasons"]
    assert c.get(BASE + "/combos/999999999").status_code == 404


def test_results_group_with_sample_sizes_and_never_call_a_small_sample_a_finding(world: World) -> None:
    draw(world)
    out = data(client(world.db), "/results")["evaluation"]
    assert out["version"] == "parlay-lab-eval-v1" and out["comparisons"] == len(out["groups"]) > 0
    assert all(x["sample"] == "muestra_insuficiente" and x["settled"] == 0 for x in out["groups"])
    assert {x["key"]["eligible"] for x in out["groups"]} <= {True, False}
    only = data(client(world.db), "/results", by="structure")["evaluation"]
    assert {tuple(x["key"]) for x in only["groups"]} == {("structure",)}


def independent_combo(world: World) -> int:
    """A combination of two matches with distinct teams (the world's own matches share their teams), registered through the real writer."""
    legs = []
    for n, name in enumerate(("A", "B")):
        legs.append(g.PoolLeg(pick_id=world.picks[name], fixture_id=world.fixtures[name], kickoff_at=NOW + timedelta(hours=3 + n), day="2031-06-16",
                              home_team_id=100 + 2 * n, away_team_id=101 + 2 * n, competition_id=1, market_key="1X2", selection="Home", line=Decimal(0),
                              odds=Decimal("2.30"), p_model=Decimal("0.500000"), p_low=Decimal("0.450000"), p_high=Decimal("0.550000"),
                              p_market=Decimal("0.430000"), n_bookmakers=5, price_at=NOW - timedelta(minutes=30)))
    combo = g.build(legs, structure="distinct", stratum="d2:test")
    assert combo.p_joint is not None and combo.eligible
    store.write_wave(world.db, day=NOW.date(), slot=5, at=NOW, window=(NOW, NOW + timedelta(hours=48)), combos=[combo], report=g.WaveReport(pool_size=2),
                     budget=BUDGET, code_version="test")
    row = world.db.execute("SELECT id FROM ai.parlay_lab_combos WHERE combo_key = %s", (combo.key,)).fetchone()
    assert row is not None
    return int(row[0])


def test_a_settled_combination_enters_the_results_and_the_calibration_without_a_conclusion(world: World) -> None:
    combo_id = independent_combo(world)
    later = NOW + timedelta(days=2)
    for (pick,) in world.db.execute("SELECT pick_id FROM ai.parlay_lab_legs WHERE combo_id = %s", (combo_id,)).fetchall():
        world.db.execute("INSERT INTO picks.pick_results (pick_id, result_status, profit_units, settled_at, settlement_basis, rule_version) "
                         "VALUES (%s, 'loss', -1, %s, 'regulation', 'settle-v4') ON CONFLICT (pick_id) DO UPDATE SET result_status = 'loss', "
                         "profit_units = -1, settled_at = %s, settlement_basis = 'regulation', rule_version = 'settle-v4'", (pick, later, later))
    store.settle(world.db, at=later, before=later)
    c = client(world.db)
    res = data(c, "/results")["evaluation"]
    assert res["overall"]["settled"] == 1 and res["overall"]["lost"] == 1 and res["overall"]["sample"] == "muestra_insuficiente"
    assert res["overall"]["p_joint_mean"] == 0.25 and res["overall"]["hit_rate"] == 0.0
    cal = data(c, "/calibration")
    assert cal["n"] == 1 and cal["criterion"]["meets"] is None and cal["criterion"]["reason"] == "muestra_insuficiente"
    assert one_bin(cal)["n"] == 1 and one_bin(cal)["sample"] == "muestra_insuficiente"
    one = data(c, f"/combos/{combo_id}")
    assert one["settlement"]["result"] == "lost" and one["reading"] == "independiente_supuesto" and one["combo"]["eligible"] is True
    assert data(c, "/combos", eligible="true")["items"][0]["id"] == combo_id


def one_bin(cal: dict[str, Any]) -> dict[str, Any]:
    return next(b for b in cal["bins"] if b["n"])


def test_health_reports_resources_and_the_switch(world: World) -> None:
    draw(world)
    h = data(client(world.db), "/health")
    assert h["waves"]["waves_7d"] >= 0 and h["storage"]["total_bytes"] > 0 and h["budgets"]["max_combos"] == 1000 and h["state"]["mode"] == "off"


def test_patterns_experiments_and_learning_say_plainly_nothing_is_registered_before_the_first_run(world: World) -> None:
    c = client(world.db)
    assert data(c, "/patterns")["reason"] == "aun_no_hay_informe_diario" and data(c, "/patterns")["hypotheses"] == []
    assert data(c, "/experiments")["no_data"] == "sin dato" and data(c, "/experiments")["items"] == []
    assert data(c, "/learning")["no_data"] == "sin dato" and data(c, "/learning")["history"] == []


def test_a_reader_cannot_see_any_view_and_nothing_is_written_by_reading(world: World) -> None:
    draw(world)
    before = world.db.execute("SELECT (SELECT count(*) FROM ai.parlay_lab_combos), (SELECT count(*) FROM ai.parlay_lab_settlements)").fetchone()
    for role in ("USER", "ADMIN"):
        assert client(world.db, role).get(BASE + "/summary").status_code == 403
    c = client(world.db)
    for path in ("/summary", "/generation", "/results", "/combos", "/calibration", "/health"):
        data(c, path)
    assert world.db.execute("SELECT (SELECT count(*) FROM ai.parlay_lab_combos), (SELECT count(*) FROM ai.parlay_lab_settlements)").fetchone() == before
