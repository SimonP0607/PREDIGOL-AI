"""IA-679: one man under two numbers of the provider, or under none. Who he is, is told by his name inside one list and never in doubt."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from fbi.ai import absence_word, evidence
from fbi.ai.packet import spoken_of
from fbi.people import two_numbers as two

LIST = {11: "D. Kamara", 12: "J. Smith", 13: "Luan Patrick", 14: "A. Smith", 15: None, 16: "Mohamed Abdelaati"}


@pytest.mark.parametrize(("man", "name", "number"), [
    (11, "Otro Nombre", 11),                  # his own number is the last word
    (99, "David Kamara", 11), (99, "Patrick Luan", 13), (99, "M. Abdel Aati", 16),
    (99, "Smith", None),                      # two men of the list go by it
    (99, "Pedro Rojas", None), (99, None, None), (None, "David Kamara", 11)])
def test_a_man_is_looked_for_by_his_name_when_the_list_does_not_have_his_number(man: int | None, name: str | None, number: int | None) -> None:
    assert two.number_in(LIST, man, name) == number


def test_the_ones_known_by_another_number() -> None:
    assert two.known_as(LIST, {99: "David Kamara", 12: "J. Smith", 98: "Pedro Rojas", 0: "Patrick Luan"}) == {11: 99}, "a man without a number is nobody's twin"
    assert two.known_as(LIST, {99: "David Kamara", 98: "D. Kamara"}) == {}, "two who fit the same man are neither"
    assert two.known_as(LIST, {99: "David Kamara", 11: "Diego Kamara"}) == {}, "the list's number is already somebody"
    assert two.known_as({}, {99: "David Kamara"}) == {}


@pytest.mark.parametrize(("a", "b", "same"), [("David Kamara", "David Kamara", True), ("D. Kamara", "D. Kamara", False), ("Douglas", "Douglas", False), ("Luan Patrick", "Patrick Luan", False),
                                              ("Enes Alić", "Enes Alic", True), (None, None, False)])
def test_a_name_and_a_surname_written_alike(a: str | None, b: str | None, same: bool) -> None:
    assert two.same_in_full(a, b) is same


def test_the_men_a_packet_speaks_of() -> None:
    content = {"dossier": {"players": {"home": [{"id": 99, "name": "David Kamara"}, {"id": None, "name": "J. Stones"}, {"id": 0, "name": "Otro"}]}},
               "absences": {"checked": True, "home": {"players": [{"player_id": 98, "name": "J. Smith"}]}, "away": {"players": []}}}
    assert spoken_of(content) == {"home": {99: "David Kamara", 98: "J. Smith"}, "away": {}}
    assert spoken_of({"dossier": {"error": "OperationalError"}, "absences": {"checked": False}}) == {"home": {}, "away": {}}


def test_a_man_the_list_reports_under_another_number_is_in_the_squad_and_plays() -> None:
    squad = frozenset(range(1, 21))
    known = absence_word.Known(squad={"home": squad}, same={99: 11})
    asked: Mapping[str, Any] = {"reason": "Knee Injury", "doubtful": False, "known": known}
    assert absence_word.word(99, "David Kamara", "home", **asked) == ("plays", "official") and absence_word.word(98, "Pedro Rojas", "home", **asked) == ("out", "official")
    assert absence_word.agrees("available", 99, "David Kamara", "home", known=known, listed={}) and not absence_word.agrees("out", 99, "David Kamara", "home", known=known, listed={})


def test_a_report_of_a_man_who_starts_under_another_number_is_out_of_date() -> None:
    at = datetime(2026, 12, 29, 15, tzinfo=UTC)
    row = evidence.Row(id=1, fixture_id=5, team_id=7, player_id=99, player_name="David Kamara", kind="injury", origin="provider", tier="provider", domain=None, assertion="out", published_at=None,
                       retrieved_at=at, story_key="absence:5:99", status="PROBABLE", attributes={"player_name": "David Kamara"})
    starters, bench = frozenset(range(1, 12)), frozenset(range(12, 21))

    def status(same: Mapping[int, int]) -> str:
        sheets = {7: evidence.Sheet(starters, bench, same)}
        return evidence.classify([row], kickoff=at, at=at, lineup_starters={7: set(starters)}, absences_checked_at=at, sheets=sheets)[1][0]

    assert status({}) == "CONFIRMED", "without knowing who he is, the list confirms that he is out"
    assert status({99: 11}) == "OUTDATED" and status({99: 15}) == "OUTDATED", "in the eleven or on the bench"


def test_the_database_is_asked_only_when_a_name_was_found() -> None:
    def never(**_: Any) -> None:
        raise AssertionError("nobody to ask about")

    conn: Any = SimpleNamespace(cursor=never)
    assert two.in_match(conn, LIST, {98: "Pedro Rojas"}) == {} == two.in_match(conn, {}, {})
