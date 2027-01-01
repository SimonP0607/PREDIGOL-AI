"""``leak-audit-v11`` (IA-663) on a real database: the three things of the nights of 17 to 30 Dec 2026 that v9 takes for a leak and are not one - a score at the break
that came after the result, a forecast being written at the packet's moment, a meeting read again by the post-match job - are explained by what the database kept of
each, and stay a violation without it. Every case v9 catches is still caught. The transaction is rolled back."""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ai.packet import store_packet
from fbi.intel import leakage_v11 as v11
from tests.integration import h2h_world
from tests.integration.conftest import Seed
from tests.integration.tactics_world import AT
from tests.integration.tactics_world import World as TacticsWorld
from tests.integration.test_forecast_in_the_packet import READ, forecast_world
from tests.integration.test_forecast_in_the_packet import built as forecast_packet
from tests.integration.test_forecast_in_the_packet import handmade as forecast_handmade
from tests.integration.test_forecast_in_the_packet import tampered as forecast_tampered
from tests.integration.test_h2h_in_the_packet import _cases as h2h_cases
from tests.integration.test_h2h_in_the_packet import built as h2h_packet
from tests.integration.test_h2h_in_the_packet import handmade as h2h_handmade
from tests.integration.test_h2h_in_the_packet import played
from tests.integration.test_h2h_in_the_packet import tampered as h2h_tampered
from tests.integration.test_leak_audit_v11_ia662 import both, nothing
from tests.integration.test_match_forecast import AT as STATED
from tests.integration.test_match_forecast import CUT
from tests.integration.test_match_forecast import World as ForecastWorld
from tests.integration.test_scenarios_in_the_packet import handmade, tampered
from tests.integration.test_tactics_in_the_packet import packet

pytestmark = pytest.mark.integration

(_TABLE, _TABLE_EXPLAINED, PROFILE, PROFILE_REREAD, PROFILE_HALF_TIME, FORECAST, FORECAST_EXPLAINED, MEETINGS, MEETINGS_EXPLAINED) = v11.RULE_NAMES


def one(pid: int, n: int = 1) -> dict[str, Any]:
    return {"checked": n, "violations": 0, "examples": [pid]}


def found(pid: int, checked: int, n: int = 1) -> dict[str, Any]:
    return {"checked": checked, "violations": n, "examples": [pid]}


# ── a score at the break that came after the result ───────────────────────────────────────────────────────────


@pytest.fixture
def side(db: psycopg.Connection[Any], seed: Seed) -> TacticsWorld:
    w = TacticsWorld(db, seed)
    w.build()
    return w


def score_at_the_break(db: psycopg.Connection[Any], fid: int, score: tuple[int | None, int | None], *, on_record: datetime | None) -> None:
    """The provider gives, corrects or takes away the score at the break of a match. The trigger of the table writes the change with the clock of the database, which
    in this world of 2034 is long before any packet; ``on_record`` is when that same row says it was observed (None: nothing of after the packet's moment is on
    record)."""
    db.execute("UPDATE core.fixture_results SET ht_goals_home = %s, ht_goals_away = %s WHERE fixture_id = %s", (*score, fid))
    if on_record is not None:
        db.execute("INSERT INTO core.fixture_result_revisions (fixture_id, kind, observed_at, old_state, new_state, changed) "
                   "SELECT fixture_id, kind, %s, old_state, new_state, changed FROM core.fixture_result_revisions WHERE fixture_id = %s ORDER BY id DESC LIMIT 1",
                   (on_record, fid))


def test_the_trigger_of_the_results_writes_what_the_audit_reads(side: TacticsWorld, db: psycopg.Connection[Any]) -> None:
    score_at_the_break(db, side.f["F"], (1, 0), on_record=None)
    row = db.execute("SELECT kind, old_state ->> 'ht_goals_home', old_state ->> 'ht_goals_away', new_state ->> 'ht_goals_home', changed "
                     "FROM core.fixture_result_revisions WHERE fixture_id = %s", (side.f["F"],)).fetchone()
    assert row is not None and row[0] == v11.SCORE and row[1] is None and row[2] is None and row[3] == "1"
    assert {"ht_goals_home", "ht_goals_away"} <= set(row[4])


def test_a_score_at_the_break_that_came_after_the_moment_is_explained(side: TacticsWorld, db: psycopg.Connection[Any]) -> None:
    """20 Dec 2026: eight packets of one match counted nine matches with a score at the break; the tenth's came the next morning."""
    pid = store_packet(db, packet(db, side), built_at=AT)  # F has a result and no score at the break: six of the seven matches have one
    score_at_the_break(db, side.f["F"], (1, 0), on_record=AT + timedelta(hours=20))
    old, new = both(db, AT)
    assert old[PROFILE] == found(pid, 14), "v9 counts the matches that have one today"
    assert new[PROFILE] == nothing(14) and new[PROFILE_HALF_TIME] == one(pid) and new[PROFILE_REREAD] == nothing(0)


def test_a_score_at_the_break_that_was_taken_away_after_the_moment_is_explained(side: TacticsWorld, db: psycopg.Connection[Any]) -> None:
    """19 Dec 2026: the provider gave the score at the break of a match with its result and took it away that night. Three packets built in between counted ten matches
    with one, and the night found nine."""
    pid = store_packet(db, packet(db, side), built_at=AT)  # A has its score at the break: six of the seven matches have one
    score_at_the_break(db, side.f["A"], (None, None), on_record=AT + timedelta(hours=7))
    old, new = both(db, AT)
    assert old[PROFILE] == found(pid, 14), "v9 counts the matches that have one today"
    assert new[PROFILE] == nothing(14) and new[PROFILE_HALF_TIME] == one(pid) and new[PROFILE_REREAD] == nothing(0)


def test_one_that_came_and_one_that_went_are_both_counted(side: TacticsWorld, db: psycopg.Connection[Any]) -> None:
    """A's was taken away and F's came, both after the moment: the table holds six today as it did then, and a packet that tells five is wrong whatever came later."""
    def one_fewer(c: dict[str, Any]) -> None:
        c["dossier"]["tactics"]["home"]["with_the_score"]["half_time"]["n"] -= 1
    honest = packet(db, side)
    score_at_the_break(db, side.f["A"], (None, None), on_record=AT + timedelta(hours=7))
    score_at_the_break(db, side.f["F"], (1, 0), on_record=AT + timedelta(hours=20))
    store_packet(db, honest, built_at=AT)
    wrong = handmade(db, side.f["U"], tampered(honest, one_fewer), AT + timedelta(minutes=1))
    old, new = both(db, AT)
    assert old[PROFILE] == new[PROFILE] == found(wrong, 28) and new[PROFILE_HALF_TIME] == nothing(0)


def _gone_and_nothing_on_record(db: psycopg.Connection[Any], w: TacticsWorld) -> Callable[[dict[str, Any]], None] | None:
    score_at_the_break(db, w.f["A"], (None, None), on_record=None)
    return None


def _nothing_on_record(db: psycopg.Connection[Any], w: TacticsWorld) -> Callable[[dict[str, Any]], None] | None:
    score_at_the_break(db, w.f["F"], (1, 0), on_record=None)
    return None


def _on_record_before_the_moment(db: psycopg.Connection[Any], w: TacticsWorld) -> Callable[[dict[str, Any]], None] | None:
    score_at_the_break(db, w.f["F"], (1, 0), on_record=AT - timedelta(minutes=5))
    return None


def _a_score_that_was_corrected(db: psycopg.Connection[Any], w: TacticsWorld) -> Callable[[dict[str, Any]], None] | None:
    """A had its score at the break by the moment and the provider corrected it afterwards: a packet that did not count A was wrong then."""
    score_at_the_break(db, w.f["A"], (2, 1), on_record=AT + timedelta(hours=20))

    def one_fewer(c: dict[str, Any]) -> None:
        c["dossier"]["tactics"]["home"]["with_the_score"]["half_time"]["n"] -= 1
    return one_fewer


def _two_fewer_than_today(db: psycopg.Connection[Any], w: TacticsWorld) -> Callable[[dict[str, Any]], None] | None:
    score_at_the_break(db, w.f["F"], (1, 0), on_record=AT + timedelta(hours=20))

    def one_fewer(c: dict[str, Any]) -> None:
        c["dossier"]["tactics"]["home"]["with_the_score"]["half_time"]["n"] -= 1
    return one_fewer


def _first_it_had_one_and_then_it_did_not(db: psycopg.Connection[Any], w: TacticsWorld) -> Callable[[dict[str, Any]], None] | None:
    """The first change after the moment found a score at the break (A's was taken away) and a later one put it back: at the moment A had it."""
    db.execute("INSERT INTO core.fixture_result_revisions (fixture_id, kind, observed_at, old_state, new_state, changed) VALUES (%s, %s, %s, %s, %s, %s)",
               (w.f["A"], v11.SCORE, AT + timedelta(hours=2), Jsonb({"ht_goals_home": 1, "ht_goals_away": 1}), Jsonb({"ht_goals_home": None, "ht_goals_away": None}),
                ["ht_goals_away", "ht_goals_home"]))
    db.execute("INSERT INTO core.fixture_result_revisions (fixture_id, kind, observed_at, old_state, new_state, changed) VALUES (%s, %s, %s, %s, %s, %s)",
               (w.f["A"], v11.SCORE, AT + timedelta(hours=3), Jsonb({"ht_goals_home": None, "ht_goals_away": None}), Jsonb({"ht_goals_home": 1, "ht_goals_away": 1}),
                ["ht_goals_away", "ht_goals_home"]))

    def one_fewer(c: dict[str, Any]) -> None:
        c["dossier"]["tactics"]["home"]["with_the_score"]["half_time"]["n"] -= 1
    return one_fewer


def _a_change_of_status_and_not_of_the_score(db: psycopg.Connection[Any], w: TacticsWorld) -> Callable[[dict[str, Any]], None] | None:
    """The only row of after the moment is the other kind of the table (a status, which has no score at the break in it at all)."""
    db.execute("ALTER TABLE core.fixture_results DISABLE TRIGGER USER")
    db.execute("UPDATE core.fixture_results SET ht_goals_home = 1, ht_goals_away = 0 WHERE fixture_id = %s", (w.f["F"],))
    db.execute("ALTER TABLE core.fixture_results ENABLE TRIGGER USER")
    db.execute("INSERT INTO core.fixture_result_revisions (fixture_id, kind, observed_at, old_state, new_state, changed) VALUES (%s, 'status', %s, %s, %s, %s)",
               (w.f["F"], AT + timedelta(hours=20), Jsonb({"status_short": "FT"}), Jsonb({"status_short": "AET"}), ["status_short"]))
    return None


NOT_THE_BREAK: list[tuple[str, Callable[[psycopg.Connection[Any], TacticsWorld], Callable[[dict[str, Any]], None] | None]]] = [
    ("the score at the break is there and nothing says when it came", _nothing_on_record),
    ("the score at the break is gone and nothing says when it went", _gone_and_nothing_on_record),
    ("it came before the packet's moment", _on_record_before_the_moment),
    ("the match had one by the moment, and it was corrected later", _a_score_that_was_corrected),
    ("the packet tells two fewer than today and one came later", _two_fewer_than_today),
    ("the match had one at the moment, lost it and got it back", _first_it_had_one_and_then_it_did_not),
    ("what changed after the moment was the status of the match", _a_change_of_status_and_not_of_the_score),
]


@pytest.mark.parametrize("index", range(len(NOT_THE_BREAK)))
def test_a_number_of_matches_with_a_score_at_the_break_that_nothing_explains_stays_a_violation(side: TacticsWorld, db: psycopg.Connection[Any], index: int) -> None:
    name, arrange = NOT_THE_BREAK[index]
    honest = packet(db, side)
    change = arrange(db, side)
    pid = store_packet(db, honest, built_at=AT) if change is None else handmade(db, side.f["U"], tampered(honest, change), AT)
    old, new = both(db, AT)
    assert old[PROFILE] == found(pid, 14), name
    assert new[PROFILE] == found(pid, 14) and new[PROFILE_HALF_TIME] == nothing(0), name


def test_the_goals_of_the_matches_read_are_judged_before_the_break(side: TacticsWorld, db: psycopg.Connection[Any]) -> None:
    """A side whose goals are not the matches' is a violation whatever came later at the break: one fault explained does not excuse another."""
    def more_goals(c: dict[str, Any]) -> None:
        c["dossier"]["tactics"]["home"]["goals"]["total_for"] += 1
    pid = handmade(db, side.f["U"], tampered(packet(db, side), more_goals), AT)
    score_at_the_break(db, side.f["F"], (1, 0), on_record=AT + timedelta(hours=20))
    _old, new = both(db, AT)
    assert new[PROFILE] == found(pid, 14) and new[PROFILE_HALF_TIME] == nothing(0)


# ── a forecast being written at the packet's moment ───────────────────────────────────────────────────────────


@pytest.fixture
def forecasts(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> ForecastWorld:
    monkeypatch.setenv("FBI_FORECAST_SEAL", "off")
    return ForecastWorld(db, seed)


LATER = STATED + timedelta(hours=2)
"""When PrediGol states the match again (14:00)."""
MOMENT = LATER + timedelta(minutes=1)
"""The moment of a packet that still carries the forecast of 12:00."""


def restated(w: ForecastWorld, fid: int, at: datetime = LATER, *, shift: float = 0.12) -> None:
    w.predict_all(fid, "dixon_coles", cutoff=CUT + (at - STATED) / 2, shift=shift)
    w.write(fid, at)


def a_pass(db: psycopg.Connection[Any], at: datetime, closed: datetime | None, *, job: str = v11.PASS) -> None:
    """The row of the pass that stated the forecasts of ``at``, as ``fbi.picks.pipeline.run_pipeline`` opens and closes it."""
    db.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, params, started_at, finished_at, status) VALUES (%s, %s, %s, %s, %s, %s)",
               (job, job, Jsonb({"at": at.isoformat(), "apply": True}), at + timedelta(milliseconds=1), closed, "running" if closed is None else "completed"))


def carried(w: ForecastWorld) -> tuple[int, dict[str, Any]]:
    fid = forecast_world(w, champion=False)
    return fid, copy.deepcopy(forecast_packet(w, fid).content)  # read at 13:00: the forecast of 12:00


def test_an_honest_forecast_passes_the_same_checks_as_in_v9(forecasts: ForecastWorld, db: psycopg.Connection[Any]) -> None:
    fid = forecast_world(forecasts)
    store_packet(db, forecast_packet(forecasts, fid), built_at=READ)
    old, new = both(db, READ)
    assert old[FORECAST] == new[FORECAST] == nothing(3) and new[FORECAST_EXPLAINED] == nothing(0)


@pytest.mark.parametrize("closed", [LATER + timedelta(minutes=3), None])
def test_a_forecast_whose_pass_had_not_closed_at_the_packets_moment_is_explained(forecasts: ForecastWorld, db: psycopg.Connection[Any], closed: datetime | None) -> None:
    """17 Dec 2026: the pass of 15:05:33 closed at 15:09:02, and fifteen markets of packets built at 15:06:34 carried the forecast before it."""
    fid, content = carried(forecasts)
    restated(forecasts, fid)
    a_pass(db, LATER, closed)
    pid = forecast_handmade(forecasts, fid, content, MOMENT)
    old, new = both(db, MOMENT)
    assert old[FORECAST] == found(pid, 3, 3), "to v9 the forecast of 14:00 was known at 14:01"
    assert new[FORECAST] == nothing(3) and new[FORECAST_EXPLAINED] == one(pid, 3)


def _closed_before_the_moment(db: psycopg.Connection[Any], w: ForecastWorld, fid: int) -> None:
    a_pass(db, LATER, LATER + timedelta(seconds=30))


def _no_pass(db: psycopg.Connection[Any], w: ForecastWorld, fid: int) -> None:
    pass


def _a_pass_of_another_moment(db: psycopg.Connection[Any], w: ForecastWorld, fid: int) -> None:
    a_pass(db, LATER + timedelta(microseconds=1), None)


def _another_job_of_that_moment(db: psycopg.Connection[Any], w: ForecastWorld, fid: int) -> None:
    a_pass(db, LATER, None, job="family_forecasts")


def _a_moment_that_is_not_one(db: psycopg.Connection[Any], w: ForecastWorld, fid: int) -> None:
    db.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, params, started_at, status) VALUES (%s, %s, %s, %s, 'running')",
               (v11.PASS, v11.PASS, Jsonb({"at": "about two"}), LATER))


def _one_of_two_was_there_to_be_read(db: psycopg.Connection[Any], w: ForecastWorld, fid: int) -> None:
    restated(w, fid, LATER - timedelta(minutes=30), shift=0.06)
    a_pass(db, LATER - timedelta(minutes=30), LATER - timedelta(minutes=28))
    a_pass(db, LATER, None)


THERE_TO_BE_READ: list[tuple[str, Callable[[psycopg.Connection[Any], ForecastWorld, int], None]]] = [
    ("the pass had closed before the packet's moment", _closed_before_the_moment),
    ("no pass answers for the forecast", _no_pass),
    ("the open pass is of another moment", _a_pass_of_another_moment),
    ("the open run of that moment is another job's", _another_job_of_that_moment),
    ("the row of the run does not say a moment", _a_moment_that_is_not_one),
    ("of two newer forecasts, one's pass had closed", _one_of_two_was_there_to_be_read),
]


@pytest.mark.parametrize("index", range(len(THERE_TO_BE_READ)))
def test_a_newer_forecast_that_was_there_to_be_read_stays_a_violation(forecasts: ForecastWorld, db: psycopg.Connection[Any], index: int) -> None:
    name, arrange = THERE_TO_BE_READ[index]
    fid, content = carried(forecasts)
    arrange(db, forecasts, fid)
    restated(forecasts, fid)
    pid = forecast_handmade(forecasts, fid, content, MOMENT)
    old, new = both(db, MOMENT)
    assert new[FORECAST] == old[FORECAST] == found(pid, 3, 3) and new[FORECAST_EXPLAINED] == nothing(0), name


FAULTY: list[tuple[str, Callable[[list[dict[str, Any]]], None]]] = [
    ("a forecast of after the packet's moment", lambda ms: ms[0].update(known_at=(MOMENT + timedelta(minutes=5)).isoformat())),
    ("a forecast that was never stated", lambda ms: ms[1].update(known_at=(STATED - timedelta(minutes=3)).isoformat())),
    ("a forecast of another model than the one stored", lambda ms: ms[2].update(model="poisson")),
]


@pytest.mark.parametrize("index", range(len(FAULTY)))
def test_an_open_pass_explains_nothing_else_of_a_forecast(forecasts: ForecastWorld, db: psycopg.Connection[Any], index: int) -> None:
    name, change = FAULTY[index]
    fid = forecast_world(forecasts)
    a_pass(db, STATED, None)  # the pass that stated the forecast the packet carries is open: it is not what is wrong with it
    a_pass(db, MOMENT + timedelta(minutes=5), None)
    pid = forecast_handmade(forecasts, fid, forecast_tampered(forecast_packet(forecasts, fid), change), MOMENT)
    old, new = both(db, MOMENT)
    assert new[FORECAST] == old[FORECAST] == found(pid, 3) and new[FORECAST_EXPLAINED] == nothing(0), name


# ── a meeting read again by the post-match job ───────────────────────────────────────────────────────────────


def coach_claim(c: dict[str, Any]) -> None:
    c["h2h"]["meetings"][1]["coach_changed"] = {"home": True, "away": None}


def test_an_honest_head_to_head_passes_the_same_checks_as_in_v9(db: psycopg.Connection[Any], seed: Seed) -> None:
    _w, match, _ = played(db, seed)
    store_packet(db, h2h_packet(db, match), built_at=h2h_world.AT)
    old, new = both(db, h2h_world.AT)
    assert old[MEETINGS] == new[MEETINGS] == nothing(4) and new[MEETINGS_EXPLAINED] == nothing(0)


def test_a_meeting_read_again_after_the_moment_is_explained_by_when_its_sheet_was_first_seen(db: psycopg.Connection[Any], seed: Seed) -> None:
    """17 Dec 2026: the two sides had met the evening before; the packet of 19:56 said the coaches were the same, and at 21:36 the post-match job read that meeting
    again, which moved the moment its line-ups say they were fetched."""
    w, match, _ = played(db, seed)
    honest = h2h_packet(db, match)
    cited = int(honest.content["h2h"]["meetings"][1]["fixture_id"])
    w.bench(cited, "home", 7, "The coach", h2h_world.AT - timedelta(days=1))
    db.execute("UPDATE core.fixture_lineups SET fetched_at = %s WHERE fixture_id = %s", (h2h_world.AT + timedelta(hours=1), cited))
    pid = h2h_handmade(db, match, h2h_tampered(honest, coach_claim))
    old, new = both(db, h2h_world.AT)
    assert old[MEETINGS] == found(pid, 4), "v9 reads the moment the line-up says today"
    assert new[MEETINGS] == nothing(4) and new[MEETINGS_EXPLAINED] == one(pid)


def test_a_sheet_nobody_had_seen_by_the_moment_explains_no_coach(db: psycopg.Connection[Any], seed: Seed) -> None:
    w, match, _ = played(db, seed)
    honest = h2h_packet(db, match)
    cited = int(honest.content["h2h"]["meetings"][1]["fixture_id"])
    w.bench(cited, "home", 7, "The coach", h2h_world.AT + timedelta(hours=1))
    pid = h2h_handmade(db, match, h2h_tampered(honest, coach_claim))
    old, new = both(db, h2h_world.AT)
    assert new[MEETINGS] == old[MEETINGS] == found(pid, 4) and new[MEETINGS_EXPLAINED] == nothing(0)


@pytest.mark.parametrize("index", range(7))
def test_v11_catches_every_head_to_head_v9_catches(db: psycopg.Connection[Any], seed: Seed, index: int) -> None:
    w, match, ids = played(db, seed)
    other = w.fixture("league", 0, 2, h2h_world.AT - timedelta(days=20), result=(5, 0))
    name, change = h2h_cases(ids, other)[index]
    pid = h2h_handmade(db, match, h2h_tampered(h2h_packet(db, match), change))
    old, new = both(db, h2h_world.AT)
    assert new[MEETINGS] == old[MEETINGS] and new[MEETINGS]["violations"] == 1 and new[MEETINGS]["examples"] == [pid], name
    assert new[MEETINGS_EXPLAINED] == nothing(0), name
