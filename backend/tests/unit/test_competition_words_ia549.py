"""IA-549 (the owner's fourth axis: the names): a competition is told by the name the page gives it, with its country when the name alone
is not one competition, and with the article Spanish gives it. Pure."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from fbi.api.services import competition_words as cw
from fbi.competitions import sheet
from fbi.narrative import basic

from .test_basic_narrative import story, text
from .test_user_narrative import FACTS, LIV, MU, F

WEB = Path(__file__).resolve().parents[3] / "web" / "src"


def dictionary(lang: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((WEB / "locales" / lang / "matches.json").read_text(encoding="utf-8"))
    return found


def test_the_names_are_the_ones_of_the_page() -> None:
    """The page names a tournament and a country's competition from its own dictionaries (``web/src/product/matches/country.ts``,
    IA-511). A name changed there and not here would be one competition told two ways on the same page."""
    es, en = dictionary("es"), dictionary("en")
    assert {k: (es["tournament"][k], en["tournament"][k]) for k in es["tournament"]} == cw.TOURNAMENT
    assert set(es["tournament"]) == set(en["tournament"])
    assert {c: {k: (es["domestic"][c][k], en["domestic"][c][k]) for k in names} for c, names in es["domestic"].items()} == cw.DOMESTIC
    source = (WEB / "product" / "matches" / "country.ts").read_text(encoding="utf-8")
    assert "matches.tournament.${key}" in source and "matches.domestic.${where}.${key}" in source, "the keys the page looks its names up by"
    assert '.replace(/[^a-z0-9]+/g, "_")' in source and '.replace(/^_|_$/g, "")' in source, "… and how it makes them (``name_key``)"
    assert cw.name_key("Division Profesional - Apertura") == "division_profesional_apertura"
    assert cw.name_key("King's Cup") == "king_s_cup" and cw.name_key(" Saudi-Arabia ") == "saudi_arabia" and cw.name_key(None) == ""


def test_the_page_s_own_name_or_the_provider_s() -> None:
    assert cw.own("FA Cup", "Scotland") == ("Copa de Escocia", "Scottish Cup")
    assert cw.own("FA Cup", "England") is None, "the one that has a name of its own keeps it"
    assert cw.own("UEFA Europa Conference League", "World") == ("UEFA Conference League", "UEFA Conference League")
    assert cw.own("Cup", "Egypt") == ("Copa de Egipto", "Egypt Cup") and cw.own("Cup", "Colombia") is None
    assert cw.own("Serie A", "Italy") is None and cw.own(None, None) is None and cw.own("", "Spain") is None


@pytest.mark.parametrize(("name", "country", "es", "en"), [
    # the name alone means one country's; in the others it goes with its country
    ("Premier League", "England", "la Premier League", "Premier League"),
    ("Premier League", "Egypt", "la Premier League de Egipto", "Premier League (Egypt)"),
    ("Premier League", "Russia", "la Premier League de Rusia", "Premier League (Russia)"),
    ("Championship", "Scotland", "la Championship de Escocia", "Championship (Scotland)"),
    ("Serie A", "Italy", "la Serie A", "Serie A"),
    ("Serie A", "Brazil", "la Serie A de Brasil", "Serie A (Brazil)"),
    ("Bundesliga", "Austria", "la Bundesliga de Austria", "Bundesliga (Austria)"),
    ("Primera B", "Colombia", "la Primera B", "Primera B"),
    ("Primera B", "Chile", "la Primera B de Chile", "Primera B (Chile)"),
    # a name that no country has alone: every one with its country
    ("Primera División", "Chile", "la Primera División de Chile", "Primera División (Chile)"),
    ("Pro League", "Saudi-Arabia", "la Pro League de Arabia Saudí", "Pro League (Saudi Arabia)"),
    ("Pro League", "United-Arab-Emirates", "la Pro League de EAU", "Pro League (UAE)"),
    # the page's own name: one that says its country is left as it is; one that several share goes with it
    ("FA Cup", "Scotland", "la Copa de Escocia", "Scottish Cup"),
    ("League Cup", "England", "la EFL Cup", "EFL Cup"),
    ("Super Cup", "Spain", "la Supercopa de España", "Spanish Super Cup"),
    ("Division 1", "Saudi-Arabia", "la Segunda División de Arabia Saudí", "First Division League (Saudi Arabia)"),
    ("Division 1", "United-Arab-Emirates", "la Segunda División de EAU", "First Division League (UAE)"),
    ("Second League", "Egypt", "la Segunda División de Egipto", "Second Division (Egypt)"),
    ("Segunda División", "Spain", "la Segunda División de España", "Segunda División (Spain)"),
    ("UEFA Europa Conference League", "World", "la UEFA Conference League", "UEFA Conference League"),
    # what the page writes after «·», in words
    ("World Cup - Qualification Europe", "World", "las Eliminatorias al Mundial de Europa", "World Cup qualifying (Europe)"),
    ("World Cup - Qualification South America", "World", "las Eliminatorias Sudamericanas", "World Cup qualifying (South America)"),
    ("Division Profesional - Apertura", "Paraguay", "la Primera División de Paraguay (Apertura)", "Primera División (Paraguay, Apertura)"),
    # the article: «la» of a league or a cup, «el» of a trophy, the plural, and none where the name has its own
    ("EFL Trophy", "England", "el EFL Trophy", "EFL Trophy"),
    ("Community Shield", "England", "el Community Shield", "Community Shield"),
    ("Campeón de Campeones", "Mexico", "el Campeón de Campeones", "Campeón de Campeones"),
    ("Paulista - A1", "Brazil", "el Paulistão", "Paulistão"),
    ("World Cup", "World", "el Mundial", "World Cup"),
    ("Friendlies Clubs", "World", "los Amistosos de clubes", "Club friendlies"),
    ("La Liga", "Spain", "La Liga", "La Liga"),
    ("Africa Cup of Nations - Qualification", "World", "la Clasificación a la Copa Africana", "Africa Cup of Nations qualifying"),
    # a competition that is not followed, or of a country that is not named: its name, and nothing made up
    ("Liga Dimayor", "Atlantis", "la Liga Dimayor", "Liga Dimayor"),
    ("Premier League", None, "la Premier League", "Premier League"),
])
def test_how_a_sentence_says_a_competition(name: str, country: str | None, es: str, en: str) -> None:
    assert cw.said(name, country) == (es, en)
    told = cw.told(name, country)
    assert es.endswith(told[0]) and told[1] == en, "``said`` is ``told`` with its article"


def test_no_name_and_the_countries_spanish_names_with_an_article() -> None:
    assert cw.said(None, None) == ("", "") and cw.told("", "Spain") == ("", "")
    assert cw.country_told("Saudi-Arabia") == ("Arabia Saudí", "Saudi Arabia") and cw.country_told("World") is None
    assert cw.country_told(None) is None and cw.country_told("Atlantis") is None
    assert cw.COUNTRY_SAID["India"][0] == "la India" and cw.COUNTRY_SAID["Países Bajos"][0] == "los Países Bajos"


def test_every_competition_followed_is_told_by_a_name_of_its_own() -> None:
    """Read on 24-dic-2026: of the 200 competitions followed, twenty of the provider's names are carried by more than one («Super Cup»
    by eleven, «Primera División» by five, «Premier League» by four). Told, none is: a sentence names one competition."""
    entries = sheet.loaded().sheets.competitions
    assert len(entries) >= 200
    provider = Counter(e.name for e in entries)
    assert sum(1 for n in provider.values() if n > 1) >= 15, "the provider's names are shared"
    for lang in (0, 1):
        told = Counter(cw.told(e.name, e.country)[lang] for e in entries)
        assert not {name: n for name, n in told.items() if n > 1}, "… and the names told are not"
    for e in entries:
        es = cw.said(e.name, e.country)[0]
        assert re.match(r"(?:la|el|los|las) \S|La Liga$", es), es
        assert " · " not in es and "  " not in es, es
    alone = {(name, country) for name, country in cw.ALONE.items()}
    assert alone <= {(e.name, e.country) for e in entries}, "a name that alone means a competition PrediGol follows"


def lead(competition: str, country: str | None, lang: str = "es", **intro: Any) -> str:
    facts = tuple(F("P:fixture", "summary", "match_intro", **{"competition": competition, "neutral": None, **intro})
                  if f.code == "match_intro" else f for f in FACTS)
    verdict = basic.told(story(facts=facts, competition=competition, country=country))
    assert verdict.ok and verdict.content is not None and not verdict.dropped, (verdict.problems, verdict.dropped)
    return text(verdict.content, lang, "summary")[0]


def test_the_basic_chronicle_s_lead_names_the_competition_so() -> None:
    """Read in production on 24-dic-2026: «El Gouna FC recibe a Ghazl El Mehalla en la jornada 13 de Premier League» (Egypt's),
    «Livingston recibe a Stenhousemuir en la jornada 20 de Championship» (Scotland's), «…en las semifinales de Emperor Cup»."""
    assert lead("FA Cup", "Scotland", round="5th Round") == f"{MU} recibe a {LIV} en la quinta ronda de la Copa de Escocia."
    assert lead("FA Cup", "Scotland", "en", round="5th Round") == f"{MU} hosts {LIV} in the fifth round of Scottish Cup."
    assert lead("Premier League", "Egypt", match_day=9, round=None) == f"{MU} recibe a {LIV} en la jornada 9 de la Premier League de Egipto."
    assert lead("Premier League", "Egypt", "en", match_day=9, round=None) == f"{MU} hosts {LIV} on matchday 9 of Premier League (Egypt)."
    assert lead("Premier League", "England", match_day=17, round=None) == f"{MU} recibe a {LIV} en la jornada 17 de la Premier League."
    assert lead("EFL Trophy", "England", round="Quarter-finals") == f"{MU} recibe a {LIV} en los cuartos de final del EFL Trophy."
    assert lead("La Liga", "Spain", match_day=17, round=None) == f"{MU} recibe a {LIV} en la jornada 17 de La Liga."
    assert lead("Division 1", "Saudi-Arabia") == f"{MU} recibe a {LIV} en la Segunda División de Arabia Saudí."
    # a half of the season the round's label carries: «del Clausura de la Primera B», of Colombia's - and Chile's with its country
    assert lead("Primera B", "Colombia", round="Clausura - Final") == f"{MU} y {LIV} se enfrentan en la final del Clausura de la Primera B."
    assert lead("Primera B", "Chile", round=None, match_day=22, stage="Clausura") == \
        f"{MU} recibe a {LIV} en la jornada 22 del Clausura de la Primera B de Chile."
    assert lead("Primera B", "Chile", "en", round=None, match_day=22, stage="Clausura") == \
        f"{MU} hosts {LIV} on matchday 22 of the Primera B (Chile) Clausura."
    # … and one the competition's own name carries is said once
    assert lead("Division Profesional - Clausura", "Paraguay", round="Clausura - Final") == \
        f"{MU} y {LIV} se enfrentan en la final de la Primera División de Paraguay (Clausura)."


def test_the_story_and_its_checks_are_the_same() -> None:
    """Only the words of the lead change: the fact, its reference and what the checks read of it are the provider's name, as before."""
    facts = tuple(replace(f, params={**f.params, "competition": "FA Cup"}) if f.code == "match_intro" else f for f in FACTS)
    plain, placed = story(facts=facts, competition="FA Cup"), story(facts=facts, competition="FA Cup", country="Scotland")
    assert plain.hash == placed.hash, "the identity of what a chronicle is written from does not change: nothing is written again for it"
    a, b = basic.told(plain), basic.told(placed)
    assert a.ok and b.ok and a.content is not None and b.content is not None
    assert text(a.content, "es", "summary")[0].endswith("en la FA Cup.") and text(b.content, "es", "summary")[0].endswith("en la Copa de Escocia.")
    assert [s["refs"] for s in a.content["es"][0]["sentences"]] == [s["refs"] for s in b.content["es"][0]["sentences"]]
    assert text(a.content, "es", "home") == text(b.content, "es", "home")


@pytest.mark.parametrize(("name", "country", "es", "en"), [
    ("Premier League", "England", "Premier League (Inglaterra)", "Premier League (England)"),
    ("Premier League", "Egypt", "Premier League (Egipto)", "Premier League (Egypt)"),
    ("Emperor Cup", "Japan", "Copa del Emperador (Japón)", "Emperor's Cup (Japan)"),
    ("Primera A", "Colombia", "Liga BetPlay (Colombia)", "Liga BetPlay (Colombia)"),
    ("FA Cup", "Scotland", "Copa de Escocia", "Scottish Cup"),
    ("UEFA Champions League", "World", "UEFA Champions League", "UEFA Champions League"),
    ("Liga del Litoral", "Litoral", "Liga del Litoral", "Liga del Litoral"),
    ("Premier League", "Costa-Firme", "Premier League (Costa Firme)", "Premier League (Costa Firme)")])
def test_in_a_list_of_many_countries_each_goes_with_its_own(name: str, country: str, es: str, en: str) -> None:
    """IA-705: the Monday report names competitions of everywhere one beside the other, and called them as the provider does («Emperor Cup (Japan)»)."""
    assert cw.listed(name, country) == (es, en)


def test_every_country_followed_has_a_name_of_its_own() -> None:
    unnamed = {e.country for e in sheet.loaded().sheets.competitions if e.country and e.country != cw.WORLD and cw.country_told(e.country) is None}
    assert unnamed == set()
