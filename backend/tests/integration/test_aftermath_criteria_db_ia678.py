"""IA-678 on a real database: the criteria of the eighth axis read what the passes kept, and write nothing."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import aftermath_criteria as ac

from fbi.api.services.aftermath import account
from fbi.research import exp_protocol
from fbi.research.protocol import fingerprint
from tests.integration import test_learning_report_db_ia674 as weeks
from tests.integration.conftest import Seed
from tests.integration.test_learning_report_db_ia674 import AT, END, Week, make

pytestmark = pytest.mark.integration


@pytest.fixture()
def week(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> Week:
    monkeypatch.setattr(weeks, "ACCOUNT", {**weeks.ACCOUNT, "picks": []})  # no pick was given of these matches
    return Week(db, seed)


def ask(db: psycopg.Connection[Any]) -> dict[int, ac.Criterion]:
    return {c.number: c for c in ac.ask(db, since=END - timedelta(days=7), at=AT)}


def test_each_criterion_reads_what_was_kept(db: psycopg.Connection[Any], week: Week) -> None:
    for days in (1, 2):
        week.match(END - timedelta(days=days))
    db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short) "
               "VALUES (674999, %s, %s, %s, %s, 'scheduled', 'NS')", (week.seed.season_id, week.seed.home_team_id, week.seed.away_team_id, AT + timedelta(hours=6)))
    make(db)
    found = ask(db)
    assert (found[3].of, found[3].failed) == (2, 0) == (found[5].of, found[5].failed)
    assert found[4].of > 200 and not found[4].wrong
    assert found[6].holds is None and list(found) == list(range(1, 9))


def test_a_figure_that_is_not_the_one_of_the_seal_is_told_by_its_match(db: psycopg.Connection[Any], week: Week) -> None:
    fid = week.match(END - timedelta(days=1))
    db.execute("INSERT INTO intel.match_accounts (fixture_id, kickoff_at, stage, version, seal_id, made_at, data_at, unexpected, least_p, content, changes, digest, code_version) "
               "SELECT fixture_id, kickoff_at, %s, version, seal_id, made_at + interval '1 hour', data_at, unexpected, least_p, jsonb_set(content, '{expected,0,p}', '1'), '[]', md5(digest) || md5(digest || 'x'), code_version "
               "FROM intel.match_accounts WHERE fixture_id = %s AND stage = %s", (account.CORRECTED, fid, account.FIRM))
    assert ask(db)[3].wrong == [str(fid)]


def test_the_cycle_moves_when_the_clock_runs_nothing_waits_and_there_is_a_verdict(db: psycopg.Connection[Any]) -> None:
    old = db.execute("INSERT INTO analytics.research_hypotheses (proposed_by, title, hypothesis, rationale, status, created_at) VALUES ('ai', 'Vieja', 'x', 'x', 'PROPOSED', %s) RETURNING id",
                     (AT - timedelta(days=40),)).fetchone()
    first = ask(db)[7]
    assert old is not None and (first.of, first.failed) == (3, 3) and "no ha corrido" in first.told()
    db.execute("UPDATE analytics.research_hypotheses SET status = 'ARCHIVED', decided_at = %s", (AT,))
    for hours, notes in ((3, "completed: exit 0"), (1, "refused: another experiment is running")):
        db.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, started_at, finished_at, status, params, notes) VALUES ('experiment_run', 'experiment_run', %s, %s, 'completed', %s, %s)",
                   (AT - timedelta(hours=hours), AT - timedelta(hours=hours), Jsonb({"job": "experiments_due", "dry_run": False}), notes))
    protocol = exp_protocol.EXPERIMENTS["EXP-E4"]
    db.execute("INSERT INTO analytics.experiment_verdicts (experiment, protocol_version, protocol_fingerprint, verdict, reason, n, mean, low, high, computed_at, recorded_at, recorded_by) "
               "VALUES ('EXP-E4', %s, %s, 'abandono', 'no mejora al de ahora', 4153, 0.002, 0.001, 0.003, %s, %s, 'system')", (protocol.version, fingerprint(protocol), END, END))
    moved = ask(db)[7]
    assert moved.holds is True and "corrió hace 3 h" in moved.note and "EXP-E4 (abandono)" in moved.note


def test_the_alarm_looks_every_night(db: psycopg.Connection[Any]) -> None:
    assert ask(db)[8].holds is False
    db.execute("INSERT INTO intel.runs (job, started_at, finished_at, status, counts) VALUES ('nightly', %s, %s, 'ok', '{\"calibration\": {\"retired\": 0}}')", (AT - timedelta(hours=20), AT - timedelta(hours=20)))
    assert ask(db)[8].holds is True
