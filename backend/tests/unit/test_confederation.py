"""IA-262: a competition is read in its own confederation (pure)."""

from __future__ import annotations

import pytest

from fbi.competitions.confederation import confederation


@pytest.mark.parametrize(("country", "conf"), [
    ("England", "UEFA"), ("Scotland", "UEFA"), ("Israel", "UEFA"), ("Turkey", "UEFA"), ("Kazakhstan", "UEFA"),
    ("Brazil", "CONMEBOL"), ("Colombia", "CONMEBOL"), ("Paraguay", "CONMEBOL"), ("Ecuador", "CONMEBOL"), ("Bolivia", "CONMEBOL"),
    ("Mexico", "CONCACAF"), ("USA", "CONCACAF"), ("Saudi-Arabia", "AFC"), ("Australia", "AFC"), ("Egypt", "CAF"),
    ("World", None), (None, None), ("", None), ("Atlantis", None),
])
def test_each_country_has_its_confederation_or_none(country: str | None, conf: str | None) -> None:
    assert confederation(country) == conf


def test_a_text_that_calls_non_european_places_european_is_caught_and_a_competition_name_is_not() -> None:
    from fbi.competitions.confederation import names_europe_wrongly

    assert names_europe_wrongly("Fluminense busca seguir en las plazas europeas.", "Brazil") == "europeas"
    assert names_europe_wrongly("Fluminense seeks to keep their place in the European places.", "Brazil") == "european"
    assert names_europe_wrongly("Fluminense pelea por las plazas internacionales.", "Brazil") is None
    assert names_europe_wrongly("El Arsenal pelea por las plazas europeas.", "England") is None
    assert names_europe_wrongly("Al Hilal juega la AFC Champions League Elite.", "Saudi-Arabia",
                                names=("AFC Champions League Elite",)) is None
    assert names_europe_wrongly("Sacramento avanza en la Champions League.", "USA") == "champions league"
    assert names_europe_wrongly("Cualquier texto europeo.", "World") is None


def test_a_confederations_own_champions_league_is_not_europe_ia318() -> None:
    """IA-318 (readers' chronicles of 7 days, 6-dic-2026): 18 of 77 chronicles of Asian leagues were hidden from the reader for telling a
    past result «en la AFC Champions League Two»: the reading takes out only the match's own competition name."""
    from fbi.competitions.confederation import names_europe_wrongly

    for text in ("Al-Hilal empató 2-2 con Neftchi en la AFC Champions League Elite.", "Machida won 2-1 in the AFC Champions League Two.",
                 "Al Ahly ganó en la CAF Champions League.", "Ganó en la Liga de Campeones de la AFC.", "Won in the OFC Champions League."):
        assert names_europe_wrongly(text, "Japan", names=("J1 League",)) is None, text
    assert names_europe_wrongly("Machida sueña con la Champions League.", "Japan") == "champions league"
    assert names_europe_wrongly("Ganó en la Liga de Campeones.", "Japan") == "liga de campeones"
    assert names_europe_wrongly("Pelea por los puestos europeos tras ganar en la AFC Champions League Two.", "Japan") == "europeos"

