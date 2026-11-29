"""IA-234 (RP-9.4, EXP-E4): the registered definition, the walk, the choice and the verdict of the hierarchical cards model against the model of today,
on SIMULATED leagues whose truth is known and on verdicts written by hand. No match of 2026 is read here. Pure."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

import numpy as np
import pytest

from fbi.families import exp_e4 as e4
from fbi.families import fit, forecast, hier, referee
from fbi.families.fit import Match, known_at
from fbi.research import exp_conditions, exp_protocol, verdicts
from fbi.research.protocol import fingerprint

REGISTERED = "bf5dd1e5a837d8148b2dd0aa843b632dbd392cc9f26b037bc6cbdde1da047d3c"
"""The fingerprint of the definition as it was registered (29 Nov 2026). Changing the definition is a visible diff here: it is another version."""
LEAGUE = "domestic_league"
HISTORY_FROM = datetime(2021, 7, 5, 15, tzinfo=UTC)
"""Four years before the first block: more than the three the engine reads."""
CHOOSE_FROM = datetime(2025, 7, 1, tzinfo=UTC)
TEST_FROM = datetime(2025, 8, 26, tzinfo=UTC)
TEST_UNTIL = datetime(2025, 11, 18, tzinfo=UTC)
SMALL: dict[str, Any] = {"select_from": CHOOSE_FROM, "judge_from": TEST_FROM, "judge_until": TEST_UNTIL, "min_competitions": 5}
"""A small experiment: two blocks to choose on, three to judge on, and a majority that eight leagues can reach."""


def world(seed: int, dispersions: Sequence[float], *, levels: Sequence[float] | None = None, until: datetime = TEST_UNTIL, teams: int = 10,
          starts: Sequence[datetime] | None = None) -> tuple[dict[int, list[Match]], dict[int, str]]:
    """One league per dispersion: ``teams`` sides with their own strengths, a round of ``teams / 2`` matches a week from its start (July 2021 unless
    ``starts`` says later), six referees, and cards whose two sides share a match effect of that dispersion around the means of the teams (a negative
    binomial for each side and for the total)."""
    rng = np.random.default_rng(seed)
    by_competition: dict[int, list[Match]] = {}
    types: dict[int, str] = {}
    fixture = 0
    for c, phi in enumerate(dispersions, start=1):
        types[c] = LEAGUE
        level = 4.4 if levels is None else levels[c - 1]
        attack, defence = rng.normal(0.0, 0.12, size=teams), rng.normal(0.0, 0.12, size=teams)
        matches: list[Match] = []
        t = HISTORY_FROM if starts is None else starts[c - 1]
        while t < until:
            order = rng.permutation(teams)
            for k in range(teams // 2):
                h, a = int(order[2 * k]), int(order[2 * k + 1])
                shared = float(rng.gamma(1.0 / phi, phi)) if phi > 0 else 1.0
                home = int(rng.poisson(shared * level / 2 * math.exp(attack[h] - defence[a])))
                away = int(rng.poisson(shared * level / 2 * 0.95 * math.exp(attack[a] - defence[h])))
                fixture += 1
                matches.append(Match(fixture, t + timedelta(hours=k), c * 1000 + h, c * 1000 + a, home, away, False, c * 100 + int(rng.integers(0, 6))))
            t += timedelta(days=7)
        by_competition[c] = matches
    return by_competition, types


@pytest.fixture(scope="module")
def uneven() -> tuple[dict[int, list[Match]], dict[int, str]]:
    """Eight leagues with the same level whose dispersions really differ: three are Poisson, four are very over-dispersed."""
    return world(1, (0.0, 0.0, 0.0, 0.02, 0.3, 0.3, 0.35, 0.4))


# ── the definition ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_the_definition_is_the_registered_one_and_stands_on_the_protocol_as_it_was_signed() -> None:
    assert e4.definition_fingerprint() == e4.DEFINITION_FINGERPRINT == REGISTERED
    d = e4.definition()
    assert (d["version"], d["registered_on"]) == ("exp-e4-def-v1", "2026-11-29")
    assert d["protocol"] == {"key": "EXP-E4", "version": "proto-exp-e4-v1", "fingerprint": fingerprint(exp_protocol.E4)}
    assert fingerprint(exp_protocol.E4) == "ad471f26f738e467c25dbd45936e2051e465daa4e0967268ce0f839c7c56d2c3", "the protocol of 26 Nov is not touched"
    assert d["registered_on"] > exp_protocol.E4.registered_on, "the annex is later than the protocol it completes"
    assert list(d["hierarchy"]["specs"]) == ["S1", "S2", "S3"] == list(hier.SPECS), "up to three specifications, as the plan allows (RP-9.4)"
    assert d["verdict"]["looks_at_the_test"] == 1
    json.dumps(d, allow_nan=False)


def test_the_comparator_is_the_cards_model_of_today_with_its_own_constants() -> None:
    assert e4.SPEC is next(s for s in forecast.SPECS if s.key == "cards_lines_ft")
    c = e4.definition()["comparator"]
    assert (c["spec"], c["model"]) == (e4.SPEC.spec, "family-cards_lines_ft")
    assert (e4.SPEC.xi, e4.SPEC.penalty, e4.SPEC.referee_kappa) == (0.0019, 32.0, 150.0), "the constants the proposal of 29 Nov describes"
    assert (c["history_days"], c["dispersion_days"], c["min_dispersion_matches"], c["step_days"]) == (1095, 120, 300, 28)
    assert (c["min_train"], c["min_team_matches"], c["outcome_known_after_hours"], c["referee_min_matches"], c["max_teams"]) == (120, 8, 6.0, 5, 250)


def test_the_windows_and_the_population_are_those_of_the_protocol() -> None:
    assert (datetime(2025, 7, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC)) == (e4.SELECT_FROM, e4.JUDGE_FROM), "the second half of 2025 chooses"
    assert datetime(2026, 11, 26, tzinfo=UTC) == e4.JUDGE_UNTIL and e4.JUDGE_UNTIL.date().isoformat() == exp_protocol.SIGNATURE, "2026 up to the signature judges"
    p = e4.definition()["population"]
    assert (p["min_matches"], p["window_days"], p["min_competitions"], p["registered_competitions"]) == (200, 1095, 41, 81)
    assert "81 competiciones" in exp_protocol.E4.power_note and "41" in exp_protocol.E4.power_note
    assert e4.SEED == exp_protocol.E4.seed == 20261126


def test_the_runner_refuses_a_definition_that_is_not_the_registered_one_and_a_computation_that_is_not_later(monkeypatch: pytest.MonkeyPatch) -> None:
    e4.admit_definition(datetime(2026, 11, 30, 9, tzinfo=UTC))
    for early in (datetime(2026, 11, 29, 23, tzinfo=UTC), datetime(2026, 11, 26, tzinfo=UTC)):
        with pytest.raises(exp_protocol.ProtocolRefusedError, match="no es posterior al registro"):
            e4.admit_definition(early)
    with pytest.raises(exp_protocol.ProtocolRefusedError, match="no es posterior"):
        e4.run(None, datetime(2026, 11, 29, 12, tzinfo=UTC))  # type: ignore[arg-type]  # refused before anything is read
    monkeypatch.setattr(e4, "MIN_TEST_ROWS", 10)
    assert e4.definition_fingerprint() != REGISTERED, "a constant that changes, changes the definition"
    with pytest.raises(exp_protocol.ProtocolRefusedError, match="no es la registrada"):
        e4.admit_definition(datetime(2026, 12, 1, tzinfo=UTC))
    monkeypatch.undo()
    monkeypatch.setattr(hier, "MIN_TYPE_LEAGUES", 2)
    with pytest.raises(exp_protocol.ProtocolRefusedError, match="no es la registrada"):
        e4.run(None, datetime(2026, 12, 1, tzinfo=UTC))  # type: ignore[arg-type]


def test_the_experiment_is_a_plugin_of_the_launcher_with_its_runner() -> None:
    assert "fbi.families.exp_e4" in exp_conditions.PLUGINS
    try:
        spec = e4.register()
        assert (spec.experiment, spec.required, spec.run, spec.count) == ("EXP-E4", 41, e4.run, e4.count)
    finally:
        exp_conditions.unregister("EXP-E4")


# ── the population, the scores and the choice ───────────────────────────────────────────────────────────────────────────────────────────────


def test_the_population_is_counted_in_the_three_years_up_to_the_signature_and_needs_matches_to_judge_on() -> None:
    until = datetime(2026, 11, 26, tzinfo=UTC)

    def league(n: int, last: datetime) -> list[Match]:
        return [Match(i, last - timedelta(days=i), 1, 2, 2, 2) for i in range(n)]

    by_competition = {1: league(200, until), 2: league(199, until), 3: league(400, until - timedelta(days=1000)), 4: league(250, until - timedelta(days=400))}
    population = e4.eligible(by_competition)
    assert population == {1, 4}, "199 matches are not 200, and 400 matches of which 95 fall in the three years are not either"
    assert e4.eligible(by_competition, minimum=95) == {1, 2, 3, 4}
    assert e4.with_test(by_competition, population) == {1}, "the fourth league has no match in 2026: it cannot be evaluated"
    assert e4.with_test(by_competition, population, minimum=201) == frozenset()


def test_a_prediction_is_scored_on_the_total_the_two_sides_and_the_lines() -> None:
    assert e4.SCORES == ("total", "home", "away", "line 3.5", "line 4.5", "line 5.5")
    stated = fit.prediction(2.4, 2.0, fit.Dispersion(0.05, 0.05, 0.08))
    total, home, away, *lines = e4.losses(stated, 3, 2)
    assert total == pytest.approx(-math.log(stated.pmf_total[5])) and home == pytest.approx(-math.log(stated.pmf_home[3]))
    assert away == pytest.approx(-math.log(stated.pmf_away[2]))
    over = [float(stated.pmf_total[k:].sum()) for k in (4, 5, 6)]
    assert lines == pytest.approx([-math.log(over[0]), -math.log(over[1]), -math.log(1.0 - over[2])]), "five cards: over 3.5 and 4.5, under 5.5"
    assert list(e4.losses(stated, 200, 0)[:2]) == pytest.approx([-math.log(1e-12)] * 2), "a count beyond the support scores the floor"
    sharper = fit.prediction(2.4, 2.0, fit.NO_DISPERSION)
    assert e4.losses(sharper, 9, 9)[0] > e4.losses(stated, 9, 9)[0], "eighteen cards surprise the model without dispersion more"


def row(i: int, competition: int, day: int, model: float, today: float, spec: str = hier.DISPERSION) -> e4.Scored:
    rest = (0.0,) * (len(e4.SCORES) - 1)
    return e4.Scored(i, competition, datetime(2026, 1, 1, 15, tzinfo=UTC) + timedelta(days=day), {e4.CURRENT: (today, *rest), spec: (model, *rest)})


def test_the_choice_is_the_lowest_log_loss_of_the_total_and_a_tie_keeps_the_one_that_changes_less() -> None:
    def scored(i: int, s1: float, s2: float, s3: float) -> e4.Scored:
        rest = (9.0,) * (len(e4.SCORES) - 1)
        return e4.Scored(i, 1, datetime(2025, 8, 1, tzinfo=UTC), {e4.CURRENT: (2.0, *rest), "S1": (s1, *rest), "S2": (s2, *rest), "S3": (s3, *rest)})

    chosen, means = e4.choose([scored(1, 2.1, 1.8, 1.9), scored(2, 2.1, 2.0, 1.95)])
    assert chosen == "S2" and means == {"actual": 2.0, "S1": 2.1, "S2": pytest.approx(1.9), "S3": pytest.approx(1.925)}
    assert e4.choose([scored(1, 1.9, 1.9, 1.9)])[0] == "S1", "a tie: the level alone changes the model of today the least"
    assert e4.choose([scored(1, 2.0, 1.9, 1.9)])[0] == "S2", "and the dispersion alone less than both"
    assert e4.choose([scored(1, 2.5, 2.4, 2.3)])[0] == "S3", "the best of the three is chosen even when none beats the model of today: the test will say"
    with pytest.raises(ValueError, match="nothing to choose"):
        e4.choose([])


# ── the verdict, on differences written by hand ─────────────────────────────────────────────────────────────────────────────────────────────


def series(deltas: dict[int, float], *, days: int = 40, noise: float = 0.0, seed: int = 0) -> list[e4.Scored]:
    """One match a day of each competition for ``days`` days: the model's loss is that of today plus the competition's ``delta`` (and some noise)."""
    rng = np.random.default_rng(seed)
    out = []
    for c, delta in deltas.items():
        for d in range(days):
            out.append(row(c * 1000 + d, c, d, 2.0 + delta + (float(rng.normal(0.0, noise)) if noise else 0.0), 2.0))
    return out


def test_success_needs_most_competitions_and_an_interval_wholly_below_zero() -> None:
    rows = series({1: -0.02, 2: -0.02, 3: -0.02, 4: -0.02, 5: 0.01}, noise=0.01, seed=3)
    j, figures = e4.judge(rows, hier.DISPERSION, {1, 2, 3, 4, 5}, min_competitions=5)
    assert j.verdict == "exito" and "4 de 5 competiciones evaluadas" in j.reason and j.n == 200
    values, days = e4.differences(rows, hier.DISPERSION)
    assert (j.mean, j.low, j.high) == exp_protocol.day_bootstrap_ci(values, days, seed=e4.SEED), "the common interval: whole days, the seed of the protocol"
    assert j.high < 0 and j.mean == pytest.approx(-0.014, abs=0.003), "model minus today: below zero is better"
    assert (figures["evaluated"], figures["improved"], figures["needed"], figures["few_predictions"]) == (5, 4, 3, [])
    assert figures["improve_on_their_own"] == [1, 2, 3, 4], "Holm over the competitions: it informs, it does not decide"
    assert [c["competition_id"] for c in figures["competitions"]] == [1, 2, 3, 4, 5] and all(c["n"] == 40 for c in figures["competitions"])
    assert set(figures["secondary"]) == set(e4.SCORES) - {"total"}


def test_an_improvement_smaller_than_its_error_is_abandoned_whatever_the_count_of_competitions() -> None:
    j, figures = e4.judge(series(dict.fromkeys(range(1, 6), -0.001), noise=0.05, seed=5), hier.DISPERSION, set(range(1, 6)), min_competitions=5)
    assert j.verdict == "abandono" and "menor que su error" in j.reason and j.low < 0 <= j.high
    worse = e4.judge(series(dict.fromkeys(range(1, 6), 0.02)), hier.DISPERSION, set(range(1, 6)), min_competitions=5)[0]
    assert worse.verdict == "abandono" and worse.low > 0, "clearly worse is abandoned too"
    same = e4.judge(series(dict.fromkeys(range(1, 6), 0.0)), hier.DISPERSION, set(range(1, 6)), min_competitions=5)[0]
    assert same.verdict == "abandono" and (same.mean, same.low, same.high) == (0.0, 0.0, 0.0), "exactly the model of today: nothing was gained"
    assert figures["improved"] <= 5


def test_a_mean_that_improves_without_most_competitions_is_insufficient_not_a_success() -> None:
    rows = series({1: -0.5, 2: 0.001, 3: 0.001, 4: 0.001, 5: 0.001})
    j, figures = e4.judge(rows, hier.DISPERSION, {1, 2, 3, 4, 5}, min_competitions=5)
    assert j.verdict == "insuficiente" and "1 de 5" in j.reason and j.high < 0, "one league carries the whole mean: that is not «most competitions»"
    assert figures["improve_on_their_own"] == [1] and figures["improved"] == 1 and figures["needed"] == 3
    half = e4.judge(series({1: -0.5, 2: -0.5, 3: 0.001, 4: 0.001}), hier.DISPERSION, {1, 2, 3, 4}, min_competitions=4)[0]
    assert half.verdict == "insuficiente" and "2 de 4" in half.reason, "half is not more than half"


def test_fewer_competitions_than_the_registered_majority_declare_nothing() -> None:
    rows = series(dict.fromkeys(range(1, 6), -0.02))
    j, figures = e4.judge(rows, hier.DISPERSION, set(range(1, 6)))
    assert j.verdict == "insuficiente" and "solo 5 competiciones evaluadas de las 41" in j.reason
    assert figures["evaluated"] == 5 and j.mean == pytest.approx(-0.02), "the figures are kept; the verdict is not given"
    nothing = e4.judge([], hier.DISPERSION, {1, 2})
    assert nothing[0].verdict == "insuficiente" and nothing[0].n == 0 and math.isnan(nothing[0].mean)


def test_a_competition_with_few_predictions_counts_for_the_mean_and_not_for_the_majority_and_one_outside_the_population_for_nothing() -> None:
    rows = [*series({1: -0.02, 2: -0.02, 3: 0.03}), *series({4: 0.5}, days=e4.MIN_TEST_ROWS - 1), *series({9: -9.0})]
    j, figures = e4.judge(rows, hier.DISPERSION, {1, 2, 3, 4, 5}, min_competitions=3)
    assert j.n == 3 * 40 + e4.MIN_TEST_ROWS - 1, "the league outside the population is not read at all"
    assert (figures["evaluated"], figures["improved"], figures["few_predictions"]) == (3, 2, [4, 5]), "29 predictions and none: neither for nor against"
    assert j.verdict == "abandono" and j.mean > 0, "but the matches of the fourth league are matches of the population: they are in the mean"
    with_thirty = e4.judge([*series({1: -0.02, 2: -0.02, 3: 0.03}), *series({4: 0.5}, days=e4.MIN_TEST_ROWS)], hier.DISPERSION, {1, 2, 3, 4}, min_competitions=3)[1]
    assert (with_thirty["evaluated"], with_thirty["improved"]) == (4, 2)


# ── the walk, on simulated leagues ──────────────────────────────────────────────────────────────────────────────────────────────────────────


def known(matches: Sequence[Match], at: datetime) -> list[Match]:
    """What the engine has of a league at ``at``: the matches of its three years whose result is known."""
    since = at - timedelta(days=forecast.HISTORY_DAYS)
    return [m for m in matches if m.kickoff_at >= since and known_at(m) <= at]


def out_of_sample(by_competition: dict[int, list[Match]], at: datetime, factors: dict[int, float] | None = None) -> dict[int, hier.Oos]:
    """The test's own reading of what ``forecast.out_of_sample`` gathers at ``at``, kept league by league: every league fitted 120 days before on the
    matches it had then, predicting the ones known since, with the referee. ``factors`` scales the means of a league (its level factor of then)."""
    past = at - timedelta(days=forecast.DISPERSION_DAYS)
    out: dict[int, hier.Oos] = {}
    for c, matches in by_competition.items():
        seen = known(matches, at)
        try:
            fitted = fit.fit_family(seen, measure=e4.MEASURE, at=past, xi=e4.SPEC.xi, penalty=e4.SPEC.penalty)
        except fit.NotEnoughHistoryError:
            continue
        multipliers = referee.factors([m for m in seen if known_at(m) <= past], fitted, kappa=e4.SPEC.referee_kappa)
        since_then = [m for m in seen if known_at(m) > past and fitted.knows(m.home_id, m.away_id)]
        scale = [multipliers.get(m.referee_id or 0, 1.0) * (1.0 if factors is None else factors.get(c, 1.0)) for m in since_then]
        means = [fitted.means(m.home_id, m.away_id) for m in since_then]
        out[c] = hier.oos([m.home for m in since_then], [m.away for m in since_then], [x[0] * f for x, f in zip(means, scale, strict=True)],
                          [x[1] * f for x, f in zip(means, scale, strict=True)])
    return out


def pooled(rows: dict[int, hier.Oos]) -> fit.Dispersion:
    return fit.estimate_dispersion(*(np.concatenate([getattr(rows[c], name) for c in sorted(rows)]) for name in ("y_home", "mu_home", "y_away", "mu_away")))


def test_the_walk_scores_the_same_matches_for_every_model_and_only_those_of_the_population(uneven: tuple[dict[int, list[Match]], dict[int, str]]) -> None:
    by_competition, types = uneven
    walked = e4.walk(by_competition, types, {1, 2, 5}, start=CHOOSE_FROM, end=CHOOSE_FROM + timedelta(days=56))
    assert (walked.blocks, walked.silent_blocks, walked.failed_fits) == (2, 0, 0)
    assert {r.competition_id for r in walked.rows} == {1, 2, 5}, "the other leagues inform the groups; they are not predicted"
    assert len({r.fixture_id for r in walked.rows}) == len(walked.rows) == 3 * 8 * 5, "eight weekly rounds of five matches in 56 days, each once"
    assert all(set(r.loss) == {e4.CURRENT, *hier.SPECS} and all(len(v) == len(e4.SCORES) for v in r.loss.values()) for r in walked.rows), "equal populations"
    assert all(CHOOSE_FROM <= r.kickoff_at < CHOOSE_FROM + timedelta(days=56) for r in walked.rows)
    assert all(len(blocks) == 2 and set(blocks[0]) == {e4.CURRENT, *hier.SPECS} for blocks in walked.moves.values())
    only = e4.walk(by_competition, types, {1, 2, 5}, start=CHOOSE_FROM, end=CHOOSE_FROM + timedelta(days=28), specs=(hier.DISPERSION,))
    assert all(set(r.loss) == {e4.CURRENT, hier.DISPERSION} for r in only.rows)
    first = {r.fixture_id: r for r in walked.rows if r.kickoff_at < CHOOSE_FROM + timedelta(days=28)}
    assert all(first[r.fixture_id].loss[hier.DISPERSION] == r.loss[hier.DISPERSION] for r in only.rows), "a specification does not depend on which others are computed"


def test_the_comparator_states_what_the_engine_of_today_states_number_by_number(uneven: tuple[dict[int, list[Match]], dict[int, str]]) -> None:
    by_competition, types = uneven
    walked = e4.walk(by_competition, types, set(by_competition), start=CHOOSE_FROM, end=CHOOSE_FROM + timedelta(days=28), specs=(hier.DISPERSION,))
    seen = {c: known(matches, CHOOSE_FROM) for c, matches in by_competition.items()}
    assert all(770 < len(matches) < 790 and len([m for m in by_competition[c] if known_at(m) <= CHOOSE_FROM]) > 1030 for c, matches in seen.items()), (
        "the engine reads three years of weekly rounds of five matches; the simulated leagues have four")
    dispersion, n = forecast.out_of_sample(seen, measure=e4.MEASURE, at=CHOOSE_FROM, xi=e4.SPEC.xi, penalty=e4.SPEC.penalty, referee_kappa=e4.SPEC.referee_kappa)
    assert n >= forecast.MIN_DISPERSION_MATCHES
    for c in by_competition:
        level, stated_total = walked.moves[c][0][e4.CURRENT]
        assert level == 1.0 and stated_total == pytest.approx(dispersion.total, rel=1e-9), "the engine's own measure of its one dispersion"
    fitted = fit.fit_family(seen[3], measure=e4.MEASURE, at=CHOOSE_FROM, xi=e4.SPEC.xi, penalty=e4.SPEC.penalty, dispersion=dispersion)
    multipliers = referee.factors(seen[3], fitted, kappa=e4.SPEC.referee_kappa)
    assert multipliers, "the simulated referees have matches enough for a multiplier"
    rows = {r.fixture_id: r for r in walked.rows if r.competition_id == 3}
    assert len(rows) == 20
    for m in by_competition[3]:
        if m.fixture_id in rows:
            stated = fitted.predict(m.home_id, m.away_id, factor=multipliers.get(m.referee_id or 0, 1.0))
            assert stated is not None
            assert rows[m.fixture_id].loss[e4.CURRENT] == pytest.approx(e4.losses(stated, m.home, m.away), rel=1e-9), "the fit, the referee and the dispersion of today"


def test_nothing_is_stated_with_a_match_of_its_own_block_or_later(uneven: tuple[dict[int, list[Match]], dict[int, str]]) -> None:
    by_competition, types = uneven
    second = CHOOSE_FROM + timedelta(days=28)
    end = CHOOSE_FROM + timedelta(days=56)
    population = set(by_competition)
    base = e4.walk(by_competition, types, population, start=CHOOSE_FROM, end=end)
    touched = next(m for m in by_competition[4] if CHOOSE_FROM <= m.kickoff_at < second)
    altered = {c: [Match(m.fixture_id, m.kickoff_at, m.home_id, m.away_id, m.home + 25 if m.fixture_id == touched.fixture_id else m.home * 2 if m.kickoff_at >= second else m.home,
                         m.away, m.neutral, m.referee_id) for m in matches] for c, matches in by_competition.items()}
    again = e4.walk(altered, types, population, start=CHOOSE_FROM, end=end)
    before, after = {r.fixture_id: r for r in base.rows}, {r.fixture_id: r for r in again.rows}
    assert set(before) == set(after)
    first_block = [f for f, r in before.items() if r.kickoff_at < second and f != touched.fixture_id]
    assert len(first_block) == 8 * 4 * 5 - 1 and all(before[f] == after[f] for f in first_block), "what happened in the block, or after it, changed no number of the block"
    assert all(base.moves[c][0] == again.moves[c][0] for c in population), "neither a level nor a dispersion of the first block"
    assert before[touched.fixture_id].loss != after[touched.fixture_id].loss, "(the altered match itself is scored on what happened in it)"
    assert base.moves[4][1] != again.moves[4][1], "and it is known, and counts, from the next block on"


def test_the_level_and_the_dispersion_of_a_block_are_those_of_what_was_known_at_its_start() -> None:
    """Leagues of different levels, two of them young: the seventh has 28 weeks of matches 120 days before the block and 45 at its start; the eighth
    has too few 120 days before (no out-of-sample prediction of its own) and enough at the start (it is predicted)."""
    weeks = timedelta(days=7)
    starts = [HISTORY_FROM] * 6 + [HISTORY_FROM + 164 * weeks, HISTORY_FROM + 179 * weeks]
    by_competition, _ = world(6, (0.1,) * 8, levels=(3.6, 3.9, 4.2, 4.4, 4.6, 4.9, 5.4, 3.3), starts=starts, until=CHOOSE_FROM + timedelta(days=28))
    types = {c: LEAGUE if c != 3 else "domestic_cup" for c in by_competition}
    leagues = sorted(by_competition)
    past = CHOOSE_FROM - timedelta(days=forecast.DISPERSION_DAYS)
    walked = e4.walk(by_competition, types, set(leagues), start=CHOOSE_FROM, end=CHOOSE_FROM + timedelta(days=28))
    stated = {c: walked.moves[c][0] for c in leagues}
    assert walked.failed_fits == 0 and len(stated) == 8

    seen = {c: known(by_competition[c], CHOOSE_FROM) for c in leagues}
    before = {c: [m for m in seen[c] if known_at(m) <= past] for c in leagues}
    assert len(before[8]) < fit.MIN_TRAIN <= len(before[7]) < len(seen[8]) < len(seen[7]) < 230 and 770 < len(seen[1]) < 790, (
        "the eighth league cannot be fitted 120 days before and can at the start; the old leagues are read three years back, never the fourth")
    now = hier.level_factors(seen, types, at=CHOOSE_FROM, xi=e4.SPEC.xi)
    then = hier.level_factors({c: before[c] for c in leagues if len(before[c]) >= fit.MIN_TRAIN}, types, at=past, xi=e4.SPEC.xi)
    assert set(now) == set(leagues) and set(then) == set(leagues) - {8}, "no fit, no level, then"
    assert abs(now[7] - then[7]) > 1e-4, "the level factor of a young league is not the same 120 days apart"

    plain = out_of_sample(by_competition, CHOOSE_FROM)
    scaled = out_of_sample(by_competition, CHOOSE_FROM, then)
    assert set(plain) == set(leagues) - {8}
    engine, n = forecast.out_of_sample(seen, measure=e4.MEASURE, at=CHOOSE_FROM, xi=e4.SPEC.xi, penalty=e4.SPEC.penalty, referee_kappa=e4.SPEC.referee_kappa)
    assert n == sum(len(r) for r in plain.values()) and pooled(plain).total == pytest.approx(engine.total, rel=1e-9), "the reading of this test is the engine's"
    own, own_scaled = hier.league_dispersions(plain, types, leagues), hier.league_dispersions(scaled, types, leagues)
    for c in leagues:
        today, s1, s2, s3 = (stated[c][name] for name in (e4.CURRENT, *hier.SPECS))
        assert today[0] == 1.0 and today[1] == pytest.approx(engine.total, rel=1e-9), "the model of today: no level factor, the one dispersion"
        assert s1[0] == pytest.approx(now[c], rel=1e-12) and s3[0] == s1[0] and s2[0] == 1.0, "S1 and S3 scale the means by the level factor of the block's start"
        assert s1[1] == pytest.approx(pooled(scaled).total, rel=1e-9), "S1 keeps ONE dispersion, measured on the means it stated: scaled by the level of THEN"
        assert s2[1] == pytest.approx(own[c].total, rel=1e-9), "S2: the league's own dispersion on the means of today"
        assert s3[1] == pytest.approx(own_scaled[c].total, rel=1e-9), "S3: its own dispersion on the scaled means"
    assert pooled(scaled).total != pooled(plain).total and stated[1][hier.LEVEL][1] != stated[1][e4.CURRENT][1]
    assert stated[8][hier.DISPERSION][1] == pytest.approx(own[8].total) and 8 not in plain, "the league with no predictions of its own takes the value of its type"
    assert 0.97 < now[1] < 1.03 and now[1] > 1.0 > now[6], "eight hundred matches: the level hardly moves, and the little it moves is towards its type"


def test_where_the_engine_of_today_states_nothing_neither_model_is_scored() -> None:
    by_competition, types = world(2, (0.1, 0.1, 0.1), until=CHOOSE_FROM + timedelta(days=28))
    walked = e4.walk(by_competition, types, set(by_competition), start=CHOOSE_FROM, end=CHOOSE_FROM + timedelta(days=28))
    assert (walked.blocks, walked.silent_blocks, walked.rows) == (1, 1, []), "three leagues give 255 out-of-sample matches: under the 300 the engine asks"
    early = e4.walk(by_competition, types, set(by_competition), start=HISTORY_FROM + timedelta(days=60), end=HISTORY_FROM + timedelta(days=88))
    assert early.rows == [] and early.silent_blocks == 1, "and with no history nothing is fitted at all"


# ── the whole experiment ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_leagues_whose_dispersion_really_differs_are_found_and_the_hierarchical_model_wins(uneven: tuple[dict[int, list[Match]], dict[int, str]], monkeypatch: pytest.MonkeyPatch) -> None:
    by_competition, types = uneven
    calls: list[tuple[datetime, datetime, tuple[str, ...]]] = []
    real = e4.walk

    def spy(*args: Any, **kwargs: Any) -> e4.Walk:
        calls.append((kwargs["start"], kwargs["end"], tuple(kwargs.get("specs", hier.SPECS))))
        return real(*args, **kwargs)

    monkeypatch.setattr(e4, "walk", spy)
    j, population = e4.experiment(by_competition, types, **SMALL)
    assert population["spec"] in (hier.DISPERSION, hier.BOTH), "the level is the same everywhere: the dispersion is what was planted"
    assert calls == [(CHOOSE_FROM, TEST_FROM, hier.SPECS), (TEST_FROM, TEST_UNTIL, (population["spec"],))], (
        "the three are compared on the choosing window; on the judging window only the chosen one is ever computed, once")
    assert j.verdict == "exito" and j.high < 0 and j.n == 8 * 12 * 5, "twelve weekly rounds of five matches in each of the eight leagues"
    assert (population["eligible"], population["with_test"], population["evaluated"]) == (8, 8, 8) and population["improved"] >= 5
    assert population["test_looked"] is True and population["definition_fingerprint"] == e4.DEFINITION_FINGERPRINT
    assert population["choice"]["log_loss"][population["spec"]] < population["choice"]["log_loss"][e4.CURRENT]
    moved = {m["competition_id"]: m for m in population["moved"]}
    assert all(moved[c]["dispersion_total"] < moved[c]["dispersion_total_today"] < moved[k]["dispersion_total"] for c in (1, 2, 3) for k in (6, 7, 8))
    json.dumps(population, allow_nan=False)
    assert len(json.dumps(population)) < 20_000, "what is kept with the verdict stays small"


def test_leagues_that_do_not_differ_give_no_success() -> None:
    by_competition, types = world(4, (0.1,) * 8)
    j, population = e4.experiment(by_competition, types, **SMALL)
    assert j.verdict == "abandono" and j.low < 0 < j.high and abs(j.mean) < 0.003, "nothing was planted: the difference is noise around zero"
    assert population["test_looked"] is True and population["evaluated"] == 8


def test_without_competitions_enough_the_test_is_never_looked_at(uneven: tuple[dict[int, list[Match]], dict[int, str]], monkeypatch: pytest.MonkeyPatch) -> None:
    by_competition, types = uneven
    monkeypatch.setattr(e4, "walk", lambda *a, **k: pytest.fail("nothing may be walked"))
    j, population = e4.experiment(by_competition, types, select_from=CHOOSE_FROM, judge_from=TEST_FROM, judge_until=TEST_UNTIL)
    assert j.verdict == "insuficiente" and "8 competiciones con partidos de prueba de las 41" in j.reason and j.n == 0
    assert population["test_looked"] is False and "judge" not in population and "spec" not in population
    assert (population["eligible"], population["with_test"]) == (8, 8)
    empty = e4.experiment({}, {})
    assert empty[0].verdict == "insuficiente" and empty[1]["eligible"] == 0 and empty[1]["test_looked"] is False


def test_a_verdict_that_already_looked_at_the_test_is_repeated_without_computing() -> None:
    at = datetime(2026, 12, 3, 9, 40, tzinfo=UTC)
    stored = verdicts.Stored(7, "EXP-E4", "proto-exp-e4-v1", "f" * 64, "insuficiente", "solo mejora en 30 de 78", 15000, -0.001, -0.002, -0.0001, None, {},
                             {"definition_fingerprint": e4.DEFINITION_FINGERPRINT, "test_looked": True, "spec": "S2", "eligible": 81, "evaluated": 78, "improved": 30,
                              "judge": {"competitions": []}}, at, at, "system")
    j, population = e4.repeated(stored)
    assert (j.verdict, j.n, j.mean, j.low, j.high) == ("insuficiente", 15000, -0.001, -0.002, -0.0001)
    assert "ya se miró el 2026-12-03" in j.reason and "veredicto 7" in j.reason and "sin recalcular" in j.reason
    assert population == {"definition": "exp-e4-def-v1", "definition_fingerprint": e4.DEFINITION_FINGERPRINT, "hierarchy": "hier-cards-v1", "test_looked": True,
                          "repeats": 7, "spec": "S2", "eligible": 81, "evaluated": 78, "improved": 30}
    assert isinstance(date.fromisoformat(e4.DEFINITION_REGISTERED_ON), date)
