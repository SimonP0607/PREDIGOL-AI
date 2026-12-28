"""The probability beside every price (sixth axis, IA-571, ``reader_lines-v1``): the parts that need no database.

What is held here: a figure is given only on a line that passed its measurement; the figures of a match are coherent - the whole match is
its calibrated forecast to the digit where the page states it, and a score matrix's everywhere else; whole and quarter lines, double
chances, draw no bet and handicaps are read off what they are made of; a line the owner signed keeps its number; and the file of the
measurement says what its own numbers say."""

from __future__ import annotations

import json
import math
import pickle
from collections.abc import Mapping
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError
from scripts import families as cli
from scripts import ia_reader_lines as tool
from scripts import ia_reader_lines_score as board

from fbi.api.contracts.intelligence.market_probs import MEASURED_ORIGIN, MarketProbsPrivate
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reader_lines as service
from fbi.families import derive, evaluate, rows, variants
from fbi.families.fit import Dispersion, Match, Prediction, prediction
from fbi.familylevel import league, level, own, pairs
from fbi.forecasting import score_matrix as sm
from fbi.market import coherence, half_corners, half_counts
from fbi.market import reader_lines as rl
from fbi.market.catalogue import market_key_for
from fbi.odds.quote_taxonomy import catalogue_specs

AT = datetime(2026, 12, 26, 12, tzinfo=UTC)
D = Decimal
C14 = Path(__file__).resolve().parents[1] / "fixtures" / "contracts" / "intelligence" / "C-14"


class Open(rl.Gate):
    """A gate that lets every line through as it is."""

    def allows(self, unit: str, line: Decimal) -> bool:
        return True

    def allows_one(self, unit: str, line: Decimal, selection: str) -> bool:
        return True


EVERY = Open()
KEYS_OF_THE_COUNTS = frozenset(f"{count}_{kind}" for count in ("CARDS", "YELLOW", "SHOTS") for kind in ("OU", "OU_HOME", "OU_AWAY", "1X2"))


def stated_of(p: Mapping[tuple[str, str, Decimal], float]) -> dict[service.Key, tuple[float, datetime]]:
    return {k: (p[k], AT) for k in service.STATED}


def forecast_of(params: sm.Params) -> dict[service.Key, tuple[float, datetime]]:
    prices = sm.derive(sm.build(params))
    return stated_of({k: prices[k].win for k in service.STATED})


def reader(*, gate: rl.Gate = EVERY, stated: Mapping[service.Key, tuple[float, datetime]] | None = None, signed: service.Sets | None = None,
           level_sets: service.Sets | None = None) -> service.ReaderLines:
    return service.ReaderLines(gate=gate, stated=stated or {}, signed=signed or {}, counts=level_sets or {})


def said(r: service.ReaderLines, unit: str, selection: str, line: str | Decimal = "0") -> float | None:
    found = r.figure(unit, selection, D(line))
    return None if found is None else found.p


def sets_of(markets: list[rows.MarketProbs]) -> service.Sets:
    return service._sets([{"market_key": m.market_key, "line": D(str(m.line)), "selection": s, "p": p, "known_at": AT} for m in markets for s, p in m.outcomes])


# ── one number, one version ──────────────────────────────────────────────────────────────────────────────────────────

def test_the_versions_are_the_ones_of_who_writes_them() -> None:
    assert service.ORIGIN == rl.VERSION == MEASURED_ORIGIN == "reader_lines-v1"
    assert service.LEVEL_ORIGIN == level.VERSION and service.OWN_ORIGIN == own.VERSION and service.LEAGUE_ORIGIN == league.VERSION


def test_each_count_is_read_from_the_version_it_was_measured_in() -> None:
    """The cards, the yellow cards and the shots come with the level of their competition (IA-575) and from nowhere else: with that pass off
    their prices are shown alone, never with a figure measured another way."""
    def one(*units: str) -> service.Sets:
        return {(unit, D("2.5")): service._Set({"Over": 0.5, "Under": 0.5}, AT) for unit in units}

    level_sets = one("CORNERS_OU", "CARDS_OU", "YELLOW_OU_HOME", "OU_1H")
    own_sets, league_sets = one("SHOTS_OU", "SOT_OU"), one("CARDS_OU", "YELLOW_OU_HOME", "SHOTS_OU", "CORNERS_OU")
    found = service.counts_of(level_sets, own_sets, league_sets)
    assert found == {**{k: level_sets[k] for k in level_sets if k[0] in ("CORNERS_OU", "OU_1H")}, **{k: own_sets[k] for k in own_sets if k[0] == "SOT_OU"},
                     **{k: league_sets[k] for k in league_sets if k[0] != "CORNERS_OU"}}
    assert {k[0] for k in service.counts_of(level_sets, own_sets, {})} == {"CORNERS_OU", "OU_1H", "SOT_OU"}
    stated = {m.market_key for s in league.SPECS for m in s.build([prediction(4.1, 4.4, Dispersion(0.0, 0.0, 0.0))], KEYS_OF_THE_COUNTS)}
    assert stated and all(k.startswith(service.LEAGUE_COUNTS) for k in stated) and {k.split("_")[0] + "_" for k in stated} == set(service.LEAGUE_COUNTS)


# ── the lines a bet is settled on ────────────────────────────────────────────────────────────────────────────────────

def test_a_whole_line_leaves_out_what_is_given_back_and_a_quarter_line_is_half_of_each_neighbour() -> None:
    ladder = rl.Ladder({D("1.5"): 0.75, D("2.5"): 0.5, D("3.5"): 0.3})
    assert ladder.outcome("Over", D("2.5")) == (0.5, 0.0) and ladder.outcome("Under", D("2.5")) == (0.5, 0.0)
    assert ladder.outcome("Over", D(3)) == pytest.approx((0.3, 0.2)) and ladder.outcome("Under", D(3)) == pytest.approx((0.5, 0.2))
    assert rl.decided(0.3, 0.2) == pytest.approx(0.375), "of the matches that do not end with exactly three goals"
    assert rl.legs(D("2.75")) == (D("2.5"), D(3)) and rl.legs(D("-0.25")) == (D("-0.5"), D(0)) and rl.legs(D(3)) == (D(3),)
    assert ladder.outcome("Over", D("2.75")) == pytest.approx(((0.5 + 0.3) / 2, 0.1))
    assert ladder.outcome("Over", D(4)) is None and ladder.outcome("Over", D("3.75")) is None, "a neighbour is missing"
    assert ladder.outcome("Exactly", D("2.5")) is None


def test_a_ladder_never_rises_and_the_lines_a_reader_already_sees_do_not_move() -> None:
    crossed = {D("8.5"): 0.6, D("9.5"): 0.52, D("10.5"): 0.53, D("11.5"): 0.3}
    assert rl.ladder(crossed).over == {D("8.5"): 0.6, D("9.5"): 0.52, D("10.5"): 0.52, D("11.5"): 0.3}
    held = rl.ladder(crossed, (D("10.5"),)).over
    assert held == {D("8.5"): 0.6, D("9.5"): 0.53, D("10.5"): 0.53, D("11.5"): 0.3}, "the signed line stays; the one beside it gives way"


def test_the_bets_made_of_a_result() -> None:
    r = rl.Result.of({"Home": 0.5, "Draw": 0.25, "Away": 0.25})
    assert r is not None and rl.Result.of({"Home": 0.5, "Draw": 0.5}) is None
    assert r.double_chance("1X") == 0.75 and r.draw_no_bet("Home") == pytest.approx(2 / 3) and r.draw_no_bet("Draw") is None
    assert r.handicap("Home", D("-0.5")) == (0.5, 0.0) and r.handicap("Home", D("0.5")) == (0.75, 0.0) and r.handicap("Away", D(0)) == (0.25, 0.25)
    assert r.handicap("Home", D("-0.25")) == (0.5, 0.125) and r.handicap("Home", D("0.25")) == (0.625, 0.125)
    assert r.handicap("Home", D(1)) is None, "a goal is not in the result"


# ── the goals of the whole match ─────────────────────────────────────────────────────────────────────────────────────

GOAL_LINES = tuple(D(n) / 4 for n in range(3, 24))  # 0.75 ... 5.75
HANDICAPS = tuple(D(n) / 4 for n in range(-14, 15))  # -3.5 ... +3.5


@pytest.mark.parametrize("params", [sm.Params(1.62, 1.08, -0.06, "dixon_coles"), sm.Params(0.9, 1.9, 0.03, "dixon_coles"),
                                    sm.Params(2.7, 0.6, -0.1, "dixon_coles")])
def test_the_whole_match_of_a_score_matrix_is_that_matrix(params: sm.Params) -> None:
    """The result and over 2.5 of a forecast give back every other line of the matrix they come from."""
    r = reader(stated=forecast_of(params))
    prices = sm.derive(sm.build(params), ou_lines=GOAL_LINES, team_lines=GOAL_LINES, ah_lines=HANDICAPS, eh_lines=())
    checked = 0
    for (unit, selection, line), o in prices.items():
        if unit in ("1X2", "BTTS"):
            continue
        expected = rl.decided(o.win, o.push)
        assert expected is not None
        got = r.figure(unit, selection, line)
        if not rl.sayable(expected):
            continue
        assert got is not None and got.p == pytest.approx(expected, abs=2e-4), (unit, selection, line)
        assert got.as_of == AT
        checked += 1
    assert checked > 150


CALIBRATED = {("1X2", "Home", D(0)): 0.47, ("1X2", "Draw", D(0)): 0.262, ("1X2", "Away", D(0)): 0.268, ("OU", "Over", D("2.5")): 0.561,
              ("OU", "Under", D("2.5")): 0.439, ("BTTS", "Yes", D(0)): 0.52, ("BTTS", "No", D(0)): 0.48}


def test_a_calibrated_forecast_no_matrix_says_exactly_is_kept_to_the_digit() -> None:
    r = reader(stated=stated_of(CALIBRATED))
    assert said(r, "OU", "Over", "2.5") == pytest.approx(0.561) and said(r, "AH", "Home", "-0.5") == pytest.approx(0.47)
    assert said(r, "AH", "Away", "0.5") == pytest.approx(0.53) and said(r, "AH", "Home", "0.5") == pytest.approx(0.732)
    assert said(r, "DC", "1X") == pytest.approx(0.732) and said(r, "DNB", "Home") == pytest.approx(0.47 / 0.738)
    assert said(r, "AH", "Home", "0") == pytest.approx(0.47 / 0.738), "level is draw no bet"
    totals = [said(r, "OU", "Over", x) for x in ("0.5", "1.5", "2.5", "3.5", "4.5", "5.5")]
    assert None not in totals and totals == sorted(totals, key=lambda x: -(x or 0)), "a higher line is never likelier"
    ahead = [said(r, "AH", "Home", x) for x in ("-2.5", "-1.5", "-1", "-0.75", "-0.5", "-0.25", "0", "0.25", "0.5", "1", "1.5")]
    assert None not in ahead and ahead == sorted(ahead, key=lambda x: x or 0)
    for line in ("-1.5", "-1", "-0.25", "0.75"):
        home, away = said(r, "AH", "Home", line), said(r, "AH", "Away", str(-D(line)))
        assert home is not None and away is not None and home + away == pytest.approx(1.0), "the two sides of one bet"


def test_what_was_learnt_of_the_home_sides_wins_moves_the_handicaps_and_nothing_the_page_states() -> None:
    """A home side wins by two or more less often than a matrix of goals says; the figures of the page stay to the digit."""
    before, after = service.whole_match(stated_of(CALIBRATED)), service.whole_match(stated_of(CALIBRATED), home_by=(-0.2, -0.25))
    assert before is not None and after is not None
    plain, told = before.goals, after.goals
    assert told.result.home == pytest.approx(plain.result.home) and told.total.over[D("2.5")] == pytest.approx(0.561)
    assert told.margin.over[D("1.5")] < plain.margin.over[D("1.5")] - 0.02 and told.margin.over[D("2.5")] < plain.margin.over[D("2.5")]
    assert told.margin.over[D("0.5")] == pytest.approx(0.47) and told.margin.over[D("-1.5")] == pytest.approx(plain.margin.over[D("-1.5")], abs=0.01)
    assert sm.coherence(sm.derive(told.score), tol=1e-8) == []
    gate = rl.parse({"version": rl.VERSION, "home_by": [-0.2, -0.25], "first_half": 0.4, "halves": {"even": 0.05, "turned": 0.1}, "lines": []})
    empty = rl.parse({"version": rl.VERSION, "lines": []})
    every = gate.every_line()
    assert (gate.home_by, gate.first_half, gate.halves) == ((-0.2, -0.25), 0.4, {"even": 0.05, "turned": 0.1}) == (every.home_by, every.first_half, every.halves)
    assert (empty.home_by, empty.first_half, empty.halves) == ((0.0, 0.0), rl.FIRST_HALF, {})
    read_with = service.ReaderLines(gate=gate, stated=stated_of(CALIBRATED), signed={}, counts={}).whole
    assert read_with is not None and read_with.goals.margin == told.margin and read_with.split == sm.Split(0.4, even=0.05, turned=0.1)


@pytest.mark.parametrize("params", [sm.Params(1.62, 1.08, -0.06, "dixon_coles"), sm.Params(2.7, 0.6, -0.1, "dixon_coles")])
def test_what_is_read_off_a_distribution_is_what_the_matrix_says(params: sm.Params) -> None:
    goals = service.Goals.of(sm.build(params))
    prices = sm.derive(goals.score, ou_lines=service.TOTAL_LINES, ah_lines=service.MARGIN_LINES, team_lines=service.TOTAL_LINES, eh_lines=())
    for unit, ladder in (("OU", goals.total), ("OU_HOME", goals.home), ("OU_AWAY", goals.away)):
        assert all(ladder.over[x] == pytest.approx(prices[(unit, "Over", x)].win, abs=1e-12) for x in service.TOTAL_LINES), unit
    assert all(goals.margin.over[x] == pytest.approx(prices[("AH", "Home", -x + 0)].win, abs=1e-12) for x in service.MARGIN_LINES)
    assert goals.result.home == pytest.approx(prices[("1X2", "Home", D(0))].win) and goals.both_score("Yes") == pytest.approx(prices[("BTTS", "Yes", D(0))].win)
    assert goals.both_score("Draw") is None and goals.parity("Yes") is None


def test_the_bets_on_the_score_are_the_same_distribution_as_the_rest_of_the_match() -> None:
    """IA-574: the European handicap, odd or even and every exact score add up with the totals, the result and the handicaps a reader sees."""
    r = reader(stated=stated_of(CALIBRATED))
    assert r.whole is not None
    goals = r.whole.goals
    grid = {(h, a): goals.exactly(f"{h}:{a}") for h in range(11) for a in range(11)}
    assert None not in grid.values() and sum(v or 0 for v in grid.values()) == pytest.approx(1.0)
    assert sum(v or 0 for (h, a), v in grid.items() if h > a) == pytest.approx(0.47) and sum(v or 0 for (h, a), v in grid.items() if h + a > 2) == pytest.approx(0.561)
    odd = sum(v or 0 for (h, a), v in grid.items() if (h + a) % 2)
    assert said(r, "OE", "Odd") == pytest.approx(odd) and said(r, "OE", "Even") == pytest.approx(1 - odd)
    level = sum(v or 0 for (h, a), v in grid.items() if h - a == 1)
    three = [said(r, "EH", s, "-1") for s in ("Home", "Draw", "Away")]
    assert None not in three and sum(x or 0 for x in three) == pytest.approx(1.0) and three[1] == pytest.approx(level), "the home side by one is the draw of the three"
    assert three[0] == pytest.approx(said(r, "AH", "Home", "-1.5")) and said(r, "EH", "Home", "1") == pytest.approx(said(r, "AH", "Home", "0.5"))
    assert said(r, "EH", "Yes", "-1") is None and service.european(goals.margin, "Home", D(-9)) is None, "beyond the lines that are read"
    assert said(r, "CS", "1:1") == pytest.approx(grid[(1, 1)]) and said(r, "CS", "4:4") is None, "it would read «0 %»"
    assert goals.exactly("11:0") == 0.0 and said(r, "CS", "11:0") is None and said(r, "CS", "1:1", "1") is None
    first = r.whole.part("1H")
    assert said(r, "CS_1H", "0:0") == pytest.approx(first.exactly("0:0")) and said(r, "EH_1H", "Home", "-1") == pytest.approx(said(r, "AH_1H", "Home", "-1.5"))


def test_each_exact_score_is_let_through_on_its_own() -> None:
    """Nobody lists every score, so there is no market to pass or fail whole: a score that was measured and passed has its figure."""
    ok = {"a": 0.0, "b": 1.0, "matches": 6000, "said": 0.11, "happened": 0.115, "recent": 0.001, "bands": 0.005}
    gate = rl.parse({"version": rl.VERSION, "lines": [{"unit": "CS", "line": 0.0, "passes": False, "selections": {"1:1": ok, "0:0": {**ok, "happened": 0.2}}}]})
    assert gate.passed == frozenset() and gate.ones == {("CS", D("0.00"), "1:1")} and "CS" in rl.OPEN_UNITS
    r = reader(gate=gate, stated=stated_of(CALIBRATED))
    assert said(r, "CS", "1:1") is not None and said(r, "CS", "0:0") is None and said(r, "CS", "2:1") is None


def test_the_goals_are_read_off_the_result_and_the_total_alone() -> None:
    """IA-624: both teams to score is a sum over the goals, not a third thing they have to say."""
    whole = service.whole_match(stated_of(CALIBRATED))
    assert whole is not None and {k[0] for k in service.STATED} == {"1X2", "OU"}
    without = {k: v for k, v in stated_of(CALIBRATED).items() if k[0] != "BTTS"}
    for both in (None, 0.1, 0.52, 0.9):
        given = without if both is None else {**without, ("BTTS", "Yes", D("0.00")): (both, AT), ("BTTS", "No", D("0.00")): (1 - both, AT)}
        again = service.whole_match(given)
        assert again is not None and np.array_equal(again.goals.score.p, whole.goals.score.p), both
    assert said(reader(stated=without), "OU", "Over", "3.5") is not None and said(reader(stated=without), "CS", "1:1") is not None


def test_without_the_result_or_the_total_nothing_is_read_off_the_match() -> None:
    for gone in ("1X2", "OU"):
        short = {k: v for k, v in stated_of(CALIBRATED).items() if k[0] != gone}
        assert service.whole_match(short) is None and said(reader(stated=short), "OU", "Over", "3.5") is None, gone
    impossible = stated_of({**CALIBRATED, ("1X2", "Home", D(0)): 0.01, ("1X2", "Draw", D(0)): 0.98, ("OU", "Over", D("2.5")): 0.99, ("OU", "Under", D("2.5")): 0.01})
    assert service.whole_match(impossible) is None, "no score matrix is near those figures: nothing is read off one"


def test_the_goals_rest_on_what_their_forecast_rests_on_and_the_families_on_no_price() -> None:
    r = service.ReaderLines(gate=EVERY, stated=stated_of(CALIBRATED), signed={}, stated_base="calibrated_with_market", counts=corners())
    whole, half, count = r.figure("OU", "Over", D("3.5")), r.figure("OU_1H", "Over", D("0.5")), r.figure("CORNERS_OU", "Over", D("9.5"))
    assert whole is not None and half is not None and whole.base == half.base == "calibrated_with_market"
    assert count is not None and count.base == service.NO_PRICE == "calibrated_no_market"


# ── the halves ───────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_halves_are_the_match_split_goal_by_goal() -> None:
    """One distribution: whatever is said of the two halves adds up to what is said of the match."""
    r = reader(stated=stated_of(CALIBRATED))
    w = r.whole
    assert w is not None
    first, second = w.part("1H"), w.part("2H")
    n = np.arange(11)
    for side, axis in (("home", 1), ("away", 0)):
        mean = [float((g.score.p.sum(axis=axis) * n).sum()) for g in (first, second, w.goals)]
        assert mean[0] == pytest.approx(rl.FIRST_HALF * mean[2]) and mean[0] + mean[1] == pytest.approx(mean[2]), side
    ends = {k: said(r, "HTFT", k) for k in (f"{a}/{b}" for a in ("Home", "Draw", "Away") for b in ("Home", "Draw", "Away"))}
    assert sum(ends[f"{a}/Home"] or 0 for a in ("Home", "Draw", "Away")) == pytest.approx(0.47), "whatever the half time, the match ends as its forecast says"
    assert sum(ends[f"{a}/Draw"] or 0 for a in ("Home", "Draw", "Away")) == pytest.approx(0.262)
    assert sum(ends[f"Home/{b}"] or 0 for b in ("Home", "Draw", "Away")) == pytest.approx(said(r, "1X2_1H", "Home")), "and the half time is the first half's"
    busier = [said(r, "HSH", s) for s in ("1st Half", "Draw", "2nd Half")]
    assert None not in busier and sum(x or 0 for x in busier) == pytest.approx(1.0) and (busier[2] or 0) > (busier[0] or 0), "more goals fall in the second"
    assert said(r, "HSH_HOME", "2nd Half") and said(r, "HSH_AWAY", "Draw") and said(r, "HTFT", "Home") is None and said(r, "HSH", "X") is None


def test_every_market_of_a_half_is_read_off_its_goals() -> None:
    r = reader(stated=stated_of(CALIBRATED))
    assert r.whole is not None
    p = r.whole.part("1H").score.p
    i, j = np.indices(p.shape)
    home, draw, away = (float(p[x].sum()) for x in (i > j, i == j, i < j))
    assert said(r, "1X2_1H", "Home") == pytest.approx(home) and said(r, "DC_1H", "X2") == pytest.approx(draw + away)
    assert said(r, "DNB_1H", "Away") == pytest.approx(away / (home + away)) and said(r, "BTTS_1H", "Yes") == pytest.approx(float(p[1:, 1:].sum()))
    assert said(r, "OE_1H", "Odd") == pytest.approx(float(p[(i + j) % 2 == 1].sum())) and said(r, "OE_1H", "Even") == pytest.approx(float(p[(i + j) % 2 == 0].sum()))
    for line in ("-2", "-1.5", "-1", "-0.5", "0", "0.5", "1", "1.5"):
        win, push = float(p[i - j + float(line) > 0].sum()), float(p[i - j + float(line) == 0].sum())
        assert said(r, "AH_1H", "Home", line) == pytest.approx(win / (1 - push)), line
        assert said(r, "AH_1H", "Away", str(-D(line))) == pytest.approx(1 - win / (1 - push)), line
    outcomes = [(float(p[i - j + x > 0].sum()), float(p[i - j + x == 0].sum())) for x in (-0.5, -1.0)]
    assert said(r, "AH_1H", "Home", "-0.75") == pytest.approx(rl.decided(*rl.combine(outcomes)))
    assert said(r, "OU_1H", "Over", "1") == pytest.approx(float(p[i + j > 1].sum()) / (1 - float(p[i + j == 1].sum())))
    assert said(r, "OU_HOME_2H", "Over", "0.5") and said(r, "AH_2H", "Yes", "-0.5") is None and said(r, "1X2_1H", "Home", "1") is None
    assert said(reader(level_sets=corners()), "OU_1H", "Over", "0.5") is None, "with no calibrated forecast nothing is said of a half"


# ── the corners, the cards ───────────────────────────────────────────────────────────────────────────────────────────

SPREAD = Dispersion(0.095, 0.1, 0.021)
CORNERS = prediction(5.1, 4.4, SPREAD)
CORNER_KEYS = frozenset({"CORNERS_OU", "CORNERS_OU_HOME", "CORNERS_OU_AWAY", "CORNERS_1X2"})


def corners(p: Prediction = CORNERS, *, total: tuple[float, ...] = rows.CORNERS_TOTAL_LINES, keys: frozenset[str] = CORNER_KEYS) -> service.Sets:
    return sets_of(rows.count_markets(p, prefix="CORNERS", total_lines=total, side_lines=rows.CORNERS_SIDE_LINES, available=keys))


def test_the_corners_of_a_half_are_the_ones_of_the_match_thinned() -> None:
    p, r = CORNERS, reader(level_sets=corners())
    cells = half_corners.of_half(9.5, SPREAD.total, "1H")
    assert said(r, "CORNERS_OU_1H", "Over", "4.5") == pytest.approx(half_corners.over(cells, 4.5), abs=1e-3)
    assert said(r, "CORNERS_OU_1H", "Over", "5") == pytest.approx(half_corners.over(cells, 5.5) / (1 - cells[5]), abs=1e-3)
    whole = float(p.pmf_total[11:].sum()) / (1 - float(p.pmf_total[10]))
    assert said(r, "CORNERS_OU", "Over", "10") == pytest.approx(whole, abs=1e-5)
    result = derive.result(p)
    assert said(r, "CORNERS_DC", "1X") == pytest.approx(result[0] + result[1], abs=1e-6) and said(r, "CORNERS_1X2", "Away") == pytest.approx(result[2], abs=1e-6)
    assert said(r, "YELLOW_OU_1H", "Over", "1.5") is None and said(r, "bet_999", "Over", "1.5") is None


# ── the measurement decides ──────────────────────────────────────────────────────────────────────────────────────────

def gate_of(*lines: tuple[str, float, bool, dict[str, tuple[float, float]]]) -> rl.Gate:
    numbers = {"matches": 9000, "said": 0.5, "happened": 0.5, "recent": 0.0, "bands": 0.0}
    return rl.parse({"version": rl.VERSION, "lines": [
        {"unit": u, "line": ln, "passes": ok, "selections": {s: {"a": a, "b": b, **numbers} for s, (a, b) in shapes.items()}}
        for u, ln, ok, shapes in lines]})


def test_only_a_line_that_passed_has_a_figure_and_a_quarter_line_needs_both() -> None:
    gate = gate_of(("OU_1H", 0.5, True, {"Over": (0, 1)}), ("OU_1H", 1.0, True, {"Over": (0, 1)}), ("OU_1H", 1.5, False, {"Over": (0, 1)}),
                   ("1X2_1H", 0, True, {"Home": (0, 1), "Draw": (0, 1), "Away": (0, 1)}), ("AH_1H", -0.5, True, {"Home": (0, 1)}))
    r = reader(gate=gate, level_sets=corners(), stated=stated_of(CALIBRATED))
    assert said(r, "OU_1H", "Over", "0.5") and said(r, "OU_1H", "Under", "0.75") and said(r, "OU_1H", "Over", "1")
    assert said(r, "OU_1H", "Over", "1.5") is None and said(r, "OU_1H", "Over", "1.25") is None, "one of its halves did not pass"
    assert said(r, "1X2_1H", "Draw") and said(r, "DC_1H", "1X") is None and said(r, "HTFT", "Home/Home") is None, "each market has a row of its own"
    assert said(r, "AH_1H", "Home", "-0.5") == pytest.approx(said(r, "1X2_1H", "Home")) and said(r, "AH_1H", "Away", "0.5") and said(r, "AH_1H", "Home", "0") is None
    assert said(r, "OU", "Over", "3.5") is None and said(r, "DC", "1X") is None, "the forecast is there; its measurement is not"
    assert said(r, "CORNERS_OU", "Over", "9.5") is None and said(r, "CORNERS_DC", "1X") is None and said(r, "CORNERS_1X2", "Home") is None


def test_the_shape_of_a_market_is_put_right_and_its_outcomes_still_add_up() -> None:
    shape = rl.Shape(0.1, 1.2)
    three = {"Home": (0.1, 1.2), "Draw": (0.0, 1.0), "Away": (0.05, 0.9)}
    even = dict.fromkeys(coherence.DC_SELECTIONS, (0.0, 1.0))
    gate = gate_of(("CORNERS_OU", 9.5, True, {"Over": (0.1, 1.2)}), ("CORNERS_OU", 10.0, True, {"Over": (0, 1)}), ("CORNERS_1X2", 0, True, three),
                   ("CORNERS_DC", 0, True, even), ("SHOTS_1X2", 0, True, three), ("SHOTS_DC", 0, True, even))
    shots = sets_of(rows.count_markets(CORNERS, prefix="SHOTS", total_lines=(9.5,), side_lines=(4.5,), available=KEYS_OF_THE_COUNTS))
    r = reader(gate=gate, level_sets=corners() | shots)
    raw = float(CORNERS.pmf_total[10:].sum())
    assert said(r, "CORNERS_OU", "Over", "9.5") == pytest.approx(shape(raw), abs=1e-5) and shape(0.5) > 0.5
    assert said(r, "CORNERS_OU", "Under", "9.5") == pytest.approx(1 - shape(raw), abs=1e-5)
    outcomes = [said(r, "SHOTS_1X2", s) for s in ("Home", "Draw", "Away")]
    assert sum(x or 0 for x in outcomes) == pytest.approx(1.0) and outcomes[0] != pytest.approx(derive.result(CORNERS)[0], abs=1e-3)
    assert said(r, "SHOTS_DC", "1X") == pytest.approx((outcomes[0] or 0) + (outcomes[1] or 0)), "the double chance is the corrected result's"
    corner = [said(r, "CORNERS_1X2", s) for s in ("Home", "Draw", "Away")]
    assert corner == pytest.approx(derive.result(CORNERS), abs=1e-3) and said(r, "CORNERS_DC", "1X") == pytest.approx((corner[0] or 0) + (corner[1] or 0))
    assert corner != pytest.approx(outcomes, abs=1e-3), "who takes more corners is read off their difference, not off a shape of its own (IA-629)"


def test_a_line_the_owner_signed_keeps_its_number_where_nothing_measured_says_it_and_the_others_make_room() -> None:
    stored = corners(total=(8.5, 9.5, 10.5), keys=frozenset({"CORNERS_OU"}))
    signed = service._sets([{"market_key": "CORNERS_OU", "line": D("9.5"), "selection": s, "p": x, "known_at": AT} for s, x in (("Over", 0.70), ("Under", 0.30))])
    r = reader(gate=gate_of(("CORNERS_OU", 8.5, True, {"Over": (0, 1)})), level_sets=stored, signed=signed)
    assert said(r, "CORNERS_OU", "Over", "9.5") == 0.70, "what the page of the match says, though the row of that line did not pass"
    low = said(r, "CORNERS_OU", "Over", "8.5")
    assert low is not None and low >= 0.70, "over 8.5 is never less likely than over 9.5"
    assert said(r, "CORNERS_OU", "Over", "10.5") is None
    busier = service._sets([{"market_key": "HSH", "line": D(0), "selection": s, "p": x, "known_at": AT} for s, x in (("1st Half", 0.3), ("Draw", 0.25), ("2nd Half", 0.45))])
    assert said(reader(signed=busier), "HSH", "2nd Half") == 0.45, "a match whose goals nobody states keeps what the family said, as the owner signed it"


def test_a_line_the_owner_signed_is_said_by_what_was_measured(monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-579: one bet, one figure, and the best measured one: the lines signed on 17-dec-2026 carry the corrections of the sixth axis too."""
    stored = corners(total=(8.5, 9.5, 10.5), keys=frozenset({"CORNERS_OU"}))
    raw = float(CORNERS.pmf_total[10:].sum())
    signed = service._sets([{"market_key": "CORNERS_OU", "line": D("9.5"), "selection": s, "p": x, "known_at": AT} for s, x in (("Over", 0.70), ("Under", 0.30))])
    gate = gate_of(("CORNERS_OU", 8.5, True, {"Over": (0, 1)}), ("CORNERS_OU", 9.5, True, {"Over": (0, 1)}))
    r = reader(gate=gate, level_sets=stored, signed=signed)
    assert r.signed == {} and said(r, "CORNERS_OU", "Over", "9.5") == pytest.approx(raw, abs=1e-5) != 0.70
    busier = service._sets([{"market_key": "HSH", "line": D(0), "selection": s, "p": x, "known_at": AT} for s, x in (("1st Half", 0.3), ("Draw", 0.25), ("2nd Half", 0.45))])
    r = reader(stated=stated_of(CALIBRATED), signed=busier)
    assert said(r, "HSH", "2nd Half") == said(reader(stated=stated_of(CALIBRATED)), "HSH", "2nd Half") != 0.45, "the goals of the match say its halves"


def test_a_figure_that_would_read_zero_or_a_hundred_is_not_given() -> None:
    r = reader(stated=forecast_of(sm.Params(0.7, 0.4, -0.02, "dixon_coles")))
    assert said(r, "OU_1H", "Over", "4.5") is None and said(r, "OU_1H", "Under", "4.5") is None and said(r, "OU_1H", "Over", "1.5")
    assert not rl.sayable(0.0049) and rl.sayable(0.005) and rl.sayable(0.9949) and not rl.sayable(0.995)


# ── the file ─────────────────────────────────────────────────────────────────────────────────────────────────────────

BODY: dict[str, Any] = json.loads(rl.FILE.read_text(encoding="utf-8"))


def test_the_file_says_what_its_own_numbers_say() -> None:
    assert BODY["version"] == rl.VERSION and BODY["limits"] == dict(rl.LIMITS)
    keys = [(r["unit"], r["line"]) for r in BODY["lines"]]
    assert len(keys) == len(set(keys)) and keys == sorted(keys)
    for r in BODY["lines"]:
        assert r["passes"] == all(rl.passes(m) for m in r["selections"].values()), (r["unit"], r["line"])
        for m in r["selections"].values():
            assert math.isfinite(m["a"]) and 0.1 < m["b"] < 2.5, "a shape turns no market round"
    gate = rl.load()
    assert gate.passed == {(r["unit"], rl.line_of(r["line"])) for r in BODY["lines"] if r["passes"] and r["unit"] not in rl.OPEN_UNITS}
    assert gate.ones == {(r["unit"], rl.line_of(r["line"]), s) for r in BODY["lines"] if r["unit"] in rl.OPEN_UNITS
                         for s, m in r["selections"].items() if rl.passes(m)}
    with pytest.raises(ValueError, match="reader_lines-v0"):
        rl.parse({**BODY, "version": "reader_lines-v0"})


def test_each_line_carries_the_largest_of_its_two_distances_as_its_error() -> None:
    """IA-576: what the owner's sheet says a figure can be off by is what the same line was off by, whole window or worst band."""
    gate = rl.load()
    over = next(r for r in BODY["lines"] if (r["unit"], r["line"]) == ("OU", 3.5))["selections"]["Over"]
    assert gate.error("OU", D("3.50"), "Over") == (max(abs(over["said"] - over["happened"]), over["bands"]), over["matches"])
    assert gate.error("OU", D("3.50"), "Under") == gate.error("OU", D("3.50"), "Over"), "of two outcomes one was measured: the other is what is left"
    assert gate.error("OU", D("99.50"), "Over") is None
    home = next(r for r in BODY["lines"] if (r["unit"], r["line"]) == ("1X2_1H", 0.0))["selections"]["Home"]
    assert gate.error("1X2_1H", D("0.00"), "Home") == (max(abs(x["said"] - x["happened"]) if y == "gap" else x["bands"]
                                                           for x in (home, home["split"]) for y in ("gap", "bands")), home["matches"])
    assert gate.error("1X2_1H", D("0.00"), "Draw") != gate.error("1X2_1H", D("0.00"), "Home"), "of three, each has its own"
    worst = max(e for (unit, line, _), (e, _) in gate.errors.items() if (unit, line) in gate.passed)
    assert worst <= max(rl.LIMITS["gap"], rl.LIMITS["bands"]), "and no line that passed has one above the limits"


def test_every_market_of_the_file_is_one_of_the_catalogue_and_none_is_judged_twice() -> None:
    keys = {market_key_for(s) for s in catalogue_specs()}
    known = {"CARDS_1X2", "CARDS_DC", "SHOTS_DC", "SOT_DC", "FOULS_DC"} | set(half_counts.UNITS)
    assert {r["unit"] for r in BODY["lines"]} <= keys | known, "no bet of ours asks for them yet: the counts of a half, who gets more cards or shoots more"
    assert set(half_counts.UNITS) <= {r["unit"] for r in BODY["lines"]}, "and every count of a half was judged"


@pytest.mark.parametrize(("change", "ok"), [({}, True), ({"matches": 2999}, False), ({"happened": 0.484}, False), ({"recent": -0.026}, False), ({"recent": None}, False),
                                            ({"bands": 0.021}, False), ({"said": 0.02, "happened": 0.031}, False), ({"said": 0.02, "happened": 0.027}, True)])
def test_the_limits_of_a_line(change: dict[str, Any], ok: bool) -> None:
    assert rl.passes({"matches": 3000, "said": 0.5, "happened": 0.49, "recent": 0.02, "bands": 0.01, **change}) is ok


def test_a_bet_on_a_half_has_to_be_near_twice() -> None:
    ok = {"matches": 4200, "said": 0.5, "happened": 0.49, "recent": 0.02, "bands": 0.01}
    assert rl.passes({**ok, "split": ok}) and rl.passes({**ok, "matches": 2500, "split": {**ok, "matches": 29000}}), "one of the two samples has the matches"
    assert not rl.passes({**ok, "split": {**ok, "happened": 0.52}}) and not rl.passes({**ok, "happened": 0.52, "split": ok}), "near before the match and with its score known"
    assert not rl.passes({**ok, "matches": 2500, "split": {**ok, "matches": 2900}}) and rl.passes({**ok, "split": None})


@pytest.mark.parametrize(("matches", "ratio", "error", "out"), [(114, 1.0764, 0.0228, True), (445, 1.049, 0.0212, False), (300, 1.06, 0.03, False),
                                                                (59, 1.4, 0.05, False), (60, 0.9, 0.03, True), (126, 0.9219, 0.021, True)])
def test_a_count_is_out_of_step_in_a_competition_when_it_is_off_by_a_twentieth_and_not_by_chance(matches: int, ratio: float, error: float, out: bool) -> None:
    assert rl.out_of_step(matches, ratio, error) is out


def test_the_file_names_the_competitions_where_a_count_is_not_said() -> None:
    assert BODY["league_limits"] == dict(rl.LEAGUE_LIMITS) and BODY["quiet"], "measured with the level of each competition in (IA-575)"
    assert {x["count"] for x in BODY["quiet"]} <= set(tool.COUNTS.values()) and all(rl.out_of_step(x["matches"], x["ratio"], x["error"]) for x in BODY["quiet"])
    gate, first = rl.load(), BODY["quiet"][0]
    assert not gate.speaks(f"{first['count']}_OU", first["competition"]) and not gate.speaks(f"{first['count']}_OU_HOME", first["competition"])
    assert gate.speaks(f"{first['count']}_OU", -1) and gate.speaks("OU", first["competition"]) and rl.Gate().speaks("CARDS_OU", 7)
    assert not rl.Gate(quiet=frozenset({("SHOTS", 7)})).speaks("SHOTS_1X2", 7) and rl.Gate(quiet=frozenset({("SHOTS", 7)})).speaks("SOT_OU", 7)


# ── the contract ─────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_market_that_is_not_evaluable_carries_a_measured_figure_and_no_other() -> None:
    body = json.loads((C14 / "partido.private.json").read_text(encoding="utf-8"))
    corners = next(m for m in body["markets"]["items"] if m["unit"] == "CORNERS_OU")
    assert corners["state"] == "en_calibracion" and corners["selections"][0]["model"]["origin"] == service.ORIGIN
    MarketProbsPrivate.model_validate(body)
    corners["selections"][0]["model"]["origin"] = "family-v1"
    with pytest.raises(ValidationError, match="no model figure reaches a reader but the one of a measured line"):
        MarketProbsPrivate.model_validate(body)


# ── the tool that measures ───────────────────────────────────────────────────────────────────────────────────────────

RNG = np.random.default_rng(571)


@pytest.fixture(autouse=True)
def _the_same_draws_whoever_ran_before() -> None:
    """Every test draws from the start: with the suite shared among several processes, the ones that ran before are never the same."""
    global RNG
    RNG = np.random.default_rng(571)



def market(a: float, b: float, n: int = 40_000) -> tool.Market:
    """A market whose truth is a + b logit(what is said)."""
    p = RNG.uniform(0.15, 0.85, n)
    truth = tool.shaped(p, a, b)
    return tool.Market("X", RNG.uniform(0, 372, n), {"Yes": p}, {"Yes": (RNG.uniform(size=n) < truth).astype(float)}, False)


def test_the_shape_is_found_and_kept_only_when_it_says_the_matches_it_had_not_seen_better() -> None:
    wrong = market(-0.25, 1.3)
    a, b = tool.fit_shape(wrong.p["Yes"], wrong.y["Yes"])
    assert a == pytest.approx(-0.25, abs=0.05) and b == pytest.approx(1.3, abs=0.06)
    j = tool.judge(wrong)
    assert j.shapes is not None and j.gain > j.error and j.q["Yes"].size == int((wrong.ago < tool.SHAPE_DAYS).sum())
    assert abs(float(j.q["Yes"].mean() - wrong.y["Yes"][j.keep].mean())) < 0.01
    right = tool.judge(market(0.0, 1.0))
    assert right.shapes is None and right.q["Yes"].size == 40_000, "nothing to put right: judged on every match, as it is"


def test_the_whole_lines_of_a_ladder_are_judged_without_the_matches_that_give_the_stake_back() -> None:
    n = 20_000
    count = RNG.poisson(2.6, n).astype(float)
    pmf = np.tile([math.exp(-2.6) * 2.6 ** k / math.factorial(k) for k in range(21)], (n, 1))
    found = tool.rows_of_lines(tool.judge(tool.ladder("OU", RNG.uniform(0, 372, n), pmf, count, (1.5, 2.5, 3.5)), shape=False), count)
    assert [r["line"] for r in found] == [1.5, 2.0, 2.5, 3.0, 3.5]
    three = found[3]["selections"]["Over"]
    assert three["matches"] == int((count != 3).sum()) and three["happened"] == pytest.approx(float((count > 3).sum() / (count != 3).sum()), abs=1e-4)
    assert three["said"] == pytest.approx(float(pmf[0, 4:].sum() / (1 - pmf[0, 3])), abs=1e-4)
    assert all(r["passes"] for r in found)


def forecasts(n: int) -> tuple[list[sm.Params], list[dict[str, float]]]:
    """Calibrated forecasts no matrix says exactly: the figures of a matrix with the three markets moved a little on their own."""
    params = [sm.Params(float(RNG.uniform(0.8, 2.4)), float(RNG.uniform(0.6, 1.8)), -0.05, "dixon_coles") for _ in range(n)]
    figures = []
    for x in params:
        prices = sm.derive(sm.build(x), ou_lines=(D("2.5"),), ah_lines=(), team_lines=(), eh_lines=())
        up, over, both = (float(v) for v in RNG.normal(0, 0.01, 3))
        moved = {"1X2|Home": up, "1X2|Draw": -up / 2, "1X2|Away": -up / 2, "OU|Over": over, "OU|Under": -over, "BTTS|Yes": both, "BTTS|No": -both}
        figures.append({f"{m}|{s}": prices[(m, s, line)].win + moved[f"{m}|{s}"] for m, s, line in tool.STATED})
    return params, figures


def test_many_scores_at_once_are_said_as_the_product_says_each() -> None:
    params, figures = forecasts(40)
    home, away = RNG.integers(0, 5, 40).astype(float), RNG.integers(0, 5, 40).astype(float)
    scores = tool.Scores(np.array([sm.build(x).p for x in params]), figures, home, away)
    for home_by in ((0.0, 0.0), (-0.2, -0.3)):
        said_of = scores.said(home_by)
        for i, x in enumerate(params):
            one = sm.stating(sm.build(x), {(m, s, line): figures[i][f"{m}|{s}"] for m, s, line in tool.STATED}, home_by=home_by, markets=service.SAID)
            assert one is not None and said_of[i] == pytest.approx(float(one.p[int(home[i]), int(away[i])]), abs=1e-7)


def test_what_the_scores_say_of_the_home_sides_wins_is_found_and_judged_on_the_other_half() -> None:
    planted = (-0.6, -0.8)
    params, figures = forecasts(150)
    truth = [sm.stating(sm.build(x), {(m, s, line): f[f"{m}|{s}"] for m, s, line in tool.STATED}, home_by=planted, markets=service.SAID)
             for x, f in zip(params, figures, strict=True)]
    many, home, away = 20, [], []
    for t in truth:
        assert t is not None
        at = RNG.choice(t.p.size, size=many, p=(t.p / t.p.sum()).ravel())
        home += list(at // t.p.shape[1])
        away += list(at % t.p.shape[1])
    n = 150 * many
    matrices = np.repeat(np.array([sm.build(x).p for x in params]), many, axis=0)
    scores = tool.Scores(matrices, [f for f in figures for _ in range(many)], np.array(home, dtype=float), np.array(away, dtype=float))
    wins = tool.home_wins(scores, np.arange(n) % 2 == 0)
    assert wins.every == pytest.approx(planted, abs=0.25) and wins.of(True) == wins.halves[0] and wins.of(False) == wins.halves[1]
    assert all(x == pytest.approx(planted, abs=0.45) for x in wins.halves) and wins.gain > 2 * wins.error > 0


def test_how_the_goals_fall_in_the_halves_is_learnt_from_the_matches_played() -> None:
    """IA-628: the likeliest six numbers, given how each match ended."""
    planted, n = sm.Split(0.44, even=0.06, level_first=0.1, level_second=-0.15, home_first=0.05, turned=0.4), 6
    first: dict[int, Match] = {}
    second: dict[int, Match] = {}
    falls = sm.falls(planted, n)
    for f in range(30000):
        h, a = min(int(RNG.poisson(1.5)), n - 1), min(int(RNG.poisson(1.2)), n - 1)
        at_half = int(RNG.choice(n * n, p=falls[:, :, h, a].ravel()))
        i, j = divmod(at_half, n)
        for of, home, away in ((first, i, j), (second, h - i, a - j)):
            of[f] = Match(fixture_id=f, kickoff_at=AT - timedelta(days=f % 300), home_id=1, away_id=2, home=home, away=away)
    learnt = tool.fall(first, second)
    for name, x in asdict(planted).items():
        assert getattr(learnt, name) == pytest.approx(x, abs=0.015 if name == "share" else 0.08), name
    assert tool.fall({}, {}) == sm.Split(round(rl.FIRST_HALF, 4)), "with nothing to learn from, each goal on its own"
    assert tool.fall(first, second, before=AT - timedelta(days=150)) != learnt


def fake_walk(path: Path, measure: str, home: float, away: float, *, n: int = 9000, louder: Mapping[int, float] | None = None) -> None:
    """``n`` matches of nine competitions said before they were played; ``louder``: how many times what was said a competition gives."""
    end = datetime(2026, 12, 20, tzinfo=UTC)
    window = variants.plan(end - timedelta(days=372), end, step_days=7, burn_in_days=140)
    days = np.sort(RNG.uniform(0, (end - window.first) / timedelta(days=1), n))
    mh, ma = home * RNG.uniform(0.6, 1.4, n), away * RNG.uniform(0.6, 1.4, n)
    real = [(louder or {}).get(i % 9, 1.0) for i in range(n)]
    kept = [evaluate.Row(i, i % 9, window.first + timedelta(days=float(days[i])), int(RNG.poisson(mh[i] * real[i])), int(RNG.poisson(ma[i] * real[i])),
                         float(mh[i]), float(ma[i]), home, away) for i in range(n)]
    (path / f"walk_{measure}.pkl").write_bytes(pickle.dumps({"measure": measure, "rows": kept, "window": window}))
    (path / f"cross_{measure}.json").write_text(json.dumps({"factors": {}, "spread": [1.0, 1.0, 1.0]}), encoding="utf-8")


def test_the_tool_grades_what_production_states_and_writes_a_file_the_product_reads(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    fake_walk(tmp_path, "corners_ft", 5.1, 4.4, n=5000)
    (tmp_path / "walk_goals_1h.pkl").write_bytes(b"the goals of the halves are read off the match: this one is not opened")
    asked, halves = [], {"first": [], "second": []}  # type: ignore[var-annotated]
    for i in range(40):
        params = sm.Params(float(RNG.uniform(1.0, 2.0)), float(RNG.uniform(0.8, 1.6)), -0.05, "dixon_coles")
        prices, early, late = sm.derive(sm.build(params)), RNG.integers(0, 2, 2), RNG.integers(0, 3, 2)
        at = (AT - timedelta(days=30, hours=i)).isoformat()
        asked.append({"f": i, "c": 1, "k": at, "h": int(early[0] + late[0]), "a": int(early[1] + late[1]), "p": {f"{m}|{s}": prices[(m, s, ln)].win for m, s, ln in tool.STATED},
                      "cal": ["1X2:CALIBRATED", f"BTTS:{'UN' if i % 2 else ''}CALIBRATED", "OU:CALIBRATED"]})  # IA-624: both teams to score has no say in it
        if i:  # the first one has no half-time score
            halves["first"].append(f"1,{i},{at},7,8,{early[0]},{early[1]},0,")
            halves["second"].append(f"1,{i},{at},7,8,{late[0]},{late[1]},0,")
    old = (AT - timedelta(days=400)).isoformat()
    halves["first"].append(f"1,500,{old},7,8,30,14,0,")
    halves["second"].append(f"1,500,{old},7,8,30,26,0,")
    asked.append({**asked[0], "f": 999, "cal": ["1X2:CALIBRATED", "BTTS:CALIBRATED", "OU:UNCALIBRATED"]})
    (tmp_path / "f.jsonl").write_text("\n".join(json.dumps(x) for x in asked), encoding="utf-8")
    for name, played in halves.items():
        (tmp_path / f"{name}.csv").write_text("\n".join(["competition_id,fixture_id,kickoff_at,home_id,away_id,home,away,neutral,referee_id", *played]), encoding="utf-8")
    out = tmp_path / "lines.json"
    assert tool.main(["measure", "--walks", str(tmp_path), "--forecasts", str(tmp_path / "f.jsonl"), "--halves", str(tmp_path / "first.csv"), str(tmp_path / "second.csv"),
                      "--out", str(out), "--measured-at", "2026-12-26T18:00+00:00"]) == 0
    body = json.loads(out.read_text(encoding="utf-8"))
    by = {(r["unit"], r["line"]): r for r in body["lines"]}
    assert body["measured_at"] == "2026-12-26T18:00+00:00" and rl.parse(body).passed == {(r["unit"], rl.line_of(r["line"])) for r in body["lines"] if r["passes"]} != set()
    assert all(abs(x) < 3 for x in body["home_by"]), "forty matches teach next to nothing"
    assert rl.parse(body).home_by == tuple(body["home_by"]) and len(body["home_by_parts"]) == 2
    printed = capsys.readouterr()
    first, second = ({m.fixture_id: m for ms in cli.read_csv(tmp_path / f"{half}.csv").values() for m in ms} for half in ("first", "second"))
    before, every = tool.fall(first, second, before=AT - timedelta(days=390)), tool.fall(first, second)
    assert f"halves as {before}, seen on their own in 39 matches" in printed.err, "judged with how the goals fell in the matches played before"
    assert sm.Split(rl.parse(body).first_half, **rl.parse(body).halves) == every != before, "and the file keeps what all of them teach"
    assert by[("OU", 2.5)]["selections"]["Over"]["matches"] == 40 and not by[("OU", 2.5)]["passes"], "forty matches decide nothing"
    assert by[("AH", -1.5)]["selections"].keys() == {"Home"} and ("AH", 0.0) in by and ("DNB", 0.0) in by
    assert by[("1X2_1H", 0.0)]["selections"]["Draw"]["matches"] == by[("OU_2H", 1.5)]["selections"]["Over"]["matches"] == 39
    draw = by[("1X2_1H", 0.0)]["selections"]["Draw"]
    assert draw["split"]["matches"] == 39 and draw["split"]["said"] != draw["said"] and "split" not in by[("OU", 2.5)]["selections"]["Over"], (
        "a half is measured twice: before the match, and with its final score known (the match of a year ago is out of the window)")
    assert by[("BTTS", 0.0)]["selections"]["Yes"]["matches"] == 40, "both teams to score is measured as it is read: off the goals"
    assert len(by[("HTFT", 0.0)]["selections"]) == 9 and {("HSH", 0.0), ("HSH_HOME", 0.0), ("BTTS_2H", 0.0), ("OE_1H", 0.0), ("AH_1H", -1.0), ("DC_2H", 0.0)} <= set(by)
    assert "OU_1H" in printed.out and "lines pass ->" in printed.err
    with pytest.raises(SystemExit):
        tool.main(["measure", "--walks", str(tmp_path), "--forecasts", str(tmp_path / "f.jsonl")])


def test_the_tool_reads_each_competition_on_its_own(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A competition that gives a quarter more than what is said of it: the corners are not said there; the cards come with the level of
    each competition, which takes most of it away."""
    fake_walk(tmp_path, "corners_ft", 5.1, 4.4, louder={4: 1.25})
    fake_walk(tmp_path, "cards_lines_ft", 2.1, 2.4, louder={4: 1.25})
    (tmp_path / "pairs_cards_lines_ft.json").write_text("{}", encoding="utf-8")
    corners, cards = (tool.Walk.read(tmp_path / f"walk_{m}.pkl") for m in ("corners_ft", "cards_lines_ft"))
    assert corners.rows is corners.levelled or corners.rows == corners.levelled, "the corners go with the level of the week alone"
    (quiet,) = tool.quiet_leagues(corners)
    assert (quiet["count"], quiet["competition"]) == ("CORNERS", 4) and quiet["ratio"] > 1.15 and rl.out_of_step(quiet["matches"], quiet["ratio"], quiet["error"])
    spreads = {r.fixture_id: d.total for r, d in tool.dispersed(cards)}
    before = {x.competition: x for x in tool.by_league([r for r in cards.levelled if cards.inside(r)], spreads)}
    after = {x.competition: x for x in tool.by_league([r for r in cards.rows if cards.inside(r)], spreads, {c: x.line for c, x in before.items()})}
    assert before[4].line == after[4].line and before[4].gap < -8 and abs(after[4].gap) < 0.5 * abs(before[4].gap)
    assert tool.beyond_chance(list(after.values())) < 0.5 * tool.beyond_chance(list(before.values()))
    (tmp_path / "names.jsonl").write_text('{"id": 4, "name": "Liga Ruidosa", "country": "Nowhere"}\n', encoding="utf-8")
    assert tool.main(["leagues", "--walks", str(tmp_path), "--names", str(tmp_path / "names.jsonl"), "--worst", "1"]) == 0
    said_ = capsys.readouterr().out
    assert "NOT SAID in Liga Ruidosa (Nowhere): happened x1." in said_ and "cards_lines_ft: " in said_ and "with the competition's too" in said_


def test_the_cards_are_read_with_the_past_meetings_of_the_two_teams_or_not_at_all(tmp_path: Path) -> None:
    """IA-580: production states the cards with them, so they are measured with them: a walk without its file is refused, not measured another way."""
    fake_walk(tmp_path, "cards_lines_ft", 2.1, 2.4)
    path = tmp_path / "walk_cards_lines_ft.pkl"
    with pytest.raises(FileNotFoundError):
        tool.Walk.read(path)
    plain = tool.Walk.read(path, with_pairs=False)
    one = plain.rows[0]
    (tmp_path / "pairs_cards_lines_ft.json").write_text(json.dumps({str(one.fixture_id): 2.5}), encoding="utf-8")
    moved = {r.fixture_id: r for r in tool.Walk.read(path).rows}
    total = one.mu_home + one.mu_away
    assert moved[one.fixture_id].mu_home == pytest.approx(one.mu_home * (total + pairs.SLOPE["cards_lines_ft"] * 2.5) / total)
    assert all(moved[r.fixture_id] == r for r in plain.rows[1:]), "a match whose teams had not met is said as it was"


def test_a_count_is_read_with_what_its_match_says_of_it_or_not_at_all(tmp_path: Path) -> None:
    """IA-582: production states it with its match, so it is measured with it, the dispersions of those matches included."""
    fake_walk(tmp_path, "corners_ft", 5.1, 4.4)
    path = tmp_path / "walk_corners_ft.pkl"
    plain = tool.Walk.read(path, with_cross=False)
    one = next(r for r in plain.rows if plain.inside(r))
    (tmp_path / "cross_corners_ft.json").write_text(json.dumps({"factors": {str(one.fixture_id): [1.1, 0.9]}, "spread": [0.5, 0.25, 0.75]}), encoding="utf-8")
    walk = tool.Walk.read(path)
    moved, was = ({r.fixture_id: (r, d) for r, d in tool.dispersed(w)} for w in (walk, plain))
    (r, d), (r0, d0) = moved[one.fixture_id], was[one.fixture_id]
    assert (r.mu_home, r.mu_away) == pytest.approx((1.1 * r0.mu_home, 0.9 * r0.mu_away)) and (d.home, d.away, d.total) == pytest.approx((d0.home * 0.5, d0.away * 0.25, d0.total * 0.75))
    assert all(moved[f] == was[f] for f in was if f != one.fixture_id), "the others are said as they were"
    (tmp_path / "cross_corners_ft.json").unlink()
    with pytest.raises(FileNotFoundError):
        tool.Walk.read(path)


# ── what was said, against what happened ─────────────────────────────────────────────────────────────────────────────

class Fake:
    """The two reads of the scoreboard: the matches of the window and what each gave."""

    def __init__(self, matches: list[dict[str, Any]], outcomes: list[dict[str, Any]]) -> None:
        self.given = [matches, outcomes]

    def execute(self, sql: str, params: Mapping[str, Any]) -> Fake:
        self.last = self.given[0] if sql is board.MATCHES_SQL else [o for o in self.given[1] if o["fixture_id"] in params["ids"]]
        return self

    def fetchall(self) -> list[dict[str, Any]]:
        return self.last


def test_the_scoreboard_grades_what_each_match_was_told_with_the_rule_of_its_market(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    gate = gate_of(("OU_1H", 0.5, True, {"Over": (0, 1)}), ("OU_1H", 1.0, True, {"Over": (0, 1)}), ("OU_1H", 1.5, False, {"Over": (0, 1)}), ("DC", 0, True, dict.fromkeys(coherence.DC_SELECTIONS, (0, 1))),
                   ("CARDS_1X2", 0, True, {"Home": (0, 1), "Draw": (0, 1), "Away": (0, 1)}))
    assert {(a.unit, a.line, a.selection) for a in board.asked(gate)} == {("OU_1H", D("0.5"), "Over"), ("OU_1H", D(1), "Over"), *(("DC", D(0), s) for s in coherence.DC_SELECTIONS)}
    matches = [{"id": i, "kickoff_at": AT} for i in (1, 2, 3)]
    goals = [{"fixture_id": 1, "goals_1h_home": 1, "goals_1h_away": 0, "goals_ft_home": 1, "goals_ft_away": 1}, {"fixture_id": 2, "goals_1h_home": 1, "goals_1h_away": 1, "goals_ft_home": 2, "goals_ft_away": 1}]
    monkeypatch.setattr(forecast_service, "stated_rows", lambda conn, fixture_id, at: [])
    how: list[bool | None] = []

    def read(conn: object, fixture_id: int, at: datetime, stated: object, gate: rl.Gate, match: bool | None) -> service.ReaderLines:
        how.append(match)
        return service.ReaderLines(gate=gate, stated=stated_of(CALIBRATED), signed={}, counts={})

    monkeypatch.setattr(service, "read", read)
    report = board.score(Fake(matches, goals), since=AT - timedelta(days=7), until=AT, gate=gate)  # type: ignore[arg-type]
    board.score(Fake(matches, goals), since=AT - timedelta(days=7), until=AT, gate=gate, match=False)  # type: ignore[arg-type]
    assert how == [None, None, False, False], "as the switch says, unless it is asked for one of the two (IA-582)"
    assert (report["matches"], report["read"], report["with_figures"]) == (3, 2, 2), "a match with no outcome yet is not read"
    lines = {(r["unit"], r["line"], r["selection"]): r for r in report["lines"]}
    assert lines[("OU_1H", 0.5, "Over")]["graded"] == 2 and lines[("OU_1H", 0.5, "Over")]["happened"] == 1.0
    assert lines[("OU_1H", 1.0, "Over")]["graded"] == 1, "exactly one goal gives the stake back"
    assert lines[("DC", 0.0, "1X")]["said"] == pytest.approx(0.732) and lines[("DC", 0.0, "X2")]["happened"] == 0.5
    assert report["markets"]["OU_1H"]["graded"] == 3
    printed = board.table(report)
    assert "con cifras al lado de sus cuotas: 2" in printed and "OU_1H" in printed and "100,0" in printed
    assert board.main(["--dsn", "postgresql://nobody@127.0.0.1:1/none"]) == board.CANNOT and "no se pudo leer" in capsys.readouterr().err
