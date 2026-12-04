"""IA-282 (second audit C-13, second part): the reading names as key absences the players the Bajas tab marks, with the switch on. Pure."""

from __future__ import annotations

from typing import Any

from fbi.api.services import reading

CONTENT: dict[str, Any] = {
    "fixture": {"home": {"name": "Blues"}, "away": {"name": "Reds"}},
    "absences": {"home": {"players": [
        {"player_id": 11, "name": "Mid", "key": True},
        {"player_id": 12, "name": "Keeper", "key": False},
        {"player_id": 13, "name": "Bench", "key": False},
        {"player_id": 14, "name": "Striker", "key": False}]},
        "away": {"players": [{"player_id": 21, "name": "Back", "key": True}]}},
}


def key_facts(marks: reading.Marks | None) -> list[dict[str, Any]]:
    r = reading.Reading()
    reading.data(r, CONTENT, marks)
    return [dict(f.params) for f in r.sections["data"] if f.code == "key_absences"]


def test_off_keeps_the_packets_rule() -> None:
    assert [(f["side"], f["players"]) for f in key_facts(None)] == [("home", ["Mid"]), ("away", ["Back"])]
    assert all("marks" not in f for f in key_facts(None))


def test_on_names_the_tabs_marked_players_keeper_first() -> None:
    marks = {"home": {11: ["starter"], 12: ["keeper", "starter"], 14: ["scorer"]}, "away": {}}
    home = key_facts(marks)
    assert home == [{"side": "home", "team": "Blues", "count": 3, "players": ["Keeper", "Striker", "Mid"],
                     "marks": ["keeper", "scorer", "starter"]}]


def test_the_switch_words() -> None:
    assert reading.absence_marks_mode({}) == "off"
    assert reading.absence_marks_mode({"FBI_ABSENCE_MARKS": " ON "}) == "on"
    assert reading.absence_marks_mode({"FBI_ABSENCE_MARKS": "shadow"}) == "shadow"
    assert reading.absence_marks_mode({"FBI_ABSENCE_MARKS": "yes"}) == "off"


def test_a_leg_reads_the_same_marks() -> None:
    marks = {"home": {14: ["scorer"]}, "away": {}}
    fact = reading.leg_reason(CONTENT, "1X2", "Away", marks)
    assert fact is not None and fact.code == "key_absences" and fact.params["players"] == ["Striker"]
    assert reading.leg_reason(CONTENT, "1X2", "Away", {"home": {}, "away": {}}) is None
