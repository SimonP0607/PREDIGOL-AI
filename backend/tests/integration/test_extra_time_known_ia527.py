"""IA-527 in a real database: what shows that a match went to extra time - the provider's ``AET``, goals in it, or two events after the 90th minute that
are not of the shoot-out - and what does not: that it ended on penalties, with the extra time empty or 0-0.

The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row

from fbi.api.repositories import center

from .conftest import Seed
from .h2h_world import AT, World
from .helpers import scalar

pytestmark = pytest.mark.integration


def event(w: World, fixture_id: int, seq: int, minute: int, comments: str | None = None) -> None:
    w.db.execute("INSERT INTO core.fixture_events (fixture_id, seq, minute, event_type, detail, comments, source, payload_hash, fetched_at) "
                 "VALUES (%s, %s, %s, 'Goal', 'Penalty', %s, 'api-football', %s, %s)", (fixture_id, seq, minute, comments, w.hash, AT))


def test_an_extra_time_is_known_by_what_was_played_in_it(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db, seed)

    def pen(days: int, extra: tuple[int, int] | None) -> int:
        return w.fixture("cup", 0, 1, AT - timedelta(days=days), "PEN", result=(1, 1), extra=extra, pens=(4, 3))

    straight, zero, one, two, goals = pen(10, None), pen(20, (0, 0)), pen(30, (0, 0)), pen(40, None), pen(50, (1, 1))
    aet = w.fixture("cup", 0, 1, AT - timedelta(days=60), "AET", result=(2, 1), extra=(1, 0))
    league = w.fixture("league", 0, 1, AT - timedelta(days=70), result=(1, 1))
    for f in (straight, zero, one, two):
        event(w, f, 90, 120, "Penalty Shootout")
        event(w, f, 91, 120, "Penalty Shootout")
    event(w, one, 1, 97)
    event(w, two, 1, 97)
    event(w, two, 2, 111)
    event(w, league, 1, 93)
    event(w, league, 2, 94)
    known = {r.meeting.fixture_id: r.meeting.extra_time for r in w.h2h().rows}
    assert known == {straight: False, zero: False, one: False, two: True, goals: True, aet: True, league: False}


def test_the_legs_of_a_tie_on_the_page_say_it_by_the_same_rule(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The second leg of the final of the Copa Colombia of 2026 (reported by UX, 23-dic): over 2 h 09 min after its kick-off with the shoot-out in
    it, the provider's extra time 0-0, and the page said «Tiempo extra»."""
    w = World(db, seed)
    w.cur.execute("INSERT INTO core.competition_stages (competition_season_id, stage, ordinal, phase, base_stage, kind, role, rule, numbered, "
                  "round_key, fixtures, first_kickoff_at, last_kickoff_at, stages_version, ties_version, build_hash) VALUES (%s, 'Final', 1, 'Final', "
                  "'Final', 'knockout', 'final', 'final', false, 'final', 2, %s, %s, 'stages-1', 'ties-1', 'x') RETURNING id", (w.comp["cup"][1], AT - timedelta(days=8), AT - timedelta(days=4)))
    stage = scalar(w.cur)
    w.cur.execute("INSERT INTO core.ties (stage_id, team_a_id, team_b_id, format, status, legs, played, version) "
                  "VALUES (%s, %s, %s, 'two_legged', 'unresolved', 2, 2, 'ties-1') RETURNING id", (stage, w.team[0], w.team[1]))
    tie = scalar(w.cur)
    first = w.fixture("cup", 0, 1, AT - timedelta(days=8), result=(1, 0))
    second = w.fixture("cup", 1, 0, AT - timedelta(days=4), "PEN", result=(1, 0), extra=(0, 0), pens=(4, 2))
    db.execute("UPDATE core.fixtures SET tie_id = %s, stage_id = %s WHERE id = ANY(%s)", (tie, stage, [first, second]))

    def legs() -> list[bool]:
        with db.cursor(row_factory=dict_row) as cur:
            return [r["extra_time"] for r in cur.execute(center.TIE_LEGS, {"tie": tie}).fetchall()]

    assert legs() == [False, False]
    event(w, second, 1, 95)
    event(w, second, 2, 118)
    assert legs() == [False, True]
