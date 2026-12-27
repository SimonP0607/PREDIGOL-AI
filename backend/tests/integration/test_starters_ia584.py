"""What each man who starts will do, in a real database (sixth axis, IA-584, ``starters-v1``).

The pure parts are in tests/unit/test_starters_ia584.py. Here: a match is said once, when its two official sheets are in and not before; each row holds what it was
computed from; an empty count is a zero and a match in which nobody has one does not bring it; a sheet that is corrected is said again; nothing learnt after the
moment is read and nothing stored is changed; once its matches are played, what was said is set against what the men did, and each week is learnt once and used."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from scripts import ia_starters as script

from fbi.families import forecast as family
from fbi.families import versioning
from fbi.families.rows import MarketProbs
from fbi.familylevel import level, match_job, own, starters, starters_job
from fbi.familylevel.starters import STATS
from fbi.forecasting.match_forecast import store

from .knowledge_world import World
from .test_families_forecast import AT, catalogue, small_window, upcoming, w  # noqa: F401  (the world and its fixtures)
from .test_family_own_ia567 import KEYS, shooting

pytestmark = pytest.mark.integration

HOME, AWAY = list(range(101, 117)), list(range(201, 217))
"""The men of the two teams: the first eleven play every minute and the last five never do; the first three of each take its shots on target."""
KICKOFF = AT + timedelta(days=1)
SOON = KICKOFF - timedelta(minutes=50)
GOAL_KEYS = tuple((f"OU_{side}_{half}", 2, True) for side in ("HOME", "AWAY") for half in ("1H", "2H"))


def goals_said(w: World, fid: int, *, home: float = 1.6, away: float = 1.0) -> None:  # noqa: F811
    """What each side is said to score in each half, as ``family-level-v1`` states it."""
    import math

    version = versioning.ensure_version(w.db, model="family-goals_halves-level", description="x", spec="x", hyper={}, feature_names=["x"], train_from=AT.date(),
                                        train_to=AT.date(), n_train=1, repo_commit="test")
    for side, mean in (("HOME", home), ("AWAY", away)):
        for half in ("1H", "2H"):
            p = 1 - math.exp(-mean / 2)
            probs = MarketProbs(f"OU_{side}_{half}", 0.5, (("Over", p), ("Under", 1 - p)))
            f = family.market_forecast(fid, probs, model="family-goals_halves-level", model_version_id=version, at=AT, digest="x" * 32)
            assert store(w.db, f, at=AT, code_version="test", version=level.VERSION, family="GOALS_HALF") == 2


def lived(w: World) -> int:  # noqa: F811
    """The history of the counts of four teams, the men of the last matches of two of them, and a match of theirs tomorrow with its counts said."""
    shooting(w)
    ids = {t: i for i, t in enumerate(w.team)}
    for fid, home, away, kickoff in w.db.execute("SELECT id, home_team_id, away_team_id, kickoff_at FROM core.fixtures WHERE kickoff_at >= %s ORDER BY kickoff_at",
                                                 (AT - timedelta(days=60),)).fetchall():
        for side, team in (("home", ids[home]), ("away", ids[away])):
            men = {0: HOME, 1: AWAY}.get(team, [300 + 20 * team + i for i in range(16)])
            w.men(fid, side, [(man, {"minutes": 90 if i < 11 else None, "is_substitute": i >= 11, "goals": 1 if i == 0 else None, "assists": 1 if i == 1 else 0,
                                     "shots_on": 2 if i < 3 else None, "fouls_committed": 1 if i < 11 else None, "yellow_cards": int(i in (4, 5)), "red_cards": 0})
                              for i, man in enumerate(men)], fetched=kickoff + timedelta(hours=4))
    w.db.execute("ANALYZE core.fixtures, core.fixture_player_stats")  # the planner has to know that a table of a fresh database is no longer empty
    fid = upcoming(w)
    own.run_pass(w.db, now=AT, code_version="test", commit=False, fixture_ids=[fid])
    goals_said(w, fid)
    return fid


def sheets(w: World, fid: int, home: list[int], away: list[int], at: datetime) -> None:  # noqa: F811
    """The two official sheets: the first eleven start - a goalkeeper, four, three and three - and the rest sit."""
    w.db.execute("DELETE FROM core.fixture_lineups WHERE fixture_id = %s", (fid,))
    for side, men in (("home", home), ("away", away)):
        w.sheet(fid, side, "4-3-3", men, fetched=at)
        for i, man in enumerate(men):
            w.db.execute("UPDATE core.fixture_lineup_players SET is_starter = %s, position = %s WHERE fixture_id = %s AND team_side = %s AND provider_player_id = %s",
                         (i < 11, "FFMDDDDMMFG"[i] if i < 11 else "M", fid, side, man))


def say(db: psycopg.Connection[Any], at: datetime, ids: list[int] | None = None) -> starters_job.PassReport:
    return starters_job.run_pass(db, now=at, code_version="test", commit=False, fixture_ids=ids)


def rows(db: psycopg.Connection[Any], fid: int, at: datetime | None = None) -> dict[tuple[int, str], dict[str, Any]]:
    found = db.execute("SELECT provider_player_id, stat, side, position, side_mean, part, minutes, mean, p_over, past_matches, side_version, model_version_id, known_at, "
                       "input_hash, team_id FROM intel.starter_forecasts WHERE fixture_id = %s ORDER BY known_at", (fid,)).fetchall()
    names = ("man", "stat", "side", "position", "side_mean", "part", "minutes", "mean", "p_over", "past", "side_version", "model_version_id", "known_at", "hash", "team")
    said = [dict(zip(names, r, strict=True)) for r in found]
    return {(r["man"], r["stat"]): r for r in said if at is None or r["known_at"] == at}


def test_a_match_is_said_once_when_its_two_sheets_are_in(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, (*KEYS, *GOAL_KEYS))
    fid = lived(w)
    assert starters_job.due(db, SOON) == [], "no sheet, nobody starts"
    sheets(w, fid, HOME, AWAY, SOON - timedelta(minutes=1))
    assert starters_job.due(db, SOON - timedelta(minutes=2)) == [], "not known yet"
    assert starters_job.due(db, KICKOFF - timedelta(hours=3)) == [] and starters_job.due(db, SOON) == [fid]

    report = say(db, SOON)
    said = rows(db, fid)
    stats = {"goals", "assists", "shots_on", "fouls"}
    assert (report.due, report.matches, report.men, report.rows) == (1, 1, 22, 88) and {s for _, s in said} == stats and len(said) == 88
    assert report.not_said == {"no whole sheet": 0, "cards: its side's count is not known": 1}, "nothing states the cards of this world"
    assert {m for m, _ in said} == {*HOME[:11], *AWAY[:11]}, "who sits is not said"
    for (man, stat), r in said.items():
        assert float(r["mean"]) == pytest.approx(float(r["side_mean"]) * float(r["part"]) * float(r["minutes"]) / 90, rel=1e-3, abs=1e-4), (man, stat)
        assert r["team"] == w.team[0 if man in HOME else 1] and r["side"] == ("home" if man in HOME else "away") and r["past"] >= 25
        chances = [r["p_over"][str(line)] for line in starters.LINES[stat]]
        assert chances == sorted(chances, reverse=True) and all(0 < p < 1 for p in chances)
    assert float(said[(HOME[0], "goals")]["side_mean"]) == pytest.approx(1.6, abs=1e-3) and said[(HOME[0], "goals")]["side_version"] == level.VERSION
    assert said[(HOME[0], "shots_on")]["side_version"] == own.VERSION and said[(HOME[10], "goals")]["position"] == "G"
    assert said[(HOME[0], "goals")]["p_over"]["0.5"] > 5 * said[(HOME[2], "goals")]["p_over"]["0.5"], "he scores every goal of his team"
    assert said[(HOME[1], "assists")]["p_over"]["0.5"] == max(r["p_over"]["0.5"] for (m, s), r in said.items() if s == "assists" and m in HOME)
    assert float(said[(HOME[0], "goals")]["minutes"]) > 88, "he plays every minute"

    assert starters_job.due(db, SOON + timedelta(minutes=5)) == [] and say(db, SOON + timedelta(minutes=5)).due == 0, "said once"
    (kept,) = db.execute("SELECT DISTINCT v.id, r.name, v.hyperparameters->>'file', v.hyperparameters->>'own_since' FROM models.model_versions v "
                         "JOIN models.model_registry r ON r.id = v.model_id WHERE r.name = %s", (starters_job.MODEL,)).fetchall()
    assert {r["model_version_id"] for r in said.values()} == {kept[0]} and kept[2] == starters.load().digest and kept[3] is None

    sheets(w, fid, [HOME[11], *HOME[1:11], HOME[0], *HOME[12:]], AWAY, SOON + timedelta(minutes=10))
    assert starters_job.due(db, SOON + timedelta(minutes=11)) == [fid]
    again = say(db, SOON + timedelta(minutes=11))
    fresh = rows(db, fid, SOON + timedelta(minutes=11))
    assert again.rows == 88 and (HOME[0], "goals") not in fresh and (HOME[11], "goals") in fresh, "the sheet was corrected: he sits"
    assert fresh[(HOME[11], "goals")]["past"] == 0 and float(fresh[(HOME[11], "goals")]["part"]) == pytest.approx(starters.load().stats["goals"].base["F"], abs=1e-4)
    assert say(db, KICKOFF + timedelta(minutes=1), [fid]).rows == 0, "nothing after the kick-off"


def test_an_empty_count_is_a_zero_and_a_match_where_nobody_has_one_does_not_bring_it(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, (*KEYS, *GOAL_KEYS))
    fid = lived(w)
    before = starters_job.past_of(db, [HOME[0], HOME[5]], SOON)
    assert all(p.his["shots_on"] == 0 and p.side["shots_on"] == 6 for p, _ in before[HOME[5]]), "his empty shots are zeros"
    assert {p.minutes for p, _ in before[HOME[0]]} == {90} and all(p.started for p, _ in before[HOME[0]])
    assert starters_job.shown_in(db, [db.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (w.season,)).fetchone()[0]], SOON) != {}  # type: ignore[index]

    played = [r[0] for r in db.execute("SELECT DISTINCT f.id, f.kickoff_at FROM core.fixtures f JOIN core.fixture_player_stats s ON s.fixture_id = f.id ORDER BY f.kickoff_at DESC").fetchall()]
    db.execute("UPDATE core.fixture_player_stats SET shots_on = 0 WHERE fixture_id = ANY(%s)", (played[:20],))
    after = starters_job.past_of(db, [HOME[0]], SOON)[HOME[0]]
    assert sum("shots_on" not in p.side for p, _ in after) > 0 and all("goals" in p.side for p, _ in after), "twenty matches do not bring the shots"
    sheets(w, fid, HOME, AWAY, SOON - timedelta(minutes=1))
    report = say(db, SOON)
    assert report.not_said["shots_on: its competition does not bring it"] == 1 and {s for _, s in rows(db, fid)} == {"goals", "assists", "fouls"}

    db.execute("UPDATE core.fixture_player_stats SET fetched_at = %s", (SOON + timedelta(minutes=1),))
    assert starters_job.past_of(db, [HOME[0]], SOON) == {}, "what was learnt after the moment is not known"


def test_two_sheets_filed_under_the_other_side_are_put_right(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, (*KEYS, *GOAL_KEYS))
    fid = lived(w)
    sheets(w, fid, AWAY, HOME, SOON - timedelta(minutes=1))
    say(db, SOON)
    said = rows(db, fid)
    assert said[(HOME[0], "goals")]["side"] == "home" and said[(HOME[0], "goals")]["team"] == w.team[0] and said[(AWAY[0], "goals")]["side"] == "away"


def finish(w: World, fid: int, *, goal: list[int]) -> None:  # noqa: F811
    """The match is played: everybody's counts come in, a goal each for some."""
    w.db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (fid,))
    for side, men in (("home", HOME), ("away", AWAY)):
        w.men(fid, side, [(man, {"minutes": 90, "is_substitute": i >= 11, "goals": int(man in goal), "assists": 0, "shots_on": int(i < 3), "fouls_committed": int(i < 6),
                                 "yellow_cards": 0, "red_cards": None}) for i, man in enumerate(men) if i < 12], fetched=KICKOFF + timedelta(hours=2))


def test_what_was_said_is_set_against_what_they_did_and_each_week_is_learnt_once(db: psycopg.Connection[Any], w: World, capsys: pytest.CaptureFixture[str],  # noqa: F811
                                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    catalogue(db, (*KEYS, *GOAL_KEYS))
    fid = lived(w)
    monday = level.block_start(KICKOFF + timedelta(days=7))
    body = json.loads(json.dumps(starters.load().measured)) | {"at": (monday - timedelta(days=14)).isoformat()}
    base = starters.parse(body)
    nothing = starters_job.learn_week(db, now=monday - timedelta(days=10), code_version="test", base=base)
    assert nothing == {"week": (monday - timedelta(days=14)).isoformat(), "learnt": False, "why": "the measurement file is of this week"}
    assert starters_job.learn_week(db, now=monday, code_version="test", base=base)["why"] == "nothing stored has been played yet"

    sheets(w, fid, HOME, AWAY, SOON - timedelta(minutes=1))
    starters_job.run_pass(db, now=SOON, code_version="test", commit=False, base=base)
    assert starters_job.said_and_done(db, since=KICKOFF - timedelta(days=1), until=KICKOFF + timedelta(days=1)) == {}
    finish(w, fid, goal=[HOME[0], AWAY[4]])
    done = starters_job.said_and_done(db, since=KICKOFF - timedelta(days=1), until=KICKOFF + timedelta(days=1))
    assert {s: len(r) for s, r in done.items()} == dict.fromkeys(("goals", "assists", "shots_on", "fouls"), 22), "who came on is not a start"
    assert {(r[1], r[7]) for r in done["goals"] if r[7]} == {(HOME[0], 1), (AWAY[4], 1)} and {r[2] for r in done["goals"]} == {"G", "D", "M", "F"}

    assert script.show(db, fid, now=False) == 0 and script.score(db, days=3650, as_json=False) == 0
    printed = capsys.readouterr().out
    assert "22 titulares" in printed and "marca " in printed and "hizo: goals 1" in printed and "Titulares: lo dicho y lo ocurrido" in printed

    report = starters_job.learn_week(db, now=monday + timedelta(hours=3), code_version="test", base=base)
    assert report["learnt"] and report["starts"] == 22 and report["week"] == monday.isoformat() and 0.8 < report["file_weighs"] < 1
    assert starters_job.learn_week(db, now=monday + timedelta(days=2), code_version="test", base=base)["why"] == "already learnt"
    used, known = starters_job.in_force(db, monday + timedelta(days=1), base, code_version="test")
    old, file = starters_job.in_force(db, monday - timedelta(minutes=1), base, code_version="test")
    assert used == report["model_version_id"] != old and file.digest == base.digest != known.digest and known.file == base.file
    assert known.lines[("goals", 0.5)].says(0.2, "F", 1) == pytest.approx(base.lines[("goals", 0.5)].says(0.2, "F", 1), abs=0.01), "one match does not move twelve weeks"
    monkeypatch.setattr(starters, "learnt", lambda *a, **k: pytest.fail("a week that is recorded is never learnt again"))
    starters_job.learn_week(db, now=monday + timedelta(days=3), code_version="test", base=base)


def test_what_is_stored_is_never_changed_and_only_one_pass_runs_at_a_time(db: psycopg.Connection[Any], w: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    catalogue(db, (*KEYS, *GOAL_KEYS))
    fid = lived(w)
    sheets(w, fid, HOME, AWAY, SOON - timedelta(minutes=1))
    say(db, SOON)
    for change in ("UPDATE intel.starter_forecasts SET mean = 1", "DELETE FROM intel.starter_forecasts"):
        with pytest.raises(psycopg.errors.CheckViolation, match="append-only"), db.transaction():
            db.execute(change)
    monkeypatch.setattr(starters_job, "fit_fixtures", lambda *_: (_ for _ in ()).throw(AssertionError("it did not wait")))
    with psycopg.connect(db.info.dsn, password=db.info.password, autocommit=True) as other:
        other.execute("SELECT pg_advisory_lock(%s)", (starters_job.LOCK,))
        report = say(db, SOON, [fid])
        assert report.skipped == "another pass is running" and report.as_log()["skipped"] and report.due == 0
        other.execute("SELECT pg_advisory_unlock(%s)", (starters_job.LOCK,))


def test_the_export_of_the_measurement_has_what_the_walk_reads(db: psycopg.Connection[Any], w: World, tmp_path: Any) -> None:  # noqa: F811
    catalogue(db, (*KEYS, *GOAL_KEYS))
    lived(w)
    db.execute("UPDATE core.competitions SET is_tracked = true")
    out = tmp_path / "men.jsonl.gz"
    assert script.export(db, out, since=AT - timedelta(days=5), until=AT) == 0
    found = list(script.matches([str(out)]))
    assert len(found) >= 4 and all(len(d["men"]) == 22 for d in found), "the men with minutes"
    one = next(m for d in found for m in d["men"] if m[1] == HOME[0])
    assert one[3:] == ["?", 90, 1, 0, 2, 1, 0, False], "his position and the sheet are not known; his counts are"
    assert set(match_job.READ_FROM) >= set(starters_job.TEAM_COUNT.values()) and set(STATS) == {*starters_job.TEAM_COUNT, "goals", "assists"}
