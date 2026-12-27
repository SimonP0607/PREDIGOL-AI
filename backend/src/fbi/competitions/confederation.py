"""The football confederation a competition's country belongs to (IA-262): pure, no fbi import.

Why: the code PrediGol uses internally for «the places that lead to a continental club competition» is ``europe``, a name from the
first leagues it covered. Told to a writer, that word made chronicles of Brazilian, Paraguayan or Ecuadorian leagues speak of
«European places» (measured on 3 Dec 2026: 20 of 35 Brazilian chronicles, 15 of 20 Paraguayan and 8 of 16 Ecuadorian of the last
30 days). A competition is read in its own confederation: the continental places of CONMEBOL lead to the Libertadores or the
Sudamericana, never to Europe - and WHICH of them a given position leads to is a rule of each season that PrediGol only states
when it has it.

Country names are the provider's (API-Football: «Saudi-Arabia», «South-Korea», «Costa-Rica»). A country not listed, or «World»,
has no confederation here (``None``): nothing is assumed about it.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Final, Literal

Confederation = Literal["UEFA", "CONMEBOL", "CONCACAF", "AFC", "CAF", "OFC"]

_MEMBERS: Final[dict[Confederation, frozenset[str]]] = {
    "UEFA": frozenset({
        "Albania", "Andorra", "Armenia", "Austria", "Azerbaijan", "Belarus", "Belgium", "Bosnia", "Bulgaria", "Croatia", "Cyprus",
        "Czech-Republic", "Denmark", "England", "Estonia", "Faroe-Islands", "Finland", "France", "Georgia", "Germany", "Gibraltar",
        "Greece", "Hungary", "Iceland", "Ireland", "Israel", "Italy", "Kazakhstan", "Kosovo", "Latvia", "Liechtenstein", "Lithuania",
        "Luxembourg", "Macedonia", "North-Macedonia", "Malta", "Moldova", "Montenegro", "Netherlands", "Northern-Ireland", "Norway",
        "Poland", "Portugal", "Romania", "Russia", "San-Marino", "Scotland", "Serbia", "Slovakia", "Slovenia", "Spain", "Sweden",
        "Switzerland", "Turkey", "Ukraine", "Wales"}),
    "CONMEBOL": frozenset({"Argentina", "Bolivia", "Brazil", "Chile", "Colombia", "Ecuador", "Paraguay", "Peru", "Uruguay",
                           "Venezuela"}),
    "CONCACAF": frozenset({"Antigua-And-Barbuda", "Aruba", "Barbados", "Belize", "Bermuda", "Canada", "Costa-Rica", "Cuba", "Curacao",
                           "Dominican-Republic", "El-Salvador", "Grenada", "Guadeloupe", "Guatemala", "Haiti", "Honduras", "Jamaica", "Mexico",
                           "Nicaragua", "Panama", "Suriname", "Trinidad-And-Tobago", "USA"}),
    "AFC": frozenset({"Australia", "Bahrain", "Bangladesh", "Bhutan", "Cambodia", "China", "Chinese-Taipei", "Hong-Kong", "India", "Indonesia",
                      "Iran", "Iraq", "Japan", "Jordan", "Kuwait", "Kyrgyzstan", "Laos", "Lebanon", "Macau", "Malaysia", "Maldives", "Mongolia",
                      "Myanmar", "Nepal", "Oman", "Pakistan", "Palestine", "Philippines", "Qatar", "Saudi-Arabia", "Singapore", "South-Korea",
                      "Syria", "Tajikistan", "Thailand", "Turkmenistan", "UAE", "United-Arab-Emirates", "Uzbekistan", "Vietnam", "Yemen"}),
    "CAF": frozenset({"Algeria", "Angola", "Benin", "Botswana", "Burkina-Faso", "Burundi", "Cameroon", "Congo", "Congo-DR", "Egypt", "Eswatini",
                      "Ethiopia", "Gabon", "Gambia", "Ghana", "Guinea", "Ivory-Coast", "Kenya", "Lesotho", "Liberia", "Libya", "Malawi", "Mali",
                      "Mauritania", "Mauritius", "Morocco", "Namibia", "Nigeria", "Rwanda", "Senegal", "Somalia", "South-Africa", "Sudan",
                      "Tanzania", "Togo", "Tunisia", "Uganda", "Zambia", "Zimbabwe"}),
    "OFC": frozenset({"Fiji", "New-Zealand", "Papua-New-Guinea", "Tahiti"}),
}


def confederation(country: str | None) -> Confederation | None:
    """The confederation of a provider's country name, or None when PrediGol does not know it («World», a country not listed)."""
    if not country:
        return None
    for conf, members in _MEMBERS.items():
        if country in members:
            return conf
    return None


Continent = Literal["Europa", "América del Sur", "América del Norte", "América Central y el Caribe", "Asia", "África", "Oceanía", "Mundial"]
_CONTINENT_OF: Final[dict[str, Continent]] = {
    "UEFA": "Europa", "CONMEBOL": "América del Sur", "CONCACAF": "América Central y el Caribe", "AFC": "Asia", "CAF": "África",
    "OFC": "Oceanía", "FIFA": "Mundial"}
_ELSEWHERE: Final[dict[str, Continent]] = {
    # countries whose confederation is not their continent's, or that are in another part of the Americas than most of its members
    "Australia": "Oceanía", "Israel": "Asia", "Kazakhstan": "Asia", "Armenia": "Asia", "Azerbaijan": "Asia", "Georgia": "Asia",
    "Bermuda": "América del Norte", "Canada": "América del Norte", "Mexico": "América del Norte", "USA": "América del Norte",
    "Suriname": "América del Sur"}


def continent(country: str | None, conf: str | None = None) -> Continent | None:
    """IA-494 (the owner's first axis, 4.1: «País, continente y confederación»): the continent of a competition, in Spanish - of its country,
    which is not always its confederation's (Australia plays in Asia's, Israel in Europe's; Turkey is counted in Europe, where it plays) and,
    for an international competition («World»), of the confederation that runs it: FIFA's are of the whole world. None when neither is known."""
    if country in _ELSEWHERE:
        return _ELSEWHERE[str(country)]
    own = confederation(country)
    if own is not None:
        return _CONTINENT_OF[own]
    if country in (None, "World") and conf is not None:
        return "América del Norte" if conf == "CONCACAF" else _CONTINENT_OF.get(conf)
    return None


EUROPEAN: Final = re.compile(r"\beurop\w*|\buefa\b|(?<!afc )(?<!caf )(?<!ofc )(?<!concacaf )\bchampions league\b|\bconference league\b"
                             r"|\bliga de campeones\b(?! de la (?:afc|caf|concacaf|ofc)\b)|\bliga europa\b")
"""Europe and its club competitions, on folded text (no accents, lower case), in Spanish or English. IA-318: a confederation's own Champions
League is not Europe's - «AFC Champions League Elite / Two», «CAF Champions League», «Liga de Campeones de la AFC». The reading hid 18 of
the 77 readers' chronicles of Asian leagues of 7 days (6-dic-2026) for a result told «en la AFC Champions League Two»: the guard took
out only the match's own competition, not the one of a past result."""


def fold(text: str) -> str:
    """Lower case without accents."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def names_europe_wrongly(text: str, country: str | None, *, names: tuple[str, ...] = ()) -> str | None:
    """The European word a text uses for a competition of another confederation (``names``, such as the competition's own name, are
    taken out first), or None. A country with no known confederation is never judged."""
    conf = confederation(country)
    if conf is None or conf == "UEFA":
        return None
    for n in sorted((n for n in names if n), key=len, reverse=True):
        text = text.replace(n, " ")
    m = EUROPEAN.search(fold(text))
    return None if m is None else m.group(0)


__all__ = ["EUROPEAN", "Confederation", "Continent", "confederation", "continent", "fold", "names_europe_wrongly"]
