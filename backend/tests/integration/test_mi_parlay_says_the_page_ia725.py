"""IA-725, on a real database: what Mi parlay says PrediGol gives a leg is what the page writes beside that price, and nothing else. Until then it was the
figure of the method of before: on 2 Jan 2027 the two were more than three points apart in six of every ten prices of the five markets."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any, cast

import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.contracts.intelligence.base import Probability
from fbi.api.services import explain, market_probs, reader_lines
from fbi.api.services import forecast as forecast_service
from fbi.api.services.market_status import MarketCatalogue, load_catalogue
from fbi.api.switches import READER_LINES
from fbi.market import reader_lines as rl
from fbi.userdata import records
from tests.integration.conftest import Seed
from tests.integration.test_pick_states import NOW, World, world  # noqa: F401  (``world`` is the fixture)
from tests.integration.test_reader_lines_ia571 import (
    STATED,
    Open,
    long_shots,
    quotes,
    store_families,
    store_forecast,
)

pytestmark = pytest.mark.integration
D = Decimal
CORE = {"1X2", "OU", "BTTS", "AH", "DC"}


@dataclass
class Page:
    w: World
    policy: records.MarketPolicy

    def beside(self) -> dict[tuple[str, str, Decimal], tuple[float | None, Decimal]]:
        """(key Mi parlay asks with, selection, line) -> what C-14 writes beside that price, and the price."""
        clear_cache()
        out: dict[tuple[str, str, Decimal], tuple[float | None, Decimal]] = {}
        for m in market_probs.build(self.w.db, self.w.fixtures["A"], at=NOW).markets.items:
            for s in m.selections:
                key = m.unit if m.unit in CORE and (m.period, m.subject) == ("FT", "match") else m.key
                out[(key, s.selection, D(str(s.line)))] = (s.model.value if isinstance(s.model, Probability) else None, D(str(s.best_odds)))
        return out

    def leg(self, market: str, selection: str, line: Decimal) -> dict[str, Any]:
        v = records.validate_parlay(self.w.db, [records.LegIn(self.w.fixtures["A"], market, selection, line)], at=NOW, policy=self.policy)
        return v.legs[0]


@pytest.fixture()
def page(world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> Page:  # noqa: F811
    monkeypatch.setattr(market_probs, "book_in_force", lambda conn, fixture_id, **_: long_shots(quotes(fixture_id)))
    monkeypatch.setenv("FBI_MARKET_PROBS", "1")
    monkeypatch.setenv(READER_LINES, "on")
    monkeypatch.setattr(rl, "load", Open)
    store_forecast(world, seed)
    store_families(world, seed)
    return Page(world, market_probs.parlay_policy())


def test_every_price_of_the_match_has_one_figure_on_the_page_and_in_mi_parlay(page: Page) -> None:
    told = page.beside()
    with_figure = {k for k, (p, _) in told.items() if p is not None}
    assert {k[0] for k in with_figure} >= {"1X2", "OU", "AH", "DC", "corners_over_under.FT.match", "goals_over_under.1H.match"}, sorted({k[0] for k in with_figure})
    assert len(with_figure) > 25
    figure = market_probs.beside(page.w.db, page.w.fixtures["A"], NOW)
    for (market, selection, line), (p, odds) in told.items():
        assert figure(market, selection, line, odds) == p, (market, selection, line)
    for market, selection, line in with_figure:
        assert D(page.leg(market, selection, line)["p_model"]) == D(str(round(cast(float, told[(market, selection, line)][0]), 6))), (market, selection, line)


def test_the_method_of_before_says_nothing_in_mi_parlay(page: Page) -> None:
    """The match has a prediction of it (0.50 for the home side): the page says 0.47."""
    assert page.w.db.execute("SELECT p_calibrated FROM models.predictions WHERE fixture_id = %s", (page.w.fixtures["A"],)).fetchone() == (D("0.500000"),)
    leg = page.leg("1X2", "Home", D(0))
    assert leg["p_model"] == leg["p_used"] == str(float(STATED["1X2"]["Home"])) and leg["p_fair"] == "0.430000"


def test_where_the_page_writes_no_figure_the_houses_are_used(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:
    for switch, value in ((forecast_service.USERS_SWITCH, "0"), ("FBI_MARKET_PROBS", "0")):
        with monkeypatch.context() as m:
            m.setenv(switch, value)
            leg = page.leg("1X2", "Home", D(0))
            assert (leg["p_model"], leg["p_used"]) == (None, "0.43"), switch
    monkeypatch.setattr(reader_lines, "read", lambda *a, **k: None)
    assert page.leg("1X2", "Home", D(0))["p_model"] == "0.47", "what the page states of the match needs no measured line"
    assert page.leg("OU", "Over", D("1.5"))["p_model"] is None


def test_the_sum_and_its_explanation_are_of_those_figures(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two matches: «según PrediGol» is the product of what the page writes beside each, and «¿Por qué baja…?» tells the same numbers."""
    fixtures = [page.w.fixtures["A"], page.w.fixtures["S"]]
    figures = {fixtures[0]: 0.47, fixtures[1]: 0.61}
    monkeypatch.setattr(market_probs, "parlay_policy", lambda: records.MarketPolicy(
        beside=lambda conn, fixture_id, at: lambda market, selection, line, odds: figures[fixture_id]))
    legs = [records.LegIn(f, "1X2", "Home", D(0)) for f in fixtures]
    v = records.validate_parlay(page.w.db, legs, at=NOW, policy=market_probs.parlay_policy())
    assert v.model_probability == D("0.286700") and v.fair_probability == D("0.184900")
    answer = explain.explain_slip(page.w.db, legs, at=NOW).data
    assert answer is not None
    told = [(line.params["p"], line.params["source"]) for line in answer.lines if line.say == "parlay_leg"]
    assert told == [(0.47, "model"), (0.61, "model")]


def test_the_catalogue_is_read_once_for_the_whole_parlay(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:
    read: list[int] = []

    def counted() -> MarketCatalogue:
        read.append(1)
        return load_catalogue()

    monkeypatch.setattr(market_probs, "load_catalogue", counted)
    policy = market_probs.parlay_policy()
    records.validate_parlay(page.w.db, [records.LegIn(page.w.fixtures[x], "1X2", "Home", D(0)) for x in ("A", "S")], at=NOW + timedelta(seconds=1), policy=policy)
    assert read == [1]
