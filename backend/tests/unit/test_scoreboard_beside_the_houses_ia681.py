"""The weekly scoreboard of the page beside the houses (IA-681, the owner's sixth axis: «lo que dijimos, lo que ocurrió y lo que decían las casas»). Pure but for the two reads of the
scoreboard, which are given."""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from scripts import ia_reader_lines_score as board

from fbi.api.services import forecast as forecast_service
from fbi.api.services import reader_lines as service
from fbi.families import versus
from fbi.market import reader_lines as rl
from tests.unit.test_reader_lines_ia571 import AT, CALIBRATED, Fake, gate_of, stated_of

D = Decimal
HALF = D("0.5")


def fair(*rows: tuple[int, str, Decimal, str, float, int]) -> dict[versus.FairKey, tuple[float, int]]:
    return {(board.CLOSE, fixture, unit, line, selection): (p, books) for fixture, unit, line, selection, p, books in rows}


def test_the_page_and_the_houses_are_set_side_by_side_on_the_same_selections() -> None:
    kept = [board.Said(1, "OU_1H", HALF, "Over", 0.70, 1), board.Said(2, "OU_1H", HALF, "Over", 0.60, 0), board.Said(1, "CORNERS_OU", D("9.5"), "Over", 0.55, 1)]
    told = board.against(kept, fair((1, "OU_1H", HALF, "Over", 0.60, 5), (2, "OU_1H", HALF, "Over", 0.70, 3), (1, "CORNERS_OU", D("9.5"), "Over", 0.50, 4)))
    half = told["markets"]["OU_1H"]
    assert (half["graded"], half["matches"], half["said"], half["houses"], half["happened"], half["books"]) == (2, 2, 0.65, 0.65, 0.5, 4.0)
    assert half["loss"] < half["houses_loss"] and half["nearer"] == pytest.approx(half["houses_loss"] - half["loss"], abs=2e-5), "more to what happened and less to what did not"
    assert told["all"]["graded"] == 3 and told["all"]["matches"] == 2 and set(told["markets"]) == {"OU_1H", "CORNERS_OU"}


@pytest.mark.parametrize(("line", "books", "moment"), [(HALF, 2, board.CLOSE), (HALF, 5, "h24"), (D(1), 5, board.CLOSE), (D("1.25"), 5, board.CLOSE)])
def test_two_houses_a_price_of_another_moment_and_a_line_that_gives_money_back_are_not_compared(line: Decimal, books: int, moment: str) -> None:
    found = {(moment, 1, "OU_1H", line, "Over"): (0.6, books)}
    assert board.against([board.Said(1, "OU_1H", line, "Over", 0.7, 1)], found) == {"all": None, "markets": {}}


def test_the_bands_say_whether_what_was_told_comes_in_as_often_as_it_was_told() -> None:
    kept = [board.Said(m, "1X2_1H", D(0), s, p, won) for m, first in ((1, "Home"), (2, "Away")) for s, p in (("Home", 0.31), ("Draw", 0.44), ("Away", 0.25)) for won in (int(s == first),)]
    kept += [board.Said(3, "OU", D("0.5"), "Over", 1.0, 1), board.Said(3, "OU", D("1.5"), "Over", 0.97, 0)]
    bands = {b["from"]: b for b in board.by_band(kept)}
    assert [*bands] == [0.2, 0.3, 0.4, 0.9], "only the tenths something was told in, and a hundred per cent with the last"
    assert (bands[0.3]["graded"], bands[0.3]["matches"], bands[0.3]["said"], bands[0.3]["happened"]) == (2, 2, 0.31, 0.5)
    assert (bands[0.4]["happened"], bands[0.4]["distance"]) == (0.0, 0.44)
    assert bands[0.9]["matches"] == 1 and bands[0.9]["error"] == pytest.approx(math.sqrt(0.97 * 0.03) / 2, abs=1e-4), "one match has no error of its own: at least that of chance"
    assert sum(b["graded"] for b in bands.values()) == len(kept) and board.by_band([]) == []


def test_every_figure_is_handed_over_with_what_the_houses_said_of_it() -> None:
    kept = [board.Said(1, "OU_1H", HALF, "Over", 0.7012345, 1), board.Said(2, "CS", D(0), "1:1", 0.12, 0)]
    assert list(board.figures(kept, fair((1, "OU_1H", HALF, "Over", 0.6, 5)))) == [[1, "OU_1H", 0.5, "Over", 0.70123, 1, 0.6, 5], [2, "CS", 0.0, "1:1", 0.12, 0, None, 0]]


def test_the_scoreboard_asks_the_houses_only_when_it_is_told_to(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = gate_of(("OU_1H", 0.5, True, {"Over": (0, 1)}), ("DC", 0, True, dict.fromkeys(("1X", "12", "X2"), (0, 1))))
    matches = [{"id": i, "kickoff_at": AT} for i in (1, 2)]
    goals = [{"fixture_id": i, "goals_1h_home": 1, "goals_1h_away": 0, "goals_ft_home": 1, "goals_ft_away": 1} for i in (1, 2)]
    monkeypatch.setattr(forecast_service, "stated_rows", lambda conn, fixture_id, at: [])
    monkeypatch.setattr(service, "read", lambda conn, fixture_id, at, stated, gate, match: service.ReaderLines(gate=gate, stated=stated_of(CALIBRATED), signed={}, counts={}))
    asked: list[Mapping[str, Any]] = []

    def prices(conn: object, **how: Any) -> tuple[dict[versus.FairKey, tuple[float, int]], dict[versus.FairKey, tuple[float, int]]]:
        asked.append(how)
        return fair(*((i, "OU_1H", HALF, "Over", 0.55, 6) for i in (1, 2))), {}

    monkeypatch.setattr(versus, "read_prices", prices)
    how: dict[str, Any] = {"since": AT - timedelta(days=7), "until": AT, "gate": gate}
    plain = board.score(Fake(matches, goals), **how)  # type: ignore[arg-type]
    assert "houses" not in plain and asked == []
    beside = board.score(Fake(matches, goals), houses=True, **how)  # type: ignore[arg-type]
    assert {k: v for k, v in beside.items() if k != "houses"} == plain, "nothing else of it moves"
    assert asked == [{"fixtures": {1, 2}, "keys": ["OU_1H"], "since": how["since"]}], "a double chance has no fair price of its own"
    assert beside["houses"]["markets"]["OU_1H"]["graded"] == 2 and beside["houses"]["all"]["houses"] == 0.55
    each: list[list[Any]] = []
    assert board.score(Fake(matches, goals), houses=True, each=each.append, **how) == beside  # type: ignore[arg-type]
    assert [f for f in each if f[1] == "OU_1H"] == [[i, "OU_1H", 0.5, "Over", f[4], 1, 0.55, 6] for i, f in zip((1, 2), (f for f in each if f[1] == "OU_1H"), strict=True)]
    assert len(each) == sum(b["graded"] for b in beside["bands"]) == sum(m["graded"] for m in beside["markets"].values())
    printed = board.table(beside)
    assert "dijimos entre" in printed
    assert "al lado de las casas" in printed and "todas" in printed and "55,0" in printed and "al lado de las casas" not in board.table(plain)


def test_the_moment_is_one_the_comparison_reads_and_the_page_is_never_asked_for_a_market_it_cannot_grade() -> None:
    assert board.CLOSE in {ref for ref, _ in versus.REFERENCES}
    kinds = {spec.kind for spec, _ in board.graded_units().values()}
    assert set(versus.OUTCOMES) <= kinds | {"draw_no_bet"} and rl.VERSION
