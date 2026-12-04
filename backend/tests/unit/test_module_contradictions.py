"""IA-273 (second audit, C-20): two selections of one match that cannot both win, by the product's own settlement rule. Pure."""

from __future__ import annotations

from decimal import Decimal

from fbi.api.services.coherence import shown_of
from fbi.picks import coherence as c

Z = Decimal(0)


def k(market: str, selection: str, line: str = "0") -> tuple[str, str, Decimal]:
    return (market, selection, Decimal(line))


def test_what_cannot_both_win_is_a_contradiction_and_nothing_else() -> None:
    assert c.contradict(k("1X2", "Home"), k("DC", "X2")) is True, "the audit's case: the local wins in Picks, the rival's double chance in a parlay"
    assert c.contradict(k("1X2", "Home"), k("1X2", "Away")) is True
    assert c.contradict(k("OU", "Over", "2.5"), k("OU", "Under", "1.5")) is True
    assert c.contradict(k("BTTS", "Yes"), k("BTTS", "No")) is True
    assert c.contradict(k("OU", "Over", "2.5"), k("OU", "Under", "3.5")) is False, "both win on three goals"
    assert c.contradict(k("1X2", "Home"), k("OU", "Over", "1.5")) is False
    assert c.contradict(k("1X2", "Home"), k("AH", "Away", "1.5")) is False, "the home side wins by one: both win"
    assert c.contradict(k("1X2", "Home"), k("AH", "Away", "-0.5")) is True
    assert c.contradict(k("1X2", "Home"), k("CORNERS", "Over", "9.5")) is None, "a market the settlement does not know is never guessed"


def test_the_battery_lists_each_contradiction_once_by_level_and_says_across_which_modules() -> None:
    rows = [c.Shown("picks", "reader", 1, "1X2", "Home", Z, "pick:10"),
            c.Shown("parlay_daily", "reader", 1, "DC", "X2", Z, "parlay:5#1"),
            c.Shown("picks", "owner", 1, "1X2", "Away", Z, "pick:11"),
            c.Shown("picks", "reader", 2, "OU", "Over", Decimal("2.5"), "pick:12"),
            c.Shown("picks", "reader", 2, "OU", "Under", Decimal("3.5"), "pick:13"),
            c.Shown("picks", "reader", 3, "CORNERS", "Over", Decimal("9.5"), "pick:14")]
    out = c.battery(rows).as_json()
    assert out["contradictions"] == {"reader": 1, "owner": 0, "reader_across_modules": 1, "owner_across_modules": 0}
    item = out["items"][0]
    assert (item["fixture_id"], {item["a"]["selection"], item["b"]["selection"]}) == (1, {"X2", "Home"})
    assert sorted(item["a"]["modules"] + item["b"]["modules"]) == ["parlay_daily", "picks"]
    assert out["selections"] == {"reader": 5, "owner": 1} and out["unknown_markets"] == {"CORNERS": 1}


def test_what_a_reader_may_see_the_owner_sees_too() -> None:
    picks = [{"id": 1, "fixture_id": 9, "market_key": "1X2", "selection": "Home", "line": "0", "reader": True},
             {"id": 2, "fixture_id": 9, "market_key": "1X2", "selection": "Away", "line": "0", "reader": False}]
    legs = [{"parlay_id": 4, "leg_no": 1, "fixture_id": 9, "market_key": "DC", "selection": "X2", "line": "0", "kind": "daily",
             "source": "evaluation"}]
    out = c.battery(shown_of(picks, legs)).as_json()
    assert out["contradictions"]["reader"] == 0, "alone for readers, the home pick contradicts nothing"
    assert out["contradictions"]["owner"] == 2, "the owner sees Home against Away and against X2 (Away and X2 can both win)"
