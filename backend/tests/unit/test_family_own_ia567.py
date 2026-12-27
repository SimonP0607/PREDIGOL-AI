"""The shots and the shots on target of a match, in shadow (sixth axis, IA-567, ``family-own-v1``): the parts that need no database.

The two counts and their lines, what a week states with (its level and the dispersion measured with it), what is stated of a match,
the switch, the worker's pass after the level's, who asks for the version, the grading and the owner's command. The pass in a real database is in
tests/integration/test_family_own_ia567.py."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from scripts import ia_family_own as cli

from fbi.api.services import market_sheet
from fbi.families import evaluate, history, score, variants, versioning
from fbi.families import forecast as family
from fbi.families.fit import NO_DISPERSION, OUTCOME_KNOWN_AFTER, Dispersion, fit_family, prediction
from fbi.familylevel import job, level, own
from fbi.market.rules import RULES_BY_MEASURE
from fbi.ops.run_watchdog import timeout_for
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status

from .test_families_forecast import AT, DISP, league

SRC = Path(__file__).resolve().parents[2] / "src" / "fbi"
MONDAY = datetime(2026, 12, 21, tzinfo=UTC)
SHOTS, ON_TARGET, FOULS = own.SPECS
KEYS = frozenset({"SHOTS_OU", "SHOTS_OU_HOME", "SHOTS_OU_AWAY", "SHOTS_1X2", "SOT_OU", "SOT_OU_HOME", "SOT_OU_AWAY", "SOT_1X2"})


# ── the two counts ───────────────────────────────────────────────────────────────────�

def test_the_counts_are_the_ones_measured_and_no_family_states_them() -> None:
    assert [s.key for s in own.SPECS] == ["shots_ft", "shots_on_target_ft", "fouls_ft"]
    assert (SHOTS.measures, SHOTS.family, SHOTS.xi, SHOTS.penalty, SHOTS.over_dispersed, SHOTS.referee_kappa) == (
        ("shots_ft",), "SHOTS", 0.004, 32.0, True, 0.0)
    assert (ON_TARGET.measures, ON_TARGET.family, ON_TARGET.xi, ON_TARGET.penalty, ON_TARGET.over_dispersed, ON_TARGET.referee_kappa) == (
        ("shots_on_target_ft",), "SOT", 0.004, 8.0, True, 0.0)
    assert not {s.key for s in own.SPECS} & {s.key for s in family.SPECS} and not {m for s in own.SPECS for m in s.measures} & {
        m for s in family.SPECS for m in s.measures}, "a count a family states is the family's"
    assert (FOULS.measures, FOULS.family, FOULS.xi, FOULS.penalty, FOULS.over_dispersed, FOULS.referee_kappa) == (("fouls_ft",), "FOULS", 0.004, 32.0, True, 0.0)
    assert [level.model_of(s) for s in own.SPECS] == ["family-shots_ft-level", "family-shots_on_target_ft-level", "family-fouls_ft-level"]
    assert not {level.model_of(s) for s in own.SPECS} & {level.model_of(s) for s in family.SPECS}
    assert history.columns_of("shots_ft") == ("shots_ft_home", "shots_ft_away"), "a settlement rule reads each of them"
    assert history.columns_of("shots_on_target_ft") == ("shots_on_target_ft_home", "shots_on_target_ft_away")
    assert own.VERSION == "family-own-v1" and own.VERSION not in (level.VERSION, family.VERSION)


def test_the_lines_are_the_half_lines_the_measurement_graded() -> None:
    ladders = {"shots": own.SHOTS_TOTAL_LINES, "a side's shots": own.SHOTS_SIDE_LINES, "on target": own.SOT_TOTAL_LINES,
               "a side's on target": own.SOT_SIDE_LINES, "fouls": own.FOULS_TOTAL_LINES, "a side's fouls": own.FOULS_SIDE_LINES}
    assert {name: (lines[0], lines[-1], len(lines)) for name, lines in ladders.items()} == {
        "shots": (17.5, 33.5, 17), "a side's shots": (7.5, 18.5, 12), "on target": (4.5, 13.5, 10), "a side's on target": (1.5, 7.5, 7),
        "fouls": (14.5, 34.5, 21), "a side's fouls": (6.5, 17.5, 12)}
    assert all(b - a == 1.0 for lines in ladders.values() for a, b in pairwise(lines)), "every half line between"


def test_it_states_the_total_each_side_and_who_has_more_for_the_keys_the_catalogue_has() -> None:
    shots = SHOTS.build([prediction(14.2, 11.9, Dispersion(0.05, 0.06, 0.03))], KEYS)
    assert Counter(m.market_key for m in shots) == {"SHOTS_OU": 17, "SHOTS_OU_HOME": 12, "SHOTS_OU_AWAY": 12, "SHOTS_1X2": 1}
    overs = [dict(m.outcomes)["Over"] for m in shots if m.market_key == "SHOTS_OU"]
    assert overs == sorted(overs, reverse=True) and overs[0] > 0.9 and overs[-1] < 0.2, "the higher the line, the less likely the over"
    assert 0.4 < dict(next(m for m in shots if (m.market_key, m.line) == ("SHOTS_OU", 25.5)).outcomes)["Over"] < 0.6
    assert all(sum(p for _, p in m.outcomes) == pytest.approx(1.0) for m in shots)
    more = dict(next(m for m in shots if m.market_key == "SHOTS_1X2").outcomes)
    assert set(more) == {"Home", "Draw", "Away"} and more["Home"] > more["Away"] > more["Draw"]

    on_target = ON_TARGET.build([prediction(4.9, 4.0, Dispersion(0.08, 0.09, 0.05))], KEYS)
    assert Counter(m.market_key for m in on_target) == {"SOT_OU": 10, "SOT_OU_HOME": 7, "SOT_OU_AWAY": 7, "SOT_1X2": 1}
    assert SHOTS.build([prediction(14.2, 11.9, NO_DISPERSION)], frozenset({"SOT_OU", "CORNERS_OU"})) == [], "no key of its own, nothing stated"
    assert {m.market_key for m in SHOTS.build([prediction(14.2, 11.9, NO_DISPERSION)], frozenset({"SHOTS_OU_AWAY"}))} == {"SHOTS_OU_AWAY"}


# ── what a week states with ────────────────────────────────────────────────────────────────�

def test_a_week_is_measured_on_one_walk_forward_of_weekly_refits(monkeypatch: pytest.MonkeyPatch) -> None:
    """The level is the one the levelled families measure - the same refits, the same four weeks - and the dispersion is the research
    variant's: what the predictions of the last ``DISPERSION_DAYS`` leave once each week's are multiplied by the level of ITS week."""
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    monkeypatch.setattr(family, "MIN_DISPERSION_MATCHES", 40)
    block = level.block_start(AT)
    matches = {1: league(900, days=600, over=0.1)}
    week = own.measure(SHOTS, matches, block=block)
    alone = level.measure_factor(matches, measure="shots_ft", block=block, xi=SHOTS.xi, penalty=SHOTS.penalty)
    assert week.block == block and week.level.factors == {"shots_ft": alone} and alone.applied, "the level of the week, to the last digit"

    first = block - timedelta(days=own.WEEKS * 7)
    walked = evaluate.walk_forward(matches, measure="shots_ft", start=first, end=block, step_days=7, xi=SHOTS.xi, penalty=SHOTS.penalty)
    window = variants.Window(first, block - timedelta(days=family.DISPERSION_DAYS), block, 7)
    levelled, levels = variants.corrected(walked.rows, own.VARIANT, window)
    spread = variants.spread_at(levelled, at=block, days=family.DISPERSION_DAYS, minimum=40)
    assert spread is not None and week.dispersion == spread.dispersion and week.matches == spread.matches > 100
    assert 0.05 < week.dispersion.home < 0.2 and 0.05 < week.dispersion.away < 0.2, "the counts were drawn with a tenth of over-dispersion"
    weeks = sorted(at for at, found in levels.items() if found is not None)
    assert len(weeks) >= 17 and all(at.weekday() == 0 and at.hour == 0 for at in levels), "every refit on a Monday, as the week's own"
    unlevelled = variants.spread_at(walked.rows, at=block, days=family.DISPERSION_DAYS, minimum=40)
    assert unlevelled is not None and unlevelled.dispersion != week.dispersion, "it is the dispersion of the levelled numbers"
    assert (own.WEEKS, own.VARIANT.name, own.VARIANT.level_days, family.DISPERSION_DAYS) == (22, "recent-level:28", 28, 120)


def test_nothing_of_the_week_itself_nor_anything_not_yet_known_moves_what_it_states_with(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    monkeypatch.setattr(family, "MIN_DISPERSION_MATCHES", 40)
    block = level.block_start(AT)
    quiet = league(900, days=600, over=0.1)
    week = own.measure(SHOTS, {1: quiet}, block=block)
    later = [m if m.kickoff_at + OUTCOME_KNOWN_AFTER <= block else replace(m, home=m.home * 3, away=m.away * 3) for m in quiet]
    assert later != quiet and own.measure(SHOTS, {1: later}, block=block) == week
    hot = [m if m.kickoff_at < block - timedelta(days=28) else replace(m, home=round(m.home * 1.2), away=round(m.away * 1.2)) for m in quiet]
    found = own.measure(SHOTS, {1: hot}, block=block)
    assert found.level.of("shots_ft")[0] > week.level.of("shots_ft")[0] + 0.05, "what the count missed in the last four weeks"


def test_a_week_with_too_few_matches_states_nothing_and_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    block = level.block_start(AT)
    week = own.measure(SHOTS, {1: league(900, days=600, over=0.1)}, block=block)
    assert week.dispersion is None and 100 < week.matches < family.MIN_DISPERSION_MATCHES, "one competition is too few for a dispersion"
    assert week.dispersion_json() == {"home": None, "away": None, "total": None, "matches": week.matches, "days": 120}
    big = own.measure(SHOTS, {1: league(900, days=600, teams=40, over=0.1)}, block=block)
    monkeypatch.setattr(family, "MAX_TEAMS", 20)
    assert own.measure(SHOTS, {1: league(900, days=600, teams=40, over=0.1)}, block=block).matches == 0 < big.matches, "too many sides: left out"


def test_the_record_of_a_week_holds_its_level_and_its_dispersion_and_is_read_back() -> None:
    week = own.Week(level.WeekLevel(MONDAY, {"shots_ft": level.Factor(1.0484, 1.0297, 1746)}), Dispersion(0.058, 0.0664, 0.0158), 7480)
    hyper = own.hyper_of(SHOTS, week)
    assert hyper["own_version"] == "family-own-v1" and hyper["walk_weeks"] == 22 and hyper["level_block"] == MONDAY.isoformat()
    assert hyper["dispersion"] == {"home": 0.058, "away": 0.0664, "total": 0.0158, "matches": 7480, "days": 120}
    assert {k: hyper[k] for k in ("xi", "penalty", "level_days", "level_step_days", "level_version")} == {
        "xi": 0.004, "penalty": 32.0, "level_days": 28, "level_step_days": 7, "level_version": "family-level-v1"}
    assert own.Week.from_json(MONDAY, json.loads(json.dumps(hyper))) == week, "what a later pass reads back"
    nothing = own.Week(week.level, None, 120)
    assert own.Week.from_json(MONDAY, json.loads(json.dumps(own.hyper_of(SHOTS, nothing)))) == nothing
    assert job.spec_of(SHOTS, MONDAY) == "shots_ft:xi=0.004,penalty=32.0,level=28d@2026-12-21"
    assert versioning.version_string(job.spec_of(SHOTS, MONDAY)).endswith(f"@{versioning.code_version()}"), "and the code of the families it uses"


# ── what is stated of a match ───────────────────────────────────────────────────────────────�

def test_a_match_is_stated_with_the_fit_of_its_competition_and_the_weeks_level() -> None:
    matches = league(600, days=500, over=0.1)
    week = level.WeekLevel(MONDAY, {"shots_ft": level.Factor(1.05, 0.97, 1500)})
    report = job.SpecReport()
    targets = {7: [(1, 1, 2), (2, 3, 99_999)], 8: [(3, 1, 2)]}
    said = list(own.stated(SHOTS, {"shots_ft": {7: matches}}, targets, at=AT, week=week, dispersion=DISP,
                           available=frozenset({"SHOTS_OU"}), report=report))
    assert [s.fixture_id for s in said] == [1], "a side the count does not know and a competition without history are not stated"
    fit = fit_family(matches, measure="shots_ft", at=AT, xi=0.004, penalty=32.0, dispersion=DISP)
    mean_home, mean_away = fit.means(1, 2)
    assert said[0].mean_home == pytest.approx(mean_home * 1.05) and said[0].mean_away == pytest.approx(mean_away * 0.97)
    assert Counter(m.market_key for m in said[0].markets) == {"SHOTS_OU": 17} and len(said[0].digest) == 32
    assert (report.competitions_fitted, report.fixtures) == (1, 1)
    assert dict(report.competitions_skipped) == {"team not known": 1, "short history": 1}

    other = level.WeekLevel(MONDAY + timedelta(days=7), week.factors)
    again = list(own.stated(SHOTS, {"shots_ft": {7: matches}}, {7: [(1, 1, 2)]}, at=AT, week=other, dispersion=DISP,
                            available=frozenset({"SHOTS_OU"}), report=job.SpecReport()))
    assert again[0].markets == said[0].markets and again[0].digest != said[0].digest, "the same numbers, of another week"
    assert list(own.stated(SHOTS, {"shots_ft": {7: matches}}, {7: [(1, 1, 2)]}, at=AT, week=week, dispersion=DISP,
                           available=frozenset(), report=job.SpecReport())) == [], "no key in the catalogue, nothing to say"


# ── the switch and the worker ──────────────────────────────────────────────────────────────�

@pytest.mark.parametrize(("env", "says"), [({}, "off"), ({"FBI_FAMILY_OWN": "shadow"}, "shadow"), ({"FBI_FAMILY_OWN": " Shadow "}, "shadow"),
                                           ({"FBI_FAMILY_OWN": "on"}, "off"), ({"FBI_FAMILY_OWN": "1"}, "off"),
                                           ({"FBI_FAMILY_LEVEL": "shadow"}, "off"), ({"FBI_FAMILY_OWN": ""}, "off")])
def test_the_switch_is_off_unless_it_says_shadow(env: dict[str, str], says: str) -> None:
    assert own.mode(env) == says and own.SWITCH == "FBI_FAMILY_OWN"


def test_the_switch_is_in_the_list_with_the_owners_words() -> None:
    conf = (SRC.parents[1] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    (line,) = [x for x in conf.splitlines() if x.startswith("FBI_FAMILY_OWN ")]
    assert line.split()[1:3] == ["off,shadow", "off"] and "IA-567" in line and "«APRUEBO TODO», 25-dec-2026" in line and "the owner" in line


class Conn:
    def __enter__(self) -> Conn:
        return self

    def __exit__(self, *a: object) -> None:
        return None


def test_the_worker_runs_it_after_the_families_and_the_level_with_the_same_moment_and_only_in_the_shadow(
        monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    seen: list[tuple[str, Any]] = []
    allowed: list[bool] = []
    moment = datetime(2026, 12, 26, 9, 37, tzinfo=UTC)
    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr(scheduler, "now", lambda: moment)
    monkeypatch.setattr("fbi.families.job.run_job", lambda conn, now, code_version: seen.append(("family", now)))

    def level_pass(conn: Any, *, now: datetime, code_version: str) -> job.PassReport:
        seen.append(("level", now))
        return job.PassReport(now, level.block_start(now))

    def own_pass(conn: Any, *, now: datetime, code_version: str, may_measure: bool) -> job.PassReport:
        seen.append(("own", now))
        allowed.append(may_measure)
        return job.PassReport(now, level.block_start(now), version=own.VERSION)

    monkeypatch.setattr(job, "run_pass", level_pass)
    monkeypatch.setattr(own, "run_pass", own_pass)
    monkeypatch.delenv("FBI_FAMILY_LEVEL", raising=False)
    monkeypatch.delenv("FBI_FAMILY_OWN", raising=False)
    scheduler._family_forecasts_now()
    assert seen == [("family", moment)], "off: the families' pass and nothing else"
    monkeypatch.setenv("FBI_FAMILY_OWN", "shadow")
    scheduler._family_forecasts_now()
    assert seen[1:] == [("family", moment), ("own", moment)], "each shadow has its own switch"
    monkeypatch.setenv("FBI_FAMILY_LEVEL", "shadow")
    scheduler._family_forecasts_now()
    assert seen[3:] == [("family", moment), ("level", moment), ("own", moment)], "after the families and the level, with their moment"
    assert allowed == [True, True], "the job began a moment ago: a week without a record may be measured"

    ticks = [1000.0, 1000.0 + own.MEASURE_WITHIN + 1.0]
    monkeypatch.setattr("time.monotonic", lambda: ticks.pop(0) if len(ticks) > 1 else ticks[0])
    scheduler._family_forecasts_now()
    monkeypatch.undo()
    assert allowed[-1] is False, "the families and the level took more than ten minutes: the week waits for the next pass"
    assert own.MEASURE_WITHIN == 600.0 and timeout_for("family_forecasts").total_seconds() == 1800.0, "a third of the job's deadline"


def test_a_pass_that_fails_never_reaches_the_families_job(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr("fbi.families.job.run_job", lambda conn, now, code_version: None)
    monkeypatch.delenv("FBI_FAMILY_LEVEL", raising=False)
    monkeypatch.setenv("FBI_FAMILY_OWN", "shadow")

    def broken(conn: Any, **_: Any) -> job.PassReport:
        raise RuntimeError("the database went away")

    monkeypatch.setattr(own, "run_pass", broken)
    scheduler._family_forecasts_now()  # does not raise


def test_the_pass_says_its_own_version_in_the_log() -> None:
    report = job.PassReport(datetime(2026, 12, 26, 9, 37, tzinfo=UTC), MONDAY, targets=302, not_fit=9, version=own.VERSION)
    report.specs["shots_ft"] = job.SpecReport(competitions_fitted=15, fixtures=154, markets_written=6468, rows_written=13090,
                                              level={"shots_ft": level.Factor(1.0312, 1.0287, 1701).as_json()}, measured=True,
                                              dispersion={"home": 0.058, "away": 0.0664, "total": 0.0158, "matches": 7480, "days": 120})
    said = report.as_log()
    assert said["version"] == "family-own-v1" and said["rows"] == 13090 and said["shots_ft_level"] == {"shots_ft": [1.0312, 1.0287, 1701]}
    assert said["shots_ft_dispersion"] == [0.058, 0.0664, 0.0158, 7480]
    assert "corners_ft_dispersion" not in job.PassReport(report.at, MONDAY, specs={"corners_ft": job.SpecReport()}).as_log()
    assert report.summary().startswith("family-own-v1, week of 2026-12-21 (302 targets, 9 not fit): shots_ft: 6468 markets written")
    assert job.PassReport(report.at, MONDAY).as_log()["version"] == "family-level-v1", "the levelled families' pass says its own"


# ── who reads it ────────────────────────────────────────────────────────────────────────�

def test_only_the_owners_sheet_and_the_measured_lines_ask_for_the_version() -> None:
    """Every reader of the forecast table asks for a version by name: the name of this one is written in the package that writes it, in the
    sheet of a match, which is the owner's, and in the lines a reader gets once each was measured (IA-571), and nowhere else under
    ``src/fbi``."""
    holders = sorted(str(p.relative_to(SRC)) for p in SRC.rglob("*.py") if "__pycache__" not in p.parts
                     and own.VERSION in p.read_text(encoding="utf-8"))
    assert [h for h in holders if not h.startswith("familylevel/")] == ["api/services/market_sheet.py", "api/services/reader_lines.py"]
    assert "familylevel/own.py" in holders
    assert market_sheet.OWN_ORIGIN == own.VERSION, "the API does not import the package: the two names are held equal here"


# ── the grading ─────────────────────────────────────────────────────────────────────────�

def test_a_selection_is_graded_as_the_settlement_rule_of_its_count_grades_it() -> None:
    """The package may not import ``fbi.picks``; its own arithmetic is held equal to the rule's here, on every key, selection, line and
    count - half lines, which never return the stake, and whole ones, which do."""
    compared = 0
    for key in sorted(KEYS):
        measure = own.measure_of(key)
        rule = RULES_BY_MEASURE[measure]
        kind, subject = score.key_shape(key)
        selections = ("Over", "Under") if kind == "over_under" else ("Home", "Draw", "Away")
        lines = [Decimal(n) / 2 for n in range(0, 14)] if kind == "over_under" else [Decimal(0)]
        for home in range(0, 7):
            for away in range(0, 7):
                values = dict(zip(rule.columns, (home, away), strict=True))
                for line in lines:
                    for selection in selections:
                        status = settle_numbers(rule, kind, subject, selection, line, values)
                        expected = 1 if status is Status.WIN else 0 if status is Status.LOSS else None
                        assert own.came_in(key, selection, line, home, away) == expected, (key, selection, line, home, away, status)
                        compared += 1
    assert compared > 5000
    assert own.came_in("SHOTS_OU", "Home", Decimal("24.5"), 15, 9) is None and own.came_in("SHOTS_1X2", "Over", Decimal(0), 15, 9) is None
    assert [own.measure_of(k) for k in ("SHOTS_OU", "SHOTS_OU_HOME", "SHOTS_1X2", "SOT_OU_AWAY", "SOT_1X2")] == [
        "shots_ft", "shots_ft", "shots_ft", "shots_on_target_ft", "shots_on_target_ft"]


def test_a_row_without_its_count_is_counted_apart_and_never_read_as_a_zero() -> None:
    def said(fixture: int, key: str, line: str, selection: str, p: float) -> score.Row:
        return score.Row(fixture, "family-shots_ft-level", key, Decimal(line), selection, p, AT)

    rows = [said(1, "SHOTS_OU", "24.5", "Over", 0.55), said(1, "SHOTS_OU", "24.5", "Under", 0.45), said(1, "SHOTS_1X2", "0", "Home", 0.7),
            said(2, "SHOTS_OU", "24.5", "Over", 0.5), said(3, "SHOTS_OU", "24.5", "Over", 0.5), said(1, "SOT_OU", "8.5", "Over", 0.5)]
    counts: dict[int, dict[str, int | None]] = {1: {"shots_ft_home": 15, "shots_ft_away": 9}, 3: {"shots_ft_home": 12, "shots_ft_away": None}}
    graded, left = own.grade(rows, counts)
    assert [(g.row.key, g.row.selection, g.won) for g in graded] == [("SHOTS_OU", "Over", 0), ("SHOTS_OU", "Under", 1), ("SHOTS_1X2", "Home", 1)]
    assert left == {"pushed": 0, "ungradable": 3}, "a match with no count, one with a side unknown, and a count that was not read"


# ── the owner's command ───────────────────────────────────────────────────────────────────�

def test_the_command_tells_the_owner_each_week_in_spanish() -> None:
    assert "Todavía no hay ninguna semana registrada" in cli.render_levels([])
    text = cli.render_levels([{"family": "shots_ft", "block": "2026-12-21", "level": {"shots_ft": level.Factor(1.0312, 1.0287, 1701).as_json()}},
                              {"family": "shots_on_target_ft", "block": "2026-12-21",
                               "level": {"shots_on_target_ft": level.Factor(1.0, 1.0, 120, level.FEW.format(minimum=200)).as_json()}}])
    assert "Semana del 21-12-2026 · tiros\n   tiros: local por 1,0312 · visitante por 1,0287 (medido en 1701 partidos de los 28 días" in text
    assert "Semana del 21-12-2026 · tiros a puerta\n   tiros a puerta: sin reajuste (" in text and "120 partidos)" in text


def test_the_command_says_what_would_be_stated_of_a_match_and_that_nothing_is_stored() -> None:
    week = level.Factor(1.0312, 1.0287, 1701).as_json()
    spread = {"home": 0.0512, "away": 0.0634, "total": 0.0301, "matches": 7480, "days": 120}
    found: list[dict[str, Any]] = [
             {"count": "shots_ft", "block": "2026-12-21", "level": {"shots_ft": week}, "dispersion": spread,
              "recorded": {"level": {"shots_ft": level.Factor(1.03, 1.02, 1650).as_json()}, "dispersion": {**spread, "home": 0.05, "matches": 7300}},
              "fixtures": [7890],
              "stated": [{"fixture_id": 7890, "mean_home": 15.31, "mean_away": 10.02, "markets": [
                  {"key": "SHOTS_OU", "line": 25.5, "outcomes": [["Over", 0.4712], ["Under", 0.5288]]},
                  {"key": "SHOTS_1X2", "line": 0.0, "outcomes": [["Home", 0.81], ["Draw", 0.04], ["Away", 0.15]]}]}]},
             {"count": "shots_on_target_ft", "block": "2026-12-21", "level": {"shots_on_target_ft": week},
              "dispersion": {"home": None, "away": None, "total": None, "matches": 212, "days": 120}, "recorded": None, "fixtures": [7890],
              "stated": []}]
    text = cli.render_measure(found)
    assert text.startswith("Tiros y tiros a puerta medidos ahora (family-own-v1); no se guarda nada")
    assert "Semana del 21-12-2026 · tiros · ya registrada" in text and "Semana del 21-12-2026 · tiros a puerta · sin registrar todavía" in text
    assert "registrado al empezar la semana: local por 1,0300 · visitante por 1,0200 (1650 partidos); el registrado es el que se usa" in text
    assert ("dispersión con el nivel de cada semana: local 0,0512 · visitante 0,0634 · total 0,0301 (7480 partidos de los 120 días "
            "anteriores, pronosticados antes de jugarse)") in text
    assert ("registrada al empezar la semana: dispersión con el nivel de cada semana: local 0,0500 · visitante 0,0634 · total 0,0301 "
            "(7300 partidos de los 120 días anteriores, pronosticados antes de jugarse); la registrada es la que se usa toda la semana") in text
    assert "dispersión: sin medir (solo 212 partidos pronosticados antes de jugarse en los 120 días anteriores): esta semana no se dice nada" in text
    assert "Partido 7890: media del local 15,31 · del visitante 10,02" in text
    assert "tiros del partido 25,5: más de 47,1 %" in text and "menos de" not in text.split("tiros del partido 25,5")[1].split("\n")[0]
    assert "quién tira más: el local 81,0 % · los mismos 4,0 % · el visitante 15,0 %" in text
    assert "De los partidos pedidos no se puede decir nada" in text


def test_the_command_tells_what_was_said_against_what_happened_line_by_line() -> None:
    report = {"version": "family-own-v1", "left_out": {"pushed": 0, "ungradable": 12},
              "window": {"since": "2026-12-26T09:00:00+00:00", "until": "2027-01-08T03:00:00+00:00", "days": 14, "wait_hours": 30.0,
                         "forecast_rows": 9120},
              "models": {"family-shots_ft-level": {
                  "every_line": {"fixtures": 310, "rows": 9000, "log_loss": 0.4312, "log_loss_constant": 0.4401, "gain": 0.0089, "ece": 0.0112},
                  "markets": [{"key": "SHOTS_OU", "line": 25.5, "selection": "Over", "n": 310, "mean_p": 0.512, "observed": 0.497},
                              {"key": "SHOTS_OU", "line": 25.5, "selection": "Under", "n": 310, "mean_p": 0.488, "observed": 0.503},
                              {"key": "SHOTS_1X2", "line": 0.0, "selection": "Home", "n": 40, "mean_p": 0.55, "observed": 0.6}]}}}
    text = cli.render_score(report)
    assert "partidos del 26-12-2026 al 08-01-2027" in text and "9120 filas leídas" in text
    assert "family-shots_ft-level: 310 partidos, 9000 filas · log loss 0,4312 frente a 0,4401" in text and "ganancia 0,0089 por fila" in text
    assert "tiros del partido · más de 25,5: 310 partidos · dicho 51,2 % · ocurrió 49,7 % · distancia 1,5 pts" in text
    assert "menos de 25,5" not in text, "an under is the complement of its over and adds nothing"
    assert "quién tira más · el local: 40 partidos · dicho 55,0 % · ocurrió 60,0 % · distancia 5,0 pts (menos de 50 partidos: no se lee)" in text
    assert "no se puede medir contra un mercado" in text
    empty = cli.render_score({**report, "models": {}})
    assert "Todavía no hay partidos terminados con su pronóstico guardado antes de empezar." in empty


def test_the_command_refuses_a_window_of_no_days(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["score", "--days", "0"]) == cli.CANNOT and "--days must be at least 1" in capsys.readouterr().err
