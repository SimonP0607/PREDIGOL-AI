"""IA-562 on a real database (the owner's sixth axis, step 3): the sheet of a match states the Asian handicap and odd/even of a half
from what the family «goals by half» stored for it - with a price of our houses beside it or without one - and says nothing of a half
the family did not state. It writes nothing."""

# ruff: noqa: F811  (the pytest fixture ``world`` of test_match_forecast is used by name as a parameter)
from __future__ import annotations

import dataclasses
import math
from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

import fbi.api.services.market_sheet as ms
from fbi.market import sheet as s
from tests.integration.test_match_forecast import AT, CUT, World, world  # noqa: F401

from .test_decision_v2_replay import writes
from .test_market_sheet_ia559 import FAMILY_SQL, HOUSES, book, by_key, quote, scene

pytestmark = pytest.mark.integration
D = Decimal
HOME, AWAY = 0.55, 0.40
"""The mean goals of each side in the first half, as the family's stored lines say them."""


def first_half(w: World, fid: int) -> None:
    """What the family stores of each side's goals in the first half: its line 0.5 (of the ladder 0.5 to 3.5)."""
    w.db.execute("INSERT INTO market.markets (key, name, n_outcomes, has_line, is_exclusive, line_is_signed) VALUES "
                 "('OU_HOME_1H', 'Home goals 1H', 2, true, true, false), ('OU_AWAY_1H', 'Away goals 1H', 2, true, true, false) "
                 "ON CONFLICT DO NOTHING")
    for key, mean in (("OU_HOME_1H", HOME), ("OU_AWAY_1H", AWAY)):
        over = D(str(round(1 - math.exp(-mean), 6)))
        for sel, p in (("Over", over), ("Under", 1 - over)):
            w.db.execute(FAMILY_SQL, (AT - timedelta(hours=2), fid, "GOALS_HALF", key, sel, D("0.5"), w.version["poisson"], CUT, p, p))


def test_the_handicap_and_odd_or_even_of_a_half_are_stated_priced_or_not(db: psycopg.Connection[Any], world: World,
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    fid = scene(world, monkeypatch)
    first_half(world, fid)
    priced = tuple(dataclasses.replace(quote(house, 19, "goals_half", "asian_handicap", None, sel, line, odds), period="1H")
                   for house in HOUSES[:2] for sel, line, odds in (("Home", "-0.5", "2.90"), ("Away", "0.5", "1.38")))
    base = book(fid)
    monkeypatch.setattr(ms, "book_in_force", lambda conn, fixture_id, **_: dataclasses.replace(base, quotes=base.quotes + priced))
    before = writes(db)
    errors = ms.Errors({(ms.FAMILY_ORIGIN, "AH_1H", D("-0.50")): ms.Measured(0.0092, 29820, "recorrido de 12 meses")})
    rows = by_key(ms.build(db, fid, at=AT, errors=errors))
    assert writes(db) == before, "the sheet wrote nothing"

    home, away = rows[("AH_1H", "Home", D("-0.50"))], rows[("AH_1H", "Away", D("0.50"))]
    assert home.price is not None and (home.price.best_odds, home.price.books) == (2.90, 2)
    assert home.estimate is not None and away.estimate is not None
    leads = sum(math.exp(-HOME) * HOME**h / math.factorial(h) * math.exp(-AWAY) * AWAY**a / math.factorial(a)
                for h in range(12) for a in range(12) if h > a)
    assert home.estimate.win == pytest.approx(leads, abs=2e-5) and home.estimate.win + away.estimate.win == pytest.approx(1.0)
    assert (home.estimate.source, home.estimate.sealed, home.estimate.basis, home.estimate.origin) == ("ladder", False, "no_champion",
                                                                                                    ms.FAMILY_ORIGIN)
    assert (home.estimate.error, away.estimate.error) == (0.0092, 0.0092), "one market line: the home side's"
    assert home.own_odds == round(1 / home.estimate.win, 3) and home.min_odds is not None
    assert (home.verdict.klass, home.verdict.why) == (s.WITH_DATA, s.WHY_UNSEALED) and s.RISK_FROM_MATRIX in home.risks
    assert (home.unit, home.period, home.kind) == ("AH_1H", "1H", "asian_handicap")

    # without a price: the rest of the ladder and odd/even, each with its own odds
    whole = rows[("AH_1H", "Home", D("1.00"))]
    assert whole.price is None and whole.estimate is not None and whole.estimate.push > 0 and s.RISK_PUSH in whole.risks
    assert whole.own_odds == round(1 / s.decided(whole.estimate.win, whole.estimate.push), 3)  # type: ignore[operator]
    odd, even = rows[("OE_1H", "Odd", D("0.00"))], rows[("OE_1H", "Even", D("0.00"))]
    assert odd.estimate is not None and even.estimate is not None and odd.price is None
    assert odd.estimate.win == pytest.approx((1 - math.exp(-2 * (HOME + AWAY))) / 2, abs=2e-5)
    assert (odd.verdict.klass, odd.verdict.why, odd.kind, odd.period) == (s.WITH_DATA, s.WHY_UNSEALED, "odd_even", "1H")
    stated = {(u, sel) for (u, sel, _) in rows if u in ("AH_1H", "OE_1H")}
    assert stated == {("AH_1H", "Home"), ("AH_1H", "Away"), ("OE_1H", "Odd"), ("OE_1H", "Even")}
    assert len([k for k in rows if k[0] == "AH_1H"]) == 12, "from -1.5 to +1.5 for each side"

    # the second half: the family stated nothing of it for this match, so the sheet says nothing
    assert not [k for k in rows if k[0] in ("AH_2H", "OE_2H")]


def test_a_priced_handicap_of_a_half_the_family_did_not_state_stays_without_a_figure(db: psycopg.Connection[Any], world: World,
                                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    fid = scene(world, monkeypatch)
    priced = tuple(dataclasses.replace(quote(house, 19, "goals_half", "asian_handicap", None, sel, line, odds), period="1H")
                   for house in HOUSES[:2] for sel, line, odds in (("Home", "-0.5", "2.90"), ("Away", "0.5", "1.38")))
    base = book(fid)
    monkeypatch.setattr(ms, "book_in_force", lambda conn, fixture_id, **_: dataclasses.replace(base, quotes=base.quotes + priced))
    rows = by_key(ms.build(db, fid, at=AT))
    home = rows[("AH_1H", "Home", D("-0.50"))]
    assert home.price is not None and home.estimate is None and home.verdict.why == s.WHY_NO_FIGURE
    assert not [k for k in rows if k[0] == "OE_1H"], "nothing is stated of a half nobody forecast"
