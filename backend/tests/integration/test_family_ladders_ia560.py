"""IA-560 on a real database (the owner's sixth axis): the families state and store every half line our houses price; a pass of their
shadow decisions and the agents' package go on reading the lines they always read; and the sheet of a match reads a whole line a house
prices off the half lines the family states beside it."""

# ruff: noqa: F811  (the pytest fixture ``world`` of test_match_forecast is used by name as a parameter)
from __future__ import annotations

import dataclasses
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

import fbi.api.services.market_sheet as ms
from fbi.ai import package as mcp_package
from fbi.families import forecast
from fbi.families import rows as ladders
from fbi.familydecisions import decide as fd
from fbi.market import sheet as s
from fbi.market.judged_lines import FIRST_LADDER, judged
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import AT as SHEET_AT
from tests.integration.test_match_forecast import CUT, world  # noqa: F401
from tests.integration.test_match_forecast import World as SheetWorld

from .knowledge_world import World
from .test_families_forecast import catalogue, played, run, upcoming
from .test_familydecisions_decide import NOW
from .test_familydecisions_decide import rows as decisions
from .test_familydecisions_decide import scene as priced_scene
from .test_market_sheet_ia559 import FAMILY_SQL, HOUSES, book, by_key, quote
from .test_market_sheet_ia559 import scene as sheet_scene

pytestmark = pytest.mark.integration
D = Decimal


@pytest.fixture()
def w(db: psycopg.Connection[Any], seed: Seed) -> World:
    return World(db, seed)


@pytest.fixture(autouse=True)
def small_window(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(forecast, "MIN_DISPERSION_MATCHES", 40)


def stored_lines(db: psycopg.Connection[Any], fixture_id: int) -> dict[str, set[Decimal]]:
    out: dict[str, set[Decimal]] = defaultdict(set)
    for key, line in db.execute("SELECT DISTINCT market_key, line FROM models.match_forecasts WHERE fixture_id = %s AND version = %s",
                                (fixture_id, forecast.VERSION)).fetchall():
        out[str(key)].add(Decimal(line))
    return dict(out)


def test_a_pass_of_the_families_stores_every_half_line_and_every_set_adds_up(db: psycopg.Connection[Any], w: World) -> None:
    catalogue(db)
    played(w)
    fid = upcoming(w)
    run(db, [fid])
    stored = stored_lines(db, fid)
    assert stored["CORNERS_OU"] == {D(str(x)) for x in ladders.CORNERS_TOTAL_LINES} and len(stored["CORNERS_OU"]) == 15
    assert stored["CORNERS_OU_HOME"] == {D(str(x)) for x in ladders.CORNERS_SIDE_LINES}
    assert stored["CARDS_OU"] == {D(str(x)) for x in ladders.CARDS_TOTAL_LINES} and stored["YELLOW_OU"] == {D(str(x)) for x in ladders.YELLOW_TOTAL_LINES}
    assert stored["OU_1H"] == {D(str(x)) for x in ladders.GOALS_TOTAL_LINES}
    for key, lines in stored.items():
        assert FIRST_LADDER.get(key, lines) <= lines, key
    sums = db.execute("SELECT market_key, line, sum(p)::float8 FROM models.match_forecasts WHERE fixture_id = %s AND version = %s "
                      "AND market_key LIKE '%%\\_OU%%' GROUP BY 1, 2", (fid, forecast.VERSION)).fetchall()
    assert sums and all(total == pytest.approx(1.0, abs=1e-6) for _, _, total in sums)
    overs = [float(p) for (p,) in db.execute(
        "SELECT p FROM models.match_forecasts WHERE fixture_id = %s AND version = %s AND market_key = 'CORNERS_OU' AND selection = 'Over' "
        "ORDER BY line", (fid, forecast.VERSION)).fetchall()]
    assert overs == sorted(overs, reverse=True) and overs[0] > 0.9 > 0.1 > overs[-1], "one distribution: the ladder goes down from end to end"


def test_a_line_the_rule_does_not_read_is_not_judged_however_well_it_pays(db: psycopg.Connection[Any], w: World) -> None:
    fid, market, _ = priced_scene(db, w)  # the corners at 10.5, three books, 10 % of value: the one candidate of the pass
    market.pays(0.40, line="14.5")        # a line the family states since IA-560, priced far above what it says
    report, _ = fd.decide_families(db, at=NOW)
    assert (report.candidates, report.evaluated, report.written) == (1, 1, 1)
    [row] = decisions(db, fid)
    assert (row["market_key"], float(row["line"])) == ("CORNERS_OU", 10.5)
    loaded = fd.load_forecasts(db, at=NOW)
    assert loaded and all(judged(f.key, f.line) for f in loaded), "the pass reads what it always read"
    assert report.forecasts == len(loaded) and D("14.5") in stored_lines(db, fid)["CORNERS_OU"], "and the far line is stated all the same"


def test_the_agents_package_carries_the_lines_it_always_carried(db: psycopg.Connection[Any], w: World) -> None:
    catalogue(db)
    played(w)
    fid = upcoming(w)
    run(db, [fid])
    block = mcp_package.read_families(db, fid, at=NOW)
    carried: dict[str, set[Decimal]] = defaultdict(set)
    for m in block["markets"]:
        carried[m["market"]].add(Decimal(m["line"]))
    stored = stored_lines(db, fid)
    assert carried["CORNERS_OU"] == FIRST_LADDER["CORNERS_OU"] < stored["CORNERS_OU"]
    for key, lines in carried.items():
        assert lines == FIRST_LADDER.get(key, stored[key]), key
    assert {m["family"] for m in block["markets"]} <= set(mcp_package.FAMILY_ORDER)


def test_a_whole_line_a_house_prices_is_read_off_the_half_lines_beside_it(db: psycopg.Connection[Any], world: SheetWorld,
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    fid = sheet_scene(world, monkeypatch)  # the family's corners at 9.5: 52 % over
    for sel, p in (("Over", D("0.64")), ("Under", D("0.36"))):
        world.db.execute(FAMILY_SQL, (SHEET_AT - timedelta(hours=2), fid, "CORNERS", "CORNERS_OU", sel, D("8.5"), world.version["poisson"], CUT, p, p))
    whole = (quote(HOUSES[0], 45, "corners", "over_under", None, "Over", "9", "2.10"),
             quote(HOUSES[0], 45, "corners", "over_under", None, "Under", "9", "1.70"))
    base = book(fid)
    monkeypatch.setattr(ms, "book_in_force", lambda conn, fixture_id, **_: dataclasses.replace(base, quotes=base.quotes + whole))
    rows = by_key(ms.build(db, fid, at=SHEET_AT))
    over, under = rows[("CORNERS_OU", "Over", D("9.00"))], rows[("CORNERS_OU", "Under", D("9.00"))]
    assert over.estimate is not None and under.estimate is not None
    assert (over.estimate.win, over.estimate.push) == pytest.approx((0.52, 0.12)) and over.estimate.source == "ladder"
    assert (under.estimate.win, under.estimate.push) == pytest.approx((0.36, 0.12))
    assert over.own_odds == round(0.88 / 0.52, 3) and not over.estimate.sealed
    assert s.RISK_PUSH in over.risks and s.RISK_FROM_MATRIX in over.risks
    assert (over.verdict.klass, over.verdict.passed) == (s.WITH_DATA, frozenset({s.AVAILABLE, s.WITH_DATA}))
    half = rows[("CORNERS_OU", "Over", D("9.50"))]
    assert half.estimate is not None and half.estimate.source == "family", "a half line is the family's own figure, never read off others"
