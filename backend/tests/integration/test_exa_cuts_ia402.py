"""IA-402 on a built world and the real schema: what the owner hears of Exa's cuts (``fbi.ai.exa_cuts``).

The world is the one of ``test_daily_records`` (six matches on 1 Aug 2032, F1..F6 two to thirteen hours after 07:00 in Bogotá, each with a
market; F7 the next day). The register's rows are written by hand, as the cycle writes them:

    F1  first  searched (two searches)
    F2  first  not searched: sobre_de_busquedas_agotado          (money)
    F3  first  not searched: sin_cupo                            (a place in the caps)
    F4  none   sin_pasada                                        (no pass reached it)
    F5  first  not searched: pasada_sin_busqueda                 (another reason)
    F6  no row yet

and Exa spent 0.03 that day. The day the morning after; the cut when the day's envelope is closed, once; nothing written but what the job
writes. One transaction, rolled back.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ai import exa_cuts as ec
from fbi.ai.calendar import local_day

from .conftest import Seed
from .test_budget_v3 import settings, spend
from .test_daily_records import AT, World

pytestmark = pytest.mark.integration
DAY = local_day(AT)
MORNING = AT + timedelta(hours=17, minutes=20)  # 05:20 UTC of the 2nd: 00:20 in Bogotá
ROWS = (("F1", "first", True, None, 2), ("F2", "first", False, "sobre_de_busquedas_agotado", 0),
        ("F3", "first", False, "sin_cupo", 0), ("F4", "none", False, "sin_pasada", 0), ("F5", "first", False, "pasada_sin_busqueda", 0))


def register(db: psycopg.Connection[Any], w: World) -> None:
    for name, kind, searched, reason, searches in ROWS:
        kickoff = db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (w.fixtures[name],)).fetchone()
        assert kickoff is not None
        db.execute("INSERT INTO ai.research_coverage (fixture_id, day, pass, level, kickoff_at, at, searched, reason, searches, sources_read, "
                   "facts, version, recorded_at) VALUES (%s, %s, %s, 'C', %s, %s, %s, %s, %s, %s, %s, 'research-coverage-v1', %s)",
                   (w.fixtures[name], DAY, kind, kickoff[0], AT, searched, reason, searches, 3 if searched else None, Jsonb({}),
                    AT + timedelta(minutes=5)))


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> World:
    w = World(db, seed)
    register(db, w)
    spend(db, AT - timedelta(hours=1), "0.03", search=True)
    return w


def test_the_morning_after_the_day_says_what_was_researched_and_which_were_cut_for_money(db: psycopg.Connection[Any], world: World) -> None:
    r = ec.day_report(db, day=DAY, at=MORNING)
    assert (r.with_market, r.searched, r.no_pass, r.other) == (6, 1, 2, 1), "F4 had no pass and F6 has no row yet; F5 another reason"
    assert [line.fixture_id for line in r.cut] == [world.fixtures["F2"], world.fixtures["F3"]], "by kick-off"
    assert [line.why for line in r.cut] == ["sobre de Exa agotado", "tope de partidos"]
    assert r.spent_usd == Decimal("0.03") and r.per_match_usd == Decimal("0.03") and r.extra_usd == Decimal("0.06")
    text = ec.text_day(r)
    assert "· Daily League: F2-H - F2-A (11:00, nivel C, sobre de Exa agotado)" in text
    assert "· Daily League: F3-H - F3-A (13:00, nivel C, tope de partidos)" in text
    assert "habría costado unos US$ 0,06 más" in text


def test_a_researched_match_whose_pass_before_kick_off_was_cut_for_money_is_told_apart_ia440(db: psycopg.Connection[Any],
                                                                                              world: World) -> None:
    """F1 researched at dawn and its ``pre`` pass cut by Claude's budget: the morning after says it in the second list, never in the first.
    F2's ``pre`` row (cut as well) does not move it: never researched, it stays in the first list only."""
    for name, reason in (("F1", "cerca_del_presupuesto"), ("F2", "presupuesto_de_la_pasada")):
        kickoff = db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (world.fixtures[name],)).fetchone()
        assert kickoff is not None
        db.execute("INSERT INTO ai.research_coverage (fixture_id, day, pass, level, kickoff_at, at, searched, reason, searches, sources_read, "
                   "facts, version, recorded_at) VALUES (%s, %s, 'pre', 'C', %s, %s, false, %s, 0, 0, %s, 'research-coverage-v1', %s)",
                   (world.fixtures[name], DAY, kickoff[0], AT + timedelta(hours=1), reason, Jsonb({}), AT + timedelta(hours=1, minutes=5)))
    r = ec.day_report(db, day=DAY, at=MORNING)
    assert (r.with_market, r.searched, r.no_pass, r.other, r.refreshed) == (6, 1, 2, 1, 0)
    assert [line.fixture_id for line in r.cut] == [world.fixtures["F2"], world.fixtures["F3"]], "the first list as before"
    assert [(line.fixture_id, line.why) for line in r.no_refresh] == [(world.fixtures["F1"], "cerca del límite")]
    assert [line.why for line in r.cut] == ["sobre de Exa agotado", "tope de partidos"], "F2 keeps the reason of its first row"
    text = ec.text_day(r)
    assert "0 la tuvieron · 1 se quedó sin ella por presupuesto o tope." in text
    assert text.count(ec.CLAUDE_NOTE) == 1, "F1's reason is Claude's budget"
    assert r.today == DAY + timedelta(days=1) and r.of_yesterday, "IA-565: read the morning after, it says whose day each figure is"
    assert text.startswith(f"AYER, {DAY:%d-%m-%Y} (día de Bogotá) · investigación web\nAyer hubo 6 partidos con cuota.\n")
    assert text.endswith("De ayer, investigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope:\n"
                         "· Daily League: F1-H - F1-A (09:00, nivel C, cerca del límite)")
    replay = ec.text_day(ec.day_report(db, day=DAY, at=MORNING + timedelta(days=3)))
    assert replay.startswith(f"Investigación web del {DAY:%d-%m-%Y} (día de Bogotá)\nPartidos con cuota: 6.\n"), "read days later, the date alone"


def test_the_cut_is_none_while_exas_envelope_is_open_and_lists_the_matches_left_when_it_closes(db: psycopg.Connection[Any],
                                                                                                world: World) -> None:
    at = AT + timedelta(hours=1)  # 08:00 in Bogotá: F1..F6 still to be played
    assert ec.cut_notice(db, at=at, settings=settings()) is None, "the day's envelope is open"
    spend(db, at - timedelta(minutes=10), "10.00", search=True)  # far above any day's cap of a month of 35
    n = ec.cut_notice(db, at=at, settings=settings())
    assert n is not None and n.reason == "day_cap"
    assert [line.fixture_id for line in n.waiting] == [world.fixtures[f] for f in ("F2", "F3", "F4", "F5", "F6")], "F1 was searched"
    assert ec.text_cut(n).startswith("Exa: se agotó el sobre de Exa de hoy a las 08:00 de Bogotá.")
    late = AT + timedelta(hours=9)  # 16:00 in Bogotá: F1..F4 kicked off
    m = ec.cut_notice(db, at=late, settings=settings())
    assert m is not None and [line.fixture_id for line in m.waiting] == [world.fixtures["F5"], world.fixtures["F6"]]


def test_a_run_that_told_the_owner_today_is_the_one_that_counted_a_row(db: psycopg.Connection[Any]) -> None:
    def run(job: str, at: datetime, rows: int) -> None:
        db.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, finished_at, rows_written) "
                   "VALUES (%s, %s, 'completed', %s, %s, %s)", (job, job, at, at + timedelta(seconds=2), rows))

    assert not ec.sent_today(db, job=ec.CUT_JOB, day=DAY)
    run(ec.CUT_JOB, AT, 0)  # a check that found the envelope open
    run(ec.DAY_JOB, AT, 1)  # another job
    run(ec.CUT_JOB, AT - timedelta(hours=8), 1)  # 23:00 of the day before in Bogotá
    assert not ec.sent_today(db, job=ec.CUT_JOB, day=DAY)
    run(ec.CUT_JOB, AT + timedelta(hours=2), 1)
    assert ec.sent_today(db, job=ec.CUT_JOB, day=DAY)


def test_the_months_money_and_todays_levels_are_read_ia485(db: psycopg.Connection[Any], world: World) -> None:
    view = ec.month_view(db, at=AT, settings=settings())
    assert view.exa_spent == Decimal("0.03") and view.exa_envelope > 0 and view.claude_envelope > 0
    assert view.claude_spent >= 0 and view.claude_projected >= view.claude_spent
    assert sum(view.levels.values()) == 6 and set(view.levels) <= {"A", "B", "C", "D"}  # the six matches of the day
    lines = view.text()
    assert view.today == DAY, "IA-565: the levels say the day they are of"
    assert lines[0].startswith("Presupuesto del mes · Claude: US$ ") and lines[1] == ""
    assert lines[2].startswith(f"HOY, {DAY:%d-%m-%Y}: 6 partidos · nivel A ") and lines[2].endswith(ec.TOMORROW)
