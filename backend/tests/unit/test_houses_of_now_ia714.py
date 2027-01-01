"""«Para las casas, lo más probable es…» says what Mercados says of the same match at the same moment (IA-714): the two markets the analysis tells, each whole or as the packet had it,
and the same whole percentage."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fbi.api.services import reading
from fbi.statmath import formulas as fx

D0, D25 = Decimal(0), Decimal("2.5")
BEFORE: dict[str, Any] = {"observed": True, "overround": 1.05, "selections": [
    {"market": "1X2", "selection": "Home", "line": 0.0, "p_fair": 0.744, "opening_p_fair": 0.70, "n_bookmakers": 9, "dispersion": 0.01},
    {"market": "1X2", "selection": "Draw", "line": 0.0, "p_fair": 0.170, "opening_p_fair": 0.19, "n_bookmakers": 9},
    {"market": "1X2", "selection": "Away", "line": 0.0, "p_fair": 0.086, "opening_p_fair": 0.11, "n_bookmakers": 9},
    {"market": "OU", "selection": "Over", "line": 2.5, "p_fair": 0.56, "opening_p_fair": 0.55, "n_bookmakers": 8},
    {"market": "OU", "selection": "Under", "line": 2.5, "p_fair": 0.44, "opening_p_fair": 0.45, "n_bookmakers": 8},
    {"market": "OU", "selection": "Over", "line": 3.5, "p_fair": 0.33, "n_bookmakers": 8}]}
RESULT = {("1X2", "Home", D0): (0.7212, 11), ("1X2", "Draw", D0): (0.1833, 11), ("1X2", "Away", D0): (0.0955, 11)}
GOALS = {("OU", "Over", D25): (0.4761, 10), ("OU", "Under", D25): (0.5239, 10), ("OU", "Over", Decimal("3.5")): (0.25, 10)}


def told(block: dict[str, Any], said: reading.Said) -> dict[str, dict[str, Any]]:
    found = reading.with_the_houses_of_now(block, said)
    r = reading.Reading()
    reading.market(r, {"fixture": {"home": {"name": "Middlesbrough"}, "away": {"name": "Preston"}}, "market": block if found is None else found[0]})
    return {f.code: f.params for f in r.sections["market"]}


def test_the_analysis_says_what_the_houses_say_now_and_keeps_what_they_opened_at() -> None:
    assert told(BEFORE, {})["market_favourite"]["probability"] == 0.744, "of the packet, with no price in force"
    now = told(BEFORE, {**RESULT, **GOALS})
    assert (now["market_favourite"]["outcome"], now["market_favourite"]["probability"], now["market_favourite"]["bookmakers"]) == ("home", 0.721, 11)
    assert (now["market_total"]["outcome"], now["market_total"]["probability"]) == ("under", 0.524), "the side that is the likelier now"
    assert "market_moved" in told(BEFORE, {}) and now["market_moved"]["opening"] == 0.7 and now["market_moved"]["now"] == 0.721
    assert BEFORE["selections"][0]["p_fair"] == 0.744, "the packet is not written over"


def test_each_market_is_of_now_whole_or_as_it_was() -> None:
    half = {k: v for k, v in RESULT.items() if k[1] != "Draw"}
    now = told(BEFORE, {**half, **GOALS})
    assert now["market_favourite"]["probability"] == 0.744 and now["market_total"]["probability"] == 0.524
    found = reading.with_the_houses_of_now(BEFORE, {**half, **GOALS})
    assert found is not None and found[1] == {"OU"}
    assert [s for s in found[0]["selections"] if s["line"] == 3.5] == [BEFORE["selections"][5]], "the other lines are not touched"
    assert reading.with_the_houses_of_now(BEFORE, half) is None and reading.with_the_houses_of_now({}, {}) is None


def test_a_match_whose_packet_had_no_price_yet_says_the_ones_there_are() -> None:
    assert set(told({"observed": False, "selections": []}, {})) == {"market_unpriced"}
    now = told({"observed": False, "selections": []}, RESULT)
    assert set(now) == {"market_favourite"} and now["market_favourite"]["probability"] == 0.721, "what it opened at is not known: nothing is said to have moved"


def test_the_whole_percentage_is_the_one_of_mercados() -> None:
    assert reading._as_mercados(0.73496) == 0.73 and round(0.73496, 3) == 0.735, "73 % there, and it would have been 74 % here"
    for p in (0.49496, 0.0045, 0.995, 0.5, 0.33333, 0.285, *(k / 9973 for k in range(1, 9973))):
        said = reading._as_mercados(p)
        assert fx.pct_int(said) == fx.pct_int(p) and abs(said - p) < 0.0051 and said == round(said, 3), p
