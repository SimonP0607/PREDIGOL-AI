"""IA-549 (the owner's fourth axis, «redacción más humana, futbolística y atractiva»: the names): A COMPETITION, BY THE NAME THE PAGE GIVES
IT - AND WITH ITS COUNTRY WHEN THE NAME ALONE IS NOT ONE COMPETITION.

The provider names a competition in its own English, and often with a common noun. Of the 200 competitions followed on 24-dic-2026, twenty
names are carried by more than one: «Super Cup» by eleven, «Primera División» by five, «Premier League» by four (England, Egypt, Russia,
Ukraine), «League Cup» by four, «FA Cup» and «Cup» by three, and «Championship», «League One», «Serie A», «Bundesliga», «Pro League»,
«Division 1» and eight more by two. A chronicle told them as they come (read in production on 24-dic-2026): «El Gouna FC recibe a
Ghazl El Mehalla en la jornada 13 de Premier League» - Egypt's -, «Emirates Club recibe a Dibba Al Hisn en la jornada 15 de Division 1»
- the Emirates' second tier, and Saudi Arabia's is called the same -, «Livingston recibe a Stenhousemuir en la jornada 20 de
Championship» - Scotland's -, «…en las semifinales de Emperor Cup»; and «FA Cup» of a match of Ayr United, which is the Scottish Cup.

The page already names them (IA-511; ``web/src/product/matches/country.ts``: ``tournamentName`` and ``domesticName``, with the web's own
dictionaries), and shows each beside its country. These are the same tables - a test keeps them the same, as IA-543 does with the reasons
of an absence - and what a sentence needs besides: the country, in words, when the name is carried by another competition followed
(``told``), and the article Spanish gives it («de la Premier League», «del EFL Trophy», «de LaLiga»: ``said``).

Pure: no database, no clock. The competitions followed are the sheets' (``fbi.competitions.sheet``, IA-487) and the ones being added (``config/expansion.yaml``)."""

from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache
from typing import Final

from fbi.competitions import sheet
from fbi.migration.config import expansion_batches
from fbi.people.identity import localized

TOURNAMENT: Final[dict[str, tuple[str, str]]] = {
    "world_cup": ("Mundial", "World Cup"),
    "world_cup_qualification_south_america": ("Eliminatorias Sudamericanas", "World Cup qualifying · South America"),
    "world_cup_qualification_europe": ("Eliminatorias al Mundial · Europa", "World Cup qualifying · Europe"),
    "world_cup_qualification_africa": ("Eliminatorias al Mundial · África", "World Cup qualifying · Africa"),
    "world_cup_qualification_asia": ("Eliminatorias al Mundial · Asia", "World Cup qualifying · Asia"),
    "world_cup_qualification_concacaf": ("Eliminatorias al Mundial · Concacaf", "World Cup qualifying · Concacaf"),
    "world_cup_qualification_oceania": ("Eliminatorias al Mundial · Oceanía", "World Cup qualifying · Oceania"),
    "world_cup_qualification_intercontinental_play_offs": ("Repesca intercontinental del Mundial", "World Cup intercontinental play-offs"),
    "euro_championship": ("Eurocopa", "European Championship"),
    "uefa_u21_championship": ("Eurocopa Sub-21", "European Under-21 Championship"),
    "uefa_nations_league": ("Liga de Naciones de la UEFA", "UEFA Nations League"),
    "concacaf_nations_league": ("Liga de Naciones de la Concacaf", "Concacaf Nations League"),
    "copa_america": ("Copa América", "Copa América"),
    "concacaf_gold_cup": ("Copa Oro", "Gold Cup"),
    "africa_cup_of_nations": ("Copa Africana de Naciones", "Africa Cup of Nations"),
    "africa_cup_of_nations_qualification": ("Clasificación a la Copa Africana", "Africa Cup of Nations qualifying"),
    "asian_cup": ("Copa Asiática", "Asian Cup"),
    "friendlies": ("Amistosos de selecciones", "International friendlies"),
    "friendlies_clubs": ("Amistosos de clubes", "Club friendlies"),
    "fifa_club_world_cup": ("Mundial de Clubes", "Club World Cup"),
    "fifa_intercontinental_cup": ("Copa Intercontinental", "Intercontinental Cup"),
    "uefa_super_cup": ("Supercopa de Europa", "UEFA Super Cup"),
    "conmebol_recopa": ("Recopa Sudamericana", "Recopa Sudamericana"),
    "uefa_europa_conference_league": ("UEFA Conference League", "UEFA Conference League"),
    "uefa_champions_league_women": ("Champions League femenina", "UEFA Women's Champions League"),
    "concacaf_champions_league": ("Copa de Campeones de la Concacaf", "Concacaf Champions Cup"),
    "caf_confederation_cup": ("Copa Confederación de la CAF", "CAF Confederation Cup"),
    "asean_championship": ("Campeonato de la ASEAN", "ASEAN Championship"),
    "asean_championship_women": ("Campeonato femenino de la ASEAN", "ASEAN Women's Championship"),
    "asean_club_championship": ("Campeonato de Clubes de la ASEAN", "ASEAN Club Championship"),
    "saff_championship": ("Campeonato de la SAFF", "SAFF Championship"),
    "uefa_championship_women": ("Eurocopa femenina", "Women's Euro"),
    "uefa_championship_women_qualification": ("Clasificación a la Eurocopa femenina", "Women's Euro qualifying"),
    "euro_championship_qualification": ("Clasificación a la Eurocopa", "European Championship qualifying"),
    "world_cup_women": ("Mundial femenino", "Women's World Cup"),
    "world_cup_women_qualification_europe": ("Eliminatorias al Mundial femenino · Europa", "Women's World Cup qualifying · Europe"),
    "world_cup_u20_women": ("Mundial femenino Sub-20", "U-20 Women's World Cup"),
    "friendlies_women": ("Amistosos de selecciones femeninas", "Women's international friendlies"),
    "conmebol_uefa_finalissima": ("Finalissima", "Finalissima"),
    "caf_women_s_champions_league": ("Champions League femenina de la CAF", "CAF Women's Champions League"),
    "uefa_europa_cup_women": ("Copa de Europa femenina de la UEFA", "UEFA Women's Europa Cup"),
    "premier_league_international_cup": ("Copa Internacional Premier League (sub-21)", "Premier League International Cup (U21)"),
    "uae_qatar_super_cup": ("Supercopa Emiratos-Catar", "UAE-Qatar Super Cup"),
}
"""A tournament between countries, or one of clubs the provider names in plain English: its name on the page, in Spanish and in
English (``matches.tournament`` of the web's dictionaries, by the key ``name_key`` makes of the provider's name)."""
DOMESTIC: Final[dict[str, dict[str, tuple[str, str]]]] = {
    "albania": {
        "super_cup": ("Supercopa de Albania", "Albanian Super Cup"),
    },
    "argentina": {
        "super_copa": ("Supercopa Argentina", "Supercopa Argentina"),
        "super_copa_international": ("Supercopa Internacional", "Supercopa Internacional"),
        "trofeo_de_campeones_de_la_superliga": ("Trofeo de Campeones", "Trofeo de Campeones"),
    },
    "australia": {
        "a_league_women": ("A-League femenina", "A-League Women"),
    },
    "austria": {
        "cup": ("Copa de Austria", "Austrian Cup"),
    },
    "azerbaijan": {
        "birinci_dasta": ("Segunda División", "First Division"),
        "cup": ("Copa de Azerbaiyán", "Azerbaijan Cup"),
        "premyer_liqa": ("Premier League", "Premier League"),
    },
    "bahrain": {
        "king_s_cup": ("Copa del Rey de Baréin", "Bahraini King's Cup"),
    },
    "bangladesh": {
        "federation_cup": ("Copa Federación de Bangladés", "Bangladesh Federation Cup"),
    },
    "belgium": {
        "cup": ("Copa de Bélgica", "Belgian Cup"),
        "super_cup": ("Supercopa de Bélgica", "Belgian Super Cup"),
        "super_league_women": ("Superliga femenina de Bélgica", "Belgian Women's Super League"),
    },
    "brazil": {
        "copa_do_brasil": ("Copa do Brasil", "Copa do Brasil"),
        "mineiro_1": ("Campeonato Mineiro", "Campeonato Mineiro"),
        "paulista_a1": ("Paulistão", "Paulistão"),
    },
    "canada": {
        "canadian_championship": ("Campeonato Canadiense", "Canadian Championship"),
    },
    "chile": {
        "super_cup": ("Supercopa de Chile", "Chilean Super Cup"),
    },
    "china": {
        "fa_cup": ("Copa de China", "Chinese FA Cup"),
        "league_one": ("China League One", "China League One"),
    },
    "chinese_taipei": {
        "taiwan_football_premier_league": ("Premier League de Taiwán", "Taiwan Football Premier League"),
    },
    "colombia": {
        "primera_a": ("Liga BetPlay", "Liga BetPlay"),
    },
    "czech_republic": {
        "fnl": ("Segunda División", "National League"),
    },
    "egypt": {
        "cup": ("Copa de Egipto", "Egypt Cup"),
        "league_cup": ("Copa de la Liga de Egipto", "Egyptian League Cup"),
        "second_league": ("Segunda División", "Second Division"),
        "super_cup": ("Supercopa de Egipto", "Egyptian Super Cup"),
    },
    "el_salvador": {
        "primera_division": ("Primera División", "Primera División"),
    },
    "england": {
        "fa_wsl": ("Women's Super League", "Women's Super League"),
        "league_cup": ("EFL Cup", "EFL Cup"),
        "premier_league_2_division_one": ("Premier League 2 (sub-21)", "Premier League 2 (U21)"),
        "premier_league_cup": ("Copa Premier League sub-21", "Premier League Cup (U21)"),
        "professional_development_league": ("Liga de Desarrollo sub-21", "Professional Development League"),
        "women_s_championship": ("Women's Super League 2", "Women's Super League 2"),
        "wsl_cup": ("Copa de la Liga femenina de Inglaterra", "Women's League Cup"),
    },
    "estonia": {
        "meistriliiga": ("Premium Liiga", "Premium Liiga"),
    },
    "faroe_islands": {
        "l_gmanssteypid": ("Copa de las Islas Feroe", "Faroe Islands Cup"),
        "meistaradeildin": ("Betri deildin", "Betri deildin"),
    },
    "finland": {
        "suomen_cup": ("Copa de Finlandia", "Finnish Cup"),
    },
    "france": {
        "feminine_division_1": ("Première Ligue femenina", "Women's Première Ligue"),
    },
    "germany": {
        "super_cup": ("Supercopa de Alemania", "German Super Cup"),
    },
    "greece": {
        "cup": ("Copa de Grecia", "Greek Cup"),
        "super_league_2": ("Superliga 2", "Super League 2"),
    },
    "hong_kong": {
        "fa_cup": ("Copa FA de Hong Kong", "Hong Kong FA Cup"),
    },
    "iceland": {
        "rvalsdeild": ("Besta deild", "Besta deild"),
    },
    "indonesia": {
        "liga_1": ("Superliga de Indonesia", "Indonesian Super League"),
        "liga_2": ("Segunda División", "Championship"),
    },
    "israel": {
        "state_cup": ("Copa del Estado de Israel", "Israel State Cup"),
        "super_cup": ("Supercopa de Israel", "Israel Super Cup"),
        "toto_cup_ligat_al": ("Copa Toto de Israel", "Toto Cup"),
    },
    "italy": {
        "coppa_italia_serie_c": ("Coppa Italia de la Serie C", "Coppa Italia Serie C"),
        "coppa_italia_women": ("Coppa Italia femenina", "Women's Coppa Italia"),
        "serie_a_women": ("Serie A femenina", "Women's Serie A"),
        "serie_c_girone_a": ("Serie C · Grupo A", "Serie C · Group A"),
        "serie_c_girone_b": ("Serie C · Grupo B", "Serie C · Group B"),
        "serie_c_girone_c": ("Serie C · Grupo C", "Serie C · Group C"),
        "serie_c_supercoppa_lega_finals": ("Supercopa de la Serie C", "Supercoppa Serie C"),
        "super_cup": ("Supercopa de Italia", "Italian Super Cup"),
    },
    "japan": {
        "emperor_cup": ("Copa del Emperador", "Emperor's Cup"),
        "j_league_cup": ("Copa de la J.League", "J.League Cup"),
    },
    "jordan": {
        "league": ("Liga de Jordania", "Jordanian Pro League"),
    },
    "kuwait": {
        "emir_cup": ("Copa del Emir de Kuwait", "Kuwait Emir Cup"),
    },
    "myanmar": {
        "national_league": ("Liga Nacional", "National League"),
    },
    "netherlands": {
        "eredivisie_women": ("Eredivisie femenina", "Women's Eredivisie"),
        "super_cup": ("Supercopa de los Países Bajos", "Dutch Super Cup"),
    },
    "norway": {
        "1_division": ("Segunda División", "First Division"),
    },
    "paraguay": {
        "division_profesional_apertura": ("Primera División · Apertura", "Primera División · Apertura"),
        "division_profesional_clausura": ("Primera División · Clausura", "Primera División · Clausura"),
    },
    "peru": {
        "copa_de_la_liga": ("Copa de la Liga de Perú", "Peruvian League Cup"),
    },
    "portugal": {
        "super_cup": ("Supercopa de Portugal", "Portuguese Super Cup"),
    },
    "qatar": {
        "emir_cup": ("Copa del Emir", "Amir Cup"),
        "second_division": ("Segunda División", "Second Division"),
    },
    "saudi_arabia": {
        "division_1": ("Segunda División", "First Division League"),
        "king_s_cup": ("Copa del Rey de Arabia Saudí", "King's Cup"),
        "super_cup": ("Supercopa de Arabia Saudí", "Saudi Super Cup"),
    },
    "scotland": {
        "challenge_cup": ("Scottish Challenge Cup", "Scottish Challenge Cup"),
        "fa_cup": ("Copa de Escocia", "Scottish Cup"),
        "league_cup": ("Copa de la Liga de Escocia", "Scottish League Cup"),
    },
    "serbia": {
        "cup": ("Copa de Serbia", "Serbian Cup"),
    },
    "singapore": {
        "premier_league_2": ("Premier League 2 (reservas)", "Premier League 2 (reserves)"),
    },
    "slovakia": {
        "cup": ("Copa de Eslovaquia", "Slovak Cup"),
    },
    "slovenia": {
        "1_snl": ("PrvaLiga", "PrvaLiga"),
        "cup": ("Copa de Eslovenia", "Slovenian Cup"),
    },
    "south_korea": {
        "fa_cup": ("Copa de Corea", "Korea Cup"),
    },
    "spain": {
        "primera_divisi_n_femenina": ("Liga F", "Liga F"),
        "primera_divisi_n_rfef_group_1": ("Primera Federación · Grupo 1", "Primera Federación · Group 1"),
        "primera_divisi_n_rfef_group_2": ("Primera Federación · Grupo 2", "Primera Federación · Group 2"),
        "super_cup": ("Supercopa de España", "Spanish Super Cup"),
    },
    "sweden": {
        "ettan_norra": ("Ettan · Norte", "Ettan · North"),
        "ettan_s_dra": ("Ettan · Sur", "Ettan · South"),
    },
    "thailand": {
        "fa_cup": ("Copa FA de Tailandia", "Thai FA Cup"),
    },
    "turkey": {
        "super_cup": ("Supercopa de Turquía", "Turkish Super Cup"),
    },
    "united_arab_emirates": {
        "division_1": ("Segunda División", "First Division League"),
        "league_cup": ("Copa de la Liga de EAU", "UAE League Cup"),
        "presidents_cup": ("Copa del Presidente de EAU", "UAE President's Cup"),
        "super_cup": ("Supercopa de EAU", "UAE Super Cup"),
    },
    "uruguay": {
        "super_copa": ("Supercopa de Uruguay", "Uruguayan Super Cup"),
    },
    "usa": {
        "mls_all_star": ("Partido de las Estrellas de la MLS", "MLS All-Star Game"),
        "nwsl_women": ("NWSL", "NWSL"),
        "usl_league_one_cup": ("Copa USL", "USL Cup"),
        "usl_super_league": ("USL Super League femenina", "USL Super League (women)"),
    },
    "wales": {
        "premier_league": ("Cymru Premier", "Cymru Premier"),
    },
}
"""A country's competition the provider names with a common noun («Cup», «Super Cup», «League Cup», the «FA Cup» of Scotland) or as it
no longer is: its name on the page (``matches.domestic``, by the keys of its country and of its name)."""


WORLD: Final = "World"
"""The provider's country of a competition that is of none."""
ALONE: Final[dict[str, str]] = {
    "Premier League": "England", "Championship": "England", "League One": "England", "League Two": "England", "FA Cup": "England",
    "Serie A": "Italy", "Serie B": "Italy", "Bundesliga": "Germany", "Ligue 1": "France", "Primera B": "Colombia", "Superliga": "Colombia",
}
"""The names that, alone, mean one country's competition to a reader of football in Spanish; in the other countries that carry them the
name goes with its country («la Premier League de Egipto», «la Serie A de Brasil», «la Bundesliga de Austria»). «Primera B» and «Superliga»
are Colombia's, where PrediGol is read first; Chile's and Denmark's are told with their country. A name carried by several and listed here by none goes with its country in
all of them («la Primera División de Chile», «la Pro League de Arabia Saudí»)."""
COUNTRY_SAID: Final[dict[str, tuple[str, str]]] = {
    "India": ("la India", "India"), "Países Bajos": ("los Países Bajos", "Netherlands"),
    "Emiratos Árabes Unidos": ("EAU", "UAE"),
}
"""A country as a competition's name says it after «de», where that is not its bare name: with the article Spanish gives it («de la
India», «de los Países Bajos»), and the Emirates as the page's own names write them («Copa de la Liga de EAU»)."""
HALVES: Final = frozenset({"Apertura", "Clausura", "Norte", "Sur", "Grupo 1", "Grupo 2", "Grupo A", "Grupo B", "Grupo C"})
"""What the page writes after «·» that is a part of the competition, not a place: a half of the season («Primera División · Apertura») or one of its groups
(«Serie C · Grupo A», IA-604)."""
MASCULINE: Final = re.compile(r"^(?:Mundial|Trofeo|Torneo|Campeonato|Partido|Campe[oó]n|Brasileir[aã]o|Paulist[aã]o)\b|\b(?:Trophy|Troph[ée]e|Shield)\b",
                               re.IGNORECASE)
"""«el Mundial», «el Trofeo de Campeones», «el Campeón de Campeones», «el EFL Trophy», «el Community Shield», «el Paulistão»: every other is «la» -
a league («la Premier League», «la Bundesliga») or a cup («la FA Cup», «la Copa de Escocia»)."""
PLURAL: Final[dict[str, str]] = {"Amistosos": "los", "Eliminatorias": "las"}
BARE: Final = re.compile(r"^La ?Liga\b")
"""Told without an article, which its name already has: «de La Liga», «de LaLiga»."""


def name_key(name: str | None) -> str:
    """«Division Profesional - Apertura» -> «division_profesional_apertura»: the key of a name in the dictionaries (the web's ``nameKey``)."""
    return re.sub(r"[^a-z0-9]+", "_", (name or "").lower()).strip("_")


def own(name: str | None, country: str | None) -> tuple[str, str] | None:
    """The page's own name of a competition, in Spanish and in English: a tournament's, or a country's competition's (``TOURNAMENT``,
    ``DOMESTIC``); None for one that keeps the name the provider gives it («Serie A», «UEFA Champions League»)."""
    key = name_key(name)
    if not key:
        return None
    return TOURNAMENT.get(key) or DOMESTIC.get(name_key(country), {}).get(key)


def country_told(country: str | None) -> tuple[str, str] | None:
    """A competition's country in Spanish and in English («Arabia Saudí», "Saudi Arabia"); None for a competition of no country, and for a
    country this module cannot name with certainty."""
    named = (country or "").replace("-", " ").strip()  # the provider writes «Saudi-Arabia» on a competition
    if not named or named == WORLD:
        return None
    names = localized.COUNTRY_NAMES.get(localized.PROVIDER_COUNTRY.get(named, ""))
    return None if names is None else (names[0][0], names[1][0])


def _plain(name: str | None, country: str | None) -> tuple[str, str]:
    found = own(name, country)
    return found if found is not None else ((name or "").strip(), (name or "").strip())


def _split(text: str) -> tuple[str, str | None]:
    """«Primera División · Apertura» -> («Primera División», «Apertura»): the name, and what the page writes after its «·»."""
    base, _, tail = text.partition(" · ")
    return base, tail or None


@lru_cache(maxsize=1)
def _carried() -> Counter[str]:
    """How many countries' competitions followed go by each name, as the page names them in Spanish - the name before its «·»: the two
    halves of Paraguay's season are one «Primera División»."""
    followed = {e.league_id: (e.name, e.country) for e in sheet.loaded().sheets.competitions}
    for batch in expansion_batches():  # the ones being added have a name before they have a sheet (IA-604)
        for league, name in batch["names"].items():
            followed.setdefault(int(league), (str(name), str(batch["countries"].get(league, ""))))
    names = {(_split(_plain(name, country)[0])[0], country) for name, country in followed.values()}
    return Counter(name for name, _ in names)


def _named(name: str | None, country: str | None, *, placed: bool) -> tuple[str, str]:
    """``told``; ``placed=False``, without the country a name shared by several goes with."""
    es, en = _plain(name, country)
    (es, tail_es), (en, tail_en) = _split(es), _split(en)
    where = country_told(country) if placed else None
    shared = _carried()[es] > 1 and ALONE.get((name or "").strip()) != (country or "").strip()
    if where is not None and shared and where[0].casefold() not in es.casefold():
        said_es, said_en = COUNTRY_SAID.get(where[0], where)
        es, en = f"{es} de {said_es}", f"{en} ({said_en})"
    if tail_es is not None:
        es = f"{es} ({tail_es})" if tail_es in HALVES else f"{es} de {tail_es}"
    if tail_en is not None:
        en = f"{en[:-1]}, {tail_en})" if en.endswith(")") else f"{en} ({tail_en})"
    return es, en


def told(name: str | None, country: str | None) -> tuple[str, str]:
    """The name a sentence tells a competition by, in Spanish and in English: the page's own or the provider's and, when another
    country's competition followed goes by the same name and this is not the one the name alone means (``ALONE``), with its country -
    «Premier League de Egipto», "Premier League (Egypt)". A name that already says its country («Copa de Egipto») is left as it is. What
    the page writes after «·» is said in words: «Eliminatorias al Mundial de Europa», «Primera División de Paraguay (Apertura)»."""
    return _named(name, country, placed=True)


def listed(name: str | None, country: str | None) -> tuple[str, str]:
    """A competition in a list of those of many countries (IA-705): the page's own name and its country in brackets, always - «Premier League (Inglaterra)», «Copa del Emperador (Japón)»,
    «Liga BetPlay (Colombia)» -, but for a name that says it already («Copa de Escocia») and for a tournament of no country. A country this module cannot name keeps the provider's word:
    there are nine Premier Leagues."""
    es, en = _named(name, country, placed=False)
    plain = (country or "").replace("-", " ").strip()
    where = country_told(country) or (None if not plain or plain == WORLD else (plain, plain))
    return (es, en) if where is None or where[0].casefold() in es.casefold() else (f"{es} ({where[0]})", f"{en} ({where[1]})")


def _with_article(es: str) -> str:
    first = es.split(" ", 1)[0]
    if not es or BARE.search(es) is not None:
        return es
    if first in PLURAL:
        return f"{PLURAL[first]} {es}"
    return f"{'el' if MASCULINE.search(es) is not None else 'la'} {es}"


def said(name: str | None, country: str | None) -> tuple[str, str]:
    """``told`` as a Spanish sentence says it after «de» or «en»: with its article - «la Premier League de Egipto», «el EFL Trophy»,
    «los Amistosos de clubes», «LaLiga» -, and the English as it is."""
    es, en = told(name, country)
    return _with_article(es), en


def called(name: str | None, country: str | None) -> tuple[str, str] | None:
    """IA-551: the page's OWN name of a competition as a Spanish sentence says it - with its article, and without the country ``told``
    adds: «la Copa de Escocia» of Scotland's «FA Cup», «la Segunda División» of the Emirates' «Division 1», «la UEFA Conference League»
    - and the English; None for one that keeps the name the provider gives it. With no country, a tournament's only (``TOURNAMENT``):
    what can be said of a competition whose country nobody gave."""
    if own(name, country) is None:
        return None
    es, en = _named(name, country, placed=False)
    return _with_article(es), en
