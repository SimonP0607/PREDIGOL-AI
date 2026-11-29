"""The queries of the verdict of LAD-P1 against the real schema: the photograph of the shadow, joined to the score of a finished match (and its halves), gives each figure its outcome;
a match that went to extra time and one with no score leave no outcome."""

from __future__ import annotations

from datetime import date
from typing import Any

import psycopg
import pytest
from scripts import ia_ladder_verdict as script

from fbi.forecasting import ladder_verdict
from fbi.shadowjobs import ladder_shadow as job

from .test_ladder_shadow import contradicting, due, provider  # noqa: F401

pytestmark = pytest.mark.integration


def read(db: psycopg.Connection[Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[int, dict[str, int | None]]]:
    since = {"since": date(2026, 11, 27)}
    with db.cursor(row_factory=psycopg.rows.dict_row) as cur:
        goals = {int(r["fixture_id"]): {k: v for k, v in r.items() if k != "fixture_id"} for r in cur.execute(script.GOALS_SQL, since).fetchall()}
        shadow = cur.execute(script.SHADOW_SQL, since).fetchall()
        matches = cur.execute(script.MATCH_SQL, since).fetchall()
    return shadow, matches, goals


def finish(db: psycopg.Connection[Any], fixture: int, *, extra_time: bool = False) -> None:
    db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = %s WHERE id = %s", ("AET" if extra_time else "FT", fixture))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away, ft_goals_home, ft_goals_away, et_goals_home, et_goals_away) "
               "VALUES (%s, 2, 1, 1, 0, 1, 1, %s, %s)" if extra_time else
               "INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away) VALUES (%s, 2, 1, 1, 0)",
               (fixture, 2, 1) if extra_time else (fixture,))


def test_a_finished_match_gives_each_scored_figure_its_outcome(db: psycopg.Connection[Any], due: tuple[int, Any, Any]) -> None:  # noqa: F811
    fixture, now, _ = due
    job.run_pass(db, now=now, figures_fn=provider(contradicting()), commit=False)
    assert read(db)[2] == {}, "a match that is not over has no score"
    finish(db, fixture)
    shadow, matches, goals = read(db)
    assert goals == {fixture: {"home": 2, "away": 1, "h1_home": 1, "h1_away": 0, "h2_home": 1, "h2_away": 1}} and len(shadow) == 8 and len(matches) == 1
    rows = ladder_verdict.figure_rows(shadow, goals, variant="pooled")
    assert {(r["state"]) for r in rows} <= {"win", "push", "lose"} and rows, "the lines of 0.5, 1.5 and 2.5 goals are scored, the quarter ones would not be"
    out = ladder_verdict.verdict(shadow, matches, goals, since=date(2026, 11, 27))
    assert out["verdict"] == "pendiente" and out["matches"] == 1 and out["variants"]["pooled"]["figures"] == len(rows)
    assert out["variants"]["pooled"]["publishable_share"] == 1.0 and out["variants"]["pooled"]["refused_matches"] == 1


def test_a_match_that_went_to_extra_time_is_left_out(db: psycopg.Connection[Any], due: tuple[int, Any, Any]) -> None:  # noqa: F811
    fixture, now, _ = due
    job.run_pass(db, now=now, figures_fn=provider(contradicting()), commit=False)
    finish(db, fixture, extra_time=True)
    assert read(db)[2] == {}
