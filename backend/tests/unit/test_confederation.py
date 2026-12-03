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
