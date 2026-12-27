"""What is told of a price that hardly ever comes in (IA-597): «less than 1 %», and «more than 99 %» of one that nearly always does.

What is held here: the saying is what was measured, over every figure of a market at an end, and nothing is told of a market where it does not hold; the
line of its own a price like that lacks is not asked for; a figure a reader is given in whole points is never told this way; half time / full time is
let through one result at a time; and the corners are read past the lines their family stores."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import pytest
from scripts import ia_reader_lines as tool
from scripts import ia_reader_lines_score as board

from fbi.api.services import forecast as forecast_service
from fbi.api.services import reader_lines as service
from fbi.families import rows
from fbi.families.fit import Dispersion, prediction
from fbi.market import reader_lines as rl
from tests.unit.test_reader_lines_ia571 import AT, CALIBRATED, Fake, corners, said, stated_of

D = Decimal
BODY: dict[str, Any] = json.loads(rl.FILE.read_text(encoding="utf-8"))
RESULTS = ("Home", "Draw", "Away")


def band(figures: int = 40_000, happened: float = 0.002, error: float = 0.0003) -> dict[str, float | int]:
    return {"figures": figures, "said": 0.002, "happened": happened, "error": error}


def gate(*units: str, ones: frozenset[tuple[str, Decimal, str]] = frozenset()) -> rl.Gate:
    return rl.Gate(ends=dict.fromkeys(units, (0.0004, 4357)), ones=ones)


# ── the saying is what was measured ──────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("bands", "matches", "ok"), [
    ((band(), band()), 4300, True), ((band(happened=0.0095), band()), 4300, False), ((band(), band(happened=0.0079, error=0.0011)), 4300, False),
    ((band(), band()), 2999, False), ((band(), band(figures=0, happened=0.0, error=1.0)), 4300, True),
    ((band(figures=0, error=1.0), band(figures=0, error=1.0)), 4300, False), ((band(figures=100, happened=0.0, error=0.01), band()), 4300, False)])
def test_less_than_one_in_a_hundred_is_told_only_where_it_holds_by_two_errors(bands: tuple[dict[str, Any], ...], matches: int, ok: bool) -> None:
    assert rl.ends_hold({"matches": matches, "bands": list(bands)}) is ok
    ends = rl.parse({"version": rl.VERSION, "lines": [], "ends": {"CS": {"matches": matches, "bands": list(bands)}}}).ends
    assert ("CS" in ends) is ok and all(n == matches and 0 <= error < 0.01 for error, n in ends.values())


def test_a_price_that_hardly_ever_comes_in_is_told_without_a_line_of_its_own() -> None:
    r = service.ReaderLines(gate=gate("CS", "OU"), stated=stated_of(CALIBRATED), signed={}, counts={})
    assert r.whole is not None
    grid = r.whole.goals.score.p
    nine, never = r.end("CS", "8:3", D(0)), r.end("CS", "11:0", D(0))
    assert nine is not None and nine.p == pytest.approx(float(grid[8, 3])) and 0 < nine.p < 0.005 and nine.as_of == AT
    assert never is not None and never.p == 0.0, "past the matrix there is nothing left to say"
    under, over = r.end("OU", "Under", D("9.5")), r.end("OU", "Over", D("9.5"))
    assert under is not None and over is not None and under.p > 0.995 and under.p + over.p == pytest.approx(1.0), "and one that nearly always does"
    assert r.end("CS", "1:1", D(0)) is None and r.end("OU", "Over", D("1.5")) is None, "a figure with whole points is given by its own line or not at all"
    assert r.end("CS_1H", "5:5", D(0)) is None, "the saying was not measured in that market"
    assert said(r, "CS", "8:3") is None and said(r, "OU", "Over", "9.5") is None, "it is told apart from the figures"
    assert r.told("CS", "8:3", D(0)) == nine and r.error("CS", "8:3", D(0)) == (0.0004, 4357) and r.error("CS", "1:1", D(0)) is None


@pytest.mark.parametrize(("p", "odds", "ok"), [(0.002, 100.0, True), (0.002, 34.0, True), (0.002, 33.0, False), (0.0034, 8.85, False), (0.002, None, True),
                                                (0.998, 1.01, True), (0.998, 1.03, True), (0.998, 1.05, False), (0.998, None, True)])
def test_the_saying_is_not_told_beside_a_price_that_says_it_does_happen(p: float, odds: float | None, ok: bool) -> None:
    assert rl.beside(p, odds) is ok


def test_the_price_of_a_bet_silences_the_saying_and_never_a_figure() -> None:
    r = service.ReaderLines(gate=gate("CS", ones=frozenset({("CS", D("0.00"), "1:1")})), stated=stated_of(CALIBRATED), signed={}, counts={})
    assert r.told("CS", "8:3", D(0), 100.0) == r.end("CS", "8:3", D(0)) is not None and r.told("CS", "8:3", D(0), 21.0) is None
    assert r.told("CS", "1:1", D(0), 1.5) == r.figure("CS", "1:1", D(0)) is not None, "a figure that was measured is given whatever the price says"


def test_nothing_is_told_of_a_match_with_no_forecast_or_of_a_bet_nobody_reads() -> None:
    r = service.ReaderLines(gate=gate("CS", "bet_999", "CORNERS_OU"), stated={}, signed={}, counts={})
    assert r.end("CS", "9:9", D(0)) is None and r.end("bet_999", "Yes", D(0)) is None and r.end("CORNERS_OU", "Over", D("22.5")) is None


def test_letting_every_line_through_changes_no_correction_and_not_the_gate_itself() -> None:
    kept = rl.load()
    every = kept.every_line()
    assert every.allows("nothing", D(3)) and every.allows_one("CS", D(0), "9:9") and not kept.allows("nothing", D(3)) and not kept.allows_one("CS", D(0), "9:9")
    assert every.shapes is kept.shapes and every.ends == kept.ends and every.home_by == kept.home_by and every.quiet == kept.quiet and every.errors is kept.errors


# ── half time / full time ────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_half_time_full_time_is_let_through_one_result_at_a_time() -> None:
    r = service.ReaderLines(gate=gate(ones=frozenset({("HTFT", D("0.00"), "Draw/Home")})), stated=stated_of(CALIBRATED), signed={}, counts={})
    assert said(r, "HTFT", "Draw/Home") and said(r, "HTFT", "Home/Home") is None and "HTFT" in rl.OPEN_UNITS
    ends = {s for u, _, s in rl.load().ones if u == "HTFT"}
    assert ends <= {f"{a}/{b}" for a in RESULTS for b in RESULTS} and len(ends) >= 8


# ── the corners past the lines the family stores ─────────────────────────────────────────────────────────────────────────────────

def test_the_corners_are_read_past_the_lines_the_family_stores() -> None:
    p = prediction(5.1, 4.4, Dispersion(0.095, 0.1, 0.021))
    passed = rl.Gate(passed=frozenset({("CORNERS_OU", D("3.50")), ("CORNERS_OU", D("19.50")), ("CORNERS_OXU", D("4.00")), ("CORNERS_OXU", D("19.00"))}))
    r = service.ReaderLines(gate=passed, stated={}, signed={}, counts=corners(p))
    assert min(rows.CORNERS_TOTAL_LINES) == 4.5 and max(rows.CORNERS_TOTAL_LINES) == 18.5
    assert set(service.BEYOND["CORNERS_OU"]).isdisjoint(D(str(x)) for x in rows.CORNERS_TOTAL_LINES)
    assert said(r, "CORNERS_OU", "Over", "3.5") == pytest.approx(float(p.pmf_total[4:].sum()), abs=1e-4)
    assert said(r, "CORNERS_OXU", "Exactly", "4") == pytest.approx(float(p.pmf_total[4]), abs=1e-4) and said(r, "CORNERS_OXU", "Under", "4")
    assert said(r, "CORNERS_OXU", "Under", "19") == pytest.approx(float(p.pmf_total[:19].sum()), abs=1e-4)
    assert said(service.ReaderLines(gate=passed, stated={}, signed={}, counts=corners(p, total=(8.5, 9.5))), "CORNERS_OU", "Over", "3.5") is None, "two lines do not say a count"


# ── the tool that measures ───────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_ends_are_counted_band_by_band_and_match_by_match() -> None:
    seen = tool.AtTheEnds()
    p = np.array([0.001, 0.004, 0.3, 0.998, 0.999, 0.001])
    y = np.array([0.0, 1.0, 1.0, 1.0, 0.0, np.nan])
    seen.add("X", p, y)
    seen.add("X", np.full(6, 0.002), np.array([0.0, 1.0, 0.0, 0.0, 0.0, 0.0]))
    seen.add("Y", np.full(6, 0.5), y)
    low, high = seen.body()["X"]["bands"]
    assert seen.body().keys() == {"X"} and seen.body()["X"]["matches"] == 6, "a market that was never at an end is not in the file"
    assert low["figures"] == 9 and low["happened"] == pytest.approx(2 / 9, abs=1e-5) and low["said"] == pytest.approx((0.001 + 0.002 + 0.001 + 6 * 0.002) / 9, abs=1e-5)
    assert high["figures"] == 1 and high["happened"] == 1.0, "a bet given back is not counted, and what is said over 99.5 is the other side's"
    assert low["error"] == pytest.approx((2 + 1) ** 0.5 / 9, abs=1e-5), "one more than what came in: nought in a hundred proves little"
    with pytest.raises(SystemExit, match="X was read on 6 matches and on 5"):
        seen.add("X", p[:5], y[:5])


def test_what_comes_in_together_counts_as_one_match() -> None:
    apart, together = tool.AtTheEnds(), tool.AtTheEnds()
    y = np.zeros((1000, 4))
    y[:4, 0] = 1.0
    apart.add("X", np.full((1000, 4), 0.002), y)
    y = np.zeros((1000, 4))
    y[0] = 1.0
    together.add("X", np.full((1000, 4), 0.002), y)
    a, t = apart.body()["X"]["bands"][0], together.body()["X"]["bands"][0]
    assert a["happened"] == t["happened"] == 0.001 and t["error"] > 1.5 * a["error"]


def test_the_file_keeps_what_happened_at_the_ends_and_the_product_tells_it_where_it_holds() -> None:
    ends = rl.load().ends
    assert set(ends) == {u for u, m in BODY["ends"].items() if rl.ends_hold(m)} and {"CS", "CS_1H", "CS_2H"} <= set(ends)
    assert max(error for error, _ in ends.values()) < 0.005 and max(ends[u][0] for u in ("CS", "CS_1H", "CS_2H")) < 0.001, "off by less than half a point, and the scores by less than a tenth"
    for unit, m in BODY["ends"].items():
        assert all(b["said"] < rl.ENDS[1] and 0 <= b["happened"] <= 1 and b["error"] > 0 for b in m["bands"]), unit
    assert BODY["ends"]["CS"]["bands"][0]["figures"] > 200_000, "every score up to ten goals a side, not only the ones with a line of their own"


def test_the_scoreboard_grades_apart_what_was_told_as_hardly_ever(monkeypatch: pytest.MonkeyPatch) -> None:
    told = gate("CS")
    asked = board.at_an_end(told)
    assert {a.unit for a in asked} == {"CS"} and {a.selection for a in asked} == set(board.SCORES) and len(asked) == 121
    monkeypatch.setattr(forecast_service, "stated_rows", lambda conn, fixture_id, at: [])
    monkeypatch.setattr(service, "read", lambda conn, fixture_id, at, stated, gate, match: service.ReaderLines(gate=gate, stated=stated_of(CALIBRATED), signed={}, counts={}))
    matches = [{"id": i, "kickoff_at": AT} for i in (1, 2)]
    goals = [{"fixture_id": 1, "goals_ft_home": 1, "goals_ft_away": 1}, {"fixture_id": 2, "goals_ft_home": 7, "goals_ft_away": 5}]
    report = board.score(Fake(matches, goals), since=AT - timedelta(days=7), until=AT, gate=told)  # type: ignore[arg-type]
    r = service.ReaderLines(gate=told, stated=stated_of(CALIBRATED), signed={}, counts={})
    hardly = [s for s in board.SCORES if r.end("CS", s, D(0)) is not None]
    assert report["lines"] == [] and report["ends"]["CS"]["graded"] == 2 * len(hardly) and 80 < len(hardly) < 121
    assert report["ends"]["CS"]["happened"] == pytest.approx(1 / (2 * len(hardly)), abs=1e-4), "a 7:5 came in, once, among every score that hardly ever does"
    assert "menos del 1 %" in board.table(report) and "CS" in board.table(report)
