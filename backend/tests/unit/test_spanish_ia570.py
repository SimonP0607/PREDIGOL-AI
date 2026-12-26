"""IA-570: whether a stored sentence reads as Spanish (``fbi.api.services.spanish``). The sentences are the shapes production writes, with
invented names: the ones of the first list were kept from the reader until this change."""

from __future__ import annotations

import pytest

from fbi.api.services import spanish
from fbi.api.services.spanish import reads_as_spanish

KEPT_BACK_BEFORE = [
    "Preparador espera tenerlo disponible pese a problemas de ingle.",
    "El Medio lista a Jugador Uno como duda.",
    "Jugador Uno sigue lesionado y no disponible.",
    "Jugador Dos tiene una distensión de cadera.",
    "La fuente lista a Jugador Tres (Club Uno) como lesionado.",
    "Jugador Uno (Club Uno) está lesionado.",
    "Jugador Dos aparece como lesionado.",  # every word is Spanish, and Portuguese too
    "Jugador Dos aparece como duda.",
    "Club Uno se espera que siga sin Jugador Dos.",
    "Jugador Uno fue dado de baja: no podrá jugar tras su expulsión en Club Dos.",
    "Diario Uno (26/12/2026) dice que Jugador Tres sigue fuera.",
    "Según liga.com.au, Jugador Cuatro está suspendido.",  # a web address is not a Portuguese «com»
    "Jugador Cinco (ศุภชัย ใจเด็ด) está lesionado y seguirá ausente.",  # nor his name in his own letters another language
    "Jugador Seis y Jugador Siete son bajas de larga duración.",
    "El goleador ha vuelto a entrenar e intentará llegar al partido.",  # «e» before an «i» is Spanish
    "Jugador Uno afronta un control de fitness de último momento.",
]
ANOTHER_LANGUAGE = [
    "Giocatore Uno è assente per il derby.",
    "La Squadra comunica che Giocatore Due è tra gli indisponibili per la gara.",
    "Il Giornale indica Giocatore Tre tra i probabili assenti per infortunio.",
    "O treinador indicou que Jogador Um continua indisponível, mas o regresso estará para breve.",
    "Jogador Dois está suspenso para o jogo, segundo a rádio.",
    "Jogador Três está lesionado e fora.",
    "Jogador Quatro está ausente por lesão muscular.",
    "Jogador Cinco está em risco de cumprir um jogo de suspensão se receber um quinto cartão amarelo.",
    "Joueur Un est absent pour une blessure au genou.",
    "Spieler Eins fehlt wegen einer Verletzung und ist nicht dabei.",
    "Speler Een is geblesseerd en mist de wedstrijd.",
    "Oyuncu Bir sakatlığı nedeniyle maçta forma giyemeyecek.",  # noqa: RUF001
    "Igrač Jedan nije u konkurenciji zbog ozljede.",
    "Player One is out injured and will miss the match.",
    "Ο Παίκτης Ένα είναι τραυματίας και δεν θα αγωνιστεί.",  # noqa: RUF001
    "",
    "Jugador Uno",
    "baja",
]


@pytest.mark.parametrize("text", KEPT_BACK_BEFORE)
def test_a_plain_spanish_sentence_reads_as_spanish(text: str) -> None:
    assert reads_as_spanish(text)


@pytest.mark.parametrize("text", ANOTHER_LANGUAGE)
def test_a_sentence_of_another_language_does_not(text: str) -> None:
    assert not reads_as_spanish(text)


def test_a_name_never_decides_it_either_way() -> None:
    assert reads_as_spanish("The Paper indica que Will Van Der Uno sigue de baja."), "the names of a person and of an outlet are not English"
    assert not reads_as_spanish("El Nacional: La Liga, Los Angeles, Las Palmas."), "nor is a list of names Spanish"


def test_the_three_lists_say_what_they_are() -> None:
    assert spanish.SPANISH_ONLY < spanish.SPANISH
    assert not spanish.SPANISH & spanish.OTHER
    for words in (spanish.SPANISH, spanish.OTHER):
        assert all(w == w.lower() and w.isalpha() for w in words)
    assert all(set(w) <= spanish.LETTERS for w in spanish.SPANISH), "a Spanish word is written with the letters of Spanish"
