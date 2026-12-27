"""IA-604 (the owner, 27-dic-2026: «vamos a agregar las ligas faltantes que estos muestran y acoplarlas a todo el resto»): every competition of the provider's that
Kalshi, Polymarket or Smarkets show is followed or is in one of the four batches 10 to 13, each its own tier, with a name of its own to be told by."""

from __future__ import annotations

import pytest

from fbi.api.services import competition_words
from fbi.competitions import sheet
from fbi.ingestion import exchanges
from fbi.migration.config import EXPANSION_FILE, expansion_batches, load_migration_config

SIZES = {10: 43, 11: 28, 12: 29, 13: 12}
"""What the owner was told on 27-dic-2026: 112 competitions in four batches."""
BATCHES = {int(b["batch"]): b for b in expansion_batches(EXPANSION_FILE)}
NEW = {int(league): (str(name), str(BATCHES[n]["countries"][league])) for n in SIZES for league, name in BATCHES[n]["names"].items()}
FOLLOWED_BEFORE = {e.league_id for e in sheet.loaded().sheets.competitions if e.research is None}
"""The 200 of 21-dic-2026: a league of these batches says in its sheet that its division gives it no research level yet (IA-605)."""


def test_the_four_batches_the_owner_was_told() -> None:
    assert {n: len(BATCHES[n]["leagues"]) for n in SIZES} == SIZES and len(NEW) == sum(SIZES.values()) == 112
    before = {int(x) for n, b in BATCHES.items() if n not in SIZES for x in b["leagues"]} | FOLLOWED_BEFORE
    assert not before & set(NEW), "none was already followed"
    cfg = load_migration_config()
    for n in SIZES:
        assert BATCHES[n]["tier"] == n + 4 and cfg.tiers[n + 4] == f"P3 expansion - batch {n}"
        assert {c.league_id for c in cfg.tier_competitions({n + 4})} == {int(x) for x in BATCHES[n]["leagues"]}
        assert "IA-604" in BATCHES[n]["rule"] and all(name != str(league) for league, name in BATCHES[n]["names"].items()), "expand_leagues checks name and country"
    assert 629 in BATCHES[11]["leagues"], "the Mineiro starts on 3 January: it enters on 31 December"


def test_nothing_the_exchanges_show_is_left_out() -> None:
    shown = {league for competitions in exchanges.config().exchanges.values() for leagues in competitions.values() for league in leagues}
    assert shown - FOLLOWED_BEFORE == set(NEW)


def test_each_has_a_name_that_is_nobody_elses() -> None:
    followed = {(e.name, e.country) for e in sheet.loaded().sheets.competitions}
    told: dict[str, tuple[str, str]] = {}
    for name, country in {*followed, *NEW.values()}:
        es, en = competition_words.told(name, country)
        assert es and en and ((name, country) not in NEW.values() or " - " not in es), (name, country, es)
        assert es not in told, (es, told.get(es), (name, country))
        told[es] = (name, country)


@pytest.mark.parametrize(("league", "es", "en"), [
    (138, "la Serie C de Italia (Grupo A)", "Serie C (Italy, Group A)"), (75, "la Serie C de Brasil", "Serie C (Brazil)"),
    (435, "la Primera Federación (Grupo 1)", "Primera Federación (Group 1)"), (142, "la Liga F", "Liga F"), (110, "la Cymru Premier", "Cymru Premier"),
    (370, "la Primera División de El Salvador", "Primera División (El Salvador)"), (398, "la Premier League de Bangladés", "Premier League (Bangladesh)"),
    (184, "la League Two de Escocia", "League Two (Scotland)"), (186, "la Ligue 1 de Argelia", "Ligue 1 (Algeria)"), (866, "el Partido de las Estrellas de la MLS", "MLS All-Star Game"),
    (199, "la Copa de Grecia", "Greek Cup"), (8, "el Mundial femenino", "Women's World Cup"), (563, "la Ettan (Norte)", "Ettan (North)"),
])
def test_how_a_sentence_says_it(league: int, es: str, en: str) -> None:
    assert competition_words.said(*NEW[league]) == (es, en)


@pytest.mark.parametrize(("name", "country", "es"), [
    ("League Two", "England", "League Two"), ("Ligue 1", "France", "Ligue 1"), ("League One", "England", "League One"), ("Premier League", "England", "Premier League"),
    ("Division Profesional - Clausura", "Paraguay", "Primera División de Paraguay (Clausura)"), ("World Cup - Qualification Asia", "World", "Eliminatorias al Mundial de Asia"),
])
def test_the_ones_that_were_there_keep_their_name(name: str, country: str, es: str) -> None:
    assert competition_words.told(name, country)[0] == es
