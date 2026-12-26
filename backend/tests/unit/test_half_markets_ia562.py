"""IA-562 (the owner's sixth axis, step 3: the markets our houses price and PrediGol said nothing of): the sheet of a match reads the
Asian handicap and odd/even of each half off the two means the family «goals by half» states, with the family's own functions, priced
or not (``fbi.api.services.market_sheet.half_estimate``). Pure: no database."""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from fbi.api.services import market_sheet as ms
from fbi.families import derive, forecast
from fbi.families.fit import NO_DISPERSION, prediction
from fbi.market import catalogue, half_goals
from fbi.market import sheet as s
from fbi.odds.quote_taxonomy import extracted_specs

D = Decimal
AVAILABLE = frozenset(catalogue.key_defs(list(extracted_specs())))
FIRST, SECOND = prediction(0.55, 0.40, NO_DISPERSION), prediction(1.90, 0.35, NO_DISPERSION)


def stated(*, signed: dict[tuple[str, str, Decimal], float] | None = None) -> dict[ms.Key, s.Estimate]:
    """What the family stores for a match, as the sheet holds it: every market of both halves, the model's own number."""
    spec = next(x for x in forecast.SPECS if x.key == "goals_halves")
    out: dict[ms.Key, s.Estimate] = {}
    for m in spec.build([FIRST, SECOND], AVAILABLE):
        for selection, p in m.outcomes:
            key = (m.market_key, selection, D(str(m.line)).quantize(D("0.01")))
            sealed = (signed or {}).get(key)
            out[key] = s.Estimate(win=p if sealed is None else sealed, push=0.0, win_model=p, sealed=sealed is not None,
                                  basis="no_champion" if sealed is None else "champion", origin=ms.FAMILY_ORIGIN, model="family-goals_halves",
                                  source="family")
    return out


STATED = stated()


def at(unit: str, selection: str, line: str, estimates: dict[ms.Key, s.Estimate] | None = None, errors: ms.Errors = ms.NO_ERRORS) -> s.Estimate:
    found = ms.half_estimate((unit, selection, D(line)), STATED if estimates is None else estimates, errors)
    assert found is not None
    return found


def test_the_two_means_of_a_half_are_read_off_the_lines_the_family_stores() -> None:
    assert STATED[("OU_HOME_1H", "Over", D("0.50"))].win == pytest.approx(1 - math.exp(-0.55), abs=1e-6)
    first, second = ms._half_means("1H", STATED), ms._half_means("2H", STATED)
    assert first is not None and second is not None
    assert first[:2] == pytest.approx((0.55, 0.40), abs=1e-5) and second[:2] == pytest.approx((1.90, 0.35), abs=1e-5)
    assert half_goals.mean_of(0.0) is None and half_goals.mean_of(1.0) is None, "nothing is read off a certainty"
    assert sum(half_goals.handicap(0.55, 0.40, D("-1.25"))) == pytest.approx(1.0) and half_goals.MAX_GOALS == 20
    spec = next(x for x in forecast.SPECS if x.key == "goals_halves")
    assert half_goals.POISSON and not spec.over_dispersed, (
        "the family of the goals of a half states a Poisson count for each side: the day it does not, fbi.market.half_goals.POISSON "
        "goes False and nothing is read off its means")


def test_a_handicap_of_a_half_is_what_the_family_itself_would_say() -> None:
    for pred, period in ((FIRST, "1H"), (SECOND, "2H")):
        for line in ("-2.50", "-1.50", "-0.50", "0.50", "1.50", "2.50", "-1.00", "0.00", "1.00", "-0.75", "-0.25", "0.25", "1.25"):
            exact = derive.asian_handicap(pred, float(line))
            home, away = at(f"AH_{period}", "Home", line), at(f"AH_{period}", "Away", str(-D(line)))
            assert (home.win, home.push) == pytest.approx((exact.over, exact.push), abs=2e-5), (period, line)
            assert (away.win, away.push) == pytest.approx((exact.under, exact.push), abs=2e-5), "the away side at +L is the home side at -L"
            assert home.win + home.push + away.win == pytest.approx(1.0, abs=1e-9)


def test_it_agrees_with_what_the_family_stores_of_the_same_half() -> None:
    """Three bets the family does store are the same bets by another name: who leads at the break, the draw no bet, the result."""
    leads = STATED[("1X2_1H", "Home", D("0.00"))].win
    assert at("AH_1H", "Home", "-0.50").win == pytest.approx(leads, abs=2e-5), "the home side at -0.5 wins when it leads"
    level = at("AH_1H", "Home", "0.00")
    assert s.decided(level.win, level.push) == pytest.approx(STATED[("DNB_1H", "Home", D("0.00"))].win, abs=2e-5)
    assert level.push == pytest.approx(STATED[("1X2_1H", "Draw", D("0.00"))].win, abs=2e-5), "level at the break: the stake is returned"
    assert at("AH_2H", "Away", "-0.50").win == pytest.approx(STATED[("1X2_2H", "Away", D("0.00"))].win, abs=2e-5)


def test_a_quarter_line_is_half_the_stake_on_each_neighbour() -> None:
    quarter, whole, half = at("AH_1H", "Home", "-0.25"), at("AH_1H", "Home", "0.00"), at("AH_1H", "Home", "-0.50")
    assert (quarter.win, quarter.push) == pytest.approx(((whole.win + half.win) / 2, whole.push / 2), abs=1e-9)
    assert s.RISK_QUARTER in s.risks(line=D("-0.25"), price=None, estimate=quarter)
    assert s.RISK_PUSH in s.risks(line=D("0.00"), price=None, estimate=whole)


def test_odd_or_even_of_a_half() -> None:
    odd, even = at("OE_1H", "Odd", "0.00"), at("OE_1H", "Even", "0.00")
    assert odd.win == pytest.approx((1 - math.exp(-2 * 0.95)) / 2, abs=2e-5), "an odd number of goals of a Poisson count"
    assert odd.win == pytest.approx(derive.odd_total(FIRST), abs=2e-5) and odd.win + even.win == pytest.approx(1.0)
    assert (odd.push, even.push) == (0.0, 0.0)
    assert at("OE_2H", "Odd", "0.00").win == pytest.approx(derive.odd_total(SECOND), abs=2e-5)


def test_it_is_the_models_own_number_and_says_where_it_comes_from() -> None:
    found = at("AH_1H", "Home", "-0.50")
    assert (found.sealed, found.source, found.origin, found.basis, found.model) == (False, "ladder", ms.FAMILY_ORIGIN, "no_champion",
                                                                                   "family-goals_halves")
    assert found.win_model == found.win and (found.error, found.error_n, found.error_source) == (None, None, None)
    assert s.RISK_FROM_MATRIX in s.risks(line=D("-0.50"), price=None, estimate=found), "a figure nobody stored, and the sheet says so"
    verdict = s.classify(price=None, estimate=found, state="necesita_datos", state_reason="sin_modelo", has_rule=True, data_fit=True)
    assert (verdict.klass, verdict.why) == (s.WITH_DATA, s.WHY_UNSEALED), "with data, never calibrated: no pick can come from it"
    # a side whose line the owner signed: the distribution is still the model's own
    signed = stated(signed={("OU_HOME_1H", "Over", D("0.50")): 0.50})
    assert at("AH_1H", "Home", "-0.50", signed).win == pytest.approx(found.win, abs=1e-9)


def test_the_error_of_a_handicap_is_looked_up_by_the_home_sides_line() -> None:
    errors = ms.Errors({(ms.FAMILY_ORIGIN, "AH_1H", D("-0.50")): ms.Measured(0.0092, 29820, "recorrido de 12 meses"),
                        (ms.FAMILY_ORIGIN, "OE_1H", D("0.00")): ms.Measured(0.0079, 29820, "recorrido de 12 meses")})
    home, away = at("AH_1H", "Home", "-0.50", errors=errors), at("AH_1H", "Away", "0.50", errors=errors)
    assert (home.error, home.error_n, home.error_source) == (away.error, away.error_n, away.error_source) == (0.0092, 29820,
                                                                                                           "recorrido de 12 meses")
    assert at("AH_1H", "Home", "0.50", errors=errors).error is None, "another line: nobody measured it, and none is made up"
    assert at("OE_1H", "Even", "0.00", errors=errors).error == 0.0079
    assert s.min_odds(home) is not None and s.min_odds(at("AH_1H", "Home", "0.50")) is None


def test_nothing_is_read_where_the_family_does_not_state_both_sides_or_the_market_is_another() -> None:
    one_side = {k: v for k, v in STATED.items() if k[0] != "OU_AWAY_1H"}
    assert ms.half_estimate(("AH_1H", "Home", D("-0.50")), one_side) is None and ms._half_means("1H", one_side) is None
    assert ms.half_estimate(("AH_2H", "Home", D("-0.50")), one_side) is not None, "the other half is stated whole"
    for key in (("AH", "Home", D("-0.50")), ("OE", "Odd", D("0.00")), ("CORNERS_AH", "Home", D("-1.50")), ("AH_ET", "Home", D("0.00")),
                ("OU_1H", "Over", D("1.00")), ("AH_1H", "Draw", D("0.00")), ("OE_1H", "Yes", D("0.00"))):
        assert ms.half_estimate(key, STATED) is None, key
    of_the_figure = {**STATED, ("OU_HOME_1H", "Over", D("0.50")): s.Estimate(
        win=0.4, push=0.0, win_model=0.4, sealed=False, basis="no_champion", origin=ms.FIGURE_ORIGIN, model="poisson", source="matrix")}
    assert ms.half_estimate(("AH_1H", "Home", D("-0.50")), of_the_figure) is None, "only what the family itself stated is read"


def test_if_the_family_stops_being_a_poisson_count_nothing_is_read_this_way(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(half_goals, "POISSON", False)
    assert ms.half_estimate(("AH_1H", "Home", D("-0.50")), STATED) is None and ms.half_keys(STATED) == []


def test_the_sheet_states_the_handicaps_from_minus_one_and_a_half_to_plus_one_and_a_half_priced_or_not() -> None:
    keys = ms.half_keys(STATED)
    assert len(keys) == len(set(keys)) == 2 * (2 * 6 + 2)
    assert {k[2] for k in keys if k[0] == "AH_1H"} == {D("-1.50"), D("-1.00"), D("-0.50"), D("0.50"), D("1.00"), D("1.50")}
    assert {(k[0], k[1]) for k in keys if k[0].startswith("OE")} == {("OE_1H", "Odd"), ("OE_1H", "Even"), ("OE_2H", "Odd"), ("OE_2H", "Even")}
    assert all(ms.half_estimate(k, STATED) is not None for k in keys)
    only_first = {k: v for k, v in STATED.items() if not k[0].endswith("_2H")}
    assert {k[0] for k in ms.half_keys(only_first)} == {"AH_1H", "OE_1H"}
