"""The families with their level re-adjusted every week (sixth axis, IA-564, ``family-level-v1``): the parts that need no database.

The week and its factor, what a factor is left at one for, the record of a week read back, the levelled distributions against the family's
own, the switch, the worker's pass after the families' and the scoreboard of the two versions. The pass in a real database is in
tests/integration/test_family_level_ia564.py."""

from __future__ import annotations

import ast
import json
import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from fbi.families import evaluate, history, score, variants, versioning
from fbi.families import forecast as family
from fbi.families.fit import OUTCOME_KNOWN_AFTER, Match, fit_family
from fbi.familylevel import board, job, level

from .test_families_forecast import AT, DISP, league

SRC = Path(__file__).resolve().parents[2] / "src" / "fbi"
MONDAY = datetime(2026, 12, 21, tzinfo=UTC)
CORNERS = next(s for s in family.SPECS if s.key == "corners_ft")
HALVES = next(s for s in family.SPECS if s.key == "goals_halves")


def row(n: int, kickoff: datetime, *, y: tuple[int, int] = (6, 4), mu: tuple[float, float] = (5.0, 4.0)) -> evaluate.Row:
    return evaluate.Row(n, 1, kickoff, y[0], y[1], mu[0], mu[1], 5.0, 4.0)


def window(n: int, **how: Any) -> list[evaluate.Row]:
    """``n`` matches spread over the 27 days before the last day of the window of ``MONDAY``."""
    step = timedelta(days=27) / n
    return [row(i, MONDAY - timedelta(days=28) + step * i, **how) for i in range(n)]


# ── the week ──────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_week_begins_on_monday_at_midnight_utc() -> None:
    assert level.EPOCH.weekday() == 0 and level.EPOCH.tzinfo is UTC and level.STEP_DAYS == 7
    assert level.block_start(datetime(2026, 12, 26, 6, 15, tzinfo=UTC)) == MONDAY, "a Saturday"
    assert level.block_start(MONDAY) == MONDAY, "the first instant of the week is in it"
    assert level.block_start(MONDAY - timedelta(microseconds=1)) == MONDAY - timedelta(days=7), "the instant before is in the week before"
    assert level.block_start(datetime(2026, 12, 27, 23, 59, 59, tzinfo=UTC)) == MONDAY, "the Sunday ends it"
    assert level.block_start(datetime(2026, 12, 28, tzinfo=UTC)) == MONDAY + timedelta(days=7)
    assert all(level.block_start(MONDAY + timedelta(hours=h)).weekday() == 0 for h in range(0, 24 * 15, 5))


def test_the_level_is_the_research_variant_measured_in_ia560() -> None:
    """The memory, the week and the least matches are the variant's own (``recent-level:28``): what was measured is what is built."""
    assert (level.LEVEL_DAYS, level.STEP_DAYS, level.MIN_PAST) == (variants.LEVEL_DAYS, variants.STEP_DAYS, variants.MIN_PAST) == (28, 7, 200)
    assert level.VERSION == "family-level-v1" and str(family.VERSION) == "family-v1", "a version of its own"


# ── the factor ────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_factor_is_observed_over_predicted_each_side_on_its_own() -> None:
    found = level.factor_of(window(250), block=MONDAY)
    assert (found.home, found.away, found.matches, found.why) == (1.2, 1.0, 250, "") and found.applied
    assert found.observed == (1.2, 1.0)
    uneven = [*window(200), *window(100, y=(4, 5), mu=(5.0, 4.0))]
    found = level.factor_of(uneven, block=MONDAY)
    assert found.home == round((200 * 6 + 100 * 4) / (300 * 5.0), 6) and found.away == round((200 * 4 + 100 * 5) / (300 * 4.0), 6), "sums, not a mean of ratios"


def test_only_the_matches_of_the_window_that_were_known_when_the_week_began_enter_it() -> None:
    base = window(250)
    late = MONDAY - OUTCOME_KNOWN_AFTER + timedelta(minutes=1)  # kicked off 5 h 59 before the week: its outcome was not known yet
    extra = [row(900, late, y=(40, 40)), row(901, MONDAY + timedelta(hours=3), y=(40, 40)),
             row(902, MONDAY - timedelta(days=28, minutes=1), y=(40, 40))]
    assert level.factor_of([*base, *extra], block=MONDAY) == level.factor_of(base, block=MONDAY), "nothing of the week, nothing unknown, nothing older"
    just = row(903, MONDAY - OUTCOME_KNOWN_AFTER, y=(11, 4))  # known exactly at the start of the week
    assert level.factor_of([*base, just], block=MONDAY).matches == 251


def test_with_few_matches_the_count_is_left_as_the_family_states_it() -> None:
    found = level.factor_of(window(199), block=MONDAY)
    assert (found.home, found.away, found.matches) == (1.0, 1.0, 199) and not found.applied and found.observed is None
    assert found.why == level.FEW.format(minimum=200)
    assert level.factor_of([], block=MONDAY) == level.Factor(1.0, 1.0, 0, level.FEW.format(minimum=200))
    assert level.factor_of(window(200), block=MONDAY).applied, "two hundred are enough"


@pytest.mark.parametrize(("y", "applied"), [((6, 4), True), ((7, 4), False), ((5, 2), False), ((4, 5), True), ((3, 4), False)])
def test_a_ratio_out_of_bounds_is_not_a_level(y: tuple[int, int], applied: bool) -> None:
    """The 54 weeks measured went from 0.81 to 1.19: a ratio beyond 0.75 or 1.35 is a failure of the data, on either side."""
    found = level.factor_of(window(250, y=y), block=MONDAY)
    assert found.applied is applied and found.observed == (round(y[0] / 5.0, 6), round(y[1] / 4.0, 6))
    if not applied:
        assert (found.home, found.away) == (1.0, 1.0) and found.why == level.OUT_OF_BOUNDS.format(low=0.75, high=1.35)
    assert level.BOUNDS == (0.75, 1.35)


def test_a_factor_read_back_from_its_record_is_the_one_that_was_applied() -> None:
    odd = [row(i, MONDAY - timedelta(days=20), y=(6, 4), mu=(5.137, 4.011)) for i in range(250)]
    week = level.WeekLevel(MONDAY, {"goals_1h": level.factor_of(odd, block=MONDAY), "goals_2h": level.factor_of(window(10), block=MONDAY)})
    assert week.factors["goals_1h"].home == round(6 / 5.137, 6), "six decimals"
    back = level.WeekLevel.from_json(MONDAY, json.loads(json.dumps(week.as_json())))
    assert back == week and back.of("goals_1h") == week.of("goals_1h") and back.of("goals_2h") == (1.0, 1.0)
    assert back.of("corners_ft") == (1.0, 1.0), "a count it does not hold is left alone"
    assert week.matches == 260 and week.applied and not level.WeekLevel(MONDAY, {"x": level.NO_FACTOR}).applied


def scaled(m: Match, by: float) -> Match:
    return replace(m, home=round(m.home * by), away=round(m.away * by))


def test_the_factor_of_a_week_is_measured_on_the_familys_own_walk_forward(monkeypatch: pytest.MonkeyPatch) -> None:
    """Refitted at the start of each of the four weeks before, on what was known then: a count that ran a fifth higher in those weeks
    than the strengths explain gives a factor well above one, and nothing of the week itself - nor anything not yet known - moves it."""
    block = level.block_start(AT)
    quiet = league(900, days=600)
    few = level.measure_factor({1: quiet}, measure="corners_ft", block=block, xi=0.0019, penalty=32.0)
    assert 30 < few.matches < level.MIN_PAST and not few.applied and few.why == level.FEW.format(minimum=200), "one competition is too few"
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    plain = level.measure_factor({1: quiet}, measure="corners_ft", block=block, xi=0.0019, penalty=32.0)
    hot = [m if m.kickoff_at < block - timedelta(days=28) else scaled(m, 1.2) for m in quiet]
    found = level.measure_factor({1: hot}, measure="corners_ft", block=block, xi=0.0019, penalty=32.0)
    assert plain.applied and found.applied and found.matches == plain.matches == few.matches
    assert 0.85 < plain.home < 1.15 and 0.85 < plain.away < 1.15
    assert found.home > plain.home + 0.05 and found.away > plain.away + 0.05, "what the family missed lately, each side"
    unknown = [m if m.kickoff_at + OUTCOME_KNOWN_AFTER <= block else scaled(m, 3.0) for m in hot]
    assert unknown != hot, "the world has matches of the week itself and of its last hours before"
    assert level.measure_factor({1: unknown}, measure="corners_ft", block=block, xi=0.0019, penalty=32.0) == found


def test_a_competition_with_too_many_sides_is_left_out_as_the_family_leaves_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    block = level.block_start(AT)
    big, small = league(900, days=600, teams=40), league(900, days=600, base=1000)
    both = level.measure_factor({1: big, 2: small}, measure="corners_ft", block=block, xi=0.0019, penalty=32.0)
    monkeypatch.setattr(family, "MAX_TEAMS", 20)
    only = level.measure_factor({1: big, 2: small}, measure="corners_ft", block=block, xi=0.0019, penalty=32.0)
    alone = level.measure_factor({2: small}, measure="corners_ft", block=block, xi=0.0019, penalty=32.0)
    assert both.matches > only.matches == alone.matches > 10 and only == alone and only.applied
    assert 0.8 < only.home < 1.25 and 0.8 < only.away < 1.25


def test_a_family_of_two_counts_has_a_factor_for_each(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    block = level.block_start(AT)
    loaded = {"goals_1h": {1: league(900, days=600)}, "goals_2h": {1: league(900, days=600, seed=9)}}
    week = level.measure_week(HALVES, loaded, block=block)
    assert set(week.factors) == {"goals_1h", "goals_2h"} and week.block == block and week.applied
    assert week.factors["goals_1h"] != week.factors["goals_2h"]


# ── the levelled distributions ────────────────────────────────────────────────────────────────────────────────

def over(pmf: Any, line: float) -> float:
    return float(pmf[np.arange(pmf.size) > line].sum())


def test_with_a_factor_of_one_the_numbers_are_the_familys_to_the_last_digit() -> None:
    fit = fit_family(league(300, over=0.1), measure="corners_ft", at=AT, xi=0.0019, penalty=2.0, dispersion=DISP)
    for week in (level.WeekLevel(MONDAY, {}), level.WeekLevel(MONDAY, {"corners_ft": level.NO_FACTOR})):
        for factor in (1.0, 1.07):
            ours = job.levelled([fit], week, 1, 2, factor=factor)
            theirs = fit.predict(1, 2, factor=factor)
            assert ours is not None and theirs is not None
            assert (ours[0].mean_home, ours[0].mean_away) == (theirs.mean_home, theirs.mean_away)
            assert all(np.array_equal(a, b) for a, b in ((ours[0].pmf_home, theirs.pmf_home), (ours[0].pmf_away, theirs.pmf_away),
                                                         (ours[0].pmf_total, theirs.pmf_total)))


def test_a_factor_multiplies_the_mean_of_its_side_and_keeps_the_familys_dispersion() -> None:
    fit = fit_family(league(300, over=0.1), measure="corners_ft", at=AT, xi=0.0019, penalty=2.0, dispersion=DISP)
    week = level.WeekLevel(MONDAY, {"corners_ft": level.Factor(1.04, 1.03, 1500)})
    theirs = fit.predict(1, 2)
    ours = job.levelled([fit], week, 1, 2)
    assert ours is not None and theirs is not None
    assert ours[0].mean_home == pytest.approx(theirs.mean_home * 1.04) and ours[0].mean_away == pytest.approx(theirs.mean_away * 1.03)
    k = np.arange(ours[0].pmf_home.size)
    assert float((ours[0].pmf_home * k).sum()) == pytest.approx(theirs.mean_home * 1.04, rel=1e-4), "the distribution has the levelled mean"
    spread = float((ours[0].pmf_home * k**2).sum()) - ours[0].mean_home**2
    assert spread == pytest.approx(ours[0].mean_home + DISP.home * ours[0].mean_home**2, rel=1e-3), "and the variance of the family's dispersion"
    assert over(ours[0].pmf_total, 9.5) > over(theirs.pmf_total, 9.5) + 0.01, "more corners expected, a likelier over"
    assert job.levelled([fit], week, 1, 99_999) is None, "a side the family does not know is not stated"


def test_the_digest_says_the_week_and_its_factors() -> None:
    week = level.WeekLevel(MONDAY, {"corners_ft": level.Factor(1.04, 0.95, 1500)})
    digest = job.digest_of("abc", week)
    assert digest == job.digest_of("abc", week) and len(digest) == 32
    assert job.digest_of("abd", week) != digest, "what the family's numbers came from"
    assert job.digest_of("abc", level.WeekLevel(MONDAY + timedelta(days=7), week.factors)) != digest, "another week"
    assert job.digest_of("abc", level.WeekLevel(MONDAY, {"corners_ft": level.Factor(1.04, 0.96, 1500)})) != digest, "another factor"


# ── the record of a week and the switch ───────────────────────────────────────────────────────────────────────

def test_the_version_of_a_week_names_the_family_the_memory_and_the_monday() -> None:
    assert level.model_of(CORNERS) == "family-corners_ft-level"
    assert job.spec_of(CORNERS, MONDAY) == "corners_ft:xi=0.0019,penalty=32.0,level=28d@2026-12-21"
    assert job.spec_of(CORNERS, MONDAY) != job.spec_of(CORNERS, MONDAY + timedelta(days=7)), "a week, a version"
    version = versioning.version_string(job.spec_of(CORNERS, MONDAY))
    assert version.startswith("1.0.0/corners_ft:") and version.endswith(f"@{versioning.code_version()}"), "and the code of the family it levels"
    week = level.WeekLevel(MONDAY, {"corners_ft": level.Factor(1.04, 0.95, 1500)})
    hyper = job.hyper_of(CORNERS, week)
    assert hyper["family_model"] == "family-corners_ft" and hyper["level_version"] == "family-level-v1" and hyper["level_block"] == MONDAY.isoformat()
    assert (hyper["level_days"], hyper["level_step_days"], hyper["level_min_matches"]) == (28, 7, 200)
    assert level.WeekLevel.from_json(MONDAY, json.loads(json.dumps(hyper))["level"]) == week, "the factors a pass reads back"
    assert (hyper["xi"], hyper["penalty"], hyper["dispersion_days"]) == (CORNERS.xi, CORNERS.penalty, family.DISPERSION_DAYS)


@pytest.mark.parametrize(("env", "says"), [({}, "off"), ({"FBI_FAMILY_LEVEL": "shadow"}, "shadow"), ({"FBI_FAMILY_LEVEL": " SHADOW "}, "shadow"),
                                           ({"FBI_FAMILY_LEVEL": "on"}, "off"), ({"FBI_FAMILY_LEVEL": "1"}, "off"),
                                           ({"FBI_FAMILY_LEVEL": "off"}, "off"), ({"FBI_FAMILY_LEVEL": ""}, "off")])
def test_the_switch_is_off_unless_it_says_shadow(env: dict[str, str], says: str) -> None:
    assert job.mode(env) == says and job.SWITCH == "FBI_FAMILY_LEVEL"


def test_the_switch_is_in_the_list_with_the_owners_words() -> None:
    conf = (SRC.parents[1] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    (line,) = [x for x in conf.splitlines() if x.startswith("FBI_FAMILY_LEVEL ")]
    assert line.split()[1:3] == ["off,shadow", "off"] and "IA-564" in line and "26-dec-2026" in line and "the owner" in line


class Conn:
    def __enter__(self) -> Conn:
        return self

    def __exit__(self, *a: object) -> None:
        return None


def test_the_worker_runs_the_pass_after_the_families_with_the_same_moment_and_only_in_the_shadow(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    seen: list[tuple[str, Any]] = []
    moment = datetime(2026, 12, 26, 9, 37, tzinfo=UTC)
    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr(scheduler, "now", lambda: moment)
    monkeypatch.setattr("fbi.families.job.run_job", lambda conn, now, code_version: seen.append(("family", now)))

    def one_pass(conn: Any, *, now: datetime, code_version: str) -> job.PassReport:
        seen.append(("level", now))
        return job.PassReport(now, level.block_start(now))

    monkeypatch.setattr(job, "run_pass", one_pass)
    monkeypatch.delenv("FBI_FAMILY_LEVEL", raising=False)
    scheduler._family_forecasts_now()
    assert seen == [("family", moment)], "off: the families' pass and nothing else"
    monkeypatch.setenv("FBI_FAMILY_LEVEL", "shadow")
    scheduler._family_forecasts_now()
    assert seen[1:] == [("family", moment), ("level", moment)], "after the families, with their moment"


def test_a_pass_that_fails_never_reaches_the_families_job(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr("fbi.families.job.run_job", lambda conn, now, code_version: None)
    monkeypatch.setenv("FBI_FAMILY_LEVEL", "shadow")

    def broken(conn: Any, **_: Any) -> job.PassReport:
        raise RuntimeError("the database went away")

    monkeypatch.setattr(job, "run_pass", broken)
    scheduler._family_forecasts_now()  # does not raise


def test_the_pass_says_in_one_line_what_it_wrote_and_the_factors_of_the_week() -> None:
    report = job.PassReport(datetime(2026, 12, 26, 9, 37, tzinfo=UTC), MONDAY, targets=302, not_fit=9)
    report.specs["corners_ft"] = job.SpecReport(competitions_fitted=15, fixtures=154, markets_written=5698, rows_written=11704, unchanged=3,
                                                level={"corners_ft": level.Factor(1.0258, 1.0244, 1679).as_json()}, measured=True)
    report.specs["yellow_ft"] = job.SpecReport(error="RuntimeError: broken")
    said = report.as_log()
    assert said["version"] == "family-level-v1" and said["block"] == "2026-12-21" and said["rows"] == 11704 and said["failed"] == 1
    assert said["corners_ft_level"] == {"corners_ft": [1.0258, 1.0244, 1679]} and said["corners_ft_measured"] is True
    assert said["yellow_ft_error"] == "RuntimeError: broken" and "yellow_ft_measured" not in said
    text = report.summary()
    assert "week of 2026-12-21" in text and "corners_ft: 5698 markets written (11704 rows)/3 unchanged for 154 fixtures" in text
    assert "level measured: corners_ft home x1.0258 away x1.0244 on 1679 matches" in text and "FAILED: RuntimeError: broken" in text
    assert report.failed == ["yellow_ft: RuntimeError: broken"]


# ── where it lives ────────────────────────────────────────────────────────────────────────────────────────────

def test_nothing_of_ours_imports_the_package_and_it_is_not_one_of_the_families_sources() -> None:
    """A shadow must not move what it is compared with: the fingerprint of the families does not read these files, and no package under
    ``src/fbi`` reaches them (the worker's clock and the owner's command do)."""
    importing = []
    for path in SRC.rglob("*.py"):
        if "__pycache__" in path.parts or path.relative_to(SRC).parts[0] == "familylevel":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if any(n == "fbi.familylevel" or n.startswith("fbi.familylevel.") for n in names):
                importing.append(str(path.relative_to(SRC)))
    assert importing == []
    with_it = versioning.fingerprint(SRC)
    assert not any("familylevel" in str(p) for p in (SRC / "families").rglob("*.py")) and with_it == versioning.fingerprint()


def test_no_file_of_the_package_decides_or_names_a_reader() -> None:
    for path in (SRC / "familylevel").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        imported = {(n.module or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        reached = {m.split(".")[1] for m in imported if m.startswith("fbi.") and m.count(".")}
        assert not reached & {"intel", "picks", "api", "ai", "parlays", "narrative", "decision", "portfolio", "valuation"}, path.name


# ── the scoreboard ────────────────────────────────────────────────────────────────────────────────────────────

HOME_COLUMN, AWAY_COLUMN = history.columns_of("corners_ft")
KNOWN = datetime(2026, 12, 26, 9, 37, tzinfo=UTC)


def stated(fixture: int, p: float, *, model: str = "family-corners_ft", key: str = "CORNERS_OU", line: str = "9.5",
           selection: str = "Over") -> score.Row:
    return score.Row(fixture, model, key, Decimal(line), selection, p, KNOWN)


def both(fixture: int, p_family: float, p_level: float, **how: Any) -> tuple[score.Row, score.Row]:
    return stated(fixture, p_family, **how), stated(fixture, p_level, model="family-corners_ft-level", **how)


def test_the_two_versions_are_read_on_the_rows_both_stated_and_graded_with_what_happened() -> None:
    pairs = [both(1, 0.50, 0.60), both(2, 0.50, 0.60), both(3, 0.50, 0.40)]
    counts = {1: {HOME_COLUMN: 7, AWAY_COLUMN: 4}, 2: {HOME_COLUMN: 6, AWAY_COLUMN: 5}, 3: {HOME_COLUMN: 3, AWAY_COLUMN: 4}}
    only_family, only_level = stated(4, 0.5), stated(5, 0.5, model="family-corners_ft-level")
    report = board.compare([f for f, _ in pairs] + [only_family], [x for _, x in pairs] + [only_level], {**counts, 4: counts[1], 5: counts[1]})
    assert (report["paired_rows"], report["family_only"], report["level_only"]) == (3, 1, 1), "a row only one stated is counted and not graded"
    corners = report["families"]["corners_ft"]
    assert (corners["matches"], corners["rows"]) == (3, 3) and report["left_out"] == {"pushed": 0, "ungradable": 0}
    assert corners["log_loss_family"] == pytest.approx(-math.log(0.5))
    assert corners["log_loss_level"] == pytest.approx(-math.log(0.6)), "11 and 11 corners went over, 7 did not: 0.6, 0.6 and 1 - 0.4"
    assert corners["log_loss_diff"] == pytest.approx(math.log(0.5) - math.log(0.6)) and corners["log_loss_diff_se"] == pytest.approx(0.0, abs=1e-12)
    (line,) = corners["lines"]
    assert (line["key"], line["line"], line["selection"], line["n"]) == ("CORNERS_OU", 9.5, "Over", 3)
    assert line["happened"] == pytest.approx(2 / 3) and line["family"] == pytest.approx(0.5) and line["level"] == pytest.approx(1.6 / 3)
    assert corners["gap_family"] is None and corners["verdict"] == board.NOT_YET, "three matches say nothing yet"


def test_an_under_adds_nothing_and_a_row_that_cannot_be_graded_is_counted_apart() -> None:
    over, under = both(1, 0.55, 0.60), both(1, 0.45, 0.40, selection="Under")
    unknown = both(2, 0.55, 0.60)
    report = board.compare([over[0], under[0], unknown[0]], [over[1], under[1], unknown[1]], {1: {HOME_COLUMN: 7, AWAY_COLUMN: 4}})
    assert report["paired_rows"] == 3 and report["left_out"]["ungradable"] == 1
    assert report["families"]["corners_ft"]["rows"] == 1, "the over of the match that was played, once"


def test_the_standard_error_takes_the_rows_of_one_match_together() -> None:
    mean, se = board.clustered({1: [0.2, 0.2], 2: [-0.1, -0.1], 3: [0.05]})
    assert mean == pytest.approx(0.25 / 5)
    spread = (0.4 - 2 * mean) ** 2 + (-0.2 - 2 * mean) ** 2 + (0.05 - mean) ** 2
    assert se == pytest.approx(math.sqrt(3 / 2 * spread) / 5)
    assert board.clustered({1: [0.2, 0.3]}) == (0.25, None), "one match has no standard error"
    apart = board.clustered({n: [x] for n, x in enumerate([0.2, 0.2, -0.1, -0.1, 0.05])})[1]
    assert se is not None and apart is not None and se > apart, "the rows of a match move together: taken apart they would look surer"


@pytest.mark.parametrize(("matches", "gaps", "diff", "se", "says"), [
    (199, (0.02, 0.01), -0.01, 0.002, board.NOT_YET),
    (200, (0.02, 0.01), -0.01, 0.002, board.WINS),
    (500, (0.02, 0.01), 0.001, 0.002, board.WINS),
    (500, (0.02, 0.01), 0.003, 0.002, board.DOES_NOT),
    (500, (0.01, 0.02), -0.01, 0.002, board.DOES_NOT),
    (500, (0.02, 0.02), -0.01, 0.002, board.DOES_NOT),
    (500, (None, None), -0.01, 0.002, board.NOT_YET),
    (500, (0.02, 0.01), -0.01, None, board.NOT_YET),
])
def test_the_verdict_was_written_before_any_week_was_read(matches: int, gaps: tuple[float | None, float | None], diff: float,
                                                          se: float | None, says: str) -> None:
    assert board.verdict(matches, gaps[0], gaps[1], diff, se) == says
    assert (board.MIN_MATCHES, board.MIN_ROWS) == (200, 50) and (board.WINS, board.NOT_YET, board.DOES_NOT) == ("gana", "sin muestra", "no gana")


def test_a_family_with_enough_matches_gets_its_gaps_and_its_verdict() -> None:
    rng = np.random.default_rng(3)
    family_rows, level_rows, counts = [], [], {}
    for n in range(260):
        total = int(rng.poisson(10.3))
        counts[n] = {HOME_COLUMN: total // 2 + total % 2, AWAY_COLUMN: total // 2}
        for line, p_family, p_level in (("8.5", 0.60, 0.68), ("9.5", 0.48, 0.56), ("10.5", 0.36, 0.44)):
            f, x = both(n, p_family, p_level, line=line)
            family_rows.append(f)
            level_rows.append(x)
    corners = board.compare(family_rows, level_rows, counts)["families"]["corners_ft"]
    assert (corners["matches"], corners["rows"], corners["lines_read"]) == (260, 780, 3)
    (market,) = corners["markets"]
    assert (market["key"], market["lines"], market["lines_read"], market["matches"], market["rows"]) == ("CORNERS_OU", 3, 3, 260, 780)
    assert corners["gap_level"] < corners["gap_family"] and market["worst_level"] < market["worst_family"]
    assert corners["log_loss_diff"] < 0 and corners["log_loss_diff_se"] > 0 and corners["verdict"] == board.WINS


# ── the owner's command ───────────────────────────────────────────────────────────────────────────────────────

def test_the_command_tells_the_owner_each_week_in_spanish() -> None:
    from scripts import ia_family_level as cli

    assert cli.render_levels([]).endswith("la mide y la guarda.")
    weeks = [{"family": "corners_ft", "block": "2026-12-21", "level": {"corners_ft": level.Factor(1.0258, 1.0244, 1679).as_json()}},
             {"family": "goals_halves", "block": "2026-12-21",
              "level": {"goals_1h": level.Factor(1.0, 1.0, 150, level.FEW.format(minimum=200)).as_json(),
                        "goals_2h": level.Factor(1.0, 1.0, 900, level.OUT_OF_BOUNDS.format(low=0.75, high=1.35), (1.41, 1.02)).as_json()}}]
    text = cli.render_levels(weeks)
    assert "Semana del 21-12-2026 · córners" in text
    assert "córners: local por 1,0258 · visitante por 1,0244 (medido en 1679 partidos de los 28 días anteriores)" in text
    assert "goles de la 1.ª mitad: sin reajuste (menos de 200 partidos en la ventana: se deja como la familia; 150 partidos)" in text
    assert "goles de la 2.ª mitad: sin reajuste (cociente fuera de lo medido en un año: se deja como la familia; 900 partidos)" in text
    assert set(cli.FAMILIES) == {s.key for s in family.SPECS} and set(cli.MEASURES) == {m for s in family.SPECS for m in s.measures}


def test_the_command_says_when_the_recorded_level_is_not_the_one_measured_now() -> None:
    from scripts import ia_family_level as cli

    now = level.Factor(1.03, 1.02, 1700).as_json()
    was = level.Factor(1.0258, 1.0244, 1679).as_json()
    text = cli.render_measure([{"family": "corners_ft", "block": "2026-12-21", "level": {"corners_ft": now}, "recorded": {"corners_ft": was}},
                               {"family": "yellow_ft", "block": "2026-12-21", "level": {"yellow_ft": now}, "recorded": None},
                               {"family": "cards_lines_ft", "block": "2026-12-21", "level": {"cards_lines_ft": was}, "recorded": {"cards_lines_ft": was}}])
    assert "córners · ya registrada" in text and "amarillas · sin registrar todavía" in text
    assert text.count("registrado al empezar la semana") == 1, "said only where the two differ"
    assert "local por 1,0258 · visitante por 1,0244 (1679 partidos); el registrado es el que se usa toda la semana" in text


def test_the_command_tells_the_scoreboard_and_what_a_verdict_means() -> None:
    from scripts import ia_family_level as cli

    rng = np.random.default_rng(3)
    family_rows, level_rows, counts = [], [], {}
    for n in range(260):
        total = int(rng.poisson(10.3))
        counts[n] = {HOME_COLUMN: total // 2 + total % 2, AWAY_COLUMN: total // 2}
        f, x = both(n, 0.48, 0.56)
        family_rows.append(f)
        level_rows.append(x)
    report = board.compare(family_rows, level_rows, counts)
    report["window"] = {"since": "2026-12-26T06:00:00+00:00", "until": "2027-01-08T00:00:00+00:00", "days": 14, "wait_hours": 30.0}
    report["levels"] = []
    text = cli.render_score(report)
    assert "partidos del 26-12-2026 al 08-01-2027 (se esperan 30 h los resultados)" in text
    assert "Filas que dijeron las dos: 260 · solo la familia: 0 · solo la reajustada: 0" in text
    assert "córners: 260 partidos, 260 filas, líneas con al menos 50 partidos: 1 ·" in text and "veredicto: gana" in text
    assert "CORNERS_OU" in text and "«gana»: 200 partidos o más" in text and "nada la lee" in text
    empty = cli.render_score({**report, "families": {}, "paired_rows": 0})
    assert "Todavía no hay partidos terminados con las dos versiones guardadas antes de empezar." in empty


def test_the_command_refuses_a_window_of_no_days() -> None:
    from scripts import ia_family_level as cli

    assert cli.main(["score", "--days", "0"]) == cli.CANNOT
    assert cli.build_parser().parse_args(["levels"]).days == 14 and cli.build_parser().parse_args(["score"]).wait_hours == 30.0
