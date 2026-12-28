"""IA-613: the chronicle of a women's match called «Arsenal W» what its page calls «Arsenal Femenino» (UX-550)."""

from __future__ import annotations

import pytest

from fbi.api.services import reading
from fbi.core import side_names as sn

WOMEN = sn.marks("Arsenal W", "Chelsea W")
YOUNG = sn.marks("Chelsea U21", "Arsenal U21")


def test_the_marks_are_those_of_the_two_sides() -> None:
    assert sn.Marks(women=True) == WOMEN and sn.Marks(age=True) == YOUNG and sn.marks("Spain W U19", "France W U19", national=True) == sn.Marks(True, True, True)
    assert not sn.marks("Arsenal", "Wolves") and not sn.marks("W Connection", None)


@pytest.mark.parametrize(("text", "said"), [
    ("Manchester United W llega invicto en 10 partidos.", "Manchester United Femenino llega invicto en 10 partidos."),
    ("El Hamburger SV W recibe al Bayern Múnich W.", "El Hamburger SV Femenino recibe al Bayern Múnich Femenino."),
    ("Venció al Mainz 05 W, al Stuttgart W y al RB Leipzig W: tres seguidas.", "Venció al Mainz 05 Femenino, al Stuttgart Femenino y al RB Leipzig Femenino: tres seguidas."),
    ("Le sigue Arsenal W. Chelsea W es tercero.", "Le sigue Arsenal Femenino. Chelsea Femenino es tercero."),
    ("La técnica W. Renard no contará con W. Smith.", "La técnica W. Renard no contará con W. Smith."), ("Según W. Renard, jugará.", "Según W. Renard, jugará.")])
def test_a_chronicle_names_them_as_the_page_does(text: str, said: str) -> None:
    assert sn.told(text, WOMEN) == said


def test_only_in_a_match_of_theirs() -> None:
    assert sn.told("El equipo Grupo W es otro.", sn.marks("Arsenal", "Chelsea")) == "El equipo Grupo W es otro."
    assert sn.told("Chelsea U21 ganó a Leeds U21.", YOUNG) == "Chelsea Sub-21 ganó a Leeds Sub-21."
    assert sn.told("Chelsea U21 beat Leeds U21.", YOUNG, spanish=False) == "Chelsea U21 beat Leeds U21."
    assert sn.told("Arsenal W beat Chelsea W.", WOMEN, spanish=False) == "Arsenal Women beat Chelsea Women."
    both = sn.marks("Spain W U19", "France W U19", national=True)
    assert sn.told("España W U19 recibe a Francia W U19.", both) == "España Femenina Sub-19 recibe a Francia Femenina Sub-19."


def test_the_chronicle_and_the_summary_of_home_say_it_so_on_their_way_out() -> None:
    row = {"home_name": "Manchester United W", "away_name": "Brighton W", "home_is_national": False}
    assert reading._sides(row) == sn.Marks(women=True) and not reading._sides({"home_name": "Lazio", "away_name": None})
    section = {"key": "summary", "sentences": [{"text": "Manchester United W visita a Brighton W en la jornada 10.", "refs": ["P:fixture"]}]}
    assert reading._as_told(section, spanish=True, sides=reading._sides(row))["sentences"] == [
        {"text": "Manchester United Femenino visita a Brighton Femenino en la fecha 10.", "refs": ["P:fixture"]}]
    english = {"key": "summary", "sentences": [{"text": "Manchester United W visit Brighton W."}]}
    assert reading._first_summary({"es": [section], "en": [english]}, reading._sides(row)) == (
        "Manchester United Femenino visita a Brighton Femenino en la fecha 10.", "Manchester United Women visit Brighton Women.")
