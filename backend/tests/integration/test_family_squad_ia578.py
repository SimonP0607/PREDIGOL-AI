"""The counts of a match stated again with their match, in a real database (sixth axis, IA-578 and IA-582, ``family-match-v1``).

The pure parts are in tests/unit/test_family_squad_ia578.py and test_family_cross_ia582.py. Here: a match of which neither its teams' ratings nor who is
missing are known has no rows; with a man on the provider's list its counts are stated again under a version and models of their own, beside the ones they
start from, and a second pass writes nothing; when he comes back the next pass says so; the two official sheets take the place of the list as soon as they
are in, once; how strong each side is and another count of the match move every match, and both things together multiply; nothing learnt after the moment
of the pass is read; and a reader gets these figures only while the switch is on."""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.api.services import reader_lines
from fbi.familylevel import cross, match_job, own, squad
from fbi.market import reader_lines as rl

from .knowledge_world import World
from .test_families_forecast import AT, catalogue, small_window, stored, upcoming, w  # noqa: F401  (the world and its fixtures)
from .test_family_own_ia567 import KEYS, shooting

pytestmark = pytest.mark.integration

HOME, AWAY = list(range(101, 117)), list(range(201, 217))
"""The men of the two teams: the first eleven play every minute and the last five never do; the first three of each take its shots."""
KICKOFF = AT + timedelta(days=1)
WAY = {"used": True, "matches": 9000, "own": {"shots_out": -0.5}, "rival": {"minutes_out": 0.5}, "own_usual": {"shots_out": 0.0},
       "rival_usual": {"minutes_out": 0.0}, "limits": [0.5, 2.0]}

def says(count: str, **weights: float) -> dict[str, Any]:
    """What a match does to a count, as the measurement file holds it: nothing but these weights."""
    parts = cross.PARTS if cross.OTHER[count] else cross.PARTS[:4]
    return {"used": True, "other": cross.OTHER[count], "matches": 18000, "level": [0.0, 0.0], "weights": {p: weights.get(p, 0.0) for p in parts},
            "usual": dict.fromkeys(parts, 0.0), "limits": [0.5, 2.0], "spread": [1.0, 1.0, 1.0]}


EFFECTS = match_job.Measured(
    cross.parse({"version": cross.VERSION, "from": "2033-06-01", "to": "2035-01-01", "counts": {c: says(c, strength=0.2) for c in cross.OTHER}}),
    squad.parse({"version": squad.VERSION, "from": "2034-01-01", "to": "2035-02-01", "counts": {key: {"sheet": WAY, "list": WAY} for key in match_job.READ_FROM}}))


def lived(w: World) -> int:  # noqa: F811
    """The history of the shots, the men of the last matches of the two teams, and a match of theirs tomorrow with its counts stated."""
    shooting(w)
    ids = {t: i for i, t in enumerate(w.team)}
    rows = w.db.execute("SELECT id, home_team_id, away_team_id, kickoff_at FROM core.fixtures WHERE kickoff_at >= %s ORDER BY kickoff_at",
                        (AT - timedelta(days=60),)).fetchall()
    for fid, home, away, kickoff in rows:
        for side, team in (("home", ids[home]), ("away", ids[away])):
            men = {0: HOME, 1: AWAY}.get(team)
            if men is not None:
                w.men(fid, side, [(man, {"minutes": 90 if i < 11 else None, "shots_total": 4 if i < 3 else 0, "is_substitute": i >= 11}) for i, man in enumerate(men)],
                      fetched=kickoff + timedelta(hours=4))
    fid = upcoming(w)
    own.run_pass(w.db, now=AT, code_version="test", commit=False, fixture_ids=[fid])
    return fid


def listed(w: World, fid: int, man: int, at: datetime, *, status: str = "LISTED", kind: str = "Missing Fixture") -> None:  # noqa: F811
    w.db.execute("INSERT INTO core.player_availability_obs (fixture_id, source, provider_player_id, observed_at, status, provider_fixture_id, absence_type, payload_hash, "
                 "origin, normalizer_version) VALUES (%s, 'api-football', %s, %s, %s, 1, %s, %s, 'answer', 'v1')", (fid, man, at, status, kind, w.hash))


def sheets(w: World, fid: int, home: list[int], away: list[int], at: datetime) -> None:  # noqa: F811
    """The two official sheets: the first eleven start and the rest sit."""
    for side, men in (("home", home), ("away", away)):
        w.sheet(fid, side, "4-4-2", men, fetched=at)
        w.db.execute("UPDATE core.fixture_lineup_players SET is_starter = false WHERE fixture_id = %s AND team_side = %s AND provider_player_id = ANY(%s)",
                     (fid, side, men[11:]))


def again(db: psycopg.Connection[Any], ids: list[int] | None, at: datetime = AT, *, every: bool = True) -> match_job.PassReport:
    return match_job.run_pass(db, now=at, code_version="test", commit=False, fixture_ids=ids, every=every, effects=EFFECTS)


def overs(db: psycopg.Connection[Any], fid: int, version: str, key: str) -> dict[Decimal, float]:
    """The newest chance of passing each line."""
    return {r[1]: float(r[3]) for r in sorted(stored(db, fid, version), key=lambda r: r[10]) if r[0] == key and r[2] == "Over"}


def test_nobody_known_to_be_missing_says_nothing_and_a_man_on_the_list_moves_both_sides(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    fid = lived(w)
    before = stored(db, fid, own.VERSION)
    report = again(db, [fid])
    assert (report.targets, report.unknown, report.crossed, report.rows_written) == (1, 1, 0, 0) and stored(db, fid, match_job.VERSION) == []

    listed(w, fid, HOME[0], AT - timedelta(hours=5))
    listed(w, fid, HOME[1], AT - timedelta(hours=5), kind="Questionable")
    listed(w, fid, AWAY[0], AT + timedelta(minutes=1))
    report = again(db, [fid])
    rows = stored(db, fid, match_job.VERSION)
    assert report.by_basis == {"list": 1} and not report.not_understood and report.rows_written == len(rows) > 0
    # no corners, cards nor shots with the level of the competition here: the counts that are stated again are the two read from the version of the fouls
    assert {(r[5], r[8], r[6], r[7]) for r in rows} == {("SOT", "family-shots_on_target_ft-match-list", "UNCALIBRATED", "no_champion"),
                                                        ("FOULS", "family-fouls_ft-match-list", "UNCALIBRATED", "no_champion")}
    assert {(r[0], r[1], r[2]) for r in rows} == {(r[0], r[1], r[2]) for r in before if r[5] in ("SOT", "FOULS")}, "the markets of the version it starts from"
    assert stored(db, fid, own.VERSION) == before, "which is not touched"
    gone = match_job.usual_of(db, w.team[:2], AT)[w.team[0]].parts[HOME[0]]
    assert report.factors["shots_on_target_ft"] == pytest.approx([math.exp(-0.5 * gone[1]), math.exp(0.5 * gone[0])]), (
        "the doubtful one is not out, and what was learnt after the moment is not known")
    plain, now = (overs(db, fid, v, "SOT_OU_HOME") for v in (own.VERSION, match_job.VERSION))
    assert all(now[ln] < plain[ln] for ln in plain), "a third of its shots is out: it shoots less at any line"
    plain, now = (overs(db, fid, v, "SOT_OU_AWAY") for v in (own.VERSION, match_job.VERSION))
    assert all(now[ln] > plain[ln] for ln in plain), "and its rival more"
    (kept,) = db.execute("SELECT v.hyperparameters, v.train_from, v.n_train, v.version FROM models.model_versions v JOIN models.model_registry r ON r.id = v.model_id "
                         "WHERE r.name = 'family-shots_on_target_ft-match-list'").fetchall()
    assert kept[0]["effect"] == WAY and kept[0]["basis"] == "list" and kept[0]["read_from"] == own.VERSION and kept[2] == 18000
    assert str(kept[1]) == "2033-06-01" and f"match={EFFECTS.cross.digest},squad=list:{EFFECTS.squad.digest}" in kept[3]

    second = again(db, [fid], AT + timedelta(seconds=30))
    assert second.rows_written == 0 and second.unchanged == report.markets_written and stored(db, fid, match_job.VERSION) == rows

    listed(w, fid, HOME[0], AT + timedelta(minutes=30), status="CLEARED")
    listed(w, fid, AWAY[0], AT + timedelta(minutes=31), status="CLEARED")
    third = again(db, [fid], AT + timedelta(hours=1))
    assert not third.by_basis and third.rows_written > 0 and third.factors["shots_on_target_ft"] == [1.0, 1.0]
    plain, now = (overs(db, fid, v, "SOT_OU_HOME") for v in (own.VERSION, match_job.VERSION))
    assert all(now[ln] == pytest.approx(plain[ln], abs=0.0051) for ln in plain), "nobody is missing any more, and the figure says so"


def test_the_sheets_take_the_place_of_the_list_once_and_only_when_both_are_in(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    fid = lived(w)
    listed(w, fid, HOME[0], AT - timedelta(hours=5))
    again(db, [fid])
    soon = KICKOFF - timedelta(hours=1)
    w.sheet(fid, "home", "4-4-2", HOME[1:12], fetched=soon - timedelta(minutes=2))
    assert match_job.due(db, soon) == [], "one sheet alone is not the match"
    db.execute("DELETE FROM core.fixture_lineups WHERE fixture_id = %s", (fid,))
    sheets(w, fid, [*HOME[1:12], *HOME[12:], 901, 902], AWAY, soon - timedelta(minutes=2))
    assert match_job.due(db, soon - timedelta(minutes=3)) == [], "not known yet"
    assert match_job.due(db, soon) == [fid] and match_job.due(db, KICKOFF - timedelta(hours=3)) == []

    report = again(db, None, soon, every=False)
    assert report.by_basis == {"sheet": 1} and report.targets == 1 and report.rows_written > 0
    newest = [r for r in stored(db, fid, match_job.VERSION) if r[10] == soon]
    assert {r[8] for r in newest} == {"family-shots_on_target_ft-match-sheet", "family-fouls_ft-match-sheet"}, "another way of knowing is another model: it is said again"
    assert match_job.bases_of(r[8] for r in stored(db, fid, match_job.VERSION)) == {"sheet", "list"}
    assert match_job.due(db, soon + timedelta(minutes=5)) == [], "stated once"
    assert again(db, None, soon + timedelta(minutes=5), every=False).targets == 0
    assert again(db, [fid], KICKOFF - timedelta(minutes=30)).rows_written == 0


def rated(w: World, ratings: dict[int, float], *, matches: int = cross.MIN_RATED, computed: datetime = AT - timedelta(hours=9)) -> None:  # noqa: F811
    """A run of the ratings: each team with what it has after its last ``matches``; and, of the last one, a rating nobody knows yet."""
    (run,) = w.db.execute("INSERT INTO raw.ingestion_runs (job_name, status, params) VALUES ('elo_refresh', 'completed', '{}') RETURNING id").fetchone()  # type: ignore[misc]
    for team, rating in ratings.items():
        played = w.db.execute("SELECT id, kickoff_at FROM core.fixtures WHERE (home_team_id = %(t)s OR away_team_id = %(t)s) AND kickoff_at < %(at)s "
                              "ORDER BY kickoff_at DESC LIMIT %(n)s", {"t": w.team[team], "at": AT, "n": matches}).fetchall()
        assert len(played) == matches
        for i, (fid, kickoff) in enumerate(played):
            w.db.execute("INSERT INTO features.elo_ratings (elo_version, run_id, team_id, fixture_id, kickoff_at, rating_before, rating_after, expected_score, actual_score, "
                         "k_factor, margin_multiplier, computed_at) VALUES ('elo-v2.0', %s, %s, %s, %s, 1500, %s, 0.5, 0.5, 20, 1, %s)",
                         (run, w.team[team], fid, kickoff, rating if i == 0 else 1400.0, computed))


def test_how_strong_each_side_is_moves_every_match_and_with_who_is_missing_they_multiply(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    fid = lived(w)
    rated(w, {0: 1650.0, 1: 1500.0}, matches=cross.MIN_RATED - 1)
    assert again(db, [fid]).unknown == 1, "nine rated matches are not enough for a rating to say something"
    db.execute("DELETE FROM features.elo_ratings")
    rated(w, {0: 1650.0, 1: 1500.0})
    rated(w, {0: 1200.0, 1: 1900.0}, computed=AT + timedelta(minutes=1))
    stronger = (1650 + 65 - 1500) * math.log(10) / 400
    assert match_job.strengths(db, {fid: (w.team[0], w.team[1])}, AT) == {fid: pytest.approx(stronger)}, "the last run known by the moment, with the ground counted"

    report = again(db, [fid])
    rows = stored(db, fid, match_job.VERSION)
    assert (report.crossed, report.unknown, dict(report.by_basis)) == (1, 0, {}) and report.rows_written == len(rows) > 0
    assert {r[8] for r in rows} == {"family-fouls_ft-match"}, "the shots on target are read beside the shots, which are not stated here"
def test_a_reader_gets_them_only_while_the_switch_is_on(db: psycopg.Connection[Any], w: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    catalogue(db, KEYS)
    fid = lived(w)
    listed(w, fid, HOME[0], AT - timedelta(hours=5))
    again(db, [fid])

    class Open(rl.Gate):
        def allows(self, unit: str, line: Decimal) -> bool:
            return True

    def told(**how: Any) -> tuple[float, tuple[str, datetime] | None]:
        found = reader_lines.read(db, fid, at=AT + timedelta(hours=1), stated=[], gate=Open(), **how)
        figure = None if found is None else found.figure("SOT_OU_HOME", "Over", Decimal("4.5"))
        assert found is not None and figure is not None
        return round(figure.p, 6), found.who_plays

    plain, now = (round(overs(db, fid, v, "SOT_OU_HOME")[Decimal("4.5")], 6) for v in (own.VERSION, match_job.VERSION))
    assert plain - now > 0.02
    monkeypatch.setenv("FBI_FAMILY_MATCH", "shadow")
    assert told() == (plain, None) and told(match=True) == (now, ("bajas_conocidas", AT))
    monkeypatch.setenv("FBI_FAMILY_MATCH", "on")
    assert told() == (now, ("bajas_conocidas", AT)) and told(match=False) == (plain, None)
    soon = AT + timedelta(minutes=20)
    sheets(w, fid, HOME, AWAY, soon - timedelta(minutes=1))
    again(db, [fid], soon)
    assert told()[1] == ("alineaciones_oficiales", soon), "once the line-ups are in, the figures say so"


def test_only_one_pass_runs_at_a_time(db: psycopg.Connection[Any], w: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(match_job, "fit_fixtures", lambda *_: (_ for _ in ()).throw(AssertionError("it did not wait")))
    with psycopg.connect(db.info.dsn, password=db.info.password, autocommit=True) as other:
        other.execute("SELECT pg_advisory_lock(%s)", (match_job.LOCK,))
        report = again(db, [1])
        assert report.skipped == "another pass is running" and report.as_log()["skipped"] and report.targets == 0
        other.execute("SELECT pg_advisory_unlock(%s)", (match_job.LOCK,))
