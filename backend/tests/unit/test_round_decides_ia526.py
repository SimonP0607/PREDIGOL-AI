"""IA-526 (asked by UX on 23-dic-2026): the code of what a final decides comes in EVERY final for a title - also in the ones the provider's label
names well, which carried nothing -, in no round on the way to it, and with ``last``: whether anything comes after the tie, so that a page can
say «Asciende X» of the one that gives the place and not of a semi-final of the same play-off."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from fbi.api.contracts.common import RoundName
from fbi.api.services import match_calendar
from fbi.api.services.round_names import NO_NAME, SAID, TOURNAMENTS, match_round, round_name
from fbi.competitions import round_words as rw
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh
from fbi.competitions import team_calendar as tc
from fbi.competitions.context import reading_of

LOCALES = Path(__file__).resolve().parents[3] / "web" / "src" / "locales"
TYPE = {"league": "domestic_league"}


@pytest.mark.parametrize(("league", "season", "label", "es", "en"), [
    (239, 2026, "Clausura - Final", "Clausura · Final", "Clausura · Final"),  # Primera A
    (240, 2026, "Apertura - Final", "Apertura · Final", "Apertura · Final"),  # Primera B
    (262, 2026, "Apertura - Final", "Apertura · Final", "Apertura · Final"),  # Liga MX
    (128, 2026, "Clausura - Final", "Clausura · Final", "Clausura · Final"),  # Argentina
    (712, 2026, "Final", "Final", "Final"),  # Liga Femenina
    (268, 2026, "Torneo Intermedio - Final", "Torneo Intermedio · Final", "Torneo Intermedio · Final"),  # Uruguay, no rulebook: a label we list
    (129, 2026, "Super Final", "Superfinal", "Super final"),  # Primera Nacional
    (13, 2026, "Final", "Final", "Final"),  # Libertadores, a season before the prize we read
    (1, 2026, "Final", "Final", "Final"),  # World Cup
    (547, 2026, "Final", "Final", "Final"),  # Supercoppa
    (46, 2026, "Final", "Final", "Final"),  # EFL Trophy: its title gives no place
    (531, 2026, "Final", "Final", "Final"), (1168, 2026, "Final", "Final", "Final")])
def test_the_final_its_label_names_carries_the_code_and_the_words_of_the_page(league: int, season: int, label: str, es: str, en: str) -> None:
    entry = sh.entry_of(league)
    assert entry is not None and round_name(league, season, label, TYPE.get(entry.kind)) is None, "its rules give it no other name"
    assert match_round(league, season, label, TYPE.get(entry.kind)) == RoundName(es=es, en=en, decides="title", last=True)


def test_a_name_by_the_rules_goes_as_it_was_with_whether_anything_comes_after_it() -> None:
    for league, label, decides, last in (
            (241, "Final", "title", True), (253, "Final", "title", True), (240, "Clausura - Final", "promotion", True),
            (40, "Promotion Play-offs - Semi-finals", "promotion", False), (40, "Final", "promotion", True), (136, "Relegation Round", "stay_up", True),
            (78, "Final", "place", True), (88, "Semi-finals", "place", False), (253, "Semi-finals", None, False)):
        name = match_round(league, 2026, label)
        assert name is not None and name == round_name(league, 2026, label) and (name.decides, name.last) == (decides, last), (league, label)
    prize = match_round(241, 2026, "Final")
    assert prize is not None and prize.decides_es == "el título, que da una plaza en la Copa Sudamericana 2027"


@pytest.mark.parametrize(("league", "label"), [
    (37, "Final"),  # the World Cup's intercontinental play-offs: a place, not a title
    (667, "Final"), (10, "Final"),  # friendlies
    (900001, "Final"),  # a competition with no sheet
    (45, "Plate Final"), (536, "Play-In Final"),  # another final
    (239, "Clausura - Quadrangular - 6"), (39, "Regular Season - 3"), (143, "Round of 32"), (143, "Semi-finals"),  # any other round
    (2, "1st Phase - Final")])  # words nobody read
def test_nothing_else_is_said_to_give_a_title(league: int, label: str) -> None:
    name = match_round(league, 2026, label)
    assert name is None or name.decides != "title"


def test_a_league_final_nobody_describes_says_nothing() -> None:
    assert match_round(72, 2026, "Final", "domestic_league") == NO_NAME and NO_NAME.decides is None and NO_NAME.last is None
    assert match_round(None, None, None) is None and match_round(239, 2026, None) is None
    called = match_round(712, 2026, "Promotion Group - 4", "domestic_league")
    assert called is not None and called.decides is None and called.last is None, "a match day is no tie"


def test_the_third_place_carries_its_code_too() -> None:
    for league, label in ((1, "3rd Place Final"), (772, "Third place"), (98, "3rd place")):
        assert match_round(league, 2026, label, "domestic_league" if league == 98 else None) == RoundName(
            es="Tercer puesto", en="Third place", decides="position", last=True), (league, label)


def test_in_every_rulebook_the_title_is_only_the_finals() -> None:
    """UX's question: «¿`decides: title` llega solo en el cruce que da el título?». Over every round of every rulebook of config/rules."""
    seen = 0
    for file in rl.library().files:
        if file.rules.state != "coded":
            continue
        league, season = file.rules.league_id, max(file.rules.seasons)
        for _t, phase in file.rules.phases():
            for label in (x for x in phase.rounds if "*" not in x):
                name = match_round(league, season, label)
                reading = reading_of(label)
                if name is not None and name.decides == "title":
                    seen += 1
                    assert name.last and phase.format == "knockout", (league, label)
                    # Mexico's second division files a final as «Play Offs»: its own words say which it is
                    assert (reading is not None and reading.role == "final") or rw.told(league, season, label) is not None, (league, label)
                elif phase.format == "knockout" and reading is not None and reading.role == "final" and name is not None:
                    assert name.decides != "title"
    assert seen > 40


def test_the_words_are_the_pages() -> None:
    """The page used to write these labels itself (``roundLabel``): the name that comes with the code is the same, or its header would change."""
    for lang, i in (("es", 0), ("en", 1)):
        stage = json.loads((LOCALES / lang / "match.json").read_text(encoding="utf-8"))["round"]["stage"]
        for label, words in SAID.items():
            assert stage[label.replace(" ", "_")] == words[i], (lang, label)
        assert not {x.lower().replace(" ", "_") for x in TOURNAMENTS} & set(stage), "written as they are"


def test_a_match_of_a_calendar_carries_it() -> None:
    at = datetime(2026, 12, 20, tzinfo=UTC)
    played = tc.Match(provider_fixture_id=1, kickoff_at=at - timedelta(days=3), status_group="finished", followed=True, home=True,
                      opponent="Santa Fe", competition="Primera A", country="Colombia", competition_type="domestic_league", season=2026,
                      round="Clausura - Final", goals_for=1, goals_against=1, league_id=239)
    entry = match_calendar._entry(played, at, ahead=False)
    assert entry.round_name is not None and entry.round_name.decides == "title" and entry.round_name.last
