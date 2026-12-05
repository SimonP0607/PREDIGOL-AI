"""IA-280 (C-05, C-06): Inicio's two lines by rules - ``fbi.api.services.home_lines``. Pure."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fbi.api.services import home_lines as hl


def row(gh: int, ga: int, **kw: Any) -> dict[str, Any]:
    return {"home_name": "Blues", "away_name": "Reds", "goals_home": gh, "goals_away": ga, "status": "FT", **kw}


def test_the_switch_reaches_readers_only_when_on() -> None:
    assert hl.mode({}) == "off" and hl.mode({"FBI_HOME_LINES": "yes"}) == "off"
    assert not hl.shown(True, {"FBI_HOME_LINES": "off"})
    assert hl.shown(True, {"FBI_HOME_LINES": "shadow"}) and not hl.shown(False, {"FBI_HOME_LINES": "shadow"})
    assert hl.shown(False, {"FBI_HOME_LINES": " ON "})


def test_a_comeback_comes_first() -> None:
    es, en = hl.highlight(row(3, 2, ht_goals_home=0, ht_goals_away=2), market={"Home": (Decimal("0.2"), 5)}, reds=3) or ("", "")
    assert es == "Remontada: Blues perdía 0-2 ante Reds al descanso y ganó 3-2."
    away = hl.highlight(row(2, 3, ht_goals_home=2, ht_goals_away=0), market={}, reds=0)
    assert away is not None and away[0] == "Remontada: Reds perdía 0-2 ante Blues al descanso y ganó 3-2.", "the winner's goals first"
    assert en == "Comeback: Blues trailed Reds 0-2 at half-time and won 3-2."


def test_an_upset_needs_three_houses_and_a_low_price() -> None:
    upset = hl.highlight(row(0, 1), market={"Away": (Decimal("0.184"), 4)}, reds=0)
    assert upset is not None and upset[0] == "Sorpresa: ganó Reds, al que el mercado daba un 18 % antes del partido."
    assert hl.highlight(row(0, 1), market={"Away": (Decimal("0.18"), 2)}, reds=0) is None, "two houses are not a market"
    assert hl.highlight(row(0, 1), market={"Away": (Decimal("0.30"), 6)}, reds=0) is None
    draw = hl.highlight(row(1, 1), market={"Draw": (Decimal("0.21"), 5)}, reds=0)
    assert draw is not None and draw[0].startswith("Sorpresa: empate")


def test_rout_reds_goals_and_shootout_in_that_order() -> None:
    assert (hl.highlight(row(4, 1), market={}, reds=2) or ("",))[0] == "Goleada de Blues ante Reds: 4-1."
    assert (hl.highlight(row(0, 3), market={}, reds=0) or ("",))[0] == "Goleada de Reds ante Blues: 3-0."
    assert (hl.highlight(row(1, 1), market={}, reds=2) or ("",))[0] == "Partido con 2 expulsiones."
    assert (hl.highlight(row(3, 2), market={}, reds=1) or ("",))[0] == "Partido de 5 goles."
    assert (hl.highlight(row(5, 3), market={}, reds=0) or ("", ""))[1] == "An 8-goal match."
    assert (hl.highlight(row(4, 2), market={}, reds=0) or ("", ""))[1] == "A 6-goal match."
    pen = hl.highlight(row(1, 1, status="PEN", pen_home=4, pen_away=3), market={}, reds=0)
    assert pen is not None and pen[0] == "Se decidió en los penaltis (4-3)."


def test_an_ordinary_result_gets_no_line() -> None:
    assert hl.highlight(row(1, 0), market={"Home": (Decimal("0.55"), 8)}, reds=1) is None
    assert hl.highlight(row(2, 1, ht_goals_home=1, ht_goals_away=1), market={}, reds=0) is None, "level at half-time is no comeback"


def test_analysis_tells_the_score_and_what_was_written_before() -> None:
    before = ("Blues llega líder.", "Blues arrive top.")
    es, en = hl.analysis(home="Blues", away="Reds", goals=(1, 0), minute=63, before=before) or ("", "")
    assert es == "Blues 1-0 Reds (minuto 63). Antes del partido, PrediGol escribió: Blues llega líder."
    assert en == "Blues 1-0 Reds (minute 63). Before kick-off, PrediGol wrote: Blues arrive top."
    assert hl.analysis(home="Blues", away="Reds", goals=(1, 0), minute=63, before=None) is None
    bare = hl.analysis(home="Blues", away="Reds", goals=(None, None), minute=None, before=before)
    assert bare is not None and bare[0].startswith("Antes del partido")
