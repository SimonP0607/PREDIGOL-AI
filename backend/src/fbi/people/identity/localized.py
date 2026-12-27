"""Spanish and English names of the national teams and the competitions, as aliases for the search (C-10 1.1; AP-B02, AP-B07,
AP-E02). 0 provider requests; nothing here is fetched.

The provider names national teams in English ("Spain", "Germany U21", "Mexico W U17") and competitions in English or in their
own language ("World Cup", "DFB Pokal"). A reader who types «España», «Inglaterra», «Alemania Sub-21», «Mundial» or «Liga de
Campeones» should find them. These names become rows of ``core.entity_aliases`` (``alias_type`` ``localized``, ``languages``
``{es}`` or ``{en}``, ``source`` ``localized``) through the load of our own names (``store.sync_core``), and from there the
search index (``core.search_entries``) - no new table, no new API field.

Where the names come from (``source_detail`` ``cldr-48+reviewed``): the countries and their national teams, ``fbi.core.country_names``;
the competitions, written by hand here. A national team is matched by its provider name (``core.teams.name`` with ``is_national``), a
competition by its name and country (``core.competitions``): an entity the table does not know gets nothing, and an unknown name is
never guessed.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Final

from fbi.core.country_names import COUNTRY_NAMES as COUNTRY_NAMES
from fbi.core.country_names import PROVIDER_COUNTRY as PROVIDER_COUNTRY
from fbi.core.country_names import LocalizedName as LocalizedName
from fbi.core.country_names import team_names as team_names

SOURCE: Final = "localized"
"""The value of ``core.entity_aliases.source`` for these names (migration 0173)."""

SOURCE_DETAIL: Final = "cldr-48+reviewed"

COMPETITION_NAMES: Final[Mapping[tuple[str, str], tuple[tuple[str, ...], tuple[str, ...]]]] = {
    # (provider name, provider country) -> (Spanish names, English names)
    ("World Cup", "World"): (("Copa del Mundo", "Mundial", "Copa Mundial de la FIFA"), ("FIFA World Cup",)),
    ("World Cup - Qualification Africa", "World"): (("Eliminatorias al Mundial África", "Clasificación al Mundial África"),
                                                    ("World Cup Qualifiers Africa",)),
    ("World Cup - Qualification Asia", "World"): (("Eliminatorias al Mundial Asia", "Clasificación al Mundial Asia"),
                                                  ("World Cup Qualifiers Asia",)),
    ("World Cup - Qualification CONCACAF", "World"): (("Eliminatorias al Mundial Concacaf",
                                                       "Clasificación al Mundial Concacaf"),
                                                      ("World Cup Qualifiers CONCACAF",)),
    ("World Cup - Qualification Europe", "World"): (("Eliminatorias al Mundial Europa", "Clasificación al Mundial Europa"),
                                                    ("World Cup Qualifiers Europe",)),
    ("World Cup - Qualification Intercontinental Play-offs", "World"): (("Repesca intercontinental del Mundial",),
                                                                        ("World Cup Intercontinental Play-offs",)),
    ("World Cup - Qualification Oceania", "World"): (("Eliminatorias al Mundial Oceanía", "Clasificación al Mundial Oceanía"),
                                                     ("World Cup Qualifiers Oceania",)),
    ("World Cup - Qualification South America", "World"): (("Eliminatorias Sudamericanas",
                                                            "Eliminatorias al Mundial Sudamérica"),
                                                           ("World Cup Qualifiers South America",)),
    ("Euro Championship", "World"): (("Eurocopa", "Campeonato de Europa"), ("UEFA European Championship", "Euro")),
    ("UEFA Nations League", "World"): (("Liga de Naciones de la UEFA", "Liga de Naciones"), ("Nations League",)),
    ("UEFA U21 Championship", "World"): (("Eurocopa Sub-21",), ("UEFA European Under-21 Championship", "Euro U21")),
    ("UEFA Champions League", "World"): (("Liga de Campeones de la UEFA", "Liga de Campeones", "Champions"),
                                         ("Champions League",)),
    ("UEFA Champions League Women", "World"): (("Liga de Campeones Femenina de la UEFA", "Liga de Campeones Femenina",
                                                "Champions Femenina"), ("Women's Champions League",)),
    ("UEFA Europa League", "World"): (("Liga Europa de la UEFA", "Liga Europa"), ("Europa League",)),
    ("UEFA Europa Conference League", "World"): (("Liga Conferencia de la UEFA", "Conference League"),
                                                 ("UEFA Conference League", "Conference League")),
    ("UEFA Super Cup", "World"): (("Supercopa de Europa", "Supercopa de la UEFA"), ("Super Cup",)),
    ("Copa America", "World"): (("Copa América",), ("CONMEBOL Copa America",)),
    ("CONMEBOL Libertadores", "World"): (("Copa Libertadores", "Libertadores"), ("Copa Libertadores",)),
    ("CONMEBOL Sudamericana", "World"): (("Copa Sudamericana", "Sudamericana"), ("Copa Sudamericana",)),
    ("CONMEBOL Recopa", "World"): (("Recopa Sudamericana",), ("Recopa Sudamericana",)),
    ("CONCACAF Gold Cup", "World"): (("Copa Oro de la Concacaf", "Copa Oro"), ("Gold Cup",)),
    ("CONCACAF Nations League", "World"): (("Liga de Naciones de la Concacaf",), ("CONCACAF Nations League",)),
    ("CONCACAF Champions League", "World"): (("Copa de Campeones de la Concacaf", "Liga de Campeones de la Concacaf"),
                                             ("CONCACAF Champions Cup",)),
    ("Africa Cup of Nations", "World"): (("Copa Africana de Naciones", "Copa de África"), ("AFCON",)),
    ("Africa Cup of Nations - Qualification", "World"): (("Clasificación a la Copa Africana de Naciones",),
                                                         ("AFCON Qualifiers",)),
    ("Asian Cup", "World"): (("Copa Asiática", "Copa de Asia"), ("AFC Asian Cup",)),
    ("AFC Champions League Elite", "World"): (("Liga de Campeones de la AFC",), ("AFC Champions League Elite",)),
    ("CAF Champions League", "World"): (("Liga de Campeones de la CAF",), ("CAF Champions League",)),
    ("CAF Confederation Cup", "World"): (("Copa Confederación de la CAF",), ("CAF Confederation Cup",)),
    ("CAF Super Cup", "World"): (("Supercopa de la CAF",), ("CAF Super Cup",)),
    ("OFC Champions League", "World"): (("Liga de Campeones de la OFC",), ("OFC Champions League",)),
    ("FIFA Club World Cup", "World"): (("Mundial de Clubes", "Copa Mundial de Clubes de la FIFA"), ("Club World Cup",)),
    ("FIFA Intercontinental Cup", "World"): (("Copa Intercontinental de la FIFA", "Copa Intercontinental"),
                                             ("Intercontinental Cup",)),
    ("World Cup - Women", "World"): (("Mundial Femenino", "Copa Mundial Femenina de la FIFA"), ("FIFA Women's World Cup", "Women's World Cup")),
    ("World Cup - Women - Qualification Europe", "World"): (("Eliminatorias al Mundial Femenino Europa",),
                                                            ("Women's World Cup Qualifiers Europe",)),
    ("World Cup - U20 - Women", "World"): (("Mundial Femenino Sub-20",), ("FIFA U-20 Women's World Cup",)),
    ("Euro Championship - Qualification", "World"): (("Clasificación a la Eurocopa", "Eliminatorias a la Eurocopa"), ("Euro Qualifiers",)),
    ("UEFA Championship - Women", "World"): (("Eurocopa Femenina",), ("UEFA Women's Euro", "Women's Euro")),
    ("UEFA Championship - Women - Qualification", "World"): (("Clasificación a la Eurocopa Femenina",), ("Women's Euro Qualifiers",)),
    ("Friendlies Women", "World"): (("Amistosos de selecciones femeninas",), ("Women's International Friendlies",)),
    ("ASEAN Championship", "World"): (("Campeonato de la ASEAN", "Copa ASEAN"), ("ASEAN Cup",)),
    ("SAFF Championship", "World"): (("Campeonato de la SAFF",), ("SAFF Championship",)),
    ("CAF Women's Champions League", "World"): (("Liga de Campeones Femenina de la CAF",), ("CAF Women's Champions League",)),
    ("Friendlies", "World"): (("Amistosos internacionales", "Partidos amistosos"), ("International Friendlies",)),
    ("Friendlies Clubs", "World"): (("Amistosos de clubes",), ("Club Friendlies",)),
    ("Leagues Cup", "World"): (("Leagues Cup",), ("Leagues Cup",)),
    ("Premier League", "England"): (("Premier League inglesa",), ("English Premier League", "EPL")),
    ("FA Cup", "England"): (("Copa FA", "FA Cup inglesa"), ("Emirates FA Cup",)),
    ("League Cup", "England"): (("Copa de la Liga inglesa", "Carabao Cup"), ("EFL Cup", "Carabao Cup")),
    ("Championship", "England"): (("Championship inglesa",), ("EFL Championship",)),
    ("Community Shield", "England"): (("Supercopa de Inglaterra",), ("FA Community Shield",)),
    ("La Liga", "Spain"): (("LaLiga", "Primera División de España", "Liga española"), ("LaLiga", "Spanish La Liga")),
    ("Segunda División", "Spain"): (("LaLiga Hypermotion", "Segunda División de España"), ("Spanish Segunda Division",)),
    ("Copa del Rey", "Spain"): (("Copa del Rey",), ("Spanish Copa del Rey", "King's Cup")),
    ("Super Cup", "Spain"): (("Supercopa de España",), ("Spanish Super Cup",)),
    ("Bundesliga", "Germany"): (("Bundesliga alemana",), ("German Bundesliga",)),
    ("DFB Pokal", "Germany"): (("Copa de Alemania",), ("German Cup", "DFB Cup")),
    ("Super Cup", "Germany"): (("Supercopa de Alemania",), ("German Super Cup",)),
    ("Serie A", "Italy"): (("Serie A italiana", "Liga italiana"), ("Italian Serie A",)),
    ("Coppa Italia", "Italy"): (("Copa de Italia",), ("Italian Cup",)),
    ("Super Cup", "Italy"): (("Supercopa de Italia",), ("Italian Super Cup", "Supercoppa Italiana")),
    ("Ligue 1", "France"): (("Ligue 1 francesa", "Liga francesa"), ("French Ligue 1",)),
    ("Coupe de France", "France"): (("Copa de Francia",), ("French Cup",)),
    ("Trophée des Champions", "France"): (("Supercopa de Francia",), ("French Super Cup", "Champions Trophy")),
    ("Eredivisie", "Netherlands"): (("Eredivisie neerlandesa", "Liga neerlandesa"), ("Dutch Eredivisie",)),
    ("KNVB Beker", "Netherlands"): (("Copa de los Países Bajos",), ("Dutch Cup", "KNVB Cup")),
    ("Super Cup", "Netherlands"): (("Supercopa de los Países Bajos",), ("Johan Cruyff Shield",)),
    ("Primeira Liga", "Portugal"): (("Liga portuguesa", "Primera Liga de Portugal"), ("Liga Portugal",)),
    ("Taça de Portugal", "Portugal"): (("Copa de Portugal",), ("Portuguese Cup",)),
    ("Taça da Liga", "Portugal"): (("Copa de la Liga de Portugal",), ("Portuguese League Cup",)),
    ("Süper Lig", "Turkey"): (("Superliga turca", "Liga turca"), ("Turkish Super League",)),
    ("Türkiye Kupası", "Turkey"): (("Copa de Turquía",), ("Turkish Cup",)),  # noqa: RUF001 - the provider spells it so
    ("Super Cup", "Turkey"): (("Supercopa de Turquía",), ("Turkish Super Cup",)),
    ("Premiership", "Scotland"): (("Premiership escocesa", "Liga escocesa"), ("Scottish Premiership",)),
    ("Liga MX", "Mexico"): (("Liga MX",), ("Mexican Liga MX",)),
    ("Major League Soccer", "USA"): (("MLS",), ("MLS",)),
    ("Liga Profesional Argentina", "Argentina"): (("Liga Profesional de Fútbol", "Liga argentina"),
                                                  ("Argentine Primera Division",)),
    ("Serie A", "Brazil"): (("Brasileirão", "Liga brasileña"), ("Brasileirao", "Brazilian Serie A")),
    ("Copa Do Brasil", "Brazil"): (("Copa de Brasil",), ("Brazilian Cup",)),
    ("Mineiro - 1", "Brazil"): (("Campeonato Mineiro",), ("Campeonato Mineiro",)),
    ("Primera División RFEF - Group 1", "Spain"): (("Primera Federación Grupo 1", "Primera RFEF Grupo 1"), ("Primera Federacion Group 1",)),
    ("Primera División RFEF - Group 2", "Spain"): (("Primera Federación Grupo 2", "Primera RFEF Grupo 2"), ("Primera Federacion Group 2",)),
    ("Primera División Femenina", "Spain"): (("Liga F", "Liga femenina de España"), ("Liga F",)),
    ("Premier League", "Wales"): (("Cymru Premier", "Liga de Gales"), ("Cymru Premier", "Welsh Premier League")),
    ("Botola Pro", "Morocco"): (("Liga de Marruecos",), ("Moroccan Botola",)),
    ("FNL", "Czech-Republic"): (("Segunda División de Chequia",), ("Czech National Football League",)),
}
"""(the provider's name, the provider's country) of a competition -> (Spanish names, English names). Only competitions whose
usual name in a language is not already the provider's; the rest are found by their own name."""


def competition_names(provider_name: str, country: str) -> Iterator[LocalizedName]:
    """The Spanish and English names of a competition, by its provider name and country; nothing when it is not listed."""
    names = COMPETITION_NAMES.get((provider_name.strip(), (country or "").strip()))
    if names is None:
        return
    es_names, en_names = names
    for text in es_names:
        yield LocalizedName(text, "es")
    for text in en_names:
        yield LocalizedName(text, "en")
