"""A figure is rounded once (IA-717). Of the 4,196 club sheets of 1 January 2027, 357 lines said points that the wins and draws beside them do not give: «Ganó 4, empató 6 y perdió 3: 1,39
puntos por partido» are 18 points in 13 matches, 1.3846, that the sheet kept as 1.385 and its sentence rounded again. The seal did the same to one figure in two hundred."""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest

from fbi.api.services.aftermath import club_say, seal
from fbi.statmath import formulas as fx
from fbi.stats import club_sheet


@pytest.mark.parametrize(("won", "drawn", "lost", "es"), [
    (4, 6, 3, "Ganó 4, empató 6 y perdió 3: 1,38 puntos por partido."), (9, 9, 8, "Ganó 9, empató 9 y perdió 8: 1,38 puntos por partido."),
    (9, 4, 0, "Ganó 9, empató 4 y no perdió: 2,38 puntos por partido."), (8, 8, 6, "Ganó 8, empató 8 y perdió 6: 1,45 puntos por partido."),
    (1, 2, 5, "Ganó 1, empató 2 y perdió 5: 0,63 puntos por partido."), (3, 0, 0, "Ganó los 3: 3 puntos por partido.")])
def test_the_points_are_the_ones_of_the_wins_beside_them(won: int, drawn: int, lost: int, es: str) -> None:
    kept = {"n": won + drawn + lost, "won": won, "drawn": drawn, "lost": lost, "points": round((3 * won + drawn) / (won + drawn + lost), 3)}
    assert club_say.record(kept)[0] == es, "also of the sheets that are kept with three decimals"


def test_every_record_of_a_season_says_its_own_points() -> None:
    for n in range(1, 47):
        for won in range(n + 1):
            for drawn in range(n + 1 - won):
                said = club_say.record({"n": n, "won": won, "drawn": drawn, "lost": n - won - drawn})[1]
                exact = Decimal(3 * won + drawn) / n
                assert abs(Decimal(said.split(": ")[1].split(" ")[0]) - exact) <= Decimal("0.005"), said


def test_what_a_sheet_keeps_reads_like_what_it_is() -> None:
    for x in (1.38461538, 0.48462, 1.89497, 2.004999, 0.3349):
        kept = club_sheet._r(x)
        assert kept is not None and fx.half_up(kept, 2) == fx.half_up(x, 2) and fx.half_up(100 * kept) == fx.half_up(100 * x)
    assert club_sheet._r(None) is None and club_sheet._r(float(np.nan)) is None


@pytest.mark.parametrize(("p", "kept", "read"), [
    (0.60497, 6049, 60), (0.604951, 6049, 60), (0.60494, 6049, 60), (0.605, 6050, 61), (0.605001, 6050, 61), (0.145005, 1451, 15), (0.20497, 2049, 20), (0.2, 2000, 20), (0.999999, 10000, 100), (0.0, 0, 0)])
def test_the_seal_reads_like_the_page(p: float, kept: int, read: int) -> None:
    """The rule of a match that was not expected is asked of the figure the page shows: of «20 %», 20."""
    assert seal.whole(p) == kept and fx.pct_int(kept / seal.WHOLE) == fx.pct_int(p) == read
    assert seal.whole(None) is None


def test_no_figure_of_the_page_reads_otherwise_in_its_seal() -> None:
    for i in range(0, 1_000_001, 7):
        p = i / 1_000_000
        x = seal.whole(p)
        assert x is not None and fx.pct_int(x / seal.WHOLE) == fx.pct_int(p) and abs(x - p * seal.WHOLE) < 1.5, p
