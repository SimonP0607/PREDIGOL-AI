"""The shots, the shots on target and the fouls of a match, in a real database (sixth axis, IA-567 and IA-568, ``family-own-v1``).

The pure parts are in tests/unit/test_family_own_ia567.py. Here: one pass measures and records the week, writes the markets of the
three counts under a version and models of its own, and a second one writes nothing; a recorded week is read back - its level moves the
means and its dispersion is the one stated with - and never measured again; a week without matches enough for a dispersion states
nothing; a count that fails costs the others nothing; the sheet of the match shows them with PrediGol's own odds, and the shots of each half, and no
page shows them; and the scoreboard grades them on what the match turned out to be."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import psycopg
import pytest

from fbi.api.services import forecast as page
from fbi.api.services import market_sheet
from fbi.families import forecast as family
from fbi.families import versioning
from fbi.families.fit import Dispersion
from fbi.familylevel import job, level, own
from fbi.market import sheet

from .knowledge_world import World
from .test_families_forecast import AT, catalogue, small_window, stored, upcoming, w  # noqa: F401  (the world and its fixtures)
from .test_families_score import KICKOFF, NOW

pytestmark = pytest.mark.integration

BLOCK = level.block_start(AT)
SHOTS, ON_TARGET, FOULS = own.SPECS
KEYS = tuple((f"{count}{kind}", 3 if kind == "_1X2" else 2, kind != "_1X2") for count in ("SHOTS", "SOT", "FOULS")
             for kind in ("_OU", "_OU_HOME", "_OU_AWAY", "_1X2"))
AVAILABLE = frozenset(key for key, _, _ in KEYS)


def shooting(w: World, n: int = 330, days: int = 330) -> None:  # noqa: F811
    """``n`` finished matches of four teams, one a day up to a day before ``AT``, with the shots, the shots on target and the fouls of each side."""
    rng, whistles = np.random.default_rng(11), np.random.default_rng(12)
    attack, defence = np.array([0.25, 0.05, -0.10, -0.20]), np.array([0.15, 0.0, -0.05, -0.10])
    pairs = [(h, a) for h in range(4) for a in range(4) if h != a]
    step = timedelta(days=days) / n
    for i in range(n):
        home, away = pairs[i % len(pairs)]
        fid = w.match(AT - timedelta(days=days) + step * i, home, away, goals=(1, 1), ht=(0, 0), settled=None)
        for side, s in (("home", float(np.exp(attack[home] - defence[away]))), ("away", float(np.exp(attack[away] - defence[home])))):
            shots = int(rng.poisson(13.0 * s * rng.gamma(10.0, 0.1)))
            w.team_stats(fid, side, shots=shots, shots_on_target=int(rng.binomial(shots, 0.35)), fouls=int(whistles.poisson(12.0)))


def own_pass(db: psycopg.Connection[Any], ids: list[int], at: Any = AT) -> job.PassReport:
    return own.run_pass(db, now=at, code_version="test", commit=False, fixture_ids=ids)


def records(db: psycopg.Connection[Any]) -> list[tuple[str, str, str, str, dict[str, Any]]]:
    return [(str(n), str(f), str(v), str(s), dict(h)) for n, f, v, s, h in db.execute(
        "SELECT r.name, r.family, v.version, v.status, v.hyperparameters FROM models.model_versions v JOIN models.model_registry r "
        "ON r.id = v.model_id WHERE r.name LIKE 'family-shots%%' OR r.name LIKE 'family-fouls%%' ORDER BY r.name, v.id").fetchall()]


def test_one_pass_states_the_shots_under_a_version_and_models_of_its_own(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    report = own_pass(db, [fid])
    assert report.version == own.VERSION and report.targets == 1 and report.not_fit == 0 and report.block == BLOCK and not report.failed
    assert all(r.markets_written > 0 and r.measured and r.without_family == 0 for r in report.specs.values()), report.summary()

    rows = stored(db, fid, own.VERSION)
    assert Counter((r[0], r[5], r[8]) for r in rows) == {
        ("SHOTS_OU", "SHOTS", "family-shots_ft-level"): 34, ("SHOTS_OU_HOME", "SHOTS", "family-shots_ft-level"): 24,
        ("SHOTS_OU_AWAY", "SHOTS", "family-shots_ft-level"): 24, ("SHOTS_1X2", "SHOTS", "family-shots_ft-level"): 3,
        ("SOT_OU", "SOT", "family-shots_on_target_ft-level"): 20, ("SOT_OU_HOME", "SOT", "family-shots_on_target_ft-level"): 14,
        ("SOT_OU_AWAY", "SOT", "family-shots_on_target_ft-level"): 14, ("SOT_1X2", "SOT", "family-shots_on_target_ft-level"): 3,
        ("FOULS_OU", "FOULS", "family-fouls_ft-level"): 42, ("FOULS_OU_HOME", "FOULS", "family-fouls_ft-level"): 24,
        ("FOULS_OU_AWAY", "FOULS", "family-fouls_ft-level"): 24, ("FOULS_1X2", "FOULS", "family-fouls_ft-level"): 3}
    assert {(r[6], r[7]) for r in rows} == {("UNCALIBRATED", "no_champion")} and all(r[3] == r[4] for r in rows), "the model's own number"
    assert db.execute("SELECT DISTINCT version FROM models.match_forecasts").fetchall() == [(own.VERSION,)]
    for key in ("SHOTS_OU", "SHOTS_OU_HOME", "SOT_OU", "SOT_OU_AWAY", "FOULS_OU", "FOULS_OU_AWAY"):
        overs = [float(r[3]) for r in rows if r[0] == key and r[2] == "Over"]
        assert overs == sorted(overs, reverse=True) and overs[0] > 0.5 > overs[-1], f"{key}: the higher the line, the less likely the over"
    sets: dict[tuple[str, Any], float] = defaultdict(float)
    for r in rows:
        sets[(r[0], r[1])] += float(r[3])
    assert all(total == pytest.approx(1.0, abs=2e-6) for total in sets.values()), "each market adds up to one"

    found = records(db)
    by_name = sorted(own.SPECS, key=level.model_of)
    assert [(n, f, s) for n, f, _, s, _ in found] == [(level.model_of(s), "counts", "experimental") for s in by_name]
    for (_, _, version, _, hyper), spec in zip(found, by_name, strict=True):
        assert version == versioning.version_string(job.spec_of(spec, BLOCK)) and f"@{BLOCK:%Y-%m-%d}@" in version
        assert hyper["level_block"] == BLOCK.isoformat() and set(hyper["level"]) == set(spec.measures) and hyper["xi"] == spec.xi
        assert all(f["why"] == level.FEW.format(minimum=200) and (f["home"], f["away"]) == (1.0, 1.0) and 20 <= f["matches"] <= 30
                   for f in hyper["level"].values()), "one match a day is too few for a level: stated as the count gives it"
        spread = hyper["dispersion"]
        assert hyper["own_version"] == own.VERSION and spread["days"] == 120 and 100 <= spread["matches"] <= 125, "a match a day, 120 days"
        assert all(0.0 <= spread[side] < 0.5 for side in ("home", "away", "total"))
    described = dict(db.execute("SELECT name, description FROM models.model_registry WHERE name LIKE 'family-shots%%'").fetchall())
    assert described["family-shots_ft-level"].startswith("Shots of the match: a negative binomial per team")
    assert "IA-567, family-own-v1" in described["family-shots_on_target_ft-level"]

    again = own_pass(db, [fid], AT + timedelta(hours=1))
    assert again.rows_written == 0 and all(r.unchanged > 0 and not r.measured for r in again.specs.values()), "a second pass has nothing new to say"
    assert records(db) == found and stored(db, fid, own.VERSION) == rows, "and the week is recorded once"


def test_a_recorded_week_is_read_back_and_never_measured_again(db: psycopg.Connection[Any], w: World,  # noqa: F811
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    week = own.Week(level.WeekLevel(BLOCK, {"shots_ft": level.Factor(1.1, 0.9, 1500)}), Dispersion(0.05, 0.06, 0.02), 5000)
    version_id = own.record(db, SHOTS, week, code_version="test")
    other = own.Week(level.WeekLevel(BLOCK, {"shots_on_target_ft": level.Factor(1.0, 1.0, 1500)}), Dispersion(0.04, 0.05, 0.02), 5000)
    own.record(db, ON_TARGET, other, code_version="test")
    own.record(db, FOULS, own.Week(level.WeekLevel(BLOCK, {"fouls_ft": level.Factor(1.0, 1.0, 1500)}), Dispersion(0.02, 0.02, 0.02), 5000),
               code_version="test")
    assert own.recorded(db, SHOTS, BLOCK) == (version_id, week)
    monkeypatch.setattr(own, "measure", lambda *a, **k: pytest.fail("a week that is recorded is never measured again"))

    report = own_pass(db, [fid])
    shots = report.specs["shots_ft"]
    assert not report.failed and not shots.measured and shots.level == week.level.as_json() and shots.dispersion == week.dispersion_json()

    loaded = own.history_of(db, SHOTS, AT)
    targets = own.targets_of(db, [fid])
    (one,) = own.stated(SHOTS, loaded, targets, at=AT, week=week.level, dispersion=Dispersion(0.05, 0.06, 0.02), available=AVAILABLE,
                        report=job.SpecReport())
    (plain,) = own.stated(SHOTS, loaded, targets, at=AT, week=level.WeekLevel(BLOCK, {}), dispersion=Dispersion(0.05, 0.06, 0.02),
                          available=AVAILABLE, report=job.SpecReport())
    assert one.mean_home == pytest.approx(plain.mean_home * 1.1) and one.mean_away == pytest.approx(plain.mean_away * 0.9)

    rows = [r for r in stored(db, fid, own.VERSION) if r[5] == "SHOTS"]
    said = {(r[0], float(r[1]), r[2]): float(r[3]) for r in rows}
    expected = {(m.market_key, float(m.line), selection): p for m in one.markets for selection, p in m.outcomes}
    assert said.keys() == expected.keys() and len(said) == 85
    assert all(said[k] == pytest.approx(expected[k], abs=1e-6) for k in said), "what is stored is the count with the week's level and dispersion"
    assert {r[9] for r in rows} == {version_id}, "each row names the week's version"
    more_home = [k for k in said if k[0] == "SHOTS_OU_HOME" and k[2] == "Over"]
    unlevelled = {(m.market_key, float(m.line), selection): p for m in plain.markets for selection, p in m.outcomes}
    assert all(said[k] >= unlevelled[k] - 1e-6 for k in more_home) and sum(said[k] - unlevelled[k] > 0.02 for k in more_home) > 3


def test_a_new_week_is_a_new_record_measured_by_its_first_pass(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    first = own_pass(db, [fid])
    assert all(r.measured for r in first.specs.values())
    later = AT + timedelta(days=7)
    assert level.block_start(later) == BLOCK + timedelta(days=7)
    other = upcoming(w, home=2, away=3, when=timedelta(days=8))
    second = own_pass(db, [other], later)
    assert second.block == BLOCK + timedelta(days=7) and all(r.measured and r.markets_written > 0 for r in second.specs.values()), second.summary()
    found = records(db)
    assert len(found) == 6 and len({v for _, _, v, _, _ in found}) == 6, "a week, a version of each count"
    assert {h["level_block"] for _, _, _, _, h in found} == {BLOCK.isoformat(), (BLOCK + timedelta(days=7)).isoformat()}


def test_a_week_without_matches_enough_for_a_dispersion_states_nothing(db: psycopg.Connection[Any], w: World,  # noqa: F811
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(family, "MIN_DISPERSION_MATCHES", 10_000)
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    report = own_pass(db, [fid])
    assert report.rows_written == 0 and not report.failed and stored(db, fid, own.VERSION) == []
    assert all(r.note.startswith("only 1") and "(10000 needed): nothing stated" in r.note and r.measured for r in report.specs.values())
    assert all(h["dispersion"]["home"] is None and h["dispersion"]["matches"] > 100 for _, _, _, _, h in records(db)), "and the record says why"
    monkeypatch.setattr(family, "MIN_DISPERSION_MATCHES", 40)
    again = own_pass(db, [fid], AT + timedelta(hours=3))
    assert again.rows_written == 0 and all(not r.measured and r.note for r in again.specs.values()), "the week is one: it is not measured again"


def test_a_pass_that_came_too_late_leaves_the_week_for_the_next_one(db: psycopg.Connection[Any], w: World,  # noqa: F811
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    week = own.Week(level.WeekLevel(BLOCK, {"shots_ft": level.Factor(1.0, 1.0, 1500)}), Dispersion(0.05, 0.06, 0.02), 5000)
    own.record(db, SHOTS, week, code_version="test")
    measure = own.measure
    monkeypatch.setattr(own, "measure", lambda *a, **k: pytest.fail("a pass that came too late measures nothing"))
    late = own.run_pass(db, now=AT, code_version="test", commit=False, fixture_ids=[fid], may_measure=False)
    assert not late.failed and late.specs["shots_ft"].markets_written == 42, "a week with its record is stated as always"
    waiting = late.specs["shots_on_target_ft"]
    assert waiting.note == own.WAITS and waiting.rows_written == 0 and not waiting.measured and "shots_on_target_ft_note" in late.as_log()
    assert {r[5] for r in stored(db, fid, own.VERSION)} == {"SHOTS"} and [n for n, *_ in records(db)] == ["family-shots_ft-level"]
    monkeypatch.setattr(own, "measure", measure)
    following = own_pass(db, [fid], AT + timedelta(hours=3))
    assert following.specs["shots_on_target_ft"].measured and following.specs["shots_on_target_ft"].markets_written == 25
    assert following.specs["shots_ft"].rows_written == 0, "and the one already stated has nothing new to say"


def test_a_count_that_fails_costs_the_other_nothing(db: psycopg.Connection[Any], w: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    real = own._write

    def flaky(conn: psycopg.Connection[Any], spec: family.Spec, *args: Any, **kwargs: Any) -> None:
        real(conn, spec, *args, **kwargs)
        if spec.key == "shots_ft":
            raise RuntimeError("after its rows were written")

    monkeypatch.setattr(own, "_write", flaky)
    report = own_pass(db, [fid])
    assert report.failed == ["shots_ft: RuntimeError: after its rows were written"] and report.specs["shots_ft"].rows_written == 0
    assert {r[5] for r in stored(db, fid, own.VERSION)} == {"SOT", "FOULS"}, "a count is written whole or not at all"
    assert [n for n, *_ in records(db)] == ["family-fouls_ft-level", "family-shots_on_target_ft-level"], "nor is its week recorded"


def test_a_pass_with_nothing_upcoming_or_no_key_in_the_catalogue_writes_nothing(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    shooting(w)
    assert own_pass(db, []).specs == {} and records(db) == []
    fid = upcoming(w)
    catalogue(db)  # the families' keys: none of the shots
    report = own_pass(db, [fid])
    assert report.rows_written == 0 and all(r.fixtures == 0 for r in report.specs.values()) and stored(db, fid, own.VERSION) == []


def test_the_owners_sheet_shows_them_with_predigols_own_odds_and_no_page_does(db: psycopg.Connection[Any], w: World,  # noqa: F811
                                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    own_pass(db, [fid])
    seen = AT + timedelta(hours=1)
    stated = {(r[0], r[2], Decimal(r[1])): float(r[3]) for r in stored(db, fid, own.VERSION)}

    errors = market_sheet.Errors({(market_sheet.OWN_ORIGIN, "SHOTS_OU", None): market_sheet.Measured(0.018, 18720, "recorrido de doce meses")})
    found = market_sheet.build(db, fid, at=seen, errors=errors)
    rows = {(r.unit, r.selection, r.line): r for r in found.rows}
    assert found.data_fit and set(stated) <= set(rows), "every line of every count is on the sheet"
    over = rows[("SHOTS_OU", "Over", Decimal("25.50"))]
    assert over.estimate is not None and over.price is None
    assert (over.estimate.origin, over.estimate.source, over.estimate.sealed, over.estimate.model, over.estimate.basis) == (
        "family-own-v1", "family", False, "family-shots_ft-level", "no_champion")
    assert over.estimate.win == pytest.approx(stated[("SHOTS_OU", "Over", Decimal("25.50"))]) and over.estimate.push == 0.0
    assert (over.estimate.error, over.estimate.error_n, over.estimate.error_source) == (0.018, 18720, "recorrido de doce meses")
    assert over.own_odds == pytest.approx(1 / over.estimate.win, abs=0.01) and over.min_odds == pytest.approx(1 / (over.estimate.win - 0.018), abs=0.01)
    assert (over.state, over.state_reason, over.rule_key) == ("necesita_datos", "menos_de_3_casas", "shots_ft@v1"), "the catalogue's, read"
    assert over.verdict.klass == sheet.WITH_DATA and not over.verdict.eligible and sheet.CALIBRATED not in over.verdict.passed
    side = rows[("SOT_OU_HOME", "Over", Decimal("4.50"))]
    assert side.estimate is not None and side.estimate.source == "page" and side.estimate.error is not None and side.min_odds is not None, (
        "the shots on target of a side are measured line by line, and the sheet says what the page would (IA-576)")
    assert (side.state, side.state_reason, side.verdict.klass) == ("no_ofrecer", "sin_cuotas", sheet.CALIBRATED), "unpriced is not «no recomendar»"
    assert not any(r.verdict.eligible or r.verdict.research for k, r in rows.items() if k in stated)
    assert all(r.verdict.klass == sheet.WITH_DATA for k, r in rows.items() if k in stated and k[0].startswith("SHOTS")), (
        "the shots a reader gets come with the level of their competition (IA-575): these keep the model's own number")

    # the fouls, which no house prices, and the shots of each half, read off the match's (IA-568)
    fouls = rows[("FOULS_OU", "Over", Decimal("24.50"))]
    assert fouls.estimate is not None and (fouls.estimate.source, fouls.estimate.sealed, fouls.estimate.model) == ("page", True, "family-fouls_ft-level")
    assert (fouls.state, fouls.state_reason, fouls.rule_key, fouls.verdict.klass) == ("no_ofrecer", "sin_cuotas", "fouls_ft@v1", sheet.CALIBRATED)
    assert fouls.own_odds is not None and fouls.min_odds is not None and fouls.min_odds > fouls.own_odds, "its odds, and the lowest with value"
    half = rows[("SOT_OU_HOME_1H", "Over", Decimal("1.50"))]
    assert half.estimate is not None and (half.estimate.source, half.estimate.sealed) == ("page", True) and half.estimate.error is not None
    assert (half.state, half.state_reason, half.rule_key, half.family, half.period) == ("no_ofrecer", "sin_cuotas", "shots_on_target_1h@v1", "shots", "1H")
    first, second = (rows[(f"SHOTS_OU_{period}", "Over", Decimal("12.50"))] for period in ("1H", "2H"))
    assert first.estimate is not None and second.estimate is not None and first.estimate.win < second.estimate.win, "more shots after the break"
    assert (first.estimate.origin, first.estimate.source, first.estimate.sealed, first.verdict.klass) == ("family-own-v1", "ladder", False, sheet.WITH_DATA)

    for preview in (True, False):
        for users in ("0", "1"):
            monkeypatch.setenv(page.USERS_SWITCH, users)
            body = page.match_forecast(db, fid, preview=preview, at=seen).model_dump_json()
            assert "SHOTS" not in body and "SOT_" not in body and "shots" not in body and "FOULS" not in body, "the page of the forecast shows none of it"


def test_the_scoreboard_grades_them_on_what_the_match_turned_out_to_be(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    own_pass(db, [fid])
    empty = own.scoreboard(db, now=NOW, days=14, wait_hours=30)
    assert empty["models"] == {} and empty["left_out"]["ungradable"] == empty["window"]["forecast_rows"] == 229, "nothing is graded before the match is over"

    db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (fid,))
    w.result(fid, (2, 1), ht=(1, 0), settled=KICKOFF + timedelta(hours=3), kickoff=KICKOFF)
    w.team_stats(fid, "home", shots=15, shots_on_target=6, fouls=10)
    w.team_stats(fid, "away", shots=9, shots_on_target=3, fouls=14)
    report = own.scoreboard(db, now=NOW, days=14, wait_hours=30)
    assert report["version"] == own.VERSION and set(report["models"]) == {level.model_of(s) for s in own.SPECS}
    assert report["left_out"] == {"pushed": 0, "ungradable": 0}
    shots = {(x["key"], x["line"], x["selection"]): x for x in report["models"]["family-shots_ft-level"]["markets"]}
    assert shots[("SHOTS_OU", 23.5, "Over")]["observed"] == 1.0 and shots[("SHOTS_OU", 24.5, "Over")]["observed"] == 0.0, "24 shots"
    assert shots[("SHOTS_OU_HOME", 14.5, "Over")]["observed"] == 1.0 and shots[("SHOTS_OU_AWAY", 9.5, "Over")]["observed"] == 0.0
    assert shots[("SHOTS_1X2", 0.0, "Home")]["observed"] == 1.0 and shots[("SHOTS_1X2", 0.0, "Away")]["observed"] == 0.0
    on_target = {(x["key"], x["line"], x["selection"]): x for x in report["models"]["family-shots_on_target_ft-level"]["markets"]}
    assert on_target[("SOT_OU", 8.5, "Over")]["observed"] == 1.0 and on_target[("SOT_OU", 9.5, "Over")]["observed"] == 0.0, "nine on target"
    fouls = {(x["key"], x["line"], x["selection"]): x for x in report["models"]["family-fouls_ft-level"]["markets"]}
    assert fouls[("FOULS_OU", 23.5, "Over")]["observed"] == 1.0 and fouls[("FOULS_OU", 24.5, "Over")]["observed"] == 0.0, "twenty-four fouls"
    assert fouls[("FOULS_1X2", 0.0, "Away")]["observed"] == 1.0
    assert report["models"]["family-shots_ft-level"]["every_line"]["fixtures"] == 1
