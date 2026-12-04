"""IA-279 (second audit, C-20, second part): one eligibility rule for every module - two selections of one match that cannot both win are
never both eligible; the one PrediGol values more stays. Pure."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fbi.picks import eligibility as el


def row(pick: int, fixture: int, market: str, selection: str, p: str, odds: str | None, line: str = "0") -> dict[str, Any]:
    return {"pick_id": pick, "fixture_id": fixture, "market_key": market, "selection": selection, "line": Decimal(line),
            "p_model": Decimal(p), "best_odds": None if odds is None else Decimal(odds)}


ROWS = [row(1, 10, "1X2", "Home", "0.55", "2.10"),       # EV 0.155
        row(2, 10, "DC", "X2", "0.50", "2.20"),          # EV 0.10 - contradicts Home: out
        row(3, 10, "OU", "Over", "0.60", "1.80", "1.5"),  # can win with Home: kept
        row(4, 11, "OU", "Over", "0.50", "2.00", "2.5"),
        row(5, 11, "OU", "Under", "0.55", "1.90", "3.5"),  # both win on three goals: kept
        row(6, 11, "CORNERS", "Over", "0.70", "2.00", "9.5")]


def test_of_two_that_cannot_both_win_the_one_valued_more_stays() -> None:
    assert el.excluded(ROWS) == {(10, ("DC", "X2", Decimal(0)))}
    swapped = [row(1, 10, "1X2", "Home", "0.40", "2.10"), row(2, 10, "DC", "X2", "0.60", "1.90")]
    assert el.excluded(swapped) == {(10, ("1X2", "Home", Decimal(0)))}, "the higher expected value wins, whichever module asked"


def test_the_switch_off_and_shadow_change_nothing_and_on_screens() -> None:
    assert el.mode({}) == "off" and el.mode({"FBI_SHARED_ELIGIBILITY": "on"}) == "on"
    assert el.screen(list(ROWS), where="t", mode_word="off") == ROWS
    assert el.screen(list(ROWS), where="t", mode_word="shadow") == ROWS
    assert [r["pick_id"] for r in el.screen(list(ROWS), where="t", mode_word="on")] == [1, 3, 4, 5, 6]
