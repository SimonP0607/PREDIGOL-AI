"""A match in Spanish outside the page (BE-145): the page's own words, from the tables that already exist, and nothing in the provider's
English."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from fbi.api.services import calendar_feed as ics
from fbi.api.services import match_words as words

LOCALES = Path(__file__).resolve().parents[3] / "web" / "src" / "locales" / "es"


@pytest.mark.parametrize(("label", "said"), [
    ("Regular Season - 18", "Jornada 18"), ("Clausura - 3", "Clausura · Jornada 3"), ("Clausura - Quadrangular - 4", "Clausura · Cuadrangular · Jornada 4"),
    ("League Stage - 5", "Fase liga · Jornada 5"), ("Group Stage - 2", "Fase de grupos · Jornada 2"), ("Group A - 2", "Grupo A · Jornada 2"),
    ("Apertura - Quarter-finals", "Apertura · Cuartos de final"), ("8th Finals", "Octavos de final"), ("Round of 32", "Dieciseisavos de final"),
    ("Round of 128", "1/64 de final"), ("Semi-finals", "Semifinales"), ("Quarter-finals - 2", "Cuartos de final"), ("3rd Place Final", "Tercer puesto"),
    ("2nd Qualifying Round", "Ronda previa 2"), ("3rd Round", "Ronda 3"), ("Final", "Final")])
def test_a_round_in_the_pages_words(label: str, said: str) -> None:
    assert words.round_of(label) == said


@pytest.mark.parametrize("label", [None, "", "R60310", "Club Friendlies 3", "1st Round Replays", "Promotion Play-offs - Final", "MLS Cup - Conference Finals"])
def test_a_round_nobody_can_name_is_left_out(label: str | None) -> None:
    assert words.round_of(label) is None


def test_the_rules_of_the_competition_come_before_the_label() -> None:
    """England's second division files its promotion play-off as «Final» (IA-504)."""
    assert words.round_of("Final", league=40, season=2026, competition_type="domestic_league") == "Final del playoff de ascenso"
    assert words.round_of("Final", league=999999, season=2026, competition_type="domestic_league") == "Eliminatoria"


def test_the_words_are_the_ones_of_the_page() -> None:
    page = json.loads((LOCALES / "match.json").read_text(encoding="utf-8"))["round"]
    said = {**words.ROUNDS, **words.PHASES}
    assert set(said.values()) <= set(page["stage"].values()), set(said.values()) - set(page["stage"].values())
    assert (page["matchday"], page["group"], page["round"], page["qualifying"], page["roundOf"]) == (
        "Jornada {n}", "Grupo {name}", "Ronda {n}", "Ronda previa {n}", "1/{half} de final")


def test_a_competition_goes_by_the_name_the_page_and_the_chronicles_give_it() -> None:
    assert words.competition("Cup", "Belgium") == "Copa de Bélgica" and words.competition("Premier League", "Egypt") == "Premier League de Egipto"
    assert words.competition("World Cup - Qualification South America", "World") == "Eliminatorias Sudamericanas"
    assert words.competition("Primera A", "Colombia") == "Primera A" and words.competition("Algo", None) == "Algo"


def test_national_sides() -> None:
    assert words.team("Brazil U20", national=True) == "Brasil Sub-20" and words.team("Spain", national=True) == "España"
    assert words.team("Junior") == "Junior" and words.team("Atlantis", national=True) == "Atlantis"
    assert words.team("Germany") == "Germany", "a club that is called like a country keeps its name"


def row(**kw: Any) -> list[Any]:
    base = {"id": 7, "kickoff_at": datetime(2026, 12, 26, 20, tzinfo=UTC), "status_short": "NS", "status_group": "scheduled", "round": "Regular Season - 18",
            "venue_name": None, "venue_city": None, "home": "Spain", "away": "Brazil", "competition": "Premier League", "home_national": True,
            "away_national": True, "country": "England", "league": 39, "type": "domestic_league", "season": 2026}
    return list({**base, **kw}.values())


def test_the_calendar_is_in_spanish() -> None:
    lines = ics.vevent(ics.event_of(row()), at=datetime(2026, 12, 24, tzinfo=UTC), site="https://predigolai.com")
    assert "SUMMARY:España vs Brasil" in lines and "DESCRIPTION:Premier League · Jornada 18" in lines
    unnamed = ics.vevent(ics.event_of(row(round="R60310")), at=datetime(2026, 12, 24, tzinfo=UTC), site="https://predigolai.com")
    assert "DESCRIPTION:Premier League" in unnamed


def test_an_hour_still_to_be_set_is_told_in_the_summary() -> None:
    lines = ics.vevent(ics.event_of(row(status_short="TBD")), at=datetime(2026, 12, 24, tzinfo=UTC), site="https://predigolai.com")
    assert "SUMMARY:España vs Brasil (hora por confirmar)" in lines and "STATUS:TENTATIVE" in lines
