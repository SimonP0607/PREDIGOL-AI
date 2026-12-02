"""IA-260 over a real database: the pre-registered hypotheses are registered once and never edited, the daily report is kept once for the day that
ended, and the three views (patterns, experiments, learning) read them without computing anything. Shadow only; nothing else is written."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.parlaylab import patterns as pt
from fbi.parlaylab.preregistered import PREREGISTERED
from fbi.picks import parlay_lab_report as report
from fbi.picks import parlay_lab_store as store
from tests.integration.test_parlay_lab_api import client, data, draw
from tests.integration.test_pick_states import NOW, World
from tests.integration.test_pick_states import world as world

pytestmark = pytest.mark.integration

LATER = NOW + timedelta(days=1)


def count(db: psycopg.Connection[Any], table: str) -> int:
    row = db.execute(f"SELECT count(*) FROM ai.{table}").fetchone()
    assert row is not None
    return int(row[0])


def test_the_hypotheses_are_registered_once_and_never_edited(world: World) -> None:
    first = report.run(world.db, at=NOW - timedelta(hours=1), code_version="t")
    assert first["hypotheses_registered"] == len(PREREGISTERED) and count(world.db, "parlay_lab_hypotheses") == len(PREREGISTERED)
    again = report.run(world.db, at=LATER, code_version="t2")
    assert again["hypotheses_registered"] == 0 and count(world.db, "parlay_lab_hypotheses") == len(PREREGISTERED)
    row = world.db.execute("SELECT registered_at, code_version FROM ai.parlay_lab_hypotheses WHERE key = 'control_mas_selecciones_aciertan_menos'").fetchone()
    assert row == (NOW - timedelta(hours=1), "t"), "the first registration stands"
    with pytest.raises(psycopg.errors.CheckViolation):
        world.db.execute("UPDATE ai.parlay_lab_hypotheses SET direction = 'greater'")
    world.db.rollback()


def test_the_report_of_the_day_that_ended_is_kept_once_with_the_effective_sample(world: World) -> None:
    report.run(world.db, at=NOW - timedelta(hours=1), code_version="t")
    drawn = draw(world)
    assert drawn.combos > 0
    r = report.run(world.db, at=LATER, code_version="t")
    assert r["report_built"] is True and count(world.db, "parlay_lab_reports") == 1
    assert report.run(world.db, at=LATER + timedelta(hours=3), code_version="t")["report_built"] is False, "one report per day, never rewritten"
    row = world.db.execute("SELECT day, payload FROM ai.parlay_lab_reports").fetchone()
    assert row is not None
    payload = row[1]
    assert payload["version"] == report.VERSION and payload["totals"]["combinations"] == drawn.combos and payload["totals"]["settled"] == 0
    s = payload["sample"]
    assert s["clusters"] <= s["combinations"] and s["distinct_matches"] >= 1 and "muestra efectiva" in s["note"]
    assert payload["patterns"]["compared"] == len(PREREGISTERED) and payload["patterns"]["thresholds"]["clusters_test"] == pt.MIN_CLUSTERS_TEST
    assert all(h["rung"] == "registrada" for h in payload["patterns"]["hypotheses"]), "nothing settled: no hypothesis has a finding"
    with pytest.raises(psycopg.errors.CheckViolation):
        world.db.execute("DELETE FROM ai.parlay_lab_reports")
    world.db.rollback()


def test_no_report_without_combinations(world: World) -> None:
    r = report.run(world.db, at=LATER, code_version="t")
    assert r["report_built"] is False and count(world.db, "parlay_lab_reports") == 0 and r["hypotheses_registered"] == len(PREREGISTERED)


def test_the_views_say_plainly_what_exists_before_and_after_the_first_report(world: World) -> None:
    c = client(world.db)
    p = data(c, "/patterns")
    assert p["available"] is True and p["reason"] == "aun_no_hay_informe_diario" and p["hypotheses"] == []
    report.run(world.db, at=NOW - timedelta(hours=1), code_version="t")
    exp = data(c, "/experiments")
    assert exp["n"] == len(PREREGISTERED) and {i["rung"] for i in exp["items"]} == {"registrada"} and exp["latest_report"] is None
    draw(world)
    report.run(world.db, at=LATER, code_version="t")
    p = data(c, "/patterns")
    assert p["no_data"] is None and len(p["hypotheses"]) == len(PREREGISTERED) and p["latest_report"]["version"] == report.VERSION
    learning = data(c, "/learning")
    assert learning["by_rung"] == {"registrada": len(PREREGISTERED)} and len(learning["history"]) == 1
    assert learning["history"][0]["totals"]["combinations"] > 0 and learning["thresholds"]["days"] == pt.MIN_DAYS
    assert "firma del dueño" in learning["caution"]


def test_reading_the_views_writes_nothing(world: World) -> None:
    report.run(world.db, at=NOW - timedelta(hours=1), code_version="t")
    before = (count(world.db, "parlay_lab_hypotheses"), count(world.db, "parlay_lab_reports"), count(world.db, "parlay_lab_combos"))
    c = client(world.db)
    for view in ("patterns", "experiments", "learning"):
        data(c, f"/{view}")
    assert (count(world.db, "parlay_lab_hypotheses"), count(world.db, "parlay_lab_reports"), count(world.db, "parlay_lab_combos")) == before
    assert client(world.db, "USER").get("/api/v1/admin/intelligence/parlay-lab/patterns").status_code == 403


def test_settled_combinations_after_the_registration_enter_the_rows_with_their_selections(world: World) -> None:
    report.run(world.db, at=NOW - timedelta(hours=1), code_version="t")
    draw(world)
    rows = store.load_rows(world.db)
    assert rows and all(r["pick_ids"] and r["fixture_ids"] and r["markets"] for r in rows)
    assert all(r["known_at"] >= NOW - timedelta(hours=1) for r in rows)
