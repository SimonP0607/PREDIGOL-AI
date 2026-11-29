"""The shadow of the coherent line ladder (RP-2.2, IA-220, migration 0185) against the real schema: the job keeps, for a tracked match that kicks off in the window, each stored
figure beside its two projections and the violations of the battery; it takes ONE photograph of each, 3 to 4.5 hours before kick-off, and the database refuses to change or delete it; nothing else moves. The pass runs inside the test's transaction (``commit=False``)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.forecasting import battery
from fbi.forecasting.battery import Figure
from fbi.shadowjobs import ladder_shadow as job

from .conftest import Seed

pytestmark = pytest.mark.integration


def contradicting() -> list[Figure]:
    """More than 1.0 goals is told below more than 1.5 (impossible): the stored set is refused by test 3 and the projection repairs it."""
    d = Decimal
    return [
        Figure("OU", "Over", d("0.5"), 0.90, 0.0, 0.85, 0.95), Figure("OU", "Under", d("0.5"), 0.10, 0.0, 0.05, 0.15),
        Figure("OU", "Over", d("1"), 0.60, 0.15, 0.5, 0.7), Figure("OU", "Under", d("1"), 0.25, 0.15, 0.2, 0.3),
        Figure("OU", "Over", d("1.5"), 0.70, 0.0, 0.6, 0.8), Figure("OU", "Under", d("1.5"), 0.30, 0.0, 0.2, 0.4),
        Figure("OU", "Over", d("2.5"), 0.40, 0.0, 0.3, 0.5), Figure("OU", "Under", d("2.5"), 0.60, 0.0, 0.5, 0.7),
    ]


def provider(figs: list[Figure]) -> Any:
    def fn(conn: psycopg.Connection[Any], ids: list[int], at: datetime) -> dict[int, Sequence[Figure]]:
        return dict.fromkeys(ids, figs)

    return fn


@pytest.fixture()
def due(db: psycopg.Connection[Any], seed: Seed) -> tuple[int, datetime, datetime]:
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = (SELECT competition_id FROM core.competition_seasons WHERE id = %s)", (seed.season_id,))
    now = db.execute("SELECT now()").fetchone()[0]  # type: ignore[index]
    kickoff = now + timedelta(hours=4)
    db.execute("UPDATE core.fixtures SET kickoff_at = %s, status_group = 'scheduled' WHERE id = %s", (kickoff, seed.fixture_id))
    return seed.fixture_id, now, kickoff


def test_the_match_is_kept_with_its_figures_their_projections_and_the_violations_of_each(db: psycopg.Connection[Any], due: tuple[int, datetime, datetime]) -> None:
    fixture, now, kickoff = due
    assert not battery.check(contradicting()).publishable
    rep = job.run_pass(db, now=now, figures_fn=provider(contradicting()), commit=False)
    assert not rep.errors and rep.fixtures == 1 and rep.figures == 8 and rep.refused_stored == 1, rep.as_json()
    m = db.execute("SELECT figures, version, stored_violations, half_violations, pooled_violations, kickoff_at, taken_at FROM intel.ladder_shadow_matches "
                   "WHERE fixture_id = %s", (fixture,)).fetchone()
    assert m is not None and m[0] == 8 and m[1] == "ladder-projection-v1" and m[5] == kickoff and m[6] == now
    assert m[2]["3"] > 0 and m[3]["3"] == 0 and m[4]["3"] == 0, "the stored set contradicts itself; both projections do not"
    row = db.execute("SELECT win, push, half_win, pooled_win, half_kind, pooled_kind FROM intel.ladder_shadow WHERE fixture_id = %s AND market = 'OU' AND selection = 'Over' "
                     "AND line = 1.5", (fixture,)).fetchone()
    assert row is not None and row[0] == 0.70 and row[2] == 0.70 and row[3] < 0.70 and (row[4], row[5]) == ("half", "half"), "pooled lowers the 1.5 line, half keeps it"
    whole = db.execute("SELECT win, push, half_win, half_push, half_kind FROM intel.ladder_shadow WHERE fixture_id = %s AND market = 'OU' AND selection = 'Over' AND line = 1",
                       (fixture,)).fetchone()
    assert whole is not None and whole[:2] == (0.60, 0.15) and abs(whole[2] - 0.70) < 1e-9 and abs(whole[3] - 0.20) < 1e-9 and whole[4] == "derived", whole
    other = db.execute("SELECT win FROM intel.ladder_shadow WHERE fixture_id = %s AND market = 'OU' AND selection = 'Over' AND line = 2.5", (fixture,)).fetchone()
    assert other is not None and other[0] == 0.40


def test_a_match_is_photographed_once_and_only_inside_its_window(db: psycopg.Connection[Any], due: tuple[int, datetime, datetime]) -> None:
    fixture, now, _ = due
    assert job.run_pass(db, now=now, figures_fn=provider([]), commit=False).fixtures == 0, "a match with no figures leaves no photograph, and may be tried again"
    assert db.execute("SELECT count(*) FROM intel.ladder_shadow_matches").fetchone() == (0,)
    assert job.run_pass(db, now=now, figures_fn=provider(contradicting()), commit=False).fixtures == 1
    changed = [Figure(f.market, f.selection, f.line, min(f.win + 0.01, 0.99) if f.selection == "Over" else f.win, f.push, f.lo, f.hi) for f in contradicting()]
    later = job.run_pass(db, now=now + timedelta(minutes=30), figures_fn=provider(changed), commit=False)
    assert later.due == 0 and later.fixtures == 0, "the match already has its photograph: it is not due again"
    assert db.execute("SELECT taken_at FROM intel.ladder_shadow_matches WHERE fixture_id = %s", (fixture,)).fetchone() == (now,)
    assert db.execute("SELECT win FROM intel.ladder_shadow WHERE fixture_id = %s AND market = 'OU' AND selection = 'Over' AND line = 1.5", (fixture,)).fetchone() == (0.70,)


@pytest.mark.parametrize(("hours", "due_now"), [(2.9, 0), (3.1, 1), (4.4, 1), (4.6, 0), (30, 0)])
def test_the_window_is_between_three_and_four_and_a_half_hours_before_kickoff(db: psycopg.Connection[Any], due: tuple[int, datetime, datetime], hours: float,
                                                                           due_now: int) -> None:
    fixture, now, _ = due
    db.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (now + timedelta(hours=hours), fixture))
    assert job.run_pass(db, now=now, figures_fn=provider(contradicting()), commit=False).due == due_now


def test_the_photograph_can_neither_be_changed_nor_deleted(db: psycopg.Connection[Any], due: tuple[int, datetime, datetime]) -> None:
    job.run_pass(db, now=due[1], figures_fn=provider(contradicting()), commit=False)
    for sql in ("UPDATE intel.ladder_shadow SET win = 0.5", "DELETE FROM intel.ladder_shadow", "UPDATE intel.ladder_shadow_matches SET figures = 0",
                "DELETE FROM intel.ladder_shadow_matches"):
        with pytest.raises(psycopg.Error), db.transaction():
            db.execute(sql)


def test_the_switch_is_off_unless_it_says_shadow_and_the_cadence_stays_in_bounds() -> None:
    assert job.mode({}) == "off" and job.mode({"FBI_LADDER_SHADOW": "on"}) == "off" and job.mode({"FBI_LADDER_SHADOW": " Shadow "}) == "shadow"
    assert job.every_minutes({}) == 30 and job.every_minutes({"FBI_LADDER_SHADOW_MINUTES": "5"}) == 30 and job.every_minutes({"FBI_LADDER_SHADOW_MINUTES": "60"}) == 60
    assert job.every_minutes({"FBI_LADDER_SHADOW_MINUTES": "x"}) == 30


def test_the_pure_rows_carry_the_stored_figure_unchanged_and_say_how_each_projection_was_obtained() -> None:
    now = datetime(2026, 11, 28, 12, tzinfo=UTC)
    rows, match = job.rows_of(7, now + timedelta(hours=30), now, contradicting())
    assert len(rows) == 8 == match["figures"] and match["stored"]["3"] > 0
    stored = {(r["market"], r["selection"], r["line"]): (r["win"], r["push"]) for r in rows}
    assert stored[("OU", "Over", Decimal("1"))] == (0.60, 0.15) and all(r["half_kind"] in {"half", "derived", "kept", "none"} for r in rows)
