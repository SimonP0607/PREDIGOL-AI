"""IA-625 (fifth axis, 8.2 «entidad»): the player of a web fact read as the NAME it is, by every name the provider writes him by, and never told
when the given name says it is somebody else (``fbi.ai.web_players``). The names and the sentences are of production, 14 to 28 Dec 2026."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from fbi.ai.web_players import OUTCOMES, TOLD, Placed, may_be, place, squads
from fbi.ai.web_players import Squads as Known

HOME, AWAY = (10, "Taunton Town"), (20, "Chippenham Town")


def member(team: int, pid: int, squad_name: str, first: str | None = None, last: str | None = None, name: str | None = None) -> dict[str, Any]:
    return {"team_id": team, "provider_player_id": pid, "player_name": squad_name, "name": name or squad_name, "firstname": first, "lastname": last}


def seen(team: int, pid: int, called: str, *, times: int = 5, day: int = 1, name: str | None = None, first: str | None = None,
         last: str | None = None) -> dict[str, Any]:
    return {"team_id": team, "provider_player_id": pid, "player_name": called, "times": times, "last_seen": datetime(2026, 12, day, tzinfo=UTC),
            "name": name, "firstname": first, "lastname": last}


def names(pid: int, **written: int) -> list[dict[str, Any]]:
    return [{"provider_player_id": pid, "player_name": n.replace("_", " "), "times": t} for n, t in written.items()]


def known(rows: list[dict[str, Any]], **more: Any) -> Known:
    return squads(HOME, AWAY, rows, competition="Southern League", **more)


SQUADS = known([
    member(20, 201, "N. Paz", "Nicolás", "Paz Martínez"), member(20, 202, "P. Ng", "Perry Tian Hee", "Ng"), member(20, 203, "Pedro Neto", "Pedro", "Lomba Neto"),
    member(20, 204, "Alisson Becker", "Alisson Ramsés", "Becker"), member(20, 205, "J. King", "Joshua", "King"), member(20, 206, "D. Valkanis"),
    member(20, 207, "I. Valkanis"), member(20, 208, "Luis Fernando", "Luis Fernando", "Santos Oliveira"), member(10, 101, "E. Jones", "Eddie", "Jones"),
    member(10, 102, "Mohamed Samir", "Mohamed", "Samir Saad Ali"), member(10, 103, "G. Raspadori", "Giacomo", "Raspadori"), member(10, 104, "Fernando"),
    member(10, 105, "O. Afolayan", "Oladapo Joshua", "Afolayan"), member(10, 106, "Kristian Shevchenko", "Kristian", "Shevchenko"),
    member(10, 107, "Kaio César", "Kaio César", "Andrade Lima"), member(10, 108, "J. Repas", "Jan", "Repas"),
])


@pytest.mark.parametrize(("written", "player"), [
    ("Nico Paz", 201), ("Perry Ng", 202), ("Pedro Neto", 203), ("Alisson", 204), ("Josh King", 205), ("Dimitri Valkanis", 206), ("Ioannis Valkanis", 207),
])
def test_the_name_of_an_item_is_a_name_and_not_a_sentence(written: str, player: int) -> None:
    placed = place(written, f"{written} es baja.", side="away", known=SQUADS)
    assert (placed.side, placed.team_id, placed.player_id) == ("away", 20, player) and placed.how in TOLD and placed.how in OUTCOMES


@pytest.mark.parametrize(("written", "why"), [
    ("Valkanis", "there are two"), ("Fernando", "one in each team"), ("Paz Vega", "a given name of his is another one's surname"), ("Luka Ng", "another given name"),
    ("King", "a word of the language as well, and only of one: he is told"),
])
def test_what_a_single_word_or_another_given_name_tells(written: str, why: str) -> None:
    placed = place(written, f"{written} es baja.", side="away", known=SQUADS)
    assert placed == (Placed("away", 20, 205, "called") if written == "King" else Placed("away", 20, None, "nobody")), why


@pytest.mark.parametrize(("written", "claim"), [
    ("Dylan Jones", "Dylan Jones se perdió el partido ante Hanwell Town por una lesión leve (knock)."),  # Eddie Jones is Taunton's: it was moved to him
    ("Ali Fawzi", "Según la alineación probable, Ali Fawzi aparece como atacante titular."),  # «Mohamed Samir Saad Ali»
    ("Cristian Cesar Somerville", "Según Integri, Somerville volvió a la primera parte del entrenamiento."),  # Kaio César
])
def test_a_given_name_that_says_another_man_moves_nothing_and_tells_nobody(written: str, claim: str) -> None:
    assert place(written, claim, side="away", known=SQUADS) == Placed("away", 20, None, "nobody")
    assert place(written, claim, side="home", known=SQUADS) == Placed("home", 10, None, "nobody")


@pytest.mark.parametrize(("written", "claim", "player"), [
    ("Jack Raspadori", "Raspadori entrenó parcialmente con el grupo por segunda vez.", 103),  # «Jack» is of whoever filled the field
    ("Dapo Afolayan", "Dapo Afolayan sigue fuera.", 105),  # inside «Oladapo»
    ("Christian Shevchenko", "Christian Shevchenko estaría fuera unas seis semanas.", 106),  # the same consonants
    ("Ian Repas", "Ian Repas es duda.", 108),  # «Ian», «Jan»: a letter
    ("Jones Jr.", "Jones Jr. es duda.", 101),
])
def test_a_given_name_that_may_be_his_is_his(written: str, claim: str, player: int) -> None:
    placed = place(written, claim, side="home", known=SQUADS)
    assert placed.player_id == player and placed.how in TOLD


def test_the_word_that_says_another_man_has_to_be_in_the_sentence() -> None:
    raspadori = next(c for c in SQUADS.catalogue.players if c.id == 103)
    assert may_be("Jack Raspadori", "Raspadori entrenó con el grupo.", raspadori) and not may_be("Jack Raspadori", "Jack Raspadori entrenó.", raspadori)
    assert may_be("Βρόντης (Raspadori)", "Βρόντης (Raspadori) es baja.", raspadori), "a name in another alphabet says nothing against him"


def test_the_names_the_provider_writes_in_its_lists_are_his() -> None:
    """In the squad of Marítimo he is «Jesús Santiago», in the lists «Yellu Santiago»; under the number of Zac Williams, four events of a man of another club."""
    rows = [member(20, 301, "Jesús Santiago", "Jesús", "Santiago Pérez"), member(20, 302, "Z. Williams", "Michael", "Issac Williams"),
            member(20, 303, "I. Noel-Williams"), member(20, 304, "Waheb Saleh", "Waheb", "Saleh")]
    written = [*names(301, Yellu_Santiago=60, Jesús_Santiago=6), *names(302, Z_Williams=167, Zac_Williams=22, Isiah_Noel_Williams=4),
               *names(304, Saleh_Abu_Al_Shamat=39, Waheb_Saleh=8)]
    told = known(rows, names=written)
    for name, player in (("Yellu Santiago", 301), ("Isaiah Noel-Williams", 303), ("Saleh Abu Al-Shamat", 304), ("Zac Williams", 302)):
        assert place(name, f"{name} está lesionado.", side="away", known=told) == Placed("away", 20, player, "own"), name
    assert place("Yellu Santiago", "Yellu Santiago está lesionado.", side="away", known=known(rows)).how == "nobody", "without them he is somebody else"


def test_a_name_written_under_somebody_elses_number_is_not_his() -> None:
    rows = [member(20, 311, "O. Achouitar"), member(20, 314, "Karim Tarek", "Karim", "Tarek")]
    other = [seen(20, 312, "Omar Achouitar", times=3, name="Denis Abdullahu", first="Denis", last="Abdullahu"), seen(20, 315, "Mostafa Shalaby", times=9)]
    told = known(rows, seen=other, names=names(314, Karim_Tarek=40, M_Shalaby=20))
    assert place("Omar Achouitar", "x", side="away", known=told).player_id == 311
    assert place("Mostafa Shalaby", "x", side="away", known=told) == Placed("away", 20, 315, "seen"), "not Karim Tarek"
    assert place("Tye Barton", "x", side="away", known=known(rows, seen=[seen(20, 313, "Tye Barton", times=1)])).player_id == 313, "it is all there is of him"


def test_the_same_man_under_two_numbers_is_one_the_last_seen() -> None:
    rows = [member(20, 321, "J. Kabia"), member(20, 322, "Jaze Kabia", "Jaze", "Kabia", name="J. Kabia")]
    twice = known(rows, seen=[seen(20, 321, "Jaze Kabia", day=26), seen(20, 322, "Jaze Kabia", day=22)])
    assert [p.id for p in twice.catalogue.players] == [321] and twice.members[20] == {321}
    assert place("Jaze Kabia", "Jaze Kabia es baja.", side="away", known=twice) == Placed("away", 20, 321, "own")
    pyramids = known([member(20, 331, "Mohamed Hamdy", "Mohamed Hamdy", "Mahmoud Sharfedin"), member(20, 332, "Mohamed Hamdy", "Mohamed Hamdy", "Ibrahim Mohamed")])
    assert place("Mohamed Hamdy", "Mohamed Hamdy es baja.", side="away", known=pyramids).player_id is None, "two men, each with his own card"


def test_the_team_it_was_written_under_is_asked_before_the_other_one() -> None:
    """The stored squad of Chippenham leaves out its Dylan Jones; the lists have him, and Taunton has a D. Jones."""
    rows = [member(10, 341, "D. Jones"), member(20, 342, "A. Bray", "Alexander George", "Bray")]
    lists = [seen(20, 343, "Dylan Jones"), seen(20, 344, "O. Bray"), seen(20, 344, "Ollie Bray")]
    both = known(rows, seen=lists)
    assert place("Dylan Jones", "Dylan Jones es baja.", side="away", known=both).player_id == 343
    assert place("Ollie Bray", "Ollie Bray ha vuelto de una lesión.", side="away", known=both).player_id == 344
    assert place("Dylan Jones", "Dylan Jones es baja.", side="away", known=known(rows)) == Placed("home", 10, 341, "moved"), "nobody there has the name: his team"


@pytest.mark.parametrize("written", ["Paz, Ng", "Kamous, Paz", "Paz o Pepelu", "Alisson y Neto", "Corvi; Daffara; Ng", "King / Boateng"])
def test_a_field_with_several_names_is_of_nobody(written: str) -> None:
    assert place(written, f"{written} están en duda.", side="away", known=SQUADS) == Placed("away", 20, None, "several")


def test_a_name_with_its_surname_first_or_in_two_alphabets_is_one_name() -> None:
    assert place("Nico Paz / ניקו פז", "Nico Paz es baja.", side="away", known=SQUADS).player_id == 201
    assert place("Raspadori, Giacomo", "Raspadori, Giacomo es baja.", side="home", known=SQUADS).player_id == 103
    assert place("Raspadori, G.", "Raspadori, G. es baja.", side="home", known=SQUADS).player_id == 103


def test_a_name_the_sentence_writes_in_another_alphabet_keeps_what_it_says() -> None:
    """«우에다 유타 (Ueda Yuta)» of Kyoto was told of Yuta Kamiya, of the other team: neither word is in the sentence, so none was added to it."""
    kyoto = known([member(10, 351, "Y. Kamiya", "Yuta", "Kamiya", name="Kamiya Yuta"), member(20, 352, "K. Sakai")])
    assert place("우에다 유타 (Ueda Yuta)", "우에다 유타는 결장한다.", side="away", known=kyoto) == Placed("away", 20, None, "nobody")


@pytest.mark.parametrize(("written", "listed", "first", "last", "same"), [
    ("Youssef Belamri", "Y. Belammari", "Youssef", "Belammari", True), ("Hassan Timbukti", "H. Tambakti", "Hassan", "Al Tambakti", True),
    ("Peerapat Khamintong", "P. Kaminthong", "Peerapat", "Kaminthong", True), ("Bart Majers", "B. Meijers", "Bart", "Meijers", True),
    ("Juan Marino", "J. Moreno", "Juan", "Moreno", False),  # three consonants
    ("Pedro Martins", "P. Martinez", "Pedro", "Martínez", False), ("Karim Belamri", "Y. Belammari", "Youssef", "Belammari", False),
])
def test_a_surname_with_other_vowels_is_his_when_its_consonants_are(written: str, listed: str, first: str, last: str, same: bool) -> None:
    placed = place(written, f"{written} es baja.", side="away", known=known([member(20, 361, listed, first, last)]))
    assert placed == (Placed("away", 20, 361, "spelt") if same else Placed("away", 20, None, "nobody"))
