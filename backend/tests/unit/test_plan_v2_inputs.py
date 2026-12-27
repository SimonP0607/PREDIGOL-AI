"""RP-7.1, second stretch: what the plan of six questions is made from (``fbi.chronicle.plan_v2_inputs``), the parts that are pure - the focus
by its explicit mode, the price by the very rules of the prices board, the coverage as the register holds it - and what the module may read."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fbi.ai import coverage_registry
from fbi.api.services import market_probs
from fbi.chronicle import inputs as v1_inputs
from fbi.chronicle import plan as v1
from fbi.chronicle import plan_v2
from fbi.chronicle import plan_v2_inputs as inputs
from fbi.forecasting import figure_base
from fbi.forecasting import single_figure as sf
from fbi.forecasting.market_view import CALIBRATED
from fbi.market import in_force, price_glossary
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from fbi.stats import reading
from tests import reader_odds_cases

AT = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
SRC = Path(inputs.__file__)


# ── the focus ───────────────────────────────────────────────────────────────────────────────────────────

def fig(sel: str, p: float, *, market: str = "1X2", line: str = "0", base: str = figure_base.CALIBRATED_WITH_MARKET) -> sf.Figure:
    return sf.Figure(7, market, sel, sf.line_of(line), p, 0.0, None, None, round(p - 0.05, 2), "poisson", 3, AT, CALIBRATED, "champion", 9, AT,
                     sf.SOURCE_STORED, "seal", base=figure_base.Base(base))  # the model's own number is another: it is never the one told


def figures(*figs: sf.Figure) -> sf.FigureSet:
    return sf.FigureSet(7, {f.key: f for f in figs})


RESULT = (fig("Home", 0.31), fig("Draw", 0.27), fig("Away", 0.42))


def test_the_likeliest_result_is_the_outcome_the_single_figure_gives_most_to() -> None:
    best = inputs.likeliest(figures(*RESULT, fig("Over", 0.9, market="OU", line="2.5")))
    assert best is not None and (best.market_key, best.selection, best.p) == ("1X2", "Away", 0.42), "never a selection of another market"
    assert inputs.likeliest(None) is None and inputs.likeliest(figures()) is None
    assert inputs.likeliest(figures(*RESULT[:2])) is None, "without the three outcomes there is no «likeliest»"
    assert inputs.likeliest(figures(fig("Over", 0.9, market="OU", line="2.5"))) is None


def test_a_tie_goes_to_the_written_order_whatever_order_the_figures_come_in() -> None:
    assert inputs.OUTCOMES == ("Home", "Draw", "Away") and inputs.RESULT == "1X2"
    tied = (fig("Away", 0.4), fig("Draw", 0.2), fig("Home", 0.4))
    for order in (tied, tied[::-1], (tied[1], tied[0], tied[2])):
        best = inputs.likeliest(figures(*order))
        assert best is not None and best.selection == "Home"
    draw = inputs.likeliest(figures(fig("Home", 0.3), fig("Draw", 0.35), fig("Away", 0.35)))
    assert draw is not None and draw.selection == "Draw"


def test_the_focus_is_chosen_by_an_explicit_mode_that_the_plan_keeps() -> None:
    held = figures(*RESULT, fig("Over", 0.61, market="OU", line="2.5", base=figure_base.CALIBRATED_NO_MARKET))
    assert inputs.focus_of(held, mode=inputs.FOCUS_NONE) == (None, None)
    focus, why = inputs.focus_of(held, mode=inputs.FOCUS_LIKELIEST)
    assert why is None and focus == plan_v2.Focus("1X2", "Away", 0.0, 0.42, "calibrated_with_market", RESULT[2].reading_id, "resultado_mas_probable")
    assert focus is not None and focus.stated is True
    asked, why = inputs.focus_of(held, mode=inputs.FOCUS_ASKED, asked=inputs.Asked("OU", "Over", 2.5))
    assert why is None and asked is not None
    assert (asked.market, asked.selection, asked.line, asked.p, asked.base, asked.chosen_by) == ("OU", "Over", 2.5, 0.61, "calibrated_no_market", "pedida")
    assert inputs.FOCUS_MODES == ("ninguna", "resultado_mas_probable", "pedida")


def test_without_a_figure_the_likeliest_has_no_focus_and_a_selection_asked_for_has_no_figure() -> None:
    for nothing in (None, figures(), figures(*RESULT[:2])):
        assert inputs.focus_of(nothing, mode=inputs.FOCUS_LIKELIEST) == (None, inputs.NO_FIGURE)
    asked, why = inputs.focus_of(figures(*RESULT), mode=inputs.FOCUS_ASKED, asked=inputs.Asked("OU", "Over", 3.5))
    assert why == inputs.NO_FIGURE == "sin_cifra"
    assert asked == plan_v2.Focus("OU", "Over", 3.5, None, None, None, "pedida") and asked is not None and asked.stated is False
    assert inputs.focus_of(None, mode=inputs.FOCUS_ASKED, asked=inputs.Asked("1X2", "Home")) == (plan_v2.Focus("1X2", "Home", 0.0, chosen_by="pedida"),
                                                                                              inputs.NO_FIGURE)


def test_the_models_raw_number_is_carried_as_raw_so_the_plan_never_states_it() -> None:
    raw = tuple(fig(f.selection, f.p, base=figure_base.RAW) for f in RESULT)
    focus, _why = inputs.focus_of(figures(*raw), mode=inputs.FOCUS_LIKELIEST)
    assert focus is not None and focus.base == plan_v2.RAW == figure_base.RAW and focus.p == 0.42 and focus.stated is False
    assert set(plan_v2.BASES) == set(figure_base.STATED), "the bases the plan knows are the ones the single figure can have"


def test_a_mode_that_is_not_one_of_the_three_or_a_selection_not_given_is_an_error() -> None:
    with pytest.raises(ValueError, match="mode"):
        inputs.focus_of(figures(*RESULT), mode="la_de_mas_valor")
    with pytest.raises(ValueError, match="asked"):
        inputs.focus_of(figures(*RESULT), mode=inputs.FOCUS_ASKED)
    with pytest.raises(ValueError, match="mode"):
        inputs.load(None, 7, at=AT, focus="la_de_mas_valor")  # type: ignore[arg-type]  # refused before anything is read


# ── the price ───────────────────────────────────────────────────────────────────────────────────────────

ODDS = {1: ("2.00", "3.50", "4.00"), 2: ("2.10", "3.40", "3.80"), 3: ("1.95", "3.60", "4.20")}
"""Three houses on the result: home, draw, away."""
HOME = plan_v2.Focus("1X2", "Home", 0.0, 0.5, "calibrated_with_market", "r")
OVER = plan_v2.Focus("OU", "Over", 2.5, 0.6, "calibrated_with_market", "r")


def quote(house: int, sel: str, odds: str, *, market: str = "1X2", kind: str = "1x2", bet: int = 1, line: str = "0", period: str = "FT",
          subject: str = "match", since: datetime = AT - timedelta(minutes=40), seen: datetime = AT - timedelta(minutes=5)) -> CurrentQuote:
    return CurrentQuote(bookmaker_id=house, bookmaker=f"Casa {house}", bet_id=bet, family="result", period=period, subject=subject, kind=kind,
                        has_line=line != "0", market_key=market, provider_name="Match Winner", selection=sel, line=Decimal(line),
                        odds=Decimal(odds), captured_at=seen, since=since)


def result(houses: tuple[int, ...] = (1, 2, 3), **kw: Any) -> list[CurrentQuote]:
    return [quote(h, sel, ODDS[h][n], **kw) for h in houses for n, sel in enumerate(inputs.OUTCOMES)]


def book(*quotes: CurrentQuote) -> CurrentBook:
    return CurrentBook(fixture_id=7, kickoff_at=AT + timedelta(hours=6), in_force=None, quotes=tuple(quotes))  # type: ignore[arg-type]


def without_margin(odds: tuple[str, ...], n: int) -> float:
    """One outcome of a house's whole line without its margin, by Shin's definition solved by hand (IA-573)."""
    return reader_odds_cases.without_margin({i: 1 / float(o) for i, o in enumerate(odds)}, 1.0)[n]


def normalised(houses: tuple[int, ...], n: int) -> float:
    """The consensus of an outcome by hand: the mean over the houses of each house's price without its margin."""
    return sum(without_margin(ODDS[h], n) for h in houses) / len(houses)


def test_the_price_is_the_consensus_of_the_houses_without_margin_with_its_fair_odds_its_houses_and_its_age() -> None:
    price, why = inputs.price_of(book(*result()), HOME, at=AT)
    assert why is None and price is not None
    value = normalised((1, 2, 3), 0)
    assert price.consensus == round(value, 4) == 0.4842 and price.books == 3 and price.fair_odds == round(1 / value, 3) == 2.065
    assert (price.as_of, price.age_minutes) == (AT - timedelta(minutes=40), 40)
    assert (price.best_odds, price.bookmaker) == (2.1, "Casa 2"), "the best price in force and the house that gives it"
    away, _ = inputs.price_of(book(*result()), plan_v2.Focus("1X2", "Away"), at=AT)
    assert away is not None and away.consensus == round(normalised((1, 2, 3), 2), 4) and (away.best_odds, away.bookmaker) == (4.2, "Casa 3")


def test_it_is_the_reference_the_prices_board_states() -> None:
    rows = result()
    for n, sel in enumerate(inputs.OUTCOMES):
        price, _ = inputs.price_of(book(*rows), plan_v2.Focus("1X2", sel), at=AT)
        board = market_probs._implied(in_force.implied(rows)[(sel, Decimal(0))], AT)
        assert price is not None and (price.consensus, price.books, price.as_of, price.fair_odds, price.age_minutes) == (
            board.value, board.books, board.as_of, board.fair_odds, board.age_minutes), sel
        assert price.consensus == round(normalised((1, 2, 3), n), 4)
    two, _ = inputs.price_of(book(*result((1, 2))), HOME, at=AT)
    assert two is not None and two.fair_odds == market_probs._implied(in_force.implied(result((1, 2)))[("Home", Decimal(0))], AT).fair_odds is None


def test_two_houses_give_a_consensus_and_never_fair_odds() -> None:
    assert price_glossary.FAIR_PRICE_HOUSES == plan_v2.MIN_BOOKS == 3
    price, why = inputs.price_of(book(*result((1, 2))), HOME, at=AT)
    assert why is None and price is not None and (price.books, price.fair_odds) == (2, None) and price.consensus == round(normalised((1, 2), 0), 4)
    one, _ = inputs.price_of(book(*result((3,))), HOME, at=AT)
    assert one is not None and (one.books, one.fair_odds) == (1, None)


def test_a_house_that_does_not_price_every_outcome_is_left_out_of_the_consensus_as_on_the_board() -> None:
    partial = [*result((1, 2, 3)), quote(4, "Home", "2.50")]  # a fourth house prices the home win only
    price, _ = inputs.price_of(book(*partial), HOME, at=AT)
    assert price is not None and price.books == 3 and price.consensus == round(normalised((1, 2, 3), 0), 4)
    assert (price.best_odds, price.bookmaker) == (2.5, "Casa 4"), "its price is still the best one in force"


def test_the_best_price_of_two_equal_ones_is_the_lower_houses_as_on_the_board() -> None:
    rows = [*result((1, 2)), quote(9, "Home", "2.10"), quote(9, "Draw", "3.40"), quote(9, "Away", "3.80")]
    price, _ = inputs.price_of(book(*rows), HOME, at=AT)
    assert price is not None and (price.best_odds, price.bookmaker) == (2.1, "Casa 2")


def test_only_the_markets_own_full_time_prices_at_the_focus_line_make_the_reference() -> None:
    noise = [*result(period="1H"), *result(subject="home"), *result(market="DNB"), *result(market=None)]
    assert inputs.price_of(book(*noise), HOME, at=AT) == (None, inputs.NOT_PRICED)
    totals = [quote(h, sel, o, market="OU", kind="over_under", bet=5, line=line) for h in (1, 2, 3)
              for line, pair in (("2.5", ("1.90", "1.95")), ("3.5", ("3.10", "1.36"))) for sel, o in zip(("Over", "Under"), pair, strict=True)]
    price, _ = inputs.price_of(book(*totals, *result()), OVER, at=AT)
    assert price is not None and price.books == 3 and price.consensus == round(without_margin(("1.90", "1.95"), 0), 4) and price.best_odds == 1.9
    assert inputs.price_of(book(*totals), plan_v2.Focus("OU", "Over", 4.5), at=AT) == (None, inputs.NOT_PRICED), "a line no house prices"
    assert inputs.price_of(book(*totals), plan_v2.Focus("OU", "Exact", 2.5), at=AT) == (None, inputs.NOT_PRICED)
    assert inputs.price_of(book(*totals), HOME, at=AT) == (None, inputs.NOT_PRICED) == (None, "seleccion_sin_precio")


def test_without_prices_in_force_there_is_no_reference_and_it_says_so() -> None:
    assert inputs.price_of(None, HOME, at=AT) == (None, inputs.NO_PRICES) == (None, "sin_precios")
    assert inputs.price_of(book(), HOME, at=AT) == (None, inputs.NO_PRICES)


def test_a_price_that_came_into_force_after_the_plans_moment_is_not_read() -> None:
    late = [*result((1, 2)), *result((3,), since=AT + timedelta(seconds=1))]
    assert inputs.price_of(book(*late), HOME, at=AT) == (None, inputs.PRICE_AFTER) == (None, "precio_posterior_al_plan")
    on_time = [*result((1, 2)), *result((3,), since=AT)]
    price, why = inputs.price_of(book(*on_time), HOME, at=AT)
    assert why is None and price is not None and (price.as_of, price.age_minutes, price.books) == (AT, 0, 3)
    seen_later = result(seen=AT + timedelta(hours=1))  # in force since before the moment and still seen after it: it was the price then
    still, why = inputs.price_of(book(*seen_later), HOME, at=AT)
    assert why is None and still is not None and still.age_minutes == 40
    assert inputs.price_of(book(*late), HOME, at=AT + timedelta(minutes=1))[1] is None, "a minute later it is in force"


def test_the_age_is_whole_minutes_since_the_newest_price_of_the_consensus() -> None:
    rows = [*result((1, 2), since=AT - timedelta(hours=5)), *result((3,), since=AT - timedelta(minutes=181, seconds=59))]
    price, _ = inputs.price_of(book(*rows), HOME, at=AT)
    assert price is not None and (price.as_of, price.age_minutes) == (AT - timedelta(minutes=181, seconds=59), 181)
    assert price.age_minutes == plan_v2.MAX_PRICE_AGE_MINUTES + 1, "and an old reference is still read: the plan says how old"


# ── the coverage ────────────────────────────────────────────────────────────────────────────────────────

def held(*, searched: bool, passes: tuple[str, ...] = ("first", "pre"), facts: dict[str, int] | None = None) -> coverage_registry.Match:
    return coverage_registry.Match(fixture_id=7, level="A", kickoff_at=AT + timedelta(hours=6), searched=searched,
                                   searched_at=AT - timedelta(hours=2) if searched else None, searches=3 if searched else 0,
                                   sources_read=4 if searched else 0, facts=facts or {}, reasons=() if searched else ("sin_cupo",), passes=passes)


def test_the_coverage_is_what_the_register_holds_and_no_row_is_no_record() -> None:
    assert inputs.coverage_of(None) is None and plan_v2.coverage_of(inputs.coverage_of(None)) == plan_v2.NO_RECORD
    searched = inputs.coverage_of(held(searched=True, facts={"injury": 2, "lineup": 1}))
    assert searched == plan_v2.CoverageIn(True, AT - timedelta(hours=2), 2, 3) and plan_v2.coverage_of(searched) == plan_v2.COVERED
    not_searched = inputs.coverage_of(held(searched=False, passes=("none",)))
    assert not_searched == plan_v2.CoverageIn(False, None, 1, 0) and plan_v2.coverage_of(not_searched) == plan_v2.NOT_COVERED


# ── the readings, each asked of its owner ───────────────────────────────────────────────────────────────

def test_the_two_documents_of_each_side_are_the_season_and_the_season_at_its_venue_as_of_the_plans_moment(
        monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[dict[str, Any]] = []

    def read(conn: object, **kw: Any) -> reading.Document:
        asked.append(kw)
        return reading.Document("no_document", kw["kind"], kw["entity_id"], kw["competition_season_id"], kw["scope"], kw["context"])
    monkeypatch.setattr(reading, "read", read)
    stats, documents = inputs.stats_of(object(), competition_season_id=41, home_id=11, away_id=22, at=AT)  # type: ignore[arg-type]
    assert [(a["entity_id"], a["scope"], a["context"]) for a in asked] == [(11, "season", "all"), (11, "season", "home"), (22, "season", "all"),
                                                                           (22, "season", "away")]
    assert all(a["kind"] == "team" and a["competition_season_id"] == 41 and a["as_of"] == AT and set(a) == {
        "kind", "entity_id", "competition_season_id", "scope", "context", "as_of"} for a in asked), "every figure of the document, cut at the moment"
    assert stats == () and documents == {name: {"status": "no_document", "document_id": None, "facts": 0, "left_out": 1}
                                         for name in ("home:all", "home:home", "away:all", "away:away")}


class Conn:
    """A connection that answers the one statement of the loader with a row (or none) and records it."""

    def __init__(self, row: dict[str, Any] | None) -> None:
        self.row, self.asked = row, []  # type: ignore[var-annotated]

    def cursor(self, **_kw: Any) -> Conn:
        return self

    def __enter__(self) -> Conn:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def execute(self, sql: str, params: dict[str, Any]) -> None:
        self.asked.append((sql, params))

    def fetchone(self) -> dict[str, Any] | None:
        return self.row


ROW = {"id": 7, "kickoff_at": AT + timedelta(hours=6), "competition_season_id": 41, "home_team_id": 11, "away_team_id": 22,
       "home_name": "Getafe", "away_name": "Osasuna", "competition": "LaLiga"}


@pytest.fixture
def seams(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[Any]]:
    """Every reader the loader asks, replaced by one that records what it was asked."""
    calls: dict[str, list[Any]] = {"context": [], "stats": [], "figures": [], "book": [], "coverage": []}
    context = v1.build(v1.PlanInput(7, AT, "Getafe", "Osasuna", "LaLiga"))

    def context_of(conn: object, fixture: Any, *, at: datetime) -> tuple[v1.ContentPlan, str]:
        calls["context"].append((dict(fixture), at))
        return context, inputs.NO_PACKET

    def stats_of(conn: object, **kw: Any) -> tuple[tuple[Any, ...], dict[str, Any]]:
        calls["stats"].append(kw)
        return (), {"home:all": {"status": "no_document", "document_id": None, "facts": 0, "left_out": 1}}

    def figures_of(conn: object, fixture_id: int, *, at: datetime) -> sf.FigureSet:
        calls["figures"].append((fixture_id, at))
        return figures(*RESULT)

    def the_book(conn: object, fixture_id: int) -> CurrentBook:
        calls["book"].append(fixture_id)
        return book(*result())

    def of_fixture(conn: object, *, fixture_id: int, at: datetime) -> coverage_registry.Match:
        calls["coverage"].append((fixture_id, at))
        return held(searched=True, facts={"injury": 1})
    monkeypatch.setattr(inputs, "context_of", context_of)
    monkeypatch.setattr(inputs, "stats_of", stats_of)
    monkeypatch.setattr(inputs, "figures_of", figures_of)
    monkeypatch.setattr(in_force, "book", the_book)
    monkeypatch.setattr(coverage_registry, "of_fixture", of_fixture)
    return calls


def test_the_loader_asks_each_owner_about_this_match_at_this_moment(seams: dict[str, list[Any]]) -> None:
    conn = Conn(ROW)
    got = inputs.load(conn, 7, at=AT)  # type: ignore[arg-type]
    assert got is not None and conn.asked == [(inputs.FIXTURE_SQL, {"f": 7})]
    assert seams["context"] == [(ROW, AT)] and seams["figures"] == [(7, AT)] and seams["book"] == [7] and seams["coverage"] == [(7, AT)]
    assert seams["stats"] == [{"competition_season_id": 41, "home_id": 11, "away_id": 22, "at": AT}]
    i = got.input
    assert (i.home_team_id, i.away_team_id, i.stats, i.decision) == (11, 22, (), None), "home is home, away is away, and no decision"
    assert i.focus is not None and (i.focus.selection, i.focus.chosen_by) == ("Away", "resultado_mas_probable")
    assert i.price is not None and i.price.consensus == round(normalised((1, 2, 3), 2), 4), "the price of the focus, not of another selection"
    assert i.price.age_minutes == 40, "its age at the plan's moment, not at the kick-off"
    assert i.coverage == plan_v2.CoverageIn(True, AT - timedelta(hours=2), 2, 1)
    assert got.notes == {"version": "plan-v2-inputs-v1", "context": "no_packet", "focus": {"mode": "resultado_mas_probable", "missing": None},
                         "price": None, "coverage": 2,
                         "documents": {"home:all": {"status": "no_document", "document_id": None, "facts": 0, "left_out": 1}}}
    plan = plan_v2.build(i)
    assert plan.coverage == plan_v2.COVERED and plan.answer("que_precio_existe").abstention is None and plan.answer("que_conclusion").block["state"] == "informativo"


def test_without_a_focus_no_figure_and_no_price_are_asked_for(seams: dict[str, list[Any]]) -> None:
    got = inputs.load(Conn(ROW), 7, at=AT, focus=inputs.FOCUS_NONE)  # type: ignore[arg-type]
    assert got is not None and seams["figures"] == [] and seams["book"] == [] and got.input.focus is None and got.input.price is None
    assert got.notes["focus"] == {"mode": "ninguna", "missing": None} and got.notes["price"] is None and seams["coverage"] == [(7, AT)]
    asked = inputs.load(Conn(ROW), 7, at=AT, focus=inputs.FOCUS_ASKED, asked=inputs.Asked("1X2", "Draw"))  # type: ignore[arg-type]
    assert asked is not None and asked.input.focus is not None and (asked.input.focus.selection, asked.input.focus.p) == ("Draw", 0.27)
    assert asked.input.price is not None and asked.input.price.consensus == round(normalised((1, 2, 3), 1), 4)


def test_what_is_missing_is_noted_with_its_reason(seams: dict[str, list[Any]], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(in_force, "book", lambda conn, fixture_id: None)
    unpriced = inputs.load(Conn(ROW), 7, at=AT)  # type: ignore[arg-type]
    assert unpriced is not None and unpriced.input.price is None and unpriced.notes["price"] == inputs.NO_PRICES
    assert unpriced.notes["focus"] == {"mode": "resultado_mas_probable", "missing": None}
    monkeypatch.setattr(inputs, "figures_of", lambda conn, fixture_id, at: None)
    monkeypatch.setattr(coverage_registry, "of_fixture", lambda conn, fixture_id, at: None)
    bare = inputs.load(Conn(ROW), 7, at=AT)  # type: ignore[arg-type]
    assert bare is not None and (bare.input.focus, bare.input.price, bare.input.coverage) == (None, None, None)
    assert bare.notes["focus"] == {"mode": "resultado_mas_probable", "missing": "sin_cifra"} and bare.notes["price"] is None
    assert bare.notes["coverage"] == 0 and plan_v2.build(bare.input).coverage == plan_v2.NO_RECORD


def test_a_match_that_does_not_exist_is_asked_nothing_else(seams: dict[str, list[Any]]) -> None:
    assert inputs.load(Conn(None), 7, at=AT) is None  # type: ignore[arg-type]
    assert seams == {"context": [], "stats": [], "figures": [], "book": [], "coverage": []}


def test_the_context_is_the_first_plan_without_figures_or_sheet_and_without_a_packet_it_is_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[dict[str, Any]] = []
    full = v1.PlanInput(7, AT, "Getafe CF", "CA Osasuna", "LaLiga EA Sports", 11, 22, packet_id=70, data_at=AT - timedelta(hours=2), thin=False)

    def plan_input(conn: object, fixture_id: int, **kw: Any) -> v1.PlanInput | str:
        asked.append({"fixture_id": fixture_id, **kw})
        return full if fixture_id == 7 else "no_packet"
    monkeypatch.setattr(v1_inputs, "plan_input", plan_input)
    context, source = inputs.context_of(object(), ROW, at=AT)  # type: ignore[arg-type]
    assert asked == [{"fixture_id": 7, "at": AT, "figures": False, "sheet": False}] and source == inputs.WITH_PACKET == "paquete"
    assert context == v1.build(full) and (context.home, context.packet_id) == ("Getafe CF", 70), "the names the packet gives"
    bare, why = inputs.context_of(object(), ROW | {"id": 8}, at=AT)  # type: ignore[arg-type]
    assert why == "no_packet" and (bare.fixture_id, bare.at, bare.home, bare.away, bare.competition) == (8, AT, "Getafe", "Osasuna", "LaLiga")
    assert bare.facts == () and bare.packet_id is None and bare.abstention is not None, "a match nothing is known of: it has no fact"


# ── what the module is ──────────────────────────────────────────────────────────────────────────────────

def test_it_only_reads_and_what_it_reads_is_each_owners_reader() -> None:
    text = SRC.read_text(encoding="utf-8")
    assert inputs.FIXTURE_SQL.lstrip().upper().startswith("SELECT") and text.count(".execute(") == 1, "its one statement of its own"
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|TRUNCATE|ALTER|DROP|CREATE)\b", inputs.FIXTURE_SQL.upper()) and "commit" not in text
    imports = sorted(set(re.findall(r"^\s*(?:from|import)\s+(fbi[\w.]*)", text, flags=re.M)))
    assert imports == ["fbi.ai", "fbi.api.services.match_intelligence", "fbi.chronicle", "fbi.forecasting.single_figure", "fbi.market",
                       "fbi.market.price_glossary", "fbi.odds.quote_current", "fbi.statmath", "fbi.stats"]
    names = set(re.findall(r"^from fbi\.(?:ai|stats|market|chronicle|statmath) import (\w+)", text, flags=re.M))
    assert names == {"coverage_registry", "facts", "reading", "in_force", "inputs", "plan", "plan_v2", "formulas"}, "readers, never an engine"
    assert not re.search(r"datetime\.now|os\.environ|anthropic|decision|picks", text.split('"""', 2)[2]), "no clock, no switch, no model, no decision"
    assert (inputs.SCOPE, inputs.ALL) == ("season", "all"), "the two documents of a side: the season, and the season at its venue"


def test_the_loaded_input_has_no_decision_the_reading_is_informative() -> None:
    code = SRC.read_text(encoding="utf-8")
    assert "coverage_of(held), None), notes)" in code, "the decision handed to the plan is always None"
    assert plan_v2.state_of(None) == "informativo"
