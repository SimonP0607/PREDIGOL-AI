"""The reader's own country, for a name that is many teams' (UX-578, IA-638).

WHY. «Nacional» plays in Portugal, in Uruguay, in Paraguay, in Bolivia and in Colombia, and whoever reads in Colombia means Atlético Nacional. The bot of Telegram was the
first to know it (UX-578); the page's search put that one fifth. Both follow the rule written here.

THE RULE. Of the teams a name finds, one of the reader's country comes first when what was typed is a whole word of its name and it plays in the first division of that country
(``IN_ITS_FIRST_DIVISION``): «boca» is the one of Buenos Aires in Colombia too, and not the Boca Juniors de Cali of its second division. The bot, which has to choose one, also gives
the country's other teams a little, to break a tie (``near``); the page, which shows them all, leaves them where they were.

Words and numbers: nothing here reads a database or a provider, and nothing is of PrediGol Intelligence, so the page, the bot and the messenger may all say it.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from datetime import timedelta
from functools import cache
from typing import Final

from fbi.core.country_names import COUNTRY_NAMES, PROVIDER_COUNTRY

HOME: Final[dict[str, str]] = {
    "America/Bogota": "Colombia", "America/Mexico_City": "Mexico", "America/Monterrey": "Mexico", "America/Tijuana": "Mexico", "America/Cancun": "Mexico",
    "America/Argentina/Buenos_Aires": "Argentina", "America/Buenos_Aires": "Argentina", "America/Santiago": "Chile", "America/Lima": "Peru", "America/Guayaquil": "Ecuador",
    "America/Caracas": "Venezuela", "America/Montevideo": "Uruguay", "America/Asuncion": "Paraguay", "America/La_Paz": "Bolivia", "America/Sao_Paulo": "Brazil",
    "America/Costa_Rica": "Costa-Rica", "America/Panama": "Panama", "America/Guatemala": "Guatemala", "America/Tegucigalpa": "Honduras", "America/El_Salvador": "El-Salvador",
    "Europe/Madrid": "Spain", "Europe/London": "England", "Europe/Rome": "Italy", "Europe/Paris": "France", "Europe/Berlin": "Germany", "Europe/Lisbon": "Portugal",
}
"""The country of a reader by their time zone, as the catalogue of teams writes it; the rest have none."""
NO_TIER: Final = 99
"""A team seen in no competition lately, and a country whose first division is not followed."""
IN_ITS_FIRST_DIVISION: Final = 0.3
OF_THE_COUNTRY: Final = 0.05
"""What a team of the reader's country gains, on the scale both searches order names by: a name that begins as what was typed is worth 1, and one that has it inside, 0,9."""
SEEN: Final = timedelta(days=200)
"""How far back a team's division is looked for: a season and its holidays."""
_SAID_SO: Final[Mapping[str, str]] = {"Bosnia": "BA", "Macedonia": "MK", "Trinidad And Tobago": "TT"}
"""How the provider's catalogue of countries writes the ones it names in no other way we have."""


def _key(name: str) -> str:
    """A name without case, accents or signs, as ``core.search_key`` writes it: «Costa-Rica» is «costa rica»."""
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if not unicodedata.combining(c))))


@cache
def _codes() -> Mapping[str, str]:
    """Every way of saying a country - its code, its names in Spanish and in English, the provider's - and its code."""
    names = {name: code for code, both in COUNTRY_NAMES.items() for of in both for name in of} | dict(PROVIDER_COUNTRY) | dict(_SAID_SO)
    return {_key(code): code for code in COUNTRY_NAMES} | {_key(name): code for name, code in names.items()}


def code(country: str | None) -> str | None:
    """The code of a country told by its code («co», «GB-ENG»), by its name («Colombia», «Costa-Rica», «Países Bajos») or by the time zone of a reader (``HOME``:
    «America/Bogota»), which is what a page knows of them; None when it is none we know."""
    said = country or ""
    return _codes().get(_key(HOME.get(said, said)))


@cache
def keys(country: str | None) -> tuple[str, ...]:
    """The search keys (``core.search_key``) of every name the catalogue of teams may give a country; none for one we do not know."""
    of = code(country)
    return () if of is None else tuple(sorted(k for k, c in _codes().items() if c == of and k != _key(of)))


def near(*, whole: bool, tier: int, first: int) -> float:
    """What a team of the reader's country gains in the bot. ``whole``: what was typed is a whole word of its name; ``tier``, the best division it plays in; ``first``, the tier of its
    country's first one (``NO_TIER`` when not known)."""
    return IN_ITS_FIRST_DIVISION if whole and tier <= first else OF_THE_COUNTRY
