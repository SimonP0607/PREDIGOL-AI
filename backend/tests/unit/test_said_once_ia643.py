"""IA-643: a piece of news beside a pick names its outlet once, and two phrases an extractor writes in a Spanish nobody speaks. The sentences are the ones of 30 Dec 2026."""

from __future__ import annotations

import pytest

from fbi.ai import claim_text
from fbi.picks.ideas import answers

from .idea_matches import news_item, sheet_of


@pytest.mark.parametrize(("said", "outlet", "told"), [
    ("Brad Spencer (rodilla) seguirá de baja, según la noticia de BBC Sport.", "BBC Sport", "Brad Spencer (rodilla) seguirá de baja."),
    ("Haroun lesionado y fuera, según Bawler.", "bawler.ai", "Haroun lesionado y fuera."),
    ("Dina Ebimbe es baja por lesión de isquiotibiales según la alineación publicada por Bundesliga.", "Bundesliga", "Dina Ebimbe es baja por lesión de isquiotibiales."),
    ("Según Sports Mole, George Stanger es duda para el partido del fin de semana.", "Sports Mole", "George Stanger es duda para el partido del fin de semana."),
    ("Spittal, duda por cuádriceps según The Football Faithful.", "The Football Faithful", "Spittal, duda por cuádriceps."),
    ("Tahith Chong no disponible, según Wilder.", "The Yorkshire Post", "Tahith Chong no disponible, según Wilder."),
    ("Ryan Giles no entrena desde hace días, según Hull Live.", "Hull Daily Mail", "Ryan Giles no entrena desde hace días, según Hull Live."),
    ("Mateta está lesionado y fuera.", "BBC Sport", "Mateta está lesionado y fuera."),
    ("Mateta fuera, según Terra.", None, "Mateta fuera, según Terra.")])
def test_the_outlet_beside_a_sentence_is_not_named_in_it(said: str, outlet: str | None, told: str) -> None:
    assert claim_text.without_teller(said, outlet) == told


def test_nor_in_english() -> None:
    assert claim_text.without_teller("Vrousai out for Rio Ave through injury, per Terra.", "Terra", english=True) == "Vrousai out for Rio Ave through injury."
    assert claim_text.without_teller("Haroun injured and out, according to Bawler.", "bawler.ai", english=True) == "Haroun injured and out."
    assert claim_text.without_teller("Radinio Balker unavailable per the preview.", "everythingsportsnews.com", english=True) == "Radinio Balker unavailable per the preview."


def test_a_pick_tells_it_so() -> None:
    line = news_item("n1", player="Brad Spencer", side="away", kind="injury", assertion="out", status="CONFIRMED", outlet="BBC Sport",
                     es="Brad Spencer (rodilla) seguirá de baja, según la noticia de BBC Sport.", en="Brad Spencer stays out, per BBC Sport.")
    told = answers._told(line, sheet_of(news=[line]))
    assert (told["es"], told["en"]) == ("Brad Spencer (rodilla) seguirá de baja.", "Brad Spencer stays out.")
    assert answers._with_level(told, 0) == "Brad Spencer (rodilla) seguirá de baja (confirmada, BBC Sport)."


@pytest.mark.parametrize(("said", "ours"), [
    ("Boyes está baja por una lesión de gemelo.", "Boyes es baja por una lesión de gemelo."), ("Milne está baja para el partido.", "Milne es baja para el partido."),
    ("Lasme está baja.", "Lasme es baja."), ("Lasme está de baja por lesión.", "Lasme está de baja por lesión."), ("La moral está baja en el equipo.", "La moral está baja en el equipo."),
    ("Callum McGregor tiene una duda para el partido.", "Callum McGregor es duda para el partido."),
    ("El técnico tiene una duda en la portería.", "El técnico tiene una duda en la portería.")])
def test_who_misses_a_match_is_said_as_it_is_said(said: str, ours: str) -> None:
    assert claim_text.plainly(said) == ours
