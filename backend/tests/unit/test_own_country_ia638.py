"""IA-638: the reader's own country (``fbi.core.own_country``), the one rule of the page's search and of the bot of Telegram."""

from __future__ import annotations

import pytest

from fbi.core import own_country as own
from fbi.core.country_names import COUNTRY_NAMES, PROVIDER_COUNTRY


@pytest.mark.parametrize(("said", "code"), [
    ("CO", "CO"), ("co", "CO"), ("Colombia", "CO"), (" colombia ", "CO"), ("Costa-Rica", "CR"), ("costa rica", "CR"), ("El-Salvador", "SV"), ("GB-ENG", "GB-ENG"),
    ("England", "GB-ENG"), ("Inglaterra", "GB-ENG"), ("USA", "US"), ("Estados Unidos", "US"), ("Türkiye", "TR"), ("Turkey", "TR"), ("Bosnia", "BA"), ("Perú", "PE"),
    ("America/Bogota", "CO"), ("Europe/London", "GB-ENG"), ("America/New_York", None),
    ("", None), (None, None), ("XX", None), ("Ejemplandia", None), ("'; --", None),
])
def test_a_country_is_known_by_its_code_by_its_names_and_by_a_reader_s_time_zone(said: str | None, code: str | None) -> None:
    assert own.code(said) == code


def test_each_name_is_of_one_country_only() -> None:
    assert {name for country, both in COUNTRY_NAMES.items() for of in both for name in of if own.code(name) != country} == set()
    assert {name for name, country in PROVIDER_COUNTRY.items() if own.code(name) != country} == set()
    assert all(own.code(country) == country for country in COUNTRY_NAMES)


def test_the_keys_are_the_ways_the_catalogue_may_write_it() -> None:
    assert own.keys("CO") == ("colombia",) and set(own.keys("US")) >= {"usa", "united states"} and "us" not in own.keys("US")
    assert own.keys("XX") == own.keys(None) == ()
    for home in own.HOME.values():  # each as the catalogue of teams writes it
        assert own._key(home) in own.keys(home), home


def test_what_a_team_of_the_country_gains() -> None:
    assert own.near(whole=True, tier=2, first=2) == own.IN_ITS_FIRST_DIVISION, "Atlético Nacional, of Colombia's first division"
    assert own.near(whole=True, tier=7, first=2) == own.OF_THE_COUNTRY, "the Boca Juniors de Cali, of its second"
    assert own.near(whole=False, tier=2, first=2) == own.OF_THE_COUNTRY, "«inter» is not a word of «Internacional»"
    assert own.near(whole=True, tier=own.NO_TIER, first=2) == own.OF_THE_COUNTRY, "a team seen in no competition lately"
    assert 0 < own.OF_THE_COUNTRY < 0.1 < own.IN_ITS_FIRST_DIVISION < 1, "it moves a team among the ones of its name, never one that was not asked for"
