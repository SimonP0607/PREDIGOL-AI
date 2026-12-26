"""The families with their level re-adjusted every week, in a real database (sixth axis, IA-564, ``family-level-v1``).

The pure parts are in tests/unit/test_family_level_ia564.py. Here: one pass after the families' writes the same markets under a version of
its own and models of its own; with no level to apply the numbers are the family's; a recorded level moves the means and is read back,
never measured twice; a new week is a new record; nothing is written where the family wrote nothing; a family that fails costs the others
nothing; no page reads any of it; and the scoreboard grades the two versions on what the match turned out to be."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.services import forecast as page
from fbi.families import forecast as family
from fbi.families import job as family_job
from fbi.families import variants, versioning
from fbi.familylevel import board, job, level

from .knowledge_world import World
from .test_families_forecast import AT, catalogue, played, small_window, stored, upcoming, w  # noqa: F401  (the world and its fixtures)
from .test_families_score import NOW, play

pytestmark = pytest.mark.integration

BLOCK = level.block_start(AT)
CORNERS = next(s for s in family.SPECS if s.key == "corners_ft")


@pytest.fixture(autouse=True)
def fresh_dispersions() -> None:
    """The memory of the process is shared by the passes of a test run: every test starts without it."""
    family_job.DISPERSIONS.clear()


def families_pass(db: psycopg.Connection[Any], ids: list[int], at: Any = AT) -> family.FamilyReport:
    return family.write_family_forecasts(db, at=at, code_version="test", fixture_ids=ids, dispersions=family_job.DISPERSIONS)


def level_pass(db: psycopg.Connection[Any], ids: list[int], at: Any = AT) -> job.PassReport:
    return job.run_pass(db, now=at, code_version="test", commit=False, fixture_ids=ids)


def said(rows: list[tuple[Any, ...]]) -> list[tuple[str, float, str, float]]:
    return [(str(r[0]), float(r[1]), str(r[2]), float(r[3])) for r in rows]


def records(db: psycopg.Connection[Any]) -> list[tuple[str, str, str, str, dict[str, Any]]]:
    return [(str(n), str(f), str(v), str(s), dict(h)) for n, f, v, s, h in db.execute(
        "SELECT r.name, r.family, v.version, v.status, v.hyperparameters FROM models.model_versions v JOIN models.model_registry r "
        "ON r.id = v.model_id WHERE r.name LIKE 'family-%%-level' ORDER BY r.name, v.id").fetchall()]


def test_one_pass_writes_the_familys_markets_under_a_version_and_models_of_its_own(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db)
    played(w)
    fid = upcoming(w)
    families_pass(db, [fid])
    theirs = stored(db, fid)
    report = level_pass(db, [fid])
    assert report.targets == 1 and report.not_fit == 0 and report.block == BLOCK and not report.failed, report.summary()
    assert all(report.specs[s.key].markets_written > 0 and report.specs[s.key].without_family == 0 for s in family.SPECS), report.summary()

    ours = stored(db, fid, level.VERSION)
    assert said(ours) == said(theirs), "one match a day is too few for a level: the numbers are the family's, to the last digit"
    assert {r[8] for r in ours} == {level.model_of(s) for s in family.SPECS} and not {r[8] for r in ours} & {r[8] for r in theirs}
    assert {(r[6], r[7]) for r in ours} == {("UNCALIBRATED", "no_champion")} and {r[0]: r[5] for r in ours} == {r[0]: r[5] for r in theirs}
    assert stored(db, fid) == theirs, "the family's rows are as they were"
    assert db.execute("SELECT DISTINCT version FROM models.match_forecasts ORDER BY 1").fetchall() == [(level.VERSION,), (family.VERSION,)]

    found = records(db)
    assert [(n, f, s) for n, f, _, s, _ in found] == [(level.model_of(s), "counts", "experimental") for s in sorted(family.SPECS, key=lambda x: x.model)]
    for (_, _, version, _, hyper), spec in zip(found, sorted(family.SPECS, key=lambda x: x.model), strict=True):
        assert version == versioning.version_string(job.spec_of(spec, BLOCK)) and f"@{BLOCK:%Y-%m-%d}@" in version
        assert hyper["family_model"] == spec.model and hyper["level_block"] == BLOCK.isoformat() and set(hyper["level"]) == set(spec.measures)
        assert all(f["why"] == level.FEW.format(minimum=200) and (f["home"], f["away"]) == (1.0, 1.0) and 20 <= f["matches"] <= 30 for f in hyper["level"].values())
    assert all(report.specs[s.key].measured for s in family.SPECS), "the first pass of the week measures it and records it"

    again = level_pass(db, [fid], AT + timedelta(hours=1))
    assert again.rows_written == 0 and all(r.unchanged > 0 and not r.measured for r in again.specs.values()), "a second pass has nothing new to say"
    assert records(db) == found, "and the week is recorded once"


def test_a_recorded_level_is_read_back_and_moves_the_means_of_its_family_only(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db)
    played(w)
    fid = upcoming(w)
    families_pass(db, [fid])
    theirs = {(r[0], float(r[1]), r[2]): float(r[3]) for r in stored(db, fid)}
    week = level.WeekLevel(BLOCK, {"corners_ft": level.Factor(1.1, 1.1, 1500)})
    version_id = job.record(db, CORNERS, week, code_version="test")
    assert job.recorded(db, CORNERS, BLOCK) == (version_id, week)

    report = level_pass(db, [fid])
    assert not report.specs["corners_ft"].measured and report.specs["corners_ft"].level == week.as_json(), "read from its record"
    ours = {(r[0], float(r[1]), r[2]): float(r[3]) for r in stored(db, fid, level.VERSION)}
    assert ours.keys() == theirs.keys()
    overs = [k for k in ours if k[0] in ("CORNERS_OU", "CORNERS_OU_HOME") and k[2] == "Over"]
    assert len(overs) > 20 and all(ours[k] >= theirs[k] for k in overs), "a tenth more corners expected: no over is less likely"
    assert sum(ours[k] - theirs[k] > 0.02 for k in overs) > 5, "and the lines near the mean move by points"
    assert all(ours[k] == theirs[k] for k in ours if not k[0].startswith("CORNERS")), "the other families are as they state them"
    assert {r[9] for r in stored(db, fid, level.VERSION) if r[0].startswith("CORNERS")} == {version_id}, "each row names the week's version"


def test_the_level_is_measured_once_a_week_and_a_new_week_is_a_new_record(db: psycopg.Connection[Any], w: World,  # noqa: F811
                                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    catalogue(db)
    played(w)
    fid = upcoming(w)
    families_pass(db, [fid])
    first = level_pass(db, [fid])
    week = first.specs["corners_ft"].level["corners_ft"]
    assert first.specs["corners_ft"].measured and 20 <= week["matches"] <= 30 and week["observed"] is not None
    assert week["why"] in ("", level.OUT_OF_BOUNDS.format(low=0.75, high=1.35)), "measured on the matches of the four weeks before"
    stated = stored(db, fid, level.VERSION)

    measure = level.measure_week
    monkeypatch.setattr(job, "measure_week", lambda *a, **k: pytest.fail("a week that is recorded is never measured again"))
    second = level_pass(db, [fid], AT + timedelta(hours=3))
    assert not second.specs["corners_ft"].measured and second.specs["corners_ft"].level == first.specs["corners_ft"].level
    assert second.rows_written == 0 and stored(db, fid, level.VERSION) == stated
    monkeypatch.setattr(job, "measure_week", measure)

    later = AT + timedelta(days=7)
    assert level.block_start(later) == BLOCK + timedelta(days=7)
    other = upcoming(w, home=2, away=3, when=timedelta(days=8))
    family_job.DISPERSIONS.clear()
    families_pass(db, [other], later)
    third = level_pass(db, [other], later)
    assert third.block == BLOCK + timedelta(days=7) and all(r.measured for r in third.specs.values()), third.summary()
    assert len(records(db)) == 2 * len(family.SPECS), "a week, a version of each levelled model"
    assert len({v for _, _, v, _, _ in records(db)}) == 2 * len(family.SPECS)


def test_nothing_is_written_where_the_family_wrote_nothing(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db)
    played(w)
    fid = upcoming(w)
    report = level_pass(db, [fid])
    assert report.rows_written == 0 and all(r.without_family > 0 and r.markets_written == 0 for r in report.specs.values()), report.summary()
    assert stored(db, fid, level.VERSION) == [] and stored(db, fid) == []
    assert "without the family" in report.summary()


def test_a_family_that_fails_costs_the_others_nothing(db: psycopg.Connection[Any], w: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    catalogue(db)
    played(w)
    fid = upcoming(w)
    families_pass(db, [fid])
    real = job._run_spec

    def flaky(conn: psycopg.Connection[Any], spec: family.Spec, *args: Any, **kwargs: Any) -> None:
        real(conn, spec, *args, **kwargs)
        if spec.key == "corners_ft":
            raise RuntimeError("after its rows were written")

    monkeypatch.setattr(job, "_run_spec", flaky)
    report = level_pass(db, [fid])
    assert "after its rows" in report.specs["corners_ft"].error and report.specs["corners_ft"].rows_written == 0
    assert report.failed == ["corners_ft: RuntimeError: after its rows were written"]
    assert {r[5] for r in stored(db, fid, level.VERSION)} == {"GOALS_HALF", "CARDS", "YELLOW"}, "a family is written whole or not at all"
    assert not [n for n, *_ in records(db) if n == "family-corners_ft-level"], "nor is its week recorded"


def test_a_pass_with_nothing_upcoming_writes_nothing_and_records_no_week(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db)
    played(w)
    report = level_pass(db, [])
    assert report.targets == 0 and report.specs == {} and records(db) == []


def test_no_page_reads_the_levelled_version(db: psycopg.Connection[Any], w: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    catalogue(db)
    played(w)
    fid = upcoming(w)
    families_pass(db, [fid])
    job.record(db, CORNERS, level.WeekLevel(BLOCK, {"corners_ft": level.Factor(1.1, 1.1, 1500)}), code_version="test")
    level_pass(db, [fid])
    assert said(stored(db, fid, level.VERSION)) != said(stored(db, fid)), "the two versions say different things here"
    seen = AT + timedelta(hours=1)
    body = page.match_forecast(db, fid, preview=True, at=seen).data
    assert body is not None and not body.forecast.data and body.families is not None
    shown = sorted((m.market, float(ln.line), o.selection, float(o.probability)) for m in body.families.data for ln in m.lines for o in ln.outcomes)
    assert shown == sorted(said(stored(db, fid))), "the owner's preview shows the family, whole, and not one levelled number"
    assert {m.model for m in body.families.data} == {s.model for s in family.SPECS}
    for users in ("0", "1"):
        monkeypatch.setenv(page.USERS_SWITCH, users)
        answer = page.match_forecast(db, fid, preview=False, at=seen)
        assert answer.data is None or (answer.data.families is None and not answer.data.forecast.data)


def test_the_scoreboard_grades_the_two_versions_on_what_the_match_turned_out_to_be(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db)
    played(w)
    fid = upcoming(w)
    families_pass(db, [fid])
    job.record(db, CORNERS, level.WeekLevel(BLOCK, {"corners_ft": level.Factor(1.1, 1.1, 1500)}), code_version="test")
    level_pass(db, [fid])
    empty = board.read(db, now=NOW, days=14, wait_hours=30)
    assert empty["families"] == {} and empty["left_out"]["ungradable"] == empty["paired_rows"] > 0, "nothing is graded before the match is over"

    play(w, fid)  # 7 corners v 4, 2-0 at the break and 3-1 at the end, 2 + 3 yellows and one red
    report = board.read(db, now=NOW, days=14, wait_hours=30)
    assert set(report["families"]) == {s.key for s in family.SPECS} and report["family_only"] == 0 == report["level_only"]
    assert all(f["matches"] == 1 and f["rows"] > 0 and f["verdict"] == board.NOT_YET for f in report["families"].values())
    corners = report["families"]["corners_ft"]
    line = next(x for x in corners["lines"] if (x["key"], x["line"], x["selection"]) == ("CORNERS_OU", 10.5, "Over"))
    assert line["happened"] == 1.0 and line["level"] > line["family"], "eleven corners: the over the levelled version found likelier came in"
    assert corners["log_loss_level"] != corners["log_loss_family"]
    halves = report["families"]["goals_halves"]
    assert halves["log_loss_diff"] == pytest.approx(0.0, abs=1e-12), "no level, the same numbers, the same loss"
    assert not any(x["selection"] == "Under" for f in report["families"].values() for x in f["lines"])
    weeks = report["levels"]
    assert {(x["family"], x["block"]) for x in weeks} == {(s.key, f"{BLOCK:%Y-%m-%d}") for s in family.SPECS}
    assert next(x for x in weeks if x["family"] == "corners_ft")["level"]["corners_ft"]["home"] == 1.1
    assert board.levels(db, since=BLOCK + timedelta(days=1)) == [], "a week is listed from the Monday it began"
