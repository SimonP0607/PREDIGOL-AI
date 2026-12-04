"""One name per country (IA-269, second audit C-16): ``countries-v1``. Pure; here, beside ``confederation``, so the news store and the
Admin Console's coverage read the same table.

The audit found «España» and «Spain» as two countries of the news bank (788 and 129 stories, 4 Dec 2026): the provider writes a team's
country in English («Spain», ``core.teams.country``) and the source directory in Spanish («España», ``pais``). A story's country is now
always the provider's English name, whatever wrote it; a name this table does not know is kept as written (never guessed).
"""

from __future__ import annotations

import unicodedata
from typing import Final

VERSION: Final = "countries-v1"

_ES: Final[dict[str, str]] = {
    "espana": "Spain", "inglaterra": "England", "escocia": "Scotland", "gales": "Wales", "irlanda": "Ireland",
    "irlanda del norte": "Northern-Ireland", "alemania": "Germany", "italia": "Italy", "francia": "France", "paises bajos": "Netherlands",
    "holanda": "Netherlands", "belgica": "Belgium", "suiza": "Switzerland", "turquia": "Turkey", "grecia": "Greece", "dinamarca": "Denmark",
    "suecia": "Sweden", "noruega": "Norway", "finlandia": "Finland", "polonia": "Poland", "croacia": "Croatia", "serbia": "Serbia",
    "rusia": "Russia", "ucrania": "Ukraine", "republica checa": "Czech-Republic", "chequia": "Czech-Republic", "rumania": "Romania",
    "hungria": "Hungary", "mexico": "Mexico", "estados unidos": "USA", "ee. uu.": "USA", "eeuu": "USA", "ee.uu.": "USA",
    "canada": "Canada", "brasil": "Brazil", "peru": "Peru", "egipto": "Egypt", "iran": "Iran", "tailandia": "Thailand",
    "japon": "Japan", "corea del sur": "South-Korea", "arabia saudita": "Saudi-Arabia", "arabia saudi": "Saudi-Arabia",
    "emiratos arabes unidos": "United-Arab-Emirates", "catar": "Qatar", "marruecos": "Morocco", "argelia": "Algeria", "tunez": "Tunisia",
    "sudafrica": "South-Africa", "singapur": "Singapore", "costa rica": "Costa-Rica", "el salvador": "El-Salvador",
    "republica dominicana": "Dominican-Republic", "nueva zelanda": "New-Zealand", "panama": "Panama",
}
"""Spanish names the source directory uses, to the provider's English. Names that are the same in both (Colombia, Argentina, Chile,
Portugal, Uruguay...) need no entry."""
_EN: Final[dict[str, str]] = {
    "united states": "USA", "us": "USA", "south korea": "South-Korea", "saudi arabia": "Saudi-Arabia", "czech republic": "Czech-Republic",
    "costa rica": "Costa-Rica", "el salvador": "El-Salvador", "south africa": "South-Africa", "northern ireland": "Northern-Ireland",
    "new zealand": "New-Zealand", "united arab emirates": "United-Arab-Emirates", "dominican republic": "Dominican-Republic",
    "holland": "Netherlands",
}
"""English spellings the provider writes with a hyphen."""


def _key(name: str) -> str:
    folded = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return " ".join(folded.lower().replace("-", " ").split())


def canonical(name: str | None) -> str:
    """The provider's English name of a country (``""`` for none). «España», «espana» and «Spain» are all «Spain»."""
    raw = " ".join((name or "").split())
    if not raw:
        return ""
    key = _key(raw)
    return _ES.get(key) or _EN.get(key) or _ES.get(key.replace(" ", "")) or raw


__all__ = ["VERSION", "canonical"]
