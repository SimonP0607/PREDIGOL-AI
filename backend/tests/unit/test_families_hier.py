"""IA-234 (RP-9.4): the level and the dispersion of a league shrunk towards its type of competition (``hier-cards-v1``), on SIMULATED data whose
truth is known: the method recovers the value of a group, how much its leagues really differ, the level and the dispersion they were generated
with - before it is ever shown a real match. Pure."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from fbi.families import hier
from fbi.families.counts import PHI_FLOOR, fit_dispersion
from fbi.families.fit import Dispersion, Match

AT = datetime(2026, 1, 1, tzinfo=UTC)
LEAGUE, CUP = "domestic_league", "domestic_cup"


def noisy(rng: np.random.Generator, centre: float, spread: float, variances: np.ndarray) -> tuple[np.ndarray, list[hier.Estimate]]:
    """True values of leagues around ``centre`` and one noisy estimate of each, with the variance of its noise."""
    truth = rng.normal(centre, spread, size=variances.size)
    return truth, [(float(rng.normal(truth[i], math.sqrt(variances[i]))), float(variances[i])) for i in range(variances.size)]


def test_a_group_recovers_its_value_and_how_much_its_leagues_really_differ() -> None:
    rng = np.random.default_rng(7)
    _, estimates = noisy(rng, 0.30, 0.12, rng.uniform(0.002, 0.02, size=400))
    group = hier.pool(estimates)
    assert group.members == 400
    assert group.centre == pytest.approx(0.30, abs=0.02)
    assert math.sqrt(group.between) == pytest.approx(0.12, rel=0.15), "the spread of the TRUE values, not of the estimates (which carry their noise too)"
    raw = float(np.std([e[0] for e in estimates]))
    assert math.sqrt(group.between) < raw, "the noise of each league was taken out"


def test_leagues_that_differ_by_no_more_than_their_noise_take_the_value_of_the_group() -> None:
    group = hier.pool([(1.0, 0.04), (1.1, 0.04), (0.9, 0.04)])
    assert group.between == 0.0, "differences of 0.1 with a standard error of 0.2: nothing but noise"
    assert group.centre == pytest.approx(1.0)
    assert [group.shrunk(e) for e in ((1.1, 0.04), (0.9, 0.04))] == [group.centre, group.centre]
    assert hier.pool([(2.0, 0.5)]).between == 0.0, "one league says nothing about how leagues differ"


def test_a_league_weighs_its_own_estimate_by_how_precise_it_is() -> None:
    group = hier.Group(centre=1.0, between=0.01, members=5)
    assert group.weight(0.0001) == pytest.approx(0.990, abs=1e-3), "many matches: it hardly moves"
    assert group.weight(0.09) == pytest.approx(0.10), "few matches: it goes to its type"
    assert group.shrunk((2.0, 0.09)) == pytest.approx(1.1)
    assert group.shrunk((2.0, 0.0001)) == pytest.approx(1.990, abs=1e-3)


def test_the_shrunk_value_is_closer_to_the_truth_than_the_estimate_alone_and_than_the_group_alone() -> None:
    rng = np.random.default_rng(11)
    truth, estimates = noisy(rng, 1.5, 0.10, rng.uniform(0.001, 0.05, size=300))
    group = hier.pool(estimates)
    shrunk = np.array([group.shrunk(e) for e in estimates])
    alone = np.array([e[0] for e in estimates])

    def mse(x: np.ndarray) -> float:
        return float(((x - truth) ** 2).mean())

    assert mse(shrunk) < 0.6 * mse(alone), "borrowing helps the leagues with little sample (the theory says about a quarter of the error)"
    assert mse(shrunk) < 0.8 * mse(np.full(truth.size, group.centre)), "and it does not erase what the leagues with sample say (about two thirds)"


def test_a_group_needs_estimates_with_a_real_variance() -> None:
    for bad in ([], [(1.0, 0.0)], [(1.0, -0.1)], [(math.nan, 0.1)], [(1.0, math.inf)]):
        with pytest.raises(ValueError, match="positive, finite variance"):
            hier.pool(bad)


def test_each_type_is_its_own_group_and_a_type_with_fewer_than_three_leagues_borrows_from_all() -> None:
    estimates = {1: (1.00, 0.0001), 2: (1.05, 0.0001), 3: (0.95, 0.0001), 4: (1.60, 0.04),          # four leagues, the fourth with little sample
                 11: (2.00, 0.0001), 12: (2.10, 0.0001), 13: (1.90, 0.0001),                       # three cups, much higher
                 21: (5.00, 0.04), 22: (5.20, 0.04)}                                               # a type with two competitions: not a group
    types = {1: LEAGUE, 2: LEAGUE, 3: LEAGUE, 4: LEAGUE, 11: CUP, 12: CUP, 13: CUP, 21: "continental", 22: "continental"}
    values = hier.by_type(estimates, types, estimates)
    leagues = hier.pool([estimates[c] for c in (1, 2, 3, 4)])
    assert values[4] == pytest.approx(leagues.shrunk(estimates[4])) and 1.0 < values[4] < 1.2, "towards the leagues (about 1.0), not towards the cups"
    assert values[11] == pytest.approx(hier.pool([estimates[c] for c in (11, 12, 13)]).shrunk(estimates[11])), "the cups are their own group"
    everyone = hier.pool([estimates[c] for c in sorted(estimates)])
    assert values[21] == pytest.approx(everyone.shrunk(estimates[21])) and values[21] < 5.0, "two continental competitions borrow from all the leagues"
    assert hier.grouping(estimates, types) == ({CUP: [11, 12, 13], LEAGUE: [1, 2, 3, 4]}, sorted(estimates))


def test_a_league_without_an_estimate_takes_the_value_of_its_type_and_without_a_group_nothing_is_said() -> None:
    estimates = {1: (1.00, 0.001), 2: (1.20, 0.001), 3: (0.80, 0.001), 9: (math.nan, 0.001)}
    types = {1: LEAGUE, 2: LEAGUE, 3: LEAGUE, 5: LEAGUE, 6: CUP, 9: LEAGUE}
    values = hier.by_type(estimates, types, [1, 5, 6, 7, 9])
    centre = hier.pool([estimates[c] for c in (1, 2, 3)]).centre
    assert values[5] == pytest.approx(centre), "a league of the type with no estimate of its own"
    assert values[9] == pytest.approx(centre), "an estimate that is not a number is no estimate"
    assert values[6] == pytest.approx(centre) and values[7] == pytest.approx(centre), "a cup alone and a competition with no type: all the leagues"
    assert hier.by_type({1: (1.0, 0.001), 2: (1.2, 0.001)}, types, [1, 2, 5]) == {}, "two leagues are not a group: the model of today is kept"


# ── the level ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def season(rng: np.random.Generator, competition: int, n: int, level: float, *, phi: float = 0.08, until: datetime = AT, spacing_days: float = 1.0) -> list[Match]:
    """``n`` matches of one league before ``until``, the newest last, whose total of cards has mean ``level`` and negative-binomial dispersion ``phi``."""
    out = []
    for i in range(n):
        shared = rng.gamma(1.0 / phi, phi) if phi > 0 else 1.0
        home, away = int(rng.poisson(shared * level * 0.52)), int(rng.poisson(shared * level * 0.48))
        out.append(Match(competition * 10_000 + i, until - timedelta(days=(n - i) * spacing_days), competition * 100 + i % 10, competition * 100 + 10 + i % 10, home, away))
    return out


def test_the_level_of_a_league_is_the_logarithm_of_its_mean_and_its_variance_is_the_noise_of_that_figure() -> None:
    rng = np.random.default_rng(3)
    found = [hier.level_estimate(season(rng, 1, 300, 4.4), at=AT, xi=0.0) for _ in range(300)]
    values = np.array([f[0] for f in found if f is not None])
    variances = np.array([f[1] for f in found if f is not None])
    assert values.size == 300
    assert values.mean() == pytest.approx(math.log(4.4), abs=0.01)
    assert variances.mean() == pytest.approx(values.var(), rel=0.20), "what it says of its own noise is the noise it has"
    assert hier.level_estimate([], at=AT, xi=0.0019) is None and hier.level_estimate(season(rng, 1, 1, 4.4), at=AT, xi=0.0019) is None
    no_cards = [Match(i, AT - timedelta(days=i + 1), 1, 2, 0, 0) for i in range(50)]
    assert hier.level_estimate(no_cards, at=AT, xi=0.0019) is None, "a mean of zero has no logarithm"


def test_the_level_uses_the_time_decay_of_the_model() -> None:
    rng = np.random.default_rng(5)
    old = season(rng, 1, 400, 3.0, until=AT - timedelta(days=400))
    recent = season(rng, 1, 400, 6.0)
    plain = hier.level_estimate([*old, *recent], at=AT, xi=0.0)
    decayed = hier.level_estimate([*old, *recent], at=AT, xi=0.0019)
    assert plain is not None and decayed is not None
    assert math.exp(plain[0]) == pytest.approx(4.5, abs=0.15)
    assert math.exp(decayed[0]) > math.exp(plain[0]) + 0.25, "the recent matches, with more cards, weigh more"
    steady = season(rng, 2, 800, 4.4)
    whole, weighted = hier.level_estimate(steady, at=AT, xi=0.0), hier.level_estimate(steady, at=AT, xi=0.0019)
    assert whole is not None and weighted is not None
    assert weighted[1] > 1.1 * whole[1], "and a decayed mean rests on a smaller effective sample: it is less sure of itself"


def test_the_level_factor_moves_a_league_with_little_sample_towards_its_type_and_leaves_one_with_sample_alone() -> None:
    rng = np.random.default_rng(9)
    trains = {c: season(rng, c, 900, level) for c, level in ((1, 3.6), (2, 4.0), (3, 4.4), (4, 4.8), (5, 5.2))}
    trains[6] = season(rng, 6, 20, 6.5)                                 # a league with twenty matches that happened to have many cards
    trains[11], trains[12], trains[13] = (season(rng, c, 900, level) for c, level in ((11, 8.0), (12, 8.4), (13, 8.8)))
    types = {**dict.fromkeys(range(1, 7), LEAGUE), 11: CUP, 12: CUP, 13: CUP}
    factors = hier.level_factors(trains, types, at=AT, xi=0.0019)
    assert set(factors) == set(trains)
    for c in (1, 2, 3, 4, 5):
        assert factors[c] == pytest.approx(1.0, abs=0.02), "nine hundred matches: its level is its own"
    assert factors[1] > 1.0 > factors[5], "and the little it moves is towards the leagues of its type"
    small = hier.level_estimate(trains[6], at=AT, xi=0.0019)
    assert small is not None
    own = math.exp(small[0])
    assert factors[6] < 0.97 and 4.2 < own * factors[6] < own, "twenty matches: it borrows from the leagues (about 4.4), not from the cups (about 8.4)"
    alone = hier.level_factors({c: trains[c] for c in (1, 2, 3, 4, 5, 6)}, types, at=AT, xi=0.0019)
    assert alone[6] == pytest.approx(factors[6]), "the cups do not enter the group of the leagues"
    assert hier.level_factors({1: trains[1], 2: trains[2]}, types, at=AT, xi=0.0019) == {}, "two leagues are not a group: no factor, the means stay"


# ── the dispersion ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def predictions(rng: np.random.Generator, n: int, phi: float, *, level: float = 4.4) -> hier.Oos:
    """``n`` out-of-sample predictions of a league whose counts have dispersion ``phi`` around the stated means (both sides share the match effect)."""
    mu_home, mu_away = rng.uniform(0.42, 0.62, size=n) * level, rng.uniform(0.38, 0.58, size=n) * level
    shared = rng.gamma(1.0 / phi, phi, size=n) if phi > 0 else np.ones(n)
    return hier.oos(rng.poisson(shared * mu_home).astype(float), rng.poisson(shared * mu_away).astype(float), mu_home, mu_away)


def test_the_information_of_a_dispersion_is_the_inverse_of_the_variance_of_its_estimate() -> None:
    for mean in (2.0, 4.3, 9.0):
        assert hier.information(np.array([mean]), PHI_FLOOR) == pytest.approx(mean * mean / 2.0, rel=0.05), "the known limit of a count that is almost Poisson"
    rng = np.random.default_rng(21)
    mu = rng.uniform(3.0, 5.5, size=120)
    estimates = []
    for _ in range(400):
        estimates.append(fit_dispersion(rng.negative_binomial(1 / 0.08, (1 / 0.08) / (1 / 0.08 + mu)).astype(float), mu))
    assert 1.0 / math.sqrt(hier.information(mu, 0.08)) == pytest.approx(float(np.std(estimates)), rel=0.15)
    assert hier.information(np.repeat(mu, 4), 0.08) == pytest.approx(4 * hier.information(mu, 0.08)), "four times the matches, four times the information"
    for bad in ((mu, 0.0), (np.array([]), 0.08)):
        with pytest.raises(ValueError, match="positive dispersion"):
            hier.information(*bad)


def test_the_dispersion_of_each_league_recovers_what_it_was_generated_with_better_than_alone_or_pooled() -> None:
    """Eight simulated worlds of sixty leagues whose true dispersions differ (0.10 on average, 0.05 of spread), a hundred and fifty predictions each on
    average: over them, the shrunk figure is closer to the truth than the league's own and than one figure for all, and the method recovers the
    value of the type and how much its leagues really differ. (One world alone can come out the other way by chance: the claim is about the method.)"""
    rng = np.random.default_rng(31)
    errors: dict[str, list[float]] = {"shrunk": [], "alone": [], "pooled": []}
    centre_error, spread_ratio = [], []
    for _ in range(8):
        truth = {c: float(max(0.0, rng.normal(0.10, 0.05))) for c in range(1, 61)}
        rows = {c: predictions(rng, int(rng.integers(60, 240)), phi) for c, phi in truth.items()}
        stated = hier.league_dispersions(rows, dict.fromkeys(truth, LEAGUE), truth)
        assert set(stated) == set(truth)
        alone = {c: fit_dispersion(*rows[c].counts()["total"]) for c in truth}
        pooled = fit_dispersion(np.concatenate([rows[c].counts()["total"][0] for c in truth]), np.concatenate([rows[c].counts()["total"][1] for c in truth]))
        shrunk = {c: stated[c].total for c in truth}
        for name, said in (("shrunk", shrunk), ("alone", alone), ("pooled", dict.fromkeys(truth, pooled))):
            errors[name].append(float(np.mean([(said[c] - truth[c]) ** 2 for c in truth])))
        group, _ = hier._within(sorted(truth), {c: rows[c].counts()["total"] for c in truth}, alone)
        assert group.centre == pooled, "the value of the type is the measure of today on all its predictions together"
        centre_error.append(group.centre - float(np.mean(list(truth.values()))))
        spread_ratio.append(math.sqrt(group.between) / float(np.std(list(truth.values()))))
        for c in truth:
            assert min(alone[c], group.centre) - 1e-9 <= shrunk[c] <= max(alone[c], group.centre) + 1e-9, "between its own figure and the type's"
    mse = {name: float(np.mean(v)) for name, v in errors.items()}
    assert mse["shrunk"] < 0.75 * mse["alone"], "a league alone is too noisy with a hundred and fifty matches"
    assert mse["shrunk"] < 0.60 * mse["pooled"], "and one figure for all hides the leagues that really differ"
    assert abs(float(np.mean(centre_error))) < 0.01, "the value of the type"
    assert float(np.mean(spread_ratio)) == pytest.approx(1.0, abs=0.15), "and how much its leagues really differ"


def test_leagues_with_the_same_dispersion_are_stated_the_dispersion_of_today() -> None:
    """With nothing to borrow the answer must be the pooled figure the engine states today: weighing each league by the variance at its OWN estimate
    would weigh more the leagues that came out low by chance, and the value of the type would come out low."""
    rng = np.random.default_rng(41)
    rows = {c: predictions(rng, 110, 0.08) for c in range(1, 41)}
    stated = hier.league_dispersions(rows, dict.fromkeys(rows, LEAGUE), rows)
    for name in ("home", "away", "total"):
        pooled = fit_dispersion(np.concatenate([rows[c].counts()[name][0] for c in rows]), np.concatenate([rows[c].counts()[name][1] for c in rows]))
        said = np.array([getattr(stated[c], name) for c in rows])
        assert float(said.mean()) == pytest.approx(pooled, abs=0.004), name
        assert float(said.std()) < 0.02, "and the leagues hardly differ from each other"
    same = {c: hier.oos(np.tile(rows[1].y_home, 3), np.tile(rows[1].y_away, 3), np.tile(rows[1].mu_home, 3), np.tile(rows[1].mu_away, 3)) for c in (1, 2, 3)}
    one = fit_dispersion(*same[1].counts()["total"])
    assert all(d.total == pytest.approx(one) for d in hier.league_dispersions(same, dict.fromkeys(same, LEAGUE), same).values()), (
        "three leagues with the very same predictions: exactly the figure of today")


def test_the_variance_of_a_leagues_dispersion_is_read_at_the_value_of_its_group_not_at_its_own_figure() -> None:
    rng = np.random.default_rng(45)
    rows = {1: predictions(rng, 200, 0.0), 2: predictions(rng, 200, 0.2), 3: predictions(rng, 200, 0.6)}
    counts = {c: rows[c].counts()["total"] for c in rows}
    own = {c: fit_dispersion(*counts[c]) for c in rows}
    group, estimates = hier._within([1, 2, 3], counts, own)
    assert own[1] < 0.1 < own[2] < 0.4 < own[3] and group.members == 3
    for c in rows:
        assert estimates[c][0] == own[c] and estimates[c][1] == pytest.approx(1.0 / hier.information(counts[c][1], group.centre))
    variances = [estimates[c][1] for c in rows]
    assert max(variances) / min(variances) < 1.3, "the same number of predictions with about the same means: about the same variance, whatever each one's own figure"
    assert hier.information(counts[1][1], max(own[1], PHI_FLOOR)) > 3 * hier.information(counts[3][1], own[3]), (
        "read at its own figure, the league that came out Poisson would be believed several times more than the one that came out dispersed")


def test_a_league_with_few_predictions_takes_the_dispersion_of_its_type() -> None:
    rng = np.random.default_rng(51)
    rows = {c: predictions(rng, 200, phi) for c, phi in ((1, 0.05), (2, 0.10), (3, 0.15), (11, 0.50), (12, 0.60), (13, 0.70))}
    rows[4] = predictions(rng, hier.MIN_DISPERSION_ROWS - 1, 1.5)            # twenty-nine predictions, wild
    types = {1: LEAGUE, 2: LEAGUE, 3: LEAGUE, 4: LEAGUE, 5: LEAGUE, 11: CUP, 12: CUP, 13: CUP}
    stated = hier.league_dispersions(rows, types, [1, 4, 5, 11])
    leagues = {c: rows[c].counts()["total"] for c in (1, 2, 3)}
    group, _ = hier._within([1, 2, 3], leagues, {c: fit_dispersion(*leagues[c]) for c in leagues})
    assert stated[4].total == pytest.approx(group.centre) == stated[5].total, "with too few predictions, and with none: the value of the leagues"
    assert stated[4].total < 0.25 < stated[11].total, "never the cups', and never its own wild figure"
    assert hier.league_dispersions({1: rows[1], 2: rows[2]}, types, [1, 2]) == {}, "two leagues with predictions are not a group: the dispersion of today is kept"


def test_a_count_that_is_not_over_dispersed_is_stated_as_poisson() -> None:
    rng = np.random.default_rng(61)
    rows = {c: predictions(rng, 300, 0.0) for c in range(1, 7)}
    stated = hier.league_dispersions(rows, dict.fromkeys(rows, LEAGUE), rows)
    assert all(d.total < 0.02 and d.home < 0.03 and d.away < 0.03 for d in stated.values()), "Poisson counts: no league is given a dispersion to speak of"
    assert hier._stated(PHI_FLOOR / 2) == 0.0 and hier._stated(PHI_FLOOR) == PHI_FLOOR, "below the floor it is a zero, as the engine states it (never a hair above)"
    assert hier._stated(99.0) == 4.0, "and never above the engine's ceiling"
    flat = {c: hier.oos([2.0] * 40, [2.0] * 40, [2.0] * 40, [2.0] * 40) for c in (1, 2, 3)}     # counts with no spread at all
    assert all(d == Dispersion(0.0, 0.0, 0.0) for d in hier.league_dispersions(flat, dict.fromkeys(flat, LEAGUE), flat).values())


def test_the_predictions_of_a_league_scale_with_its_level_factor() -> None:
    rng = np.random.default_rng(71)
    rows = predictions(rng, 40, 0.1)
    scaled = rows.scaled(1.1)
    assert len(scaled) == 40 and rows.scaled(1.0) is rows
    assert np.allclose(scaled.mu_home, rows.mu_home * 1.1) and np.allclose(scaled.mu_away, rows.mu_away * 1.1)
    assert np.array_equal(scaled.y_home, rows.y_home), "what happened does not change"
    assert np.allclose(scaled.counts()["total"][1], (rows.mu_home + rows.mu_away) * 1.1)
