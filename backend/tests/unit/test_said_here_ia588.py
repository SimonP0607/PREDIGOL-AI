"""IA-588 (the owner's yes of 26 December 2026: «las palabras de PrediGol, como se dicen en Colombia»): the words of football of another country a Spanish
sentence may bring - a chronicle of the model, a news item told from an outlet of Madrid, what was stored last week - are said as they are said here."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from fbi.api.services import news, reading
from fbi.core.said_here import said_here

SRC = Path(__file__).resolve().parents[2] / "src" / "fbi"


@pytest.mark.parametrize(("written", "said"), [
    ("El portero hizo cinco paradas y dejó la portería a cero.", "El arquero hizo cinco atajadas y dejó el arco en cero."),
    ("Ha dejado su portería a cero en 4 de sus 6 partidos.", "Ha dejado su arco en cero en 4 de sus 6 partidos."),
    ("Remató a portería y hace más tiros a puerta que su rival.", "Remató al arco y hace más tiros al arco que su rival."),
    ("Lazio visita a Inter en la jornada 17 de la Serie A; faltan 21 jornadas.", "Lazio visita a Inter en la fecha 17 de la Serie A; faltan 21 fechas."),
    ("Jornada 17 de la Premier League.", "Fecha 17 de la Premier League."), ("La alineación para la Jornada 1.", "La alineación para la Fecha 1."),
    ("Es el partido del jornada 14 de la liga.", "Es el partido de la fecha 14 de la liga."), ("Sería titular en portería.", "Sería titular en el arco."),
    ("La plantilla del entrenador quedó sin centrocampistas.", "La nómina del técnico quedó sin mediocampistas."),
    ("El exentrenador vuelve al vestuario.", "El extécnico vuelve al camerino."), ("Según el manager, el manager general se va.", "Según el técnico, el manager general se va."),
    ("El entrenador de porteros dejó el club.", "El preparador de arqueros dejó el club."),
    ("Estuvo tres veces en fuera de juego; fueras de juego: 3.", "Estuvo tres veces en fuera de lugar; fueras de lugar: 3."),
    # a word whose gender is the other one takes its article with it
    ("Tras la prórroga ganó en los penaltis.", "Tras el tiempo extra ganó en los penaltis."),
    ("La prórroga, la primera prórroga y el final de la prórroga.", "El tiempo extra, el primer tiempo extra y el final del tiempo extra."),
    ("Si termina empatado, habrá prórroga y, si hace falta, penaltis.", "Si termina empatado, habrá tiempo extra y, si hace falta, penaltis."),
    ("Vuelve al banquillo del Cali; el banquillo, en duda.", "Vuelve a la banca del Cali; la banca, en duda."),
    # IA-652: a draw told as a defeat or a win, and what only looks like one
    ("Fue técnico interino en la derrota de 0-0 ante el Brentford.", "Fue técnico interino en el empate 0-0 ante el Brentford."),
    ("Viene de la derrota por 1-1 ante el Betis y de una victoria 2 - 2.", "Viene del empate 1-1 ante el Betis y de un empate 2 - 2."),
    ("Su victoria 3-3 en casa; el triunfo por 1\u20131.", "Su empate 3-3 en casa; el empate 1\u20131."),
    ("La derrota por 0-1, la victoria 11-1 y la derrota 1-11.", "La derrota por 0-1, la victoria 11-1 y la derrota 1-11."),
    ("La derrota 1-1 (4-3 en penales) ante el Betis.", "La derrota 1-1 (4-3 en penales) ante el Betis."),
    ("Merecía la victoria en el empate 1-1 contra Alvechurch.", "Merecía la victoria en el empate 1-1 contra Alvechurch."),
    # «encajar» goals, and nothing else
    ("Encajó 3 goles y ha encajado en 5 de sus 6 partidos.", "Recibió 3 goles y ha recibido goles en 5 de sus 6 partidos."),
    ("En ese tramo, Real ha marcado 11 y encajado 7; Betis, 9 y 8.", "En ese tramo, Real ha marcado 11 y recibido 7; Betis, 9 y 8."),
    ("Lleva cuatro partidos sin encajar.", "Lleva cuatro partidos sin recibir goles."),
    ("Los goles encajados y el único gol encajado.", "Los goles recibidos y el único gol recibido."),
    ("Encaja en el esquema y el perfil encaja con el club.", "Encaja en el esquema y el perfil encaja con el club."),
    # what looks like one of them and is not
    ("El partido se jugará a puerta cerrada.", "El partido se jugará a puerta cerrada."),
    ("El club trabajó en la parada de selecciones.", "El club trabajó en la parada de selecciones."),
    ("Según La Jornada, el defensor Portero seguirá.", "Según La Jornada, el defensor Portero seguirá."),
    ("Real Madrid ganó 2-0.", "Real Madrid ganó 2-0."), ("", ""),
])
def test_a_sentence_is_said_as_it_is_said_here(written: str, said: str) -> None:
    assert said_here(written) == said
    assert said_here(said) == said, "what is already said here stays"


def test_a_stored_chronicle_is_shown_with_the_words_of_here_and_its_references_as_they_were() -> None:
    section = {"key": "summary", "sentences": [{"text": "Lazio visita a Inter en la jornada 17.", "refs": ["P:fixture"]}]}
    assert reading._as_told(section, spanish=True) == {"key": "summary", "sentences": [{"text": "Lazio visita a Inter en la fecha 17.", "refs": ["P:fixture"]}]}
    assert section["sentences"][0]["text"].endswith("jornada 17."), "what is stored is not touched"  # type: ignore[index]
    assert reading._first_summary({"es": [section], "en": [{"key": "summary", "sentences": [{"text": "Lazio visit Inter on matchday 17."}]}]}) == (
        "Lazio visita a Inter en la fecha 17.", "Lazio visit Inter on matchday 17.")


def test_the_sentence_of_a_news_item_too() -> None:
    assert news.own_summary("El entrenador confirmó que el portero titular no jugará por una lesión.", None) == (
        "El técnico confirmó que el arquero titular no jugará por una lesión.")


WRITTEN_FOR_READERS = ("chronicle/basic_chronicle.py", "chronicle/analysis.py", "chronicle/update.py", "market/rule_text.py", "market/price_glossary.py", "market/matrix.py",
                       "picks/why.py", "tracking/selections.py", "players/families.py", "api/services/selection_intelligence.py", "core/selection_words.py", "intel/h2h.py",
                       "api/services/match_words.py", "api/services/round_names.py", "api/services/share_card.py", "competitions/card.py")
THE_PROVIDER = re.compile(r"\b(?:el proveedor|proveedor de datos|API-Football|data provider|the provider(?:'s)?)\b", re.I)
IN_ITS_OWN_VOICE = ("chronicle/analysis.py", "chronicle/update.py", "market/rule_text.py", "market/price_glossary.py", "people/availability.py")


def _strings(path: Path) -> list[str]:
    """Every string of a module but its comments: a docstring, or the note under a constant, is nobody's reading."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    notes = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in notes]


@pytest.mark.parametrize("module", WRITTEN_FOR_READERS)
def test_what_the_code_writes_for_a_reader_says_them_already(module: str) -> None:
    assert [s for s in _strings(SRC / module) if said_here(s) != s and not s.isidentifier()] == []  # one word alone is a code («plantilla»: by template)


@pytest.mark.parametrize("module", IN_ITS_OWN_VOICE)
def test_no_text_says_whose_the_data_are(module: str) -> None:
    """The owner's rule of 23 December 2026: «Ningún texto que lee un cliente dice de quién son los datos ni pone en «el proveedor» lo que falta»."""
    assert [s for s in _strings(SRC / module) if THE_PROVIDER.search(s)] == []
