"""One man under two numbers of the source, in the figures made with the official sheet, in a real database (IA-680). The source files some men under one number in the line-ups and another
in the figures of the matches; told by the number, one of them was missing from a match he starts - his side was said to shoot less - and his own chances were an unknown man's."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.familylevel import match_job, starters_job

from . import test_family_squad_ia578 as counts
from . import test_starters_ia584 as men
from .knowledge_world import World
from .test_families_forecast import catalogue, small_window, w  # noqa: F401  (the world and its fixtures)
from .test_family_own_ia567 import KEYS

pytestmark = pytest.mark.integration

HOME, AWAY = counts.HOME, counts.AWAY
STAR, TWIN = HOME[0], 901
"""He takes a third of the shots of his side; the line-ups have him under 901."""


def named(db: psycopg.Connection[Any], fid: int, **other: str) -> None:
    """The sheets call their men as the figures do; ``other``: a number that goes by another name."""
    db.execute("UPDATE core.fixture_lineup_players SET player_name = 'Man ' || provider_player_id WHERE fixture_id = %s", (fid,))
    for number, name in {str(TWIN): f"Man {STAR}", **other}.items():
        db.execute("UPDATE core.fixture_lineup_players SET player_name = %s WHERE fixture_id = %s AND provider_player_id = %s", (name, fid, int(number)))


def test_a_side_whose_shooter_has_another_number_on_the_sheet_is_whole(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    fid, soon = counts.lived(w), counts.KICKOFF - timedelta(hours=1)
    counts.sheets(w, fid, [TWIN, *HOME[1:]], AWAY, soon - timedelta(minutes=2))
    named(db, fid, **{str(TWIN): "Somebody Else"})
    without = counts.again(db, [fid], soon)
    assert without.factors["shots_on_target_ft"][0] < 0.9, "somebody else plays in his place: a third of its shots is missing"

    named(db, fid)
    whole = counts.again(db, [fid], soon + timedelta(minutes=1))
    assert whole.by_basis == {"sheet": 1} and whole.factors["shots_on_target_ft"] == pytest.approx([1.0, 1.0]), "it is him"
    (kept,) = db.execute("SELECT DISTINCT v.hyperparameters->>'men' FROM models.model_versions v JOIN models.model_registry r ON r.id = v.model_id "
                         "WHERE r.name = 'family-shots_on_target_ft-match-sheet'").fetchall()
    assert kept == ("two-numbers-v1",)


def test_two_men_who_were_once_on_the_same_sheet_stay_two(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    fid, soon = counts.lived(w), counts.KICKOFF - timedelta(hours=1)
    (before,) = db.execute("SELECT id FROM core.fixtures WHERE home_team_id = %s AND status_group = 'finished' ORDER BY kickoff_at DESC LIMIT 1", (w.team[0],)).fetchone()  # type: ignore[misc]
    w.sheet(before, "home", "4-4-2", [STAR, TWIN], fetched=soon - timedelta(days=9))
    counts.sheets(w, fid, [TWIN, *HOME[1:]], AWAY, soon - timedelta(minutes=2))
    named(db, fid)
    assert counts.again(db, [fid], soon).factors["shots_on_target_ft"][0] < 0.9, "they are called alike and are not the same man"


def test_the_sheets_filed_under_the_other_side_are_read_with_their_own_teams(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    fid, soon = counts.lived(w), counts.KICKOFF - timedelta(hours=1)
    counts.sheets(w, fid, AWAY, [TWIN, *HOME[1:]], soon - timedelta(minutes=2))
    named(db, fid)
    sheets, names = match_job.sheets_and_names(db, [fid], soon)
    usual = match_job.usual_of(db, w.team[:2], soon)
    assert match_job.filed_twice(db, sheets[fid], names[fid], usual[w.team[0]], usual[w.team[1]]) == {"away": {TWIN: STAR}}
    assert match_job.filed_twice(db, sheets[fid], names[fid], usual[w.team[0]], None) == {}, "a team nobody knows"


def test_a_starter_is_said_with_all_he_has_done(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, (*KEYS, *men.GOAL_KEYS))
    fid = men.lived(w)
    men.sheets(w, fid, HOME, AWAY, men.SOON - timedelta(minutes=1))
    named(db, fid)
    assert men.say(db, men.SOON).rows == 88
    before = men.rows(db, fid)[(STAR, "goals")]
    men.sheets(w, fid, [TWIN, *HOME[1:]], AWAY, men.SOON + timedelta(minutes=4))
    named(db, fid)
    later = men.SOON + timedelta(minutes=5)
    assert men.say(db, later).rows == 88
    after = men.rows(db, fid, later)[(TWIN, "goals")]
    assert after["past"] == before["past"] >= 25 and float(after["mean"]) == pytest.approx(float(before["mean"]), rel=1e-3) and after["p_over"] == pytest.approx(before["p_over"], rel=1e-3)
    (alone,) = [m for m in starters_job.starting(db, starters_job.matches_of(db, [fid]), later)[fid] if m.id == TWIN]
    assert alone.also == STAR and alone.numbers == (TWIN, STAR)
