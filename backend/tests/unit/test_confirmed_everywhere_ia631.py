"""IA-631 (28 Dec 2026, read as a reader does): the page of FC Porto - Nacional said «Confirmado: Santiago Giménez no jugará» and the front page of the
news, of the same item, «En duda». Held on the pure functions:

* an item says it is confirmed, or not, once: the front page and Home no longer have a rule of their own (``fbi.api.services.news``);
* what confirms it is told as what it is: the player's own club is an official source, and the official matchday list is the list;
* a sentence speaks of the match and not of the text it was read in (``fbi.ai.claim_text``);
* the outlets of the general news go by their names (``fbi.api.services.news_v2``)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import claim_text, news_certainty
from fbi.ai.evidence import Row, classify
from fbi.ai.outlet_sources import name_of
from fbi.api.contracts.news import NewsTeam, TodayNewsItem, TodayNewsMatch
from fbi.api.services import news, news_v2

AT = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
KO = AT + timedelta(hours=9)
PORTO, GIMENEZ = 212, 184
OUT = "Según las declaraciones de Farioli, Santiago Giménez no jugará el partido de mañana por su situación médica."


TEAMS = {PORTO: NewsTeam(id=PORTO, name="FC Porto", side="home")}


def stored(i: int, reason: str, *, status: str = "CONFIRMED", tier: str = "media", source: str = "abola.pt") -> dict[str, Any]:
    return {"id": i, "fixture_id": 27117, "team_id": PORTO, "kind": "injury", "claim": OUT, "source_name": source, "source_url": f"https://{source}/{i}",
            "source_tier": tier, "published_at": AT, "retrieved_at": AT, "last_seen_at": None, "story_key": "s", "status": status, "status_reason": reason,
            "assertion": "out", "player": "Santiago Giménez", "title": None, "told": str(GIMENEZ)}


def card_of(*rows: dict[str, Any]) -> Any:
    (one,) = news.cards([news._row(r) for r in rows], TEAMS)
    return one


def test_the_statement_of_his_own_club_is_an_official_source() -> None:
    club = stored(1, f"{news_certainty.OFFICIAL_SOURCE} (club) with a date", tier="club", source="fcporto.pt")
    assert card_of(club).confirmed_by == "official"
    other = stored(2, "2 independent media outlets", tier="club", source="slbenfica.pt")
    assert card_of(other, stored(3, "2 independent media outlets")).confirmed_by == "media", "a club speaking of another team informs, and no more"


def test_the_official_list_is_told_as_the_list_whatever_its_status_was_before() -> None:
    reason = news_certainty.marked(news_certainty.NOT_LISTED, "PROBABLE")
    assert card_of(stored(1, reason)).confirmed_by == card_of(stored(1, news_certainty.NOT_LISTED)).confirmed_by == "list"
    assert news_certainty.why(reason) == news_certainty.NOT_LISTED and news_certainty.before("CONFIRMED", reason) == "PROBABLE"
    assert news_certainty.why(None) == ""


def test_home_and_the_front_page_say_what_the_page_of_the_match_says() -> None:
    match = TodayNewsMatch(fixture_id=27117, kickoff_at=KO, status_group="scheduled", home="FC Porto", away="Nacional", competition="Primeira Liga")
    club = card_of(stored(1, f"{news_certainty.OFFICIAL_SOURCE} (club) with a date", tier="club", source="fcporto.pt"))
    (shown,) = news.digest([TodayNewsItem(match=match, item=club)], 3)
    assert shown.item == club and shown.item.status == "CONFIRMED"
    assert not hasattr(news, "for_home") and not hasattr(news, "corroborated"), "there is one rule of what «confirmed» means"


# ── a sentence speaks of the match, not of its text ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("written", "info", "shown"), [
    ("Según The Standard, Lisandro Martínez ha estado de baja por una lesión menor; el texto no confirma si jugará este partido.", False,
     "Según The Standard, Lisandro Martínez ha estado de baja por una lesión menor; no se sabe si jugará este partido."),
    ("Joel Colwill tiene un golpe y podría recuperarse; el artículo no confirma su participación.", False,
     "Joel Colwill tiene un golpe y podría recuperarse; no se confirma su participación."),
    ("Callum Whelan se recupera de una enfermedad; la crónica del 26/12/2026 no confirma si juega.", False,
     "Callum Whelan se recupera de una enfermedad; no se sabe si juega."),
    ("El artículo indica que Duncan ha sido titular en cuatro partidos seguidos, pero no confirma su alineación.", False,
     "Duncan ha sido titular en cuatro partidos seguidos, pero no se confirma su alineación."),
    ("Marko Ilic es duda; su técnico no confirma si puede jugar.", False, "Marko Ilic es duda; su técnico no confirma si puede jugar."),
    ("Farke no confirma si Joe Rodon sustituirá a Bogle.", False, "Farke no confirma si Joe Rodon sustituirá a Bogle."),
    ("Ben Farhat podría volver contra Kiel; el texto disponible se corta y no confirma su estado.", False,
     "Ben Farhat podría volver contra Kiel; no se confirma su estado."),
    ("Un trío alrededor de Polte sigue en duda; los nombres completos no aparecen en el texto disponible.", False, "Un trío alrededor de Polte sigue en duda."),
    ("Sekgota podría tener una oportunidad tras el cambio de entrenador, según un artículo que no confirma su disponibilidad para este partido.", True,
     "Sekgota podría tener una oportunidad tras el cambio de entrenador."),
    ("Ollie Dewsbury ha sido reclamado por el Bristol Rovers, según el artículo de Play Non League.", True,
     "Ollie Dewsbury ha sido reclamado por el Bristol Rovers, según Play Non League."),
    ("Evans Kouassi ha dejado el Maldon & Tiptree, según un artículo.", True, "Evans Kouassi ha dejado el Maldon & Tiptree."),
    ("Isaac Stones ha fichado por el Leatherhead, sin que el texto diga si podrá jugar.", True, "Isaac Stones ha fichado por el Leatherhead."),
    ("Tyler Cordner fue expulsado el 26 de diciembre, y el texto no dice si estará disponible.", False, "Tyler Cordner fue expulsado el 26 de diciembre."),
    ("Jay-Dee Geusens habló en la previa de su regreso.", True, "Jay-Dee Geusens habló en la previa de su regreso.")])
def test_a_sentence_speaks_of_the_match_and_not_of_its_text(written: str, info: bool, shown: str) -> None:
    assert claim_text.tidy(written, info=info) == shown


@pytest.mark.parametrize("nothing", [
    "Según mangish.net, el entrenador Khaled Galal anunció una lista oficial de jugadores de Ghazl El Mehalla para el partido contra El Gouna, pero el texto que "
    "recibimos no indica quiénes son titulares.",
    "Toulouse ha convocado a 21 jugadores para el partido, según su web oficial; la lista nominal no aparece en el texto disponible.",
    "Diario de Cádiz publica una posible alineación del Cádiz sin detallar nombres en el texto disponible.",
    "Según VAVEL, Bordalás no aporta datos de bajas ni alineación en el extracto disponible."])
def test_a_list_of_nobody_is_no_news(nothing: str) -> None:
    assert claim_text.tells_nothing(nothing, "lineup")


@pytest.mark.parametrize("something", [
    "El técnico publicó la lista de convocados con el regreso de Miguel Baeza.", "Farioli anunció una lista de 22 jugadores sin Samu.",
    "El Toulouse convocó a 21 jugadores: Restes, Sidibé y Cresswell, entre ellos."])
def test_a_list_with_somebody_in_it_is(something: str) -> None:
    assert not claim_text.tells_nothing(something, "lineup")


# ── the outlets by their names ───────────────────────────────────────────────────────────────────────────────────────

def test_the_outlets_of_the_general_news_go_by_their_names() -> None:
    assert [news_v2.outlet(n) for n in ("espn.co.uk", "www.theweek.in", "caughtoffside.com", "goal.com", "La Nazione", "unsitio.example")] == [
        "ESPN", "The Week", "CaughtOffside", "Goal", "La Nazione", "unsitio.example"]
    assert name_of("teamtalk.com") == "TEAMtalk" and name_of("diez.bo") == "Diez (Bolivia)"


def test_the_ladder_words_an_official_source_as_the_news_reads_it() -> None:
    when = AT - timedelta(hours=5)
    club = Row(1, 1, PORTO, None, "santiago gimenez", "injury", "web", "club", "fcporto.pt", "out", when, when, "web:1:home:santiago gimenez:injury:out", "RUMOR",
               {"player_name": "Santiago Giménez", "assertion": "out"})
    decided = classify([club], kickoff=KO, at=AT, lineup_starters={}, absences_checked_at=None, failing=frozenset(), one_man=True)
    assert decided[1] == ("CONFIRMED", "an official source (club) with a date") and decided[1][1].startswith(news_certainty.OFFICIAL_SOURCE)
