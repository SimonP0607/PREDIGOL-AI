"""IA-556 (fifth axis, what was left of step 1): the notes of the reader of who plays about its own reading that IA-552 did not take
out of the sentence of a web fact (``fbi.ai.claim_text``), and the contraction before a club whose name begins with «El» in a
chronicle (``fbi.narrative.job.tidy``). Every sentence here was written in production between 24 and 25 Dec 2026 (read on 25 Dec:
38 of the 159 web facts written since IA-552 still named the text), with the names as they came."""

from __future__ import annotations

import pytest

from fbi.ai.claim_text import tidy
from fbi.narrative import job

TAKEN_OUT = [
    # a later clause about what the page did not have of who plays, or about the page itself
    ("La previa de SI indica que Burn sufre una lesión de tobillo que Jaissle espera que no le aparte mucho tiempo; no fija fecha de "
     "publicación más allá de la del texto.",
     "La previa de SI indica que Burn sufre una lesión de tobillo que Jaissle espera que no le aparte mucho tiempo."),
    ("Sports Mole lista a Mudryk como baja por lesión de pantorrilla; no hay estado de duda.",
     "Sports Mole lista a Mudryk como baja por lesión de pantorrilla."),
    ("Según newspress1st, el jugador de Shabab Al Ahli Mirsad Sifi habló sobre la importancia del partido ante Al Wahda; no informa de "
     "disponibilidad.",
     "Según newspress1st, el jugador de Shabab Al Ahli Mirsad Sifi habló sobre la importancia del partido ante Al Wahda."),
    ("Según Al Khaleej, Michel González afirmó que Shabab Al Ahli está listo para el partido ante Al Wahda; no informa de bajas ni de "
     "alineación.",
     "Según Al Khaleej, Michel González afirmó que Shabab Al Ahli está listo para el partido ante Al Wahda."),
    ("La fuente menciona la forma reciente de Pharco (D D W D W, empate 0–0 en casa con Tanta SC) pero no contiene información sobre bajas "  # noqa: RUF001
     "ni alineaciones.",
     "La fuente menciona la forma reciente de Pharco (D D W D W, empate 0–0 en casa con Tanta SC)."),  # noqa: RUF001
    # where the absences are cited is the card's own source
    ("Stroud está entre las bajas de Hull citadas en el artículo.", "Stroud está entre las bajas de Hull."),
    ("McBurnie se perderá el partido, según la lista de bajas de Hull citada en el artículo.",
     "McBurnie se perderá el partido, según la lista de bajas de Hull."),
    ("Según la previa, Salah es duda.", "Salah es duda."),
    # a later clause attributed to the text keeps what it says
    ("Bradley está descartado; según el artículo, se perderá el partido.", "Bradley está descartado; se perderá el partido."),
    ("El técnico de El Mansura, Yasser Abdel Wahed, está ultimando la alineación; el artículo dice que se mantiene el núcleo titular.",
     "El técnico de El Mansura, Yasser Abdel Wahed, está ultimando la alineación; se mantiene el núcleo titular."),
    ("FotMob lista a Gerónimo Rivera como lesionado; el artículo indica que son ausencias reportadas, no alineaciones confirmadas.",
     "FotMob lista a Gerónimo Rivera como lesionado; son ausencias reportadas, no alineaciones confirmadas."),
]

NOT_SHOWN = [
    "El informe de lesiones de injuriesandsuspensions.com para Wahda Abu Dhabi está reservado a suscriptores, por lo que no hay nombres "
    "disponibles.",
    "El artículo no contiene información sobre bajas del equipo.",
    "La previa no contiene información sobre bajas ni sanciones.",
    "La noticia no trae nombres de lesionados.",
]
"""A sentence that tells nothing that happened: the page could not be read, or had nothing of who plays."""

KEPT = [
    "No hay bajas reportadas para Al-Dhafra.",
    "Los informes de disponibilidad no coinciden sobre la forma física de El Berkaoui; no hay un dictamen oficial de que se pierda el partido.",
    "Un artículo árabe prevé a Facundo Kruspzky en el once inicial de Al Wahda; es una alineación prevista, no confirmada.",
    "Savio sigue fuera; el entrenador no tiene un plazo claro de regreso.",
    "Marco Rose afirmó que no tiene nuevas preocupaciones por lesiones antes del partido.",
    "Hákon Valdimarsson es el candidato más probable a ser titular en portería, según la previa de Sports Mole; el club solo indica que "
    "está listo para jugar.",
    "El entrenador habló del partido; no habla de lesiones.",
    "El club anunció la baja de Longoni; no informa de plazos.",
    "Mikel Rodríguez está de baja por lesión según el artículo de AS.",
    "Se prevé que Diego Sánchez sea titular; el texto lo califica de previsible, no confirmado.",
]
"""What is about the FACT, or about what a person said or did not say, stays to the letter - the rule of IA-552."""


@pytest.mark.parametrize(("written", "shown"), TAKEN_OUT)
def test_the_note_about_the_reading_goes_and_the_fact_stays(written: str, shown: str) -> None:
    assert tidy(written) == shown
    assert tidy(shown) == shown, "what is shown has nothing left to take out"


@pytest.mark.parametrize("written", NOT_SHOWN)
def test_a_sentence_that_tells_nothing_that_happened_is_not_shown(written: str) -> None:
    assert tidy(written) is None


@pytest.mark.parametrize("written", KEPT)
def test_what_is_about_the_fact_stays_to_the_letter(written: str) -> None:
    assert tidy(written) == written


@pytest.mark.parametrize(("written", "told"), [
    ("Baladiyyat Al Mehalla visitan después al El Seka El Hadid seis días después.",
     "Baladiyyat Al Mehalla visitan después a El Seka El Hadid seis días después."),
    ("El delantero del El Dakhleya llega con cuatro goles.", "El delantero de El Dakhleya llega con cuatro goles."),
    ("Del El Mansura llegan dos bajas.", "De El Mansura llegan dos bajas."),
    ("Recibe al El-Gouna el lunes.", "Recibe a El-Gouna el lunes."),
    # a name that begins with «Al» is written as the Spanish press writes it, and nothing else is a name that begins with «El»
    ("Recibe al Al Hamriyah en casa.", "Recibe al Al Hamriyah en casa."),
    ("El técnico del Al Nasr habló el viernes.", "El técnico del Al Nasr habló el viernes."),
    ("El gol del Elche llegó al final.", "El gol del Elche llegó al final."),
    ("Visita al Elversberg.", "Visita al Elversberg."),
    ("Llegó al El dorado de su carrera.", "Llegó al El dorado de su carrera."),
])
def test_no_contraction_before_a_club_whose_name_begins_with_el(written: str, told: str) -> None:
    assert job.tidy(written, "es") == told
    assert job.tidy(written, "en") == written, "only Spanish"
