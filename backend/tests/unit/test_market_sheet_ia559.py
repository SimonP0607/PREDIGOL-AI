"""IA-559 (the owner's sixth axis, 25 Dec 2026): the sheet of a match - every market, line and selection with its price, PrediGol's figure, the
odds PrediGol would set, the lowest odds with value and the class of the owner's point 9.4 it reaches (``fbi.market.sheet``,
``fbi.api.services.market_sheet``)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from scripts import ia_market_sheet as report

from fbi.api.contracts.news import NewsItem
from fbi.api.services import market_sheet as ms
from fbi.api.services import market_status
from fbi.families import versus
from fbi.forecasting import figure_base
from fbi.forecasting import single_figure as sf
from fbi.intel import decision
from fbi.intel.calibration import CalibrationState
from fbi.market import sheet as s
from fbi.models.lines import quarter_legs
from fbi.odds.quote_current import CurrentQuote
from fbi.userdata import records

AT = datetime(2026, 12, 25, 22, tzinfo=UTC)


def price(odds: float = 2.10, *, books: int = 5, market: float | None = 0.48, age: int = 30) -> s.Price:
    return s.Price(best_odds=odds, house="Casa", books=books, p_market=market, market_books=books, age_minutes=age)


def estimate(win: float = 0.52, *, push: float = 0.0, sealed: bool = True, error: float | None = 0.02, source: str = "stored",
             basis: str = "champion") -> s.Estimate:
    return s.Estimate(win=win, push=push, win_model=win - 0.03, sealed=sealed, basis=basis, origin="forecast-v2", model="dixon_coles",
                      source=source, error=error, error_n=None if error is None else 4000)


def verdict(**over: Any) -> s.Verdict:
    args: dict[str, Any] = {"price": price(), "estimate": estimate(), "state": "evaluable", "state_reason": "completo",
                            "has_rule": True, "data_fit": True}
    return s.classify(**{**args, **over})


# -- the constants are the ones of the modules they come from ---------------------------------------------------------------------------------

def test_the_thresholds_are_the_ones_the_rest_of_the_system_uses() -> None:
    assert s.MIN_BOOKS == market_status.MIN_BOOKS
    assert timedelta(minutes=s.FRESH_MINUTES) == decision.MAX_PRICE_AGE
    assert float(records.OUTLIER_EDGE) == s.OUTLIER_EDGE


def test_the_states_and_the_reason_of_no_prices_are_the_catalogues() -> None:
    assert {s.NO_OFFER, s.EVALUABLE} <= set(market_status.States)
    assert market_status.REASONS[s.NO_PRICES] == s.NO_OFFER
    assert set(s.CLASS_NAMES) == {1, 2, 3, 4, 5, 6}


# -- one footing for every line ----------------------------------------------------------------------------------------------------------------

def test_a_half_line_is_its_own_figure_and_a_whole_line_leaves_the_refunded_matches_out() -> None:
    assert s.decided(0.52, 0.0) == pytest.approx(0.52)
    assert s.decided(0.40, 0.20) == pytest.approx(0.50)
    assert s.decided(0.0, 1.0) is None  # everything comes back: nothing to decide


def test_the_odds_of_a_quarter_line_are_the_break_even_of_the_split_stake() -> None:
    line = Decimal("-0.25")
    assert quarter_legs(line) == (Decimal("-0.5"), Decimal("0.0"))
    home, draw = 0.45, 0.27  # leg -0.5 wins with the home win; leg 0 wins with it and returns the stake on a draw
    win, push = (home + home) / 2, (0.0 + draw) / 2
    odds = s.odds_of(s.decided(win, push))
    assert odds is not None
    half = 0.5
    ev = half * (home * (odds - 1) - (1 - home)) + half * (home * (odds - 1) - (1 - home - draw))
    assert ev == pytest.approx(0.0, abs=2e-3)  # three decimals of odds


def test_own_odds_are_the_break_even_and_min_odds_take_the_measured_error_off() -> None:
    e = estimate(0.50, error=0.02)
    assert s.own_odds(e) == 2.0
    assert s.min_odds(e) == round(1 / 0.48, 3)
    assert s.own_odds(None) is None and s.min_odds(None) is None


def test_no_min_odds_without_a_measured_error_nor_when_nothing_is_left_of_the_figure() -> None:
    assert s.min_odds(estimate(0.50, error=None)) is None
    assert s.min_odds(estimate(0.02, error=0.02)) is None  # 0.00 left: no odds are set for it
    assert s.own_odds(estimate(0.005)) is None


def test_a_figure_above_the_market_is_not_value_the_lowest_odds_are_never_under_the_consensus_own() -> None:
    """Measured in production on 25 Dec 2026: Rotherham - Rochdale, the home win. The houses' consensus says 48.5 %, the model 33.7 % and the
    sealed figure 53.1 % - the champion weighs the model negatively, so the figure moves away from the model, past the market. Best odds
    1.93. On PrediGol's figure alone the lowest odds with value would be 1 / (0.531 - 0.0085) = 1.914 and 1.93 would pass; on the cautious
    figure they are 1 / (0.485 - 0.0085) = 2.099 and it does not."""
    e = estimate(0.531, error=0.0085)
    p = price(1.93, books=9, market=0.485)
    assert s.min_odds(e) == round(1 / (0.531 - 0.0085), 3) == 1.914
    assert s.cautious(e, p) == pytest.approx(0.4765)
    assert s.min_odds(e, p) == 2.099
    assert s.research_why(p, e) == s.WHY_BELOW_MIN
    # a figure BELOW the market is taken as it is: the more cautious of the two
    assert s.cautious(estimate(0.45, error=0.01), p) == pytest.approx(0.44)
    # no consensus to lean on: PrediGol's figure alone
    assert s.cautious(e, price(1.93, market=None)) == pytest.approx(0.5225)


def test_quarter_and_whole_lines() -> None:
    assert s.quarter_line(Decimal("2.25")) and s.quarter_line(Decimal("-0.75"))
    assert not s.quarter_line(Decimal("2.5")) and not s.quarter_line(Decimal("3"))
    assert s.whole_line(Decimal("3.00")) and not s.whole_line(Decimal("2.5"))


# -- the six classes ----------------------------------------------------------------------------------------------------------------------------

def test_a_row_with_everything_is_eligible_and_has_a_reason_to_be_researched() -> None:
    v = verdict()  # best odds 2.10, the market at 48 %: 1 / (0.48 - 0.02) = 2.174 ... no reason on the price alone
    assert (v.klass, v.name, v.why, v.eligible, v.research) == (s.ELIGIBLE, "elegible", None, True, False)
    assert (v.passed, v.research_why) == (frozenset({1, 2, 3, 5}), s.WHY_BELOW_MIN)
    with_reason = verdict(price=price(2.20))
    assert with_reason.passed == frozenset({1, 2, 3, 4, 5}) and with_reason.research_why is None and with_reason.klass == s.ELIGIBLE


def test_nothing_to_say_is_class_six() -> None:
    assert verdict(price=None, estimate=None) == s.Verdict(s.NOT_RECOMMENDED, frozenset(), s.WHY_NOTHING, None, s.WHY_NOTHING)


@pytest.mark.parametrize("over", [
    {}, {"price": price(2.20)}, {"price": None}, {"estimate": None}, {"price": None, "estimate": None}, {"data_fit": False},
    {"has_rule": False}, {"state": "no_ofrecer", "state_reason": "fuera_de_alcance"}, {"estimate": estimate(sealed=False)},
    {"price": price(books=1)}, {"state": "en_calibracion"},
])
def test_a_row_always_says_why_it_is_not_eligible_and_why_it_is_not_worth_research(over: dict[str, Any]) -> None:
    v = verdict(**over)
    assert (v.why is None) == v.eligible
    assert (v.research_why is None) == v.research


@pytest.mark.parametrize("reason", ["sin_regla_liquidacion", "fuera_de_alcance", "fuera_del_catalogo", "regla_no_registrada",
                                    "sin_datos_de_resultado"])
def test_a_market_that_can_never_be_evaluated_is_class_six_whatever_it_has(reason: str) -> None:
    v = verdict(state="no_ofrecer", state_reason=reason)
    assert (v.klass, v.why, v.detail) == (s.NOT_RECOMMENDED, s.WHY_NOT_OFFERED, reason)
    assert v.passed == frozenset({s.AVAILABLE})


def test_a_market_our_houses_do_not_price_is_not_class_six_the_owners_answer_of_25_dec() -> None:
    """«No me aparece este mercado en una casa de apuestas, pero si te aparece a ti con valor a tal...»: the yellow cards have a rule, a
    model and signed lines and no price in our houses (``no_ofrecer`` / ``sin_cuotas``). The row is «calibrada, sin precio»: it has odds."""
    v = verdict(price=None, state="no_ofrecer", state_reason="sin_cuotas")
    assert (v.klass, v.why, v.research_why) == (s.CALIBRATED, s.WHY_NO_PRICE, s.WHY_NO_PRICE)
    assert v.passed == frozenset({s.WITH_DATA, s.CALIBRATED})


def test_data_that_is_not_fit_for_a_model_is_class_six() -> None:
    v = verdict(data_fit=False)
    assert (v.klass, v.why) == (s.NOT_RECOMMENDED, s.WHY_DATA_NOT_FIT)


def test_a_price_without_a_figure_is_only_available() -> None:
    v = verdict(estimate=None)
    assert (v.klass, v.why) == (s.AVAILABLE, s.WHY_NO_FIGURE)


def test_a_figure_without_a_settlement_rule_does_not_count_as_data() -> None:
    assert (verdict(has_rule=False).klass, verdict(has_rule=False).why) == (s.AVAILABLE, s.WHY_NO_RULE)
    assert verdict(price=None, has_rule=False).klass == s.NOT_RECOMMENDED


def test_an_unsealed_figure_stops_at_with_data_and_says_what_it_rests_on() -> None:
    v = verdict(estimate=estimate(sealed=False, basis="needs_price"))
    assert (v.klass, v.why, v.detail) == (s.WITH_DATA, s.WHY_UNSEALED, "needs_price")
    assert not v.research and not v.eligible


@pytest.mark.parametrize(("over", "why", "klass"), [
    ({"price": price(books=2)}, s.WHY_FEW_BOOKS, s.CALIBRATED),
    ({"price": price(market=None)}, s.WHY_NO_CONSENSUS, s.CALIBRATED),
    ({"price": price(2.80, market=0.48)}, s.WHY_OUTLIER, s.CALIBRATED),  # 2.80 x 0.48 - 1 = 0.34 above the consensus
    ({"state": "en_calibracion", "state_reason": "sin_calibrador_validado"}, s.WHY_STATE, s.CALIBRATED),
    ({"state": "necesita_datos", "state_reason": "sin_modelo"}, s.WHY_STATE, s.CALIBRATED),
    ({"price": price(age=s.FRESH_MINUTES + 1)}, s.WHY_STALE, s.CALIBRATED),
    ({"price": price(2.20), "state": "en_calibracion"}, s.WHY_STATE, s.RESEARCH),  # a reason to research in a market not yet evaluable
])
def test_what_keeps_a_sealed_figure_from_being_considered_for_a_pick(over: dict[str, Any], why: str, klass: int) -> None:
    v = verdict(**over)
    assert (v.klass, v.why, v.eligible) == (klass, why, False)


@pytest.mark.parametrize(("over", "why"), [
    ({"price": None}, s.WHY_NO_PRICE),
    ({"price": price(2.20, books=2)}, s.WHY_FEW_BOOKS),
    ({"price": price(2.20, market=None)}, s.WHY_NO_CONSENSUS),
    ({"price": price(2.80)}, s.WHY_OUTLIER),
    ({"price": price(2.20), "estimate": estimate(error=None)}, s.WHY_NO_ERROR),
    ({"price": price(2.17)}, s.WHY_BELOW_MIN),  # the lowest odds with value: 1 / (0.48 - 0.02) = 2.174
])
def test_what_keeps_a_sealed_figure_from_having_an_objective_reason_to_be_researched(over: dict[str, Any], why: str) -> None:
    v = verdict(**over)
    assert (v.research, v.research_why) == (False, why)


def test_best_odds_at_the_minimum_are_a_reason_to_research() -> None:
    assert verdict(price=price(2.174)).research
    assert not verdict(price=price(2.173)).research


def test_a_difference_against_the_odds_alone_never_makes_a_row_eligible() -> None:
    """9.3: «no quiero que se vuelva a presentar una diferencia frente a la cuota como si por sí sola demostrara valor real». The model's own
    number twenty points above the market, unsealed, is class 2 whatever the odds; and sealed, it is no reason to research."""
    v = verdict(price=price(3.00, market=0.34), estimate=estimate(0.55, sealed=False, basis="no_champion"))
    assert v.klass == s.WITH_DATA
    sealed = verdict(price=price(2.60, market=0.38), estimate=estimate(0.55))
    assert (sealed.research, sealed.research_why) == (False, s.WHY_BELOW_MIN)  # 1 / (0.38 - 0.02) = 2.778


# -- the risks ----------------------------------------------------------------------------------------------------------------------------------

def test_the_risks_of_a_row_in_their_order() -> None:
    assert s.risks(line=Decimal("2.5"), price=price(), estimate=estimate(0.49)) == ()
    assert s.risks(line=Decimal("2.5"), price=price(), estimate=estimate(0.52)) == (s.RISK_ABOVE_MARKET,)  # 4 points above, error 2
    assert s.risks(line=Decimal("3"), price=price(books=2, age=400), estimate=estimate(push=0.2, sealed=False, error=None, source="matrix"),
                   extra=("regla_distinta_entre_casas",)) == (
        s.RISK_PUSH, s.RISK_FEW_BOOKS, s.RISK_STALE, s.RISK_UNSEALED, s.RISK_NO_ERROR, s.RISK_FROM_MATRIX, "regla_distinta_entre_casas")
    assert s.risks(line=Decimal("2.25"), price=None, estimate=estimate(push=0.1)) == (s.RISK_QUARTER,)
    assert s.RISK_OUTLIER in s.risks(line=Decimal("2.5"), price=price(2.80), estimate=None)


def test_a_row_carries_its_odds_its_gap_and_its_class() -> None:
    r = s.row(unit="OU", family="goals", period="FT", subject="match", kind="over_under", line=Decimal("2.5"), selection="Over",
              price=price(2.10, market=0.48), estimate=estimate(0.52), state="evaluable", state_reason="completo",
              rule_key="goals_ft@v1", data_fit=True)
    assert (r.own_odds, r.min_odds) == (round(1 / 0.52, 3), round(1 / 0.46, 3))
    assert r.gap == pytest.approx(0.04) and r.cautious == pytest.approx(0.46)
    assert r.verdict.klass == s.ELIGIBLE and r.risks == (s.RISK_ABOVE_MARKET,)
    assert s.count_by_class([r]) == {1: 1, 2: 1, 3: 1, 4: 0, 5: 1, 6: 0}


# -- the market without the margin ---------------------------------------------------------------------------------------------------------------

def _quote(house: int, selection: str, odds: str, *, line: str = "6.5", kind: str = "over_under", bet: int = 5) -> CurrentQuote:
    return CurrentQuote(bookmaker_id=house, bookmaker=f"Casa {house}", bet_id=bet, family="goals", period="FT", subject="match", kind=kind,
                        has_line=True, market_key="OU", provider_name="Goals Over/Under", selection=selection, line=Decimal(line),
                        odds=Decimal(odds), captured_at=AT, since=AT)


def test_the_consensus_is_shins_and_takes_less_of_the_margin_off_the_favourite() -> None:
    """Over 6.5 goals at 15.00 against under at 1.03: sharing the margin in proportion says 6.4 %; Shin's method, which puts more of the
    margin on the long shot, says less - what happened in production (25 Dec 2026: the proportional share said 7.6 % where 4.4 % happened)."""
    quotes = [_quote(1, "Over", "15.00"), _quote(1, "Under", "1.03"), _quote(2, "Over", "13.00"), _quote(2, "Under", "1.04")]
    found = ms.consensus(quotes)
    over, under = found[("Over", Decimal("6.5"))], found[("Under", Decimal("6.5"))]
    proportional = ((1 / 15) / (1 / 15 + 1 / 1.03) + (1 / 13) / (1 / 13 + 1 / 1.04)) / 2
    assert over[0] < proportional - 0.01
    assert over[0] + under[0] == pytest.approx(1.0)
    assert (over[1], under[1], over[2]) == (2, 2, AT)


def test_a_house_that_does_not_price_the_whole_line_or_carries_no_margin_is_left_out_of_the_consensus() -> None:
    quotes = [_quote(1, "Over", "1.90", line="2.5"), _quote(1, "Under", "1.90", line="2.5"),
              _quote(2, "Over", "2.10", line="2.5"),                                              # one side only
              _quote(3, "Over", "2.10", line="2.5"), _quote(3, "Under", "2.10", line="2.5"),      # no margin: a broken quote
              _quote(4, "Over", "1.30", line="2.5"), _quote(4, "Under", "1.30", line="2.5")]      # a book of 1.54: not a real pair
    found = ms.consensus(quotes)
    over = found[("Over", Decimal("2.5"))]
    assert over[0] == pytest.approx(0.5) and over[1] == 1
    assert ms.consensus([_quote(2, "Over", "2.10", line="2.5")]) == {}


def test_a_double_chance_keeps_the_proportional_share_of_two() -> None:
    quotes = [_quote(1, name, odds, line="0", kind="double_chance", bet=12) for name, odds in (("1X", "1.30"), ("12", "1.25"), ("X2", "1.90"))]
    found = ms.consensus(quotes)
    assert sum(v[0] for v in found.values()) == pytest.approx(2.0)


# -- what the sheet asks the single figure for --------------------------------------------------------------------------------------------------

def test_the_ladder_is_every_line_priced_or_not_and_only_the_markets_of_the_menu() -> None:
    keys = ms.ladder([("OU", "Over", Decimal("2.75")), ("AH", "Away", Decimal("1.25")), ("CORNERS_OU", "Over", Decimal("9.5"))])
    assert {k for k in keys if k[0] == "OU" and k[1] == "Over"} >= {sf.key_of("OU", "Over", n + 0.5) for n in range(8)}
    assert sf.key_of("OU", "Over", "2.75") in keys and sf.key_of("AH", "Away", "1.25") in keys
    assert {k[2] for k in keys if k[0] == "AH" and k[1] == "Home"} >= {Decimal("-4.50"), Decimal("0.00"), Decimal("4.50")}
    assert {k[2] for k in keys if k[0] == "OU_HOME"} == {Decimal(f"{n}.50") for n in range(5)}
    assert not [k for k in keys if k[0] == "CORNERS_OU"]


def test_the_errors_the_caller_brings_are_looked_up_by_line_and_then_by_market() -> None:
    errors = ms.Errors({("family-v1", "CORNERS_OU", Decimal("9.50")): ms.Measured(0.031, 1694, "a"),
                        ("family-v1", "CORNERS_OU", None): ms.Measured(0.05, 8000, "b")})
    assert errors.lookup("family-v1", "CORNERS_OU", Decimal("9.5")) == ms.Measured(0.031, 1694, "a")
    assert errors.lookup("family-v1", "CORNERS_OU", Decimal("12.5")) == ms.Measured(0.05, 8000, "b")
    assert errors.lookup("family-v1:signed", "CORNERS_OU", Decimal("9.5")) is None
    assert ms.NO_ERRORS.lookup("family-v1", "CORNERS_OU", Decimal("9.5")) is None


def _figure(market: str, selection: str, line: str, *, calibration: str = "CALIBRATED", source: str = sf.SOURCE_STORED,
            model: str = "dixon_coles", basis: str = "champion") -> sf.Figure:
    return sf.Figure(7890, market, selection, sf.line_of(line), 0.52, 0.0, None, None, 0.49, model, 11, AT, calibration, basis, 5, AT,
                     source, "hash", base=figure_base.UNCALIBRATED_BASE)


def test_a_sealed_figure_carries_the_walk_forward_error_of_its_own_champion() -> None:
    cal = CalibrationState({}, {}, {("OU", "dixon_coles"): {"ece_cal": 0.0171, "n": 9000}, ("1X2", "elo_ologit"): {"ece_cal": 0.01, "n": 7000}}, {})
    e = ms._figure_estimate(_figure("OU", "Over", "3.5"), cal, ms.NO_ERRORS)
    assert (e.sealed, e.error, e.error_n, e.error_source) == (True, 0.0171, 9000, "walk-forward OU/dixon_coles")
    # an event of the result (a double chance, draw no bet, a handicap of half a goal) is the 1X2's figure: its error is the 1X2's
    dnb = ms._figure_estimate(_figure("DNB", "Home", "0", source=sf.SOURCE_RESULT, model="elo_ologit"), cal, ms.NO_ERRORS)
    assert (dnb.error, dnb.error_source) == (0.01, "walk-forward 1X2/elo_ologit")
    assert ms._figure_estimate(_figure("AH", "Home", "-1.5"), cal, ms.NO_ERRORS).error is None  # a champion nobody measured: no error


def test_an_unsealed_figure_takes_the_error_the_caller_measured_or_none() -> None:
    cal = CalibrationState({}, {}, {("OU", "dixon_coles"): {"ece_cal": 0.0171, "n": 9000}}, {})
    fig = _figure("OU", "Over", "7.5", calibration="UNCALIBRATED", source=sf.SOURCE_MATRIX, basis="needs_price")
    assert ms._figure_estimate(fig, cal, ms.NO_ERRORS).error is None
    errors = ms.Errors({(ms.FIGURE_ORIGIN, "OU", Decimal("7.50")): ms.Measured(0.012, 686, "dixon_coles sin calibrar")})
    e = ms._figure_estimate(fig, cal, errors)
    assert (e.sealed, e.basis, e.source, e.error, e.error_n) == (False, "needs_price", "matrix", 0.012, 686)


def _family_row(key: str, line: str, selection: str, p: str, **over: Any) -> dict[str, Any]:
    return {"market_key": key, "line": Decimal(line), "selection": selection, "p": Decimal(p), "p_model": Decimal(p),
            "model_name": "nb2", "basis": "no_champion", "calibration": "UNCALIBRATED", **over}


def test_a_family_figure_is_the_signed_one_where_the_owner_signed_and_the_models_own_elsewhere() -> None:
    rows = [_family_row("CARDS_OU", "4.5", "Over", "0.442"), _family_row("CARDS_OU", "4.5", "Under", "0.558"),
            _family_row("CORNERS_OU", "9.5", "Over", "0.495"), _family_row("CORNERS_OU", "9.5", "Under", "0.505")]
    signed = [{**rows[0], "p": Decimal("0.410"), "basis": "champion"}, {**rows[1], "p": Decimal("0.590"), "basis": "champion"}]
    errors = ms.Errors({("family-v1", "CORNERS_OU", None): ms.Measured(0.037, 1694, "raw"),
                        ("family-v1", "CARDS_OU", None): ms.Measured(0.046, 1690, "raw"),
                        ("family-v1:signed", "CARDS_OU", None): ms.Measured(0.016, 1690, "signed")})
    found = ms._family_estimates(rows, signed, errors)
    cards = found[("CARDS_OU", "Over", Decimal("4.50"))]
    assert (cards.sealed, cards.basis, cards.win, cards.win_model, cards.error) == (True, "champion", 0.41, 0.442, 0.016)
    corners = found[("CORNERS_OU", "Over", Decimal("9.50"))]
    assert (corners.sealed, corners.basis, corners.win, corners.error, corners.source) == (False, "no_champion", 0.495, 0.037, "family")


def test_the_sheet_is_one_row_per_selection_that_has_a_price_or_a_figure() -> None:
    cat = market_status.load_catalogue()
    estimates = {("OU", "Over", Decimal("7.50")): estimate(0.03, sealed=False, error=None, source="matrix", basis="needs_price"),
                 ("YELLOW_OU", "Over", Decimal("2.50")): estimate(0.80, error=0.03, basis="verified"),
                 ("EH", "Home", Decimal("-1.00")): estimate(0.30, sealed=False, error=None, source="matrix", basis="no_champion"),
                 ("bet_100", "Over", Decimal("1.50")): estimate(0.30, sealed=False, error=None, source="matrix", basis="no_champion")}
    rows = ms.assemble(priced={}, estimates=estimates, cat=cat, data_fit=True)
    by_unit = {r.unit: r for r in rows}
    assert [r.unit for r in rows] == ["EH", "OU", "YELLOW_OU", "bet_100"]
    assert by_unit["OU"].verdict.klass == s.WITH_DATA and by_unit["OU"].own_odds == round(1 / 0.03, 3) and by_unit["OU"].min_odds is None
    assert by_unit["OU"].rule_key == "goals_ft@v1"
    # a bet with no settlement rule is never evaluated, whatever the matrix says of it; the European handicap has one since IA-574
    assert (by_unit["bet_100"].verdict.klass, by_unit["bet_100"].verdict.why) == (s.NOT_RECOMMENDED, s.WHY_NOT_OFFERED)
    assert (by_unit["EH"].rule_key, by_unit["EH"].verdict.klass, by_unit["EH"].verdict.why) == ("goals_ft@v1", s.WITH_DATA, s.WHY_UNSEALED)
    # the yellow cards: a rule, a signed line and no price in our houses - the odds PrediGol would set, and the lowest with value
    yellow = by_unit["YELLOW_OU"]
    assert yellow.rule_key == "yellow_ft@v1"
    assert (yellow.verdict.klass, yellow.verdict.why, yellow.own_odds, yellow.min_odds) == (s.CALIBRATED, s.WHY_NO_PRICE, 1.25, round(1 / 0.77, 3))


# -- what is worth research (IA-583, class 4 of the owner's point 9.4) -------------------------------------------------------------------------------

def line_of_a_market(unit: str = "CORNERS_OU", family: str = "corners", selection: str = "Over", line: str = "9.5", *, odds: float = 2.05, books: int = 5,
                     market: float | None = 0.48, sealed: bool = True) -> s.Row:
    return s.row(unit=unit, family=family, period="FT", subject="match", kind="over_under", line=Decimal(line), selection=selection,
                 price=price(odds, books=books, market=market), estimate=estimate(0.50, sealed=sealed), state="en_calibracion", state_reason="sin_campeon",
                 rule_key="corners_ft@v1", data_fit=True)


def test_a_line_with_no_value_is_worth_research_when_its_match_gives_a_reason() -> None:
    plain = line_of_a_market()
    assert (plain.verdict.klass, plain.verdict.reasons, plain.verdict.research_why) == (s.CALIBRATED, (), s.WHY_BELOW_MIN)
    told = s.researched(plain, {s.BY_BENCH, s.BY_MOVE})
    assert told.verdict.reasons == (s.BY_MOVE, s.BY_BENCH) and told.verdict.research and told.verdict.klass == s.RESEARCH and told.verdict.research_why is None
    assert told.verdict.why == plain.verdict.why == s.WHY_STATE, "a reason to research is no licence for a pick"
    assert s.researched(plain, ()) is plain
    value = line_of_a_market(odds=2.30)
    assert value.verdict.reasons == (s.BY_PRICE,) and s.researched(value, {s.BY_MEN}).verdict.reasons == (s.BY_PRICE, s.BY_MEN)


@pytest.mark.parametrize("over", [{"sealed": False}, {"books": 2}, {"market": None}])
def test_nothing_is_worth_research_without_a_sealed_figure_or_houses_enough_to_lean_on(over: dict[str, Any]) -> None:
    r = line_of_a_market(**over)
    assert s.researched(r, set(s.REASONS)) is r and not r.verdict.research and r.verdict.reasons == ()


def test_the_reasons_of_a_whole_match_bear_on_markets_the_catalogue_has() -> None:
    families = {m.entry.family for m in market_status.load_catalogue().statuses.values()}
    assert set(s.BEARS_ON) == {s.BY_MEN, s.BY_BENCH} and all(f <= families for f in s.BEARS_ON.values())
    assert "cards" not in s.BEARS_ON[s.BY_MEN], "who is missing was measured to say nothing of the cards (IA-578)"


def sheet_of(*rows: s.Row) -> ms.Sheet:
    return ms.Sheet(fixture_id=7, kickoff_at=AT + timedelta(hours=20), home="Uno", away="Dos", competition="Liga", data_class="FULL_MODEL", quarantined=False, moment=AT,
                    rows=rows, goal_models=(), catalog_version="v", ball=None)


def test_a_price_that_moved_and_the_men_who_are_out_are_told_line_by_line() -> None:
    corners, cards = line_of_a_market(), line_of_a_market("CARDS_OU", "cards", line="4.5")
    under = line_of_a_market(selection="Under")
    found = report.worth(sheet_of(corners, under, cards), moves={("CORNERS_OU", "Over", Decimal("9.5")): 3.4, ("CORNERS_OU", "Under", Decimal("9.5")): -2.9,
                                                                 ("CARDS_OU", "Over", Decimal("4.5")): -5.0}, men=(0.02, 0.21), coach=False)
    assert [r.verdict.reasons for r in found.match.rows] == [(s.BY_MOVE, s.BY_MEN), (s.BY_MEN,), (s.BY_MOVE,)], "either way it moves, three points are three points"
    assert found.reasons == {s.BY_MOVE: 2, s.BY_MEN: 2}
    said = report.worth_json(found)
    assert said["research_rows"] == 3 and said["men_out"] == [0.02, 0.21] and said["markets"]["CARDS_OU"][0]["moved_pts"] == -5.0
    text = report.render_worth([said, report.worth_json(report.worth(sheet_of(corners), moves={}, men=(0.1, 0.17), coach=True))])
    assert "2 partidos leídos · 1 con algo que investigar" in text and "cuota_movida 2 · faltan_habituales 2 | 3 de 3 cuotas" in text and "Over 4.5 (-5.0)" in text
    assert "Uno - Dos (Liga): nada" in text, "a coach bears on the result and the goals, and there is no line of them here"


def test_a_move_is_read_between_two_consensus_of_three_houses() -> None:
    def quotes(ref: str, over: float, under: float, houses: int) -> list[versus.Quote]:
        return [versus.Quote(ref, 7, h, "CORNERS_OU", "over_under", sel, Decimal("9.5"), odds) for h in range(houses) for sel, odds in (("Over", over), ("Under", under))]

    now, before = quotes("now", 1.80, 2.00, 3), quotes("before", 2.00, 1.80, 3)
    moves = report.moved(report.fair([*now, *before]))
    assert moves[("CORNERS_OU", "Over", Decimal("9.5"))] == pytest.approx(-moves[("CORNERS_OU", "Under", Decimal("9.5"))]) and moves[("CORNERS_OU", "Over", Decimal("9.5"))] > 4
    assert report.moved(report.fair([*now, *quotes("before", 2.00, 1.80, 2)])) == {} and report.moved(report.fair(now)) == {}


def test_a_new_coach_counts_when_a_source_that_counts_says_it() -> None:
    def item(**over: Any) -> NewsItem:
        return NewsItem.model_construct(**{"news_type": "coach", "relevance": "high", "status": "CONFIRMED", **over})

    assert report.new_coach([item()]) and report.new_coach([item(news_type="statement"), item(status="PROBABLE")])
    assert not report.new_coach([item(status="RUMOR"), item(relevance="medium"), item(news_type="transfer")])
