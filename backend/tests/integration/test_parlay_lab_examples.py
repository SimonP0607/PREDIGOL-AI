"""The synthetic examples of the parlay laboratory views (contract ``parlay-lab-read-v1``), kept as JSON beside the owner's guide for the design canvas.

They are not written by hand: each is what the REAL routes answer over a small invented scenario (two matches, four registered combinations, three
settled), with the ids that depend on the database renumbered. A change in any route's shape fails here until the examples are regenerated
(``FBI_UPDATE_EXAMPLES=1``), so the web is never built against a shape the backend no longer has. Labelled synthetic: no figure is real."""

from __future__ import annotations

import json
import os
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fbi.parlaylab import generator as g
from fbi.picks import parlay_lab_report as report
from fbi.picks import parlay_lab_store as store
from tests.integration.test_parlay_lab_api import BASE, BUDGET, client, data
from tests.integration.test_pick_states import NOW, World
from tests.integration.test_pick_states import world as world

pytestmark = pytest.mark.integration

DIR = Path(__file__).resolve().parents[2] / "docs" / "owner" / "ejemplos_laboratorio_parlays"
LABEL = ("SINTÉTICO: datos inventados para el lienzo de diseño; no son combinaciones, partidos, cuotas ni resultados reales. "
         "SYNTHETIC: invented data for the design canvas; not real combinations, matches, odds or results.")
ID_KEYS = {"id", "wave_id", "combo_id", "pick_id", "fixture_id", "next_cursor"}
BYTE_KEYS = {"total_bytes", "combos_bytes", "legs_bytes", "waves_bytes", "settlements_bytes"}


def scenario(world: World) -> list[int]:
    """Four combinations of two matches at different odds (so four different registered combinations), the first three settled: won, lost, lost."""
    ids: list[int] = []
    for n, odds in enumerate(("2.30", "1.90", "2.10", "2.60")):
        legs = [g.PoolLeg(pick_id=world.picks[name], fixture_id=world.fixtures[name], kickoff_at=NOW + timedelta(hours=3 + k), day="2031-06-16",
                          home_team_id=100 + 2 * k, away_team_id=101 + 2 * k, competition_id=1, market_key="1X2", selection="Home", line=Decimal(0),
                          odds=Decimal(odds), p_model=Decimal("0.500000"), p_low=Decimal("0.450000"), p_high=Decimal("0.550000"),
                          p_market=Decimal("0.430000"), n_bookmakers=5, price_at=NOW - timedelta(minutes=30), bookmaker="Casa A", model="dixon_coles")
                for k, name in enumerate(("A", "B"))]
        combo = g.build(legs, structure="distinct", stratum="d2:ejemplo")
        store.write_wave(world.db, day=NOW.date(), slot=n * 6, at=NOW, window=(NOW, NOW + timedelta(hours=48)), combos=[combo],
                         report=g.WaveReport(pool_size=2, pool_used=2, fixtures=2, combos=1), budget=BUDGET, code_version="ejemplo")
        row = world.db.execute("SELECT id FROM ai.parlay_lab_combos WHERE combo_key = %s", (combo.key,)).fetchone()
        assert row is not None
        ids.append(int(row[0]))
    later = NOW + timedelta(days=2)
    for combo_id, status in zip(ids[:3], ("win", "loss", "loss"), strict=True):
        for (pick,) in world.db.execute("SELECT pick_id FROM ai.parlay_lab_legs WHERE combo_id = %s", (combo_id,)).fetchall():
            world.db.execute("INSERT INTO picks.pick_results (pick_id, result_status, profit_units, settled_at, settlement_basis, rule_version) "
                             "VALUES (%s, %s, 1, %s, 'regulation', 'settle-v4') ON CONFLICT (pick_id) DO UPDATE SET result_status = %s, settled_at = %s",
                             (pick, "win" if status == "win" else "loss", later, "win" if status == "win" else "loss", later))
        # the first two combinations decide on the same picks: only the first is settled by this pass if the picks are shared, so settle one at a time
        store.settle(world.db, at=later, before=later, limit=1)
    return ids


def renumber(value: Any, seen: dict[str, dict[Any, int]], key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: renumber(v, seen, k) for k, v in value.items()}
    if isinstance(value, list):
        return [renumber(v, seen, key) for v in value]
    if key in ID_KEYS and isinstance(value, int):
        return seen.setdefault(key if key != "next_cursor" else "id", {}).setdefault(value, len(seen.get(key if key != "next_cursor" else "id", {})) + 1)
    if key in BYTE_KEYS and isinstance(value, int):
        return {"total_bytes": 2_000_000, "combos_bytes": 900_000, "legs_bytes": 1_000_000, "waves_bytes": 8_000, "settlements_bytes": 92_000}[key]
    return value


def views(world: World) -> dict[str, Any]:
    report.run(world.db, at=NOW - timedelta(hours=1), code_version="ejemplo")
    ids = scenario(world)
    report.run(world.db, at=NOW + timedelta(days=1), code_version="ejemplo")
    c = client(world.db)
    seen: dict[str, dict[Any, int]] = {}
    out = {"summary": data(c, "/summary"), "generation": data(c, "/generation"), "results": data(c, "/results"), "combos": data(c, "/combos"),
           "combo": data(c, f"/combos/{ids[0]}"), "calibration": data(c, "/calibration"), "health": data(c, "/health"), "patterns": data(c, "/patterns"),
           "experiments": data(c, "/experiments"), "learning": data(c, "/learning")}
    out["health"]["waves"] = {**out["health"]["waves"], "avg_seconds": 0.0, "max_seconds": 0.0}
    return {name: {"synthetic": True, "label": LABEL, "route": f"GET {BASE.replace('/api/v1', '')}" + ("/" + name if name not in ("combo",) else "/combos/{id}"),
                   "data": renumber(json.loads(json.dumps(body, default=str)), seen)} for name, body in out.items()}


def test_the_examples_are_what_the_real_routes_answer(world: World) -> None:
    made = views(world)
    assert made["results"]["data"]["evaluation"]["overall"]["settled"] >= 1 and made["patterns"]["data"]["available"] is True and made["patterns"]["data"]["hypotheses"]
    for name, body in made.items():
        path = DIR / f"{name}.json"
        text = json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if os.environ.get("FBI_UPDATE_EXAMPLES") == "1":
            DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        assert path.read_text(encoding="utf-8") == text, f"{path.name} drifted: regenerate with FBI_UPDATE_EXAMPLES=1"
        assert body["synthetic"] is True
