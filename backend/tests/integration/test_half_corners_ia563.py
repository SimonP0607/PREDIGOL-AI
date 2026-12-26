"""IA-563 on a real database (the owner's sixth axis, step 3): the sheet of a match states the corners of each half from the ladder
the family «corners of the match» stored for it - beside the price of the one market of them our houses carry (the total of the first
half, the provider's bet 77) and without a price for the rest - and says nothing while no rule in force can grade a half. It writes
nothing."""

# ruff: noqa: F811  (the pytest fixture ``world`` of test_match_forecast is used by name as a parameter)
from __future__ import annotations

import dataclasses
import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import psycopg
import pytest
from scipy.stats import binom
from scripts import ia_half_corners as cli

import fbi.api.services.market_sheet as ms
from fbi.api.services.market_status import (
    CatalogEntry,
    Evidence,
    MarketCatalogue,
    MarketStatus,
    load_catalogue,
)
from fbi.families.fit import Dispersion, prediction
from fbi.market import half_corners, rules
from fbi.market import sheet as s
from tests.integration.test_match_forecast import AT, CUT, World, world  # noqa: F401

from .test_decision_v2_replay import writes
from .test_market_sheet_ia559 import FAMILY_SQL, HOUSES, book, by_key, quote, scene

pytestmark = pytest.mark.integration
D = Decimal
MATCH = prediction(5.6, 4.3, Dispersion(0.06, 0.09, 0.035))
"""The corners of the match as the family states them: each side's mean and the dispersions it measured."""


def corners(w: World, fid: int) -> None:
    """What the family stores of the corners of the match since IA-560: the total's ladder from 4.5 to 18.5, the model's own number
    to six decimals (newer than the one line ``scene`` stored)."""
    for n in range(4, 19):
        over = D(str(round(float(MATCH.pmf_total[n + 1:].sum()), 6)))
        if 0 < over < 1:
            for sel, p in (("Over", over), ("Under", 1 - over)):
                w.db.execute(FAMILY_SQL, (AT - timedelta(hours=1), fid, "CORNERS", "CORNERS_OU", sel, D(n) + D("0.5"),
                                          w.version["poisson"], CUT, p, p))


def catalogue() -> MarketCatalogue:
    """The catalogue once it has measured the provider's bet 77 (read since BE-144): the total corners of the first half, with its
    rule and prices and no model yet."""
    base = load_catalogue()
    entry = CatalogEntry(key="CORNERS_OU_1H", name="Total Corners (1st Half)", family="corners", period="1H", subject="match",
                         kind="over_under", bet_ids=(77,), extracted=True, rule_key="corners_1h@v2", rule_reason="ok")
    status = MarketStatus(entry, Evidence(priced_fixtures=400, books_median=4.0, fixtures_3_books=350, books_max=5, priced_finished=300,
                                          settleable=290, rule_registered=True), "necesita_datos", "sin_modelo")
    return dataclasses.replace(base, statuses={**base.statuses, "CORNERS_OU_1H": status}, by_bet={**base.by_bet, 77: "CORNERS_OU_1H"})


def with_bet_77(fid: int, monkeypatch: pytest.MonkeyPatch) -> None:
    priced = tuple(dataclasses.replace(quote(house, 77, "corners", "over_under", None, sel, "4.5", odds), period="1H")
                   for house, (over, under) in zip(HOUSES, (("1.80", "2.00"), ("1.83", "1.95"), ("1.78", "2.02")), strict=True)
                   for sel, odds in (("Over", over), ("Under", under)))
    base = book(fid)
    monkeypatch.setattr(ms, "book_in_force", lambda conn, fixture_id, **_: dataclasses.replace(base, quotes=base.quotes + priced))


def thinned_over(line: float, share: float) -> float:
    n = np.arange(MATCH.pmf_total.size)
    part = MATCH.pmf_total @ binom.pmf(n[None, :], n[:, None], share)
    return float(part[n > line].sum())


def test_the_corners_of_each_half_are_stated_priced_or_not(db: psycopg.Connection[Any], world: World,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(rules.CORNERS_BY_HALF, "on")
    fid = scene(world, monkeypatch)
    corners(world, fid)
    with_bet_77(fid, monkeypatch)
    before = writes(db)
    errors = ms.Errors({(ms.FAMILY_ORIGIN, "CORNERS_OU_1H", D("4.50")): ms.Measured(0.0384, 6338, "recorrido de la familia, sep a dic de 2026")})
    rows = by_key(ms.build(db, fid, at=AT, errors=errors, catalogue=catalogue()))
    assert writes(db) == before, "the sheet wrote nothing"

    # the one our houses price: the total of the first half
    over, under = rows[("CORNERS_OU_1H", "Over", D("4.50"))], rows[("CORNERS_OU_1H", "Under", D("4.50"))]
    assert over.price is not None and (over.price.best_odds, over.price.books, over.price.market_books) == (1.83, 3, 3)
    assert over.estimate is not None and under.estimate is not None
    assert over.estimate.win == pytest.approx(thinned_over(4.5, half_corners.FIRST_HALF_SHARE), abs=3e-4)
    assert over.estimate.win + under.estimate.win == pytest.approx(1.0) and over.estimate.push == 0.0
    assert (over.estimate.source, over.estimate.sealed, over.estimate.basis, over.estimate.origin) == ("ladder", False, "no_champion",
                                                                                                    ms.FAMILY_ORIGIN)
    assert (over.estimate.error, under.estimate.error, over.estimate.error_n) == (0.0384, 0.0384, 6338)
    assert (over.unit, over.family, over.period, over.subject, over.kind) == ("CORNERS_OU_1H", "corners", "1H", "match", "over_under")
    assert (over.state, over.state_reason, over.rule_key) == ("necesita_datos", "sin_modelo", "corners_1h@v2"), "the catalogue's, read"
    assert (over.verdict.klass, over.verdict.why, over.verdict.eligible) == (s.WITH_DATA, s.WHY_UNSEALED, False)
    assert over.own_odds == round(1 / over.estimate.win, 3) and over.min_odds is not None and over.min_odds > over.own_odds
    assert s.RISK_FROM_MATRIX in over.risks

    # the rest of its ladder, and the second half: no house, a probability and PrediGol's own odds
    other = rows[("CORNERS_OU_1H", "Over", D("5.50"))]
    assert other.price is None and other.estimate is not None and other.estimate.error is None and other.min_odds is None
    second = rows[("CORNERS_OU_2H", "Over", D("5.50"))]
    assert second.price is None and second.estimate is not None
    assert second.estimate.win == pytest.approx(thinned_over(5.5, 1 - half_corners.FIRST_HALF_SHARE), abs=3e-4)
    assert (second.state, second.state_reason, second.rule_key) == ("no_ofrecer", "sin_cuotas", "corners_2h@v2")
    assert (second.family, second.period, second.subject, second.kind) == ("corners", "2H", "match", "over_under")
    assert (second.verdict.klass, second.verdict.why) == (s.WITH_DATA, s.WHY_UNSEALED) and second.own_odds == round(1 / second.estimate.win, 3)
    assert second.estimate.win > rows[("CORNERS_OU_1H", "Over", D("5.50"))].estimate.win, "more corners after the break"  # type: ignore[union-attr]
    assert len([k for k in rows if k[0] == "CORNERS_OU_1H"]) == 16 and len([k for k in rows if k[0] == "CORNERS_OU_2H"]) == 18

    # each side's corners of a half: the family stored no ladder of a side for this match, so nothing is said of them
    assert not [k for k in rows if k[0].startswith(("CORNERS_OU_HOME_", "CORNERS_OU_AWAY_"))]
    # and the match's own lines stay the family's
    match = rows[("CORNERS_OU", "Over", D("9.50"))]
    assert match.estimate is not None and match.estimate.source == "family"


def test_nothing_is_said_of_a_half_while_no_rule_can_grade_it(db: psycopg.Connection[Any], world: World,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(rules.CORNERS_BY_HALF, raising=False)
    fid = scene(world, monkeypatch)
    corners(world, fid)
    with_bet_77(fid, monkeypatch)
    rows = by_key(ms.build(db, fid, at=AT, catalogue=catalogue()))
    over = rows[("CORNERS_OU_1H", "Over", D("4.50"))]
    assert over.price is not None and over.estimate is None and over.verdict.why == s.WHY_NO_FIGURE
    assert len([k for k in rows if k[0] == "CORNERS_OU_1H"]) == 2 and not [k for k in rows if k[0] == "CORNERS_OU_2H"]


def test_a_match_whose_corners_the_family_did_not_ladder_gets_no_half(db: psycopg.Connection[Any], world: World,
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """One stored line (what the family stated before IA-560) is not enough to read a mean and a dispersion: nothing is made up."""
    monkeypatch.setenv(rules.CORNERS_BY_HALF, "on")
    fid = scene(world, monkeypatch)
    with_bet_77(fid, monkeypatch)
    rows = by_key(ms.build(db, fid, at=AT, catalogue=catalogue()))
    assert rows[("CORNERS_OU_1H", "Over", D("4.50"))].estimate is None
    assert not [k for k in rows if k[0] == "CORNERS_OU_2H"]


def test_the_share_is_measured_again_on_the_real_tables_read_only(migrated_database: str, capsys: pytest.CaptureFixture[str]) -> None:
    """The one statement of ``scripts.ia_half_corners`` runs on the real view; with no match that has the corners of both halves it
    measures nothing, and says so."""
    assert cli.main(["measure", "--days", "30", "--json", "--dsn", migrated_database]) == cli.HOLDS
    said = json.loads(capsys.readouterr().out)
    assert (said["matches"], said["share_pct"], said["enough"], said["drift"], said["in_use_pct"]) == (0, None, False, False, 47.25)
    assert cli.main(["measure", "--dsn", "postgresql://nobody@127.0.0.1:1/none?connect_timeout=2"]) == cli.CANNOT
