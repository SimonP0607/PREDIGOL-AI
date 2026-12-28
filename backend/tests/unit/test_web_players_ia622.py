"""IA-622 (fifth axis, 8.2 «entidad»): the player of a web fact whose surname is written with one letter wrong (``fbi.ai.web_players``). The names are of
production, 14 to 28 Dec 2026."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai.web_players import MIN_SPELT, TOLD, Placed, one_letter, place, squads

SYDNEY, MACARTHUR = (10, "Sydney"), (20, "Macarthur")


def member(team: int, pid: int, squad_name: str, name: str | None = None, first: str | None = None, last: str | None = None) -> dict[str, Any]:
    return {"team_id": team, "provider_player_id": pid, "player_name": squad_name, "name": name, "firstname": first, "lastname": last}


ROWS = [
    member(20, 201, "D. Bosnjak", "D. Bosnjak", "Dean", "Bosnjak"),
    member(20, 202, "T. Akinola", "T. Akinola", "Timothy Olaoluwa", "Akinola"),
    member(20, 203, "J. Riasco"),
    member(20, 204, "A. Yasser", "A. Yasser", "Ahmed", "Yasser"),
    member(20, 205, "H. Abdallah", "H. Abdallah", "Hamza", "Abdallah"),
    member(20, 206, "M. Toure", "M. Toure", "Mory", "Touré"),
    member(20, 207, "S. Ross", "S. Ross", "Sam", "Ross"),
    member(10, 101, "Y. Yarmolyuk", "Y. Yarmolyuk", "Yehor", "Yarmolyuk"),
    member(10, 102, "M. Wieffer", "M. Wieffer", "Mats", "Wieffer"),
    member(10, 103, "P. Hansen", "P. Hansen", "Peter", "Hansen"),
    member(20, 208, "P. Hanson", "P. Hanson", "Peter", "Hanson"),
]
KNOWN = squads(SYDNEY, MACARTHUR, ROWS, competition="A-League")


@pytest.mark.parametrize(("a", "b", "same"), [
    ("bosjnak", "bosnjak", True),  # two swapped
    ("elliott", "elliot", True), ("copaldo", "copado", True),  # one more
    ("yarmoliuk", "yarmolyuk", True),  # another one
    ("belamri", "belammari", False),  # two
    ("bosnjak", "bosnjak", False), ("abcd", "badc", False), ("ab", "abcd", False),
])
def test_one_letter(a: str, b: str, same: bool) -> None:
    assert one_letter(a, b) is one_letter(b, a) is same


@pytest.mark.parametrize(("written", "side", "team", "player"), [
    ("Dean Bosjnak", "away", 20, 201), ("Tim Akintola", "away", 20, 202), ("Jean Riascos", "away", 20, 203), ("Hamza Aballah", "away", 20, 205),
    ("Mori Torre", "away", 20, 206), ("Yehor Yarmoliuk", "home", 10, 101), ("Y. Yarmoliuk", "home", 10, 101), ("Matt Wiffer", "home", 10, 102),
])
def test_a_surname_with_one_letter_wrong_is_his(written: str, side: str, team: int, player: int) -> None:
    placed = place(written, f"{written} es baja.", side=side, known=KNOWN)
    assert placed == Placed(side, team, player, "spelt") and placed.how in TOLD and not placed.moved


@pytest.mark.parametrize(("written", "side", "why"), [
    ("Dean Bosjnak", "home", "he is of the other team: a misspelt name never moves a fact"),
    ("Luka Bosjnak", "away", "another given name is another man"),
    ("Bosjnak", "away", "a surname alone, and misspelt, tells nobody"),
    ("Amr Nasser", "away", "another first letter: Nasser is not Yasser"),
    ("Sam Rose", "away", f"a surname of less than {MIN_SPELT} letters"),
    ("Peter Hansan", "home", "it may be Hansen or Hanson, one in each team"),
    ("Youssef Belamri", "away", "nobody is near"),
])
def test_what_it_does_not_tell(written: str, side: str, why: str) -> None:
    assert place(written, f"{written} es baja.", side=side, known=KNOWN) == Placed(side, 10 if side == "home" else 20, None, "nobody"), why


def test_who_is_written_right_is_told_as_before() -> None:
    assert place("Dean Bosnjak", "x", side="away", known=KNOWN).how == "own"
    assert place("Bosnjak", "x", side="away", known=KNOWN).how == "own"
    assert place("Peter Hansen", "Peter Hansen es baja.", side="home", known=KNOWN).player_id == 103
    assert place("Peter Hansen", "Peter Hansen es baja.", side="away", known=KNOWN).moved, "the squads are asked first"


def test_the_ones_the_provider_or_the_history_put_in_the_team_too() -> None:
    known = squads(SYDNEY, MACARTHUR, ROWS, competition="A-League", seen=[member(20, 250, "J. Tobin", "J. Tobin", "Josh", "Tobin")])
    assert place("Josh Tobin", "x", side="away", known=known) == Placed("away", 20, 250, "seen")
    assert place("Josh Tobyn", "x", side="away", known=known) == Placed("away", 20, 250, "spelt")
    assert place("Josh Tobyn", "x", side="home", known=known).how == "nobody"
