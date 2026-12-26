"""IA-560 (the owner's sixth axis, 25 Dec 2026: «calcular la probabilidad de todo», priced or not): the families state every half line our
houses price; the rules that decide go on reading the lines they have always read; and the sheet of a match reads a whole or a quarter line
off the half lines beside it (``fbi.families.rows``, ``fbi.market.judged_lines``, ``fbi.api.services.market_sheet``)."""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from fbi.api.services import forecast as page
from fbi.api.services import market_sheet as ms
from fbi.families import forecast, rows, score, versus
from fbi.families.fit import NO_DISPERSION, Dispersion, prediction
from fbi.families.variants import AS_IS, Variant
from fbi.familydecisions import decide as fd
from fbi.market import catalogue
from fbi.market import sheet as s
from fbi.market.judged_lines import FIRST_LADDER, judged
from fbi.odds.quote_taxonomy import extracted_specs

from .test_families_bets import DAY_BEFORE, FAIR, MODEL, books, prices, simulate
from .test_families_bets import forecast as graded
from .test_families_variants import stated as stated_by
from .test_families_variants import world
from .test_familydecisions_decide import forecast as stated
from .test_familydecisions_decide import keyed, priced

D = Decimal
AVAILABLE = frozenset(catalogue.key_defs(list(extracted_specs())))
FIRST, SECOND = prediction(0.55, 0.40, NO_DISPERSION), prediction(0.70, 0.55, NO_DISPERSION)
COUNTS = prediction(5.6, 4.4, Dispersion(0.12, 0.12, 0.09))


def half(first: float, last: float) -> set[Decimal]:
    return {D(str(x)) for x in rows.half_lines(first, last)}


def stated_lines() -> dict[str, set[Decimal]]:
    """Every (market, line) the four families state for a match, by market."""
    out: dict[str, set[Decimal]] = {}
    for spec in forecast.SPECS:
        preds = [FIRST, SECOND] if spec.key == "goals_halves" else [COUNTS]
        for m in spec.build(preds, AVAILABLE):
            out.setdefault(m.market_key, set()).add(D(str(m.line)))
    return out


# -- the ladders ----------------------------------------------------------------------------------------------------------------------------------

def test_a_ladder_is_every_half_line_between_two() -> None:
    assert rows.half_lines(3.5, 5.5) == (3.5, 4.5, 5.5)
    assert rows.half_lines(0.5, 0.5) == (0.5,)
    for first, last in ((3.0, 5.5), (3.5, 5.0), (5.5, 3.5)):
        with pytest.raises(ValueError, match="half lines"):
            rows.half_lines(first, last)


def test_the_families_state_every_half_line_our_houses_price() -> None:
    """Measured on 25 Dec 2026 (the prices of 14 days and Newcastle - Manchester City): the goals of a half up to 4.5, corners from 4.5 to
    18.5 and a side's from 1.5 to 10.5, cards from 1.5 to 9.5."""
    found = stated_lines()
    assert found["OU_1H"] == found["OU_2H"] == half(0.5, 4.5)
    assert found["OU_HOME_1H"] == found["OU_AWAY_1H"] == found["OU_HOME_2H"] == found["OU_AWAY_2H"] == half(0.5, 3.5)
    assert found["CORNERS_OU"] == half(4.5, 18.5) and found["CORNERS_OU_HOME"] == found["CORNERS_OU_AWAY"] == half(1.5, 10.5)
    assert found["CARDS_OU"] == half(1.5, 9.5) and found["CARDS_OU_HOME"] == found["CARDS_OU_AWAY"] == half(0.5, 4.5)
    assert found["YELLOW_OU"] == half(1.5, 8.5) and found["YELLOW_OU_HOME"] == found["YELLOW_OU_AWAY"] == half(0.5, 4.5)
    for key, lines in found.items():
        assert all(line == 0 or line % 1 == D("0.5") for line in lines), key  # half lines alone: the table stores no push


def test_every_line_of_a_ladder_is_a_coherent_set_and_the_ladder_goes_down() -> None:
    by_market: dict[str, dict[float, float]] = {}
    for spec in forecast.SPECS:
        for m in spec.build([FIRST, SECOND] if spec.key == "goals_halves" else [COUNTS], AVAILABLE):
            if dict(m.outcomes).keys() == {"Over", "Under"}:
                assert m.total == pytest.approx(1.0)
                by_market.setdefault(m.market_key, {})[m.line] = dict(m.outcomes)["Over"]
    assert len(by_market) == 15
    for key, ladder in by_market.items():
        overs = [ladder[line] for line in sorted(ladder)]
        assert overs == sorted(overs, reverse=True) and overs[0] > overs[-1], key


# -- the rules that decide keep their lines ------------------------------------------------------------------------------------------------------

def test_the_first_ladder_is_what_the_families_stated_until_ia560_and_they_still_state_all_of_it() -> None:
    found = stated_lines()
    assert set(FIRST_LADDER) == {k for k, lines in found.items() if lines != {D(0)}}, "every market with a ladder, and no other"
    for key, lines in FIRST_LADDER.items():
        assert lines <= found[key], key
        assert lines < found[key], f"{key}: the families state more than the first ladder"
    assert FIRST_LADDER["CORNERS_OU"] == {D("8.5"), D("9.5"), D("10.5"), D("11.5"), D("12.5")}
    assert FIRST_LADDER["OU_1H"] == {D("0.5"), D("1.5"), D("2.5")} and FIRST_LADDER["OU_2H"] == FIRST_LADDER["OU_1H"] | {D("3.5")}


def test_a_line_is_judged_when_it_is_of_the_first_ladder_or_its_market_has_none() -> None:
    assert judged("CORNERS_OU", D("9.5")) and judged("CORNERS_OU", "9.50") and judged("CORNERS_OU", 12.5)
    assert not judged("CORNERS_OU", D("13.5")) and not judged("CORNERS_OU", D("4.5")) and not judged("OU_1H", D("3.5"))
    assert judged("CORNERS_1X2", D(0)) and judged("HTFT", 0) and judged("DC_1H", D(0)) and judged("BTTS_2H", D(0))


def test_what_a_reader_is_shown_was_always_inside_the_first_ladder_or_verified_apart() -> None:
    """The signed lines of IA-479 (``FAMILY_COUNT_LINES``) are lines of the first ladder: nothing a reader sees depends on the new ones."""
    for family, lines in page.FAMILY_COUNT_LINES.items():
        keys = [k for k, f in page.FAMILY_OF_COUNT_KEY.items() if f == family]
        assert keys and all(lines <= FIRST_LADDER[k] for k in keys), family
    assert all(judged(key, line) for key, line in page.FAMILY_VERIFIED)


def test_the_simulated_bets_read_the_lines_they_always_read() -> None:
    """Two lines of the corners with the same price and the same value: 9.5 is a bet, 13.5 - stated since IA-560 - is not, and alone it is
    no bet at all (the plan's criterion: 300 bets on the ladder it was registered with)."""
    both = graded(1, 0.55, True) + graded(1, 0.60, True, line="13.5")
    quotes = books(DAY_BEFORE, ref="h24") + books(DAY_BEFORE, ref="h24", line="13.5") + books([FAIR] * 3, ref="close")
    assert [(b.key, b.line) for b in simulate(both, quotes)] == [("CORNERS_OU", D("9.5"))]
    assert simulate(graded(1, 0.60, True, line="13.5"), quotes) == []


def test_the_figure_of_a_family_against_the_books_is_on_the_lines_it_always_was() -> None:
    both = graded(1, 0.55, True) + graded(1, 0.60, True, line="13.5")
    quotes = books(DAY_BEFORE, ref="h24") + books(DAY_BEFORE, ref="h24", line="13.5")
    fair, _ = prices(quotes)
    assert {p.line for p in versus.pairs(both, fair)} == {D("9.5")}


def test_the_shadow_decisions_read_the_lines_they_always_read() -> None:
    found = fd.candidates([stated(line="13.5"), stated(line="9.5", id=101)],
                          {**keyed(1, "CORNERS_OU", "13.5", "Over", priced(2.40)), **keyed(1, "CORNERS_OU", "9.5", "Over", priced(2.05))}, {})
    assert [c.forecast.line for c in found] == [D("9.5")], "the far line pays more and is not judged"
    assert fd.candidates([stated(line="13.5")], keyed(1, "CORNERS_OU", "13.5", "Over", priced(2.40)), {}) == []


# -- every line is measured, apart ---------------------------------------------------------------------------------------------------------------

def test_every_line_is_read_against_the_books_on_its_own_and_says_whether_the_totals_are_made_of_it() -> None:
    both = graded(1, 0.55, True) + graded(1, 0.20, False, line="13.5")
    fair, _ = prices(books(DAY_BEFORE, ref="close") + books([FAIR] * 3, ref="close", line="13.5"))
    assert {p.line for p in versus.pairs(both, fair, every_line=True)} == {D("9.5"), D("13.5")}
    report = versus.versus(both, fair)
    assert report["models"][MODEL]["close"]["n"] == 2, "the total is the two sides of 9.5, as it always was"
    lines = {(x["key"], x["line"], x["selection"]): x for x in report["by_line"]}
    assert set(lines) == {("CORNERS_OU", line, side) for line in (9.5, 13.5) for side in ("Over", "Under")}
    far = lines[("CORNERS_OU", 13.5, "Over")]
    assert lines[("CORNERS_OU", 9.5, "Over")]["judged"] is True and far["judged"] is False
    assert (far["n"], far["fixtures"], far["mean_p_model"], far["mean_p_market"], far["observed"]) == (1, 1, 0.20, pytest.approx(0.5), 0.0)
    assert far["market_minus_model"] == pytest.approx(math.log(0.8 / 0.5)), "it did not happen: the one that said 20 % was nearer than the one that said 50 %"
    text = versus.render_lines(report, min_rows=1)
    assert " 13.5* Over" in text and "  9.5  Over" in text and "Under" not in text, "the far line is marked, and a mirror image is not repeated"
    assert versus.render_lines(report, min_rows=2).count("\n") == 0, "a line with too few rows is not printed"


def test_the_sums_of_a_model_are_of_the_lines_it_was_always_read_on_and_every_line_is_summed_apart() -> None:
    near = [g for f in range(1, 5) for g in graded(f, 0.6, f != 4)]
    far = [g for f in range(1, 5) for g in graded(f, 0.05, False, line="16.5")]
    before, after = score.summarise(near)["models"][MODEL], score.summarise(near + far)["models"][MODEL]
    for k in ("rows", "fixtures", "log_loss", "log_loss_constant", "gain", "brier", "ece"):
        assert after[k] == pytest.approx(before[k]), k
    assert after["reliability"] == before["reliability"]
    assert before["every_line"]["rows"] == before["rows"] == 8 and after["every_line"]["rows"] == 16
    assert after["every_line"]["log_loss"] < after["log_loss"], "a line that is nearly certain is cheap: counted in, the model would look better"
    assert "reliability" not in after["every_line"]
    assert {(m["line"], m["judged"]) for m in after["markets"]} == {(9.5, True), (16.5, False)}
    window = {"since": "2035-03-01T00:00", "until": "2035-03-02T00:00", "wait_hours": 30.0, "forecast_rows": 16}
    assert "every line it states: 16 rows" in score.render({**score.summarise(near + far), "window": window})
    assert "every line it states" not in score.render({**score.summarise(near), "window": window})


def test_a_variant_is_set_against_the_family_on_the_lines_the_comparison_always_read() -> None:
    rows_, _ = world(days=230)
    f = stated_by(rows_, Variant(AS_IS))
    assert f.rows and all(judged(r.key, r.line) for r in f.rows)
    for key in ("CORNERS_OU", "CORNERS_OU_HOME", "CORNERS_OU_AWAY"):
        assert {r.line for r in f.rows if r.key == key} == FIRST_LADDER[key], key


# -- the sheet reads a whole or a quarter line off the half lines -------------------------------------------------------------------------------

def family(win: float, *, sealed: bool = False, error: float | None = None, n: int | None = None) -> s.Estimate:
    return s.Estimate(win=win, push=0.0, win_model=win, sealed=sealed, basis="champion" if sealed else "no_champion",
                      origin=ms.FAMILY_ORIGIN, model="family-corners_ft", source="family", error=error, error_n=n)


LADDER = {("CORNERS_OU", "Over", D("8.50")): family(0.70, error=0.042, n=1683), ("CORNERS_OU", "Under", D("8.50")): family(0.30),
          ("CORNERS_OU", "Over", D("9.50")): family(0.58, error=0.037, n=1683), ("CORNERS_OU", "Under", D("9.50")): family(0.42),
          ("CORNERS_OU", "Over", D("10.50")): family(0.46, error=0.048, n=1600), ("CORNERS_OU", "Under", D("10.50")): family(0.54)}


def test_a_whole_line_wins_past_the_next_half_line_and_returns_what_lands_on_it() -> None:
    over = ms.ladder_estimate(("CORNERS_OU", "Over", D("9.00")), LADDER)
    under = ms.ladder_estimate(("CORNERS_OU", "Under", D("9.00")), LADDER)
    assert over is not None and under is not None
    assert (over.win, over.push) == pytest.approx((0.58, 0.12)), "ten or more win it; exactly nine returns the stake"
    assert (under.win, under.push) == pytest.approx((0.30, 0.12))
    assert over.win + over.push + under.win == pytest.approx(1.0)
    assert (over.source, over.sealed, over.basis, over.origin) == ("ladder", False, "no_champion", ms.FAMILY_ORIGIN)
    assert (over.error, over.error_n) == (0.042, 1683), "the larger error of its two neighbours, on the fewer figures"
    assert s.own_odds(over) == round(1 / (0.58 / 0.88), 3)


def test_a_quarter_line_is_half_the_stake_on_each_neighbour() -> None:
    over = ms.ladder_estimate(("CORNERS_OU", "Over", D("9.25")), LADDER)  # half on 9, half on 9.5
    assert over is not None and (over.win, over.push) == pytest.approx((0.58, 0.06))
    under = ms.ladder_estimate(("CORNERS_OU", "Under", D("9.75")), LADDER)  # half on 9.5 (0.42), half on 10 (0.42 wins, 0.12 returns)
    assert under is not None and (under.win, under.push) == pytest.approx((0.42, 0.06))
    assert s.RISK_FROM_MATRIX in s.risks(line=D("9.25"), price=None, estimate=over) and s.RISK_QUARTER in s.risks(
        line=D("9.25"), price=None, estimate=over)


def test_a_line_whose_neighbours_are_not_stated_has_no_figure_and_a_half_line_is_never_read_off_others() -> None:
    assert ms.ladder_estimate(("CORNERS_OU", "Over", D("8.00")), LADDER) is None, "7.5 is not stated here"
    assert ms.ladder_estimate(("CORNERS_OU", "Over", D("11.00")), LADDER) is None
    assert ms.ladder_estimate(("CORNERS_OU", "Over", D("9.50")), LADDER) is None, "a half line is the family's own figure"
    assert ms.ladder_estimate(("CORNERS_1X2", "Home", D("0.00")), LADDER) is None
    assert ms.ladder_estimate(("OU", "Over", D("3.00")), {("OU", "Over", D("2.50")): s.Estimate(
        win=0.5, push=0.0, win_model=0.5, sealed=True, basis="champion", origin=ms.FIGURE_ORIGIN, model="poisson", source="stored"),
        ("OU", "Over", D("3.50")): s.Estimate(win=0.3, push=0.0, win_model=0.3, sealed=True, basis="champion", origin=ms.FIGURE_ORIGIN,
                                               model="poisson", source="stored")}) is None, "the goals of the match come from the matrix"


def test_two_figures_sealed_apart_that_leave_less_than_nothing_on_the_line_give_no_figure() -> None:
    crossed = {**LADDER, ("CORNERS_OU", "Over", D("9.50")): family(0.72, sealed=True)}
    assert ms.ladder_estimate(("CORNERS_OU", "Over", D("9.00")), crossed) is None


def test_a_line_read_off_sealed_neighbours_is_sealed_and_one_unmeasured_neighbour_leaves_it_without_an_error() -> None:
    signed = {("CORNERS_OU_HOME", "Over", D("4.50")): family(0.55, sealed=True, error=0.023, n=1683),
              ("CORNERS_OU_HOME", "Over", D("5.50")): family(0.38, sealed=True, error=0.016, n=1683)}
    whole = ms.ladder_estimate(("CORNERS_OU_HOME", "Over", D("5.00")), signed)
    assert whole is not None and (whole.sealed, whole.basis, whole.error) == (True, "ladder", 0.023)
    mixed = {**signed, ("CORNERS_OU_HOME", "Over", D("5.50")): family(0.38)}
    half_sealed = ms.ladder_estimate(("CORNERS_OU_HOME", "Over", D("5.00")), mixed)
    assert half_sealed is not None and (half_sealed.sealed, half_sealed.error, half_sealed.error_n) == (False, None, None)
    assert half_sealed.basis == "no_champion", "the reason it is not sealed is its neighbour's, not the label of the one that is"


def test_the_models_own_figure_of_a_line_read_off_signed_neighbours_comes_from_the_models_own_ladder() -> None:
    """A signed line carries two figures: the calibrated one (``win``) and what the model said (``win_model``). Each ladder is read on its
    own: what the model said of «menos de 5» is what it left under 4.5, whatever the calibrator made of the two lines."""
    def signed(win: float, model: float) -> s.Estimate:
        return s.Estimate(win=win, push=0.0, win_model=model, sealed=True, basis="champion", origin=ms.FAMILY_ORIGIN,
                          model="family-corners_ft", source="family", error=0.02, error_n=1683)

    ladder = {("CORNERS_OU_HOME", "Over", D("4.50")): signed(0.55, 0.60), ("CORNERS_OU_HOME", "Over", D("5.50")): signed(0.38, 0.40)}
    under = ms.ladder_estimate(("CORNERS_OU_HOME", "Under", D("5.00")), ladder)
    assert under is not None and (under.win, under.push, under.win_model) == pytest.approx((0.45, 0.17, 0.40))
    over = ms.ladder_estimate(("CORNERS_OU_HOME", "Over", D("5.00")), ladder)
    assert over is not None and (over.win, over.push, over.win_model) == pytest.approx((0.38, 0.17, 0.40))
