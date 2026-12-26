"""One figure for the whole house (sixth axis, IA-576): the owner's sheet of a match says of every price what the page of the match tells a
reader, with the error measured for that very line - on a real database."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services import market_sheet, reader_lines
from fbi.market import reader_lines as rl
from fbi.market import sheet as s
from tests.integration.conftest import Seed
from tests.integration.test_pick_states import NOW, World, world  # noqa: F401  (``world`` is the fixture)
from tests.integration.test_reader_lines_ia571 import (  # noqa: F401  (``marks`` is the fixture)
    MEASURED,
    Read,
    marks,
    quotes,
    store_families,
    store_forecast,
)

pytestmark = pytest.mark.integration


@pytest.fixture()
def rows(world: World, seed: Seed, marks: Read, monkeypatch: pytest.MonkeyPatch) -> dict[tuple[str, str, float], s.Row]:  # noqa: F811
    store_forecast(world, seed)
    store_families(world, seed)
    monkeypatch.setattr(rl, "load", MEASURED)
    monkeypatch.setattr(market_sheet, "book_in_force", lambda conn, fixture_id, **_: quotes(fixture_id))
    return {(r.unit, r.selection, float(r.line)): r for r in market_sheet.build(world.db, world.fixtures["A"], at=NOW).rows}


def test_the_sheet_says_of_every_price_what_the_page_tells_a_reader(rows: dict[tuple[str, str, float], s.Row], marks: Read) -> None:  # noqa: F811
    page = marks()
    assert len(page) > 20
    for key, told in page.items():
        estimate = rows[key].estimate
        assert estimate is not None and estimate.sealed and estimate.p == pytest.approx(told.value, abs=1e-4), key
        assert estimate.source == "page" and estimate.basis in (market_sheet.STATED, market_sheet.MEASURED)
        assert estimate.origin == told.origin, key


def test_each_figure_carries_the_error_of_its_own_line_and_with_it_the_lowest_odds_with_value(rows: dict[tuple[str, str, float], s.Row]) -> None:
    gate = MEASURED()
    over = rows[("OU", "Over", 1.5)]
    measured = gate.error("OU", Decimal("1.50"), "Over")
    assert measured is not None and over.estimate is not None and (over.estimate.error, over.estimate.error_n) == measured
    assert over.estimate.basis == market_sheet.MEASURED and over.estimate.error_source == market_sheet.MEASUREMENT
    assert s.CALIBRATED in over.verdict.passed and over.min_odds is not None and over.min_odds > (over.own_odds or 0) > 1
    assert s.RISK_FROM_MATRIX not in over.risks and s.RISK_UNSEALED not in over.risks, "the line was scored against results, one by one"
    under = rows[("OU", "Under", 1.5)]
    assert under.estimate is not None and under.estimate.error == over.estimate.error, "the other side of the same line"


def test_a_handicap_is_measured_by_the_home_sides_line_and_a_quarter_line_by_the_two_beside_it(monkeypatch: pytest.MonkeyPatch) -> None:
    errors: dict[tuple[str, Decimal, str], tuple[float, int]] = {
        ("AH", Decimal("-1.50"), "Home"): (0.004, 4300), ("AH", Decimal("-1.00"), "Home"): (0.009, 3400), ("OU", Decimal("2.50"), "Over"): (0.002, 4300),
        ("1X2_1H", Decimal("0.00"), "Away"): (0.006, 4200), ("CS", Decimal("0.00"), "1:1"): (0.007, 4300)}
    lines: Any = reader_lines.ReaderLines(gate=rl.Gate(errors=errors), stated={}, signed={}, counts={})
    assert lines.error("AH", "Home", Decimal("-1.5")) == lines.error("AH", "Away", Decimal("1.5")) == (0.004, 4300)
    assert lines.error("AH", "Away", Decimal("1.25")) == (0.009, 3400), "the largest error and the fewest matches of its two halves"
    assert lines.error("OU", "Under", Decimal("2.5")) == (0.002, 4300) and lines.error("OU", "Under", Decimal("2.75")) is None
    assert lines.error("1X2_1H", "Away", Decimal(0)) == (0.006, 4200) and lines.error("1X2_1H", "Home", Decimal(0)) is None
    assert lines.error("CS", "1:1", Decimal(0)) == (0.007, 4300) and lines.error("CS", "2:1", Decimal(0)) is None


def test_a_line_that_did_not_pass_keeps_the_models_own_number(world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    store_forecast(world, seed)
    store_families(world, seed)
    monkeypatch.setattr(market_sheet, "book_in_force", lambda conn, fixture_id, **_: quotes(fixture_id))
    monkeypatch.setattr(rl, "load", rl.Gate)  # nothing passed
    found = {(r.unit, r.selection, float(r.line)): r for r in market_sheet.build(world.db, world.fixtures["A"], at=NOW).rows}
    told = {k: r for k, r in found.items() if r.estimate is not None and r.estimate.source == "page"}
    assert set(told) == {("1X2", x, 0.0) for x in ("Home", "Draw", "Away")} | {("OU", x, 2.5) for x in ("Over", "Under")} | {
        ("BTTS", x, 0.0) for x in ("Yes", "No")}, "what the page states as its forecast, and nothing else"
    assert all(r.estimate is not None and r.estimate.basis == market_sheet.STATED for r in told.values())
