"""The cards, the yellow cards and the shots with the level of their competition (sixth axis, IA-575, ``family-league-v2``): the parts that
need no database.

The three counts, how the level of a competition is read and held to one, what a week states with, what is stated of a match - its own
competition's level and the referee of a count of cards -, the switch, the worker's pass after the three before it, and who asks for the
version. The pass in a real database is in tests/integration/test_family_league_ia575.py."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from fbi.api.services import reader_lines
from fbi.families import evaluate, referee, variants
from fbi.families import forecast as family
from fbi.families.fit import OUTCOME_KNOWN_AFTER, Dispersion, fit_family
from fbi.familylevel import job, league, level, own

from .test_families_forecast import AT, DISP
from .test_families_forecast import league as matches_of

SRC = Path(__file__).resolve().parents[2] / "src" / "fbi"
MONDAY = datetime(2026, 12, 21, tzinfo=UTC)
CARDS, YELLOW, SHOTS = league.SPECS


def said(competition: int, days_before: float, seen: int, *, mean: float = 2.0) -> evaluate.Row:
    return evaluate.Row(0, competition, MONDAY - timedelta(days=days_before), seen, seen, mean, mean, mean, mean)


# ── the counts and their names ───────────────────────────────────────────────────────────────────────────────────────────

def test_the_three_counts_are_the_ones_whose_level_changes_from_a_competition_to_another() -> None:
    assert [s.key for s in league.SPECS] == list(league.COUNTS) == ["cards_lines_ft", "yellow_ft", "shots_ft"]
    assert (family.SPECS[2], family.SPECS[3]) == (CARDS, YELLOW) and SHOTS is own.SPECS[0], "the very counts, with their memory and penalty"
    assert [league.EDITION.model(s) for s in league.SPECS] == ["family-cards_lines_ft-league", "family-yellow_ft-league", "family-shots_ft-league"]
    names = {league.EDITION.model(s) for s in league.SPECS}
    assert not names & {level.model_of(s) for s in (*family.SPECS, *own.SPECS)} and not names & {s.model for s in family.SPECS}
    assert len({league.VERSION, own.VERSION, level.VERSION, family.VERSION}) == 4
    assert [own.OWN.model(s) for s in own.SPECS] == [level.model_of(s) for s in own.SPECS] and own.OWN.version == own.VERSION
    assert league.EDITION.leagues and not own.OWN.leagues, "the shots of the owner's sheet are stated as they were"


# ── the level of a competition ───────────────────────────────────────────────────────────────────────────────────────

def test_the_level_of_a_competition_is_what_it_gave_over_what_was_said_held_to_one() -> None:
    """Forty matches said 4 and gave 6: the ratio is one and a half, and what is applied is a third of the way, for forty matches are
    held by sixty."""
    rows = [said(1, 20 + i / 100, 3) for i in range(40)] + [said(2, 20 + i / 100, 2) for i in range(40)]
    found = level.leagues_at(rows, block=MONDAY)
    weight = sum(0.5 ** ((20 + i / 100) / level.LEAGUE_HALF_LIFE) for i in range(40))
    assert found[1] == level.League(round((6 * weight + 4 * 60) / (4 * weight + 4 * 60), 6), 40, 1.5)
    assert 1.15 < found[1].factor < 1.20 and found[2] == level.League(1.0, 40, 1.0)
    assert (level.LEAGUE_DAYS, level.LEAGUE_HALF_LIFE, level.LEAGUE_HOLD) == (126, 60.0, 60.0)
    many = level.leagues_at([said(1, 1 + i / 100, 3) for i in range(2000)], block=MONDAY)[1]
    assert many.factor > 1.45, "with matches enough it is what they say"


def test_the_newer_matches_count_for_more_and_only_what_was_known_counts() -> None:
    old_high = level.leagues_at([*(said(1, 100, 4) for _ in range(30)), *(said(1, 5, 2) for _ in range(30))], block=MONDAY)[1]
    new_high = level.leagues_at([*(said(1, 100, 2) for _ in range(30)), *(said(1, 5, 4) for _ in range(30))], block=MONDAY)[1]
    assert new_high.factor > old_high.factor > 1.0 and new_high.matches == old_high.matches == 60
    inside = [said(1, 30, 2) for _ in range(10)]
    outside = [said(1, 127, 9), said(1, -1, 9), said(1, OUTCOME_KNOWN_AFTER / timedelta(days=1) / 2, 9)]
    assert level.leagues_at([*inside, *outside], block=MONDAY) == level.leagues_at(inside, block=MONDAY), (
        "older than eighteen weeks, of the week itself, or of a match whose outcome was not known yet")
    assert level.leagues_at([], block=MONDAY) == {}


def test_a_week_measures_its_level_its_dispersion_and_its_competitions_on_one_walk(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(variants, "MIN_PAST", 10)
    monkeypatch.setattr(family, "MIN_DISPERSION_MATCHES", 40)
    block = level.block_start(AT)
    history = {1: matches_of(900, days=600, over=0.1), 2: matches_of(900, days=600, over=0.1, seed=3, base=5000)}
    week = own.measure(SHOTS, history, block=block, edition=league.EDITION)
    alone = own.measure(SHOTS, history, block=block)
    assert (week.level, week.dispersion, week.matches) == (alone.level, alone.dispersion, alone.matches) and alone.leagues == {}
    assert set(week.leagues) == {1, 2} and all(0.8 < x.factor < 1.2 and x.matches > 150 for x in week.leagues.values())
    louder = [m if m.kickoff_at < block - timedelta(days=100) else replace(m, home=m.home * 2, away=m.away * 2) for m in history[2]]
    moved = own.measure(SHOTS, {**history, 2: louder}, block=block, edition=league.EDITION)
    assert moved.leagues[2].factor > 1.05 > 0.95 > moved.leagues[1].factor, (
        "the week's level takes the mean of the two; each competition's says which of them it was")


def test_the_referee_of_the_cards_is_in_the_walk_the_week_is_measured_on(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[dict[str, Any]] = []
    real = evaluate.walk_forward

    def spy(by_competition: Any, **kw: Any) -> evaluate.Evaluation:
        asked.append(kw)
        return real(by_competition, **kw)

    monkeypatch.setattr(evaluate, "walk_forward", spy)
    block = level.block_start(AT)
    for spec in league.SPECS:
        own.measure(spec, {1: matches_of(60, days=300)}, block=block, edition=league.EDITION)
    assert [(kw["measure"], kw["referee_kappa"]) for kw in asked] == [("cards_lines_ft", 150.0), ("yellow_ft", 150.0), ("shots_ft", None)]


def test_the_record_of_a_week_holds_its_competitions_and_is_read_back() -> None:
    week = own.Week(level.WeekLevel(MONDAY, {"cards_lines_ft": level.Factor(0.98, 1.01, 1500)}), Dispersion(0.0, 0.0, 0.0), 6000,
                    {45: level.League(1.021, 52, 1.0704), 3: level.League(0.978, 41, 0.9142)})
    hyper = own.hyper_of(CARDS, week, league.EDITION)
    assert hyper["own_version"] == "family-league-v2" and hyper["leagues"] == {"3": [0.978, 41, 0.9142], "45": [1.021, 52, 1.0704]}
    assert (hyper["league_days"], hyper["league_half_life"], hyper["league_hold"], hyper["referee_kappa"]) == (126, 60.0, 60.0, 150.0)
    assert own.Week.from_json(MONDAY, json.loads(json.dumps(hyper))) == week
    plain = own.hyper_of(SHOTS, week)
    assert plain["own_version"] == "family-own-v1" and not [k for k in plain if k.startswith("league")], "the other record is what it was"


# ── what is stated of a match ───────────────────────────────────────────────────────────────────────────────────────

def test_a_match_is_stated_with_the_level_of_its_competition_and_the_referee_of_its_cards() -> None:
    whistled = matches_of(600, days=500, refs=(1.3, 0.8))
    week = level.WeekLevel(MONDAY, {"cards_lines_ft": level.Factor(1.05, 0.97, 1500)})
    keys = frozenset({"CARDS_OU"})

    def state(leagues: dict[int, level.League] | None, referees: dict[int, int] | None) -> own.Stated:
        (one,) = own.stated(CARDS, {"cards_lines_ft": {7: whistled}}, {7: [(1, 1, 2)]}, at=AT, week=week, dispersion=DISP, available=keys,
                            report=job.SpecReport(), leagues=leagues, referees=referees)
        return one

    fit = fit_family(whistled, measure="cards_lines_ft", at=AT, xi=CARDS.xi, penalty=CARDS.penalty, dispersion=DISP)
    mean_home, mean_away = fit.means(1, 2)
    strict = referee.factors(whistled, fit, kappa=CARDS.referee_kappa)[100]
    assert strict > 1.05
    plain, level_only = state(None, None), state({7: level.League(1.04, 50, 1.15), 8: level.League(0.9, 50, 0.7)}, None)
    both = state({7: level.League(1.04, 50, 1.15)}, {1: 100})
    assert (plain.mean_home, plain.mean_away) == pytest.approx((mean_home * 1.05, mean_away * 0.97))
    assert (level_only.mean_home, level_only.mean_away) == pytest.approx((plain.mean_home * 1.04, plain.mean_away * 1.04))
    assert (both.mean_home, both.mean_away) == pytest.approx((level_only.mean_home * strict, level_only.mean_away * strict))
    assert len({plain.digest, level_only.digest, both.digest}) == 3, "what a row was computed from holds the two"
    assert state({8: level.League(0.9, 50, 0.7)}, {1: 999}) == plain, "a competition nobody read and a referee nobody knows move nothing"


def test_the_pass_tells_how_many_competitions_and_how_far_they_go() -> None:
    report = job.PassReport(datetime(2026, 12, 27, 0, 37, tzinfo=UTC), MONDAY, targets=300, not_fit=8, version=league.VERSION)
    report.specs["cards_lines_ft"] = job.SpecReport(rows_written=900, markets_written=450, leagues={45: 1.021, 3: 0.978, 9: 1.0},
                                                    level={"cards_lines_ft": level.Factor(0.98, 1.01, 1500).as_json()})
    said_ = report.as_log()
    assert said_["version"] == "family-league-v2" and said_["cards_lines_ft_leagues"] == [3, 0.978, 1.021]
    assert "3 competitions, x0.9780 to x1.0210" in report.summary()
    assert "corners_ft_leagues" not in job.PassReport(report.at, MONDAY, specs={"corners_ft": job.SpecReport()}).as_log()


# ── the switch and the worker ──────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("env", "says"), [({}, "off"), ({"FBI_FAMILY_LEAGUE": "shadow"}, "shadow"), ({"FBI_FAMILY_LEAGUE": " Shadow "}, "shadow"),
                                           ({"FBI_FAMILY_LEAGUE": "on"}, "off"), ({"FBI_FAMILY_OWN": "shadow"}, "off")])
def test_the_switch_is_off_unless_it_says_shadow(env: dict[str, str], says: str) -> None:
    assert own.mode(env, league.SWITCH) == says and league.SWITCH == "FBI_FAMILY_LEAGUE"


def test_the_switch_is_in_the_list_with_the_owners_words() -> None:
    conf = (SRC.parents[1] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    (line,) = [x for x in conf.splitlines() if x.startswith("FBI_FAMILY_LEAGUE ")]
    assert line.split()[1:3] == ["off,shadow", "off"] and "IA-575" in line and "the owner" in line


class Conn:
    def __enter__(self) -> Conn:
        return self

    def __exit__(self, *a: object) -> None:
        return None


def test_the_worker_runs_it_last_with_the_same_moment_and_asks_for_the_time_before_each_count(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    seen: list[tuple[str, datetime, tuple[str, ...]]] = []
    allowed: list[bool] = []
    moment = datetime(2026, 12, 27, 0, 37, tzinfo=UTC)
    clock = [1000.0]
    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr(scheduler, "now", lambda: moment)
    monkeypatch.setattr("time.monotonic", lambda: clock[0])
    monkeypatch.setattr("fbi.families.job.run_job", lambda conn, now, code_version: seen.append(("family-v1", now, ())))

    def own_pass(conn: Any, *, now: datetime, code_version: str, may_measure: Any, specs: Any = own.SPECS, edition: own.Edition = own.OWN) -> job.PassReport:
        seen.append((edition.version, now, tuple(s.key for s in specs)))
        for _ in specs if callable(may_measure) else ():
            allowed.append(may_measure())
            clock[0] += 400.0
        return job.PassReport(now, level.block_start(now), version=edition.version)

    monkeypatch.setattr(own, "run_pass", own_pass)
    for name in ("FBI_FAMILY_LEVEL", "FBI_FAMILY_OWN", "FBI_FAMILY_LEAGUE"):
        monkeypatch.delenv(name, raising=False)
    scheduler._family_forecasts_now()
    assert [x[0] for x in seen] == ["family-v1"], "off: nothing of it runs"
    monkeypatch.setenv("FBI_FAMILY_OWN", "shadow")
    monkeypatch.setenv("FBI_FAMILY_LEAGUE", "shadow")
    scheduler._family_forecasts_now()
    monkeypatch.undo()
    assert seen[1:] == [("family-v1", moment, ()), ("family-own-v1", moment, ("shots_ft", "shots_on_target_ft", "fouls_ft")),
                        ("family-league-v2", moment, ("cards_lines_ft", "yellow_ft", "shots_ft"))]
    assert allowed == [True, True, False], "a count is measured while the job has run ten minutes at most; the next pass measures the rest"


def test_a_pass_that_fails_never_reaches_the_families_job(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr("fbi.families.job.run_job", lambda conn, now, code_version: None)
    for name in ("FBI_FAMILY_LEVEL", "FBI_FAMILY_OWN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FBI_FAMILY_LEAGUE", "shadow")

    def broken(conn: Any, **_: Any) -> job.PassReport:
        raise RuntimeError("the database went away")

    monkeypatch.setattr(own, "run_pass", broken)
    scheduler._family_forecasts_now()  # does not raise


# ── who reads it ─────────────────────────────────────────────────────────────────────────────────────────────────

def test_only_the_board_of_prices_asks_for_the_version() -> None:
    holders = sorted(str(p.relative_to(SRC)) for p in SRC.rglob("*.py") if "__pycache__" not in p.parts
                     and league.VERSION in p.read_text(encoding="utf-8"))
    assert [h for h in holders if not h.startswith("familylevel/")] == ["api/services/reader_lines.py"]
    assert reader_lines.LEAGUE_ORIGIN == league.VERSION
