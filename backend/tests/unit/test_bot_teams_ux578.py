"""What PrediGol's bot understands as a question about a team (UX-578), with no database: the words people use, a letter changed, and everything that is not one."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

from fbi.core.suggestions import KNOWN_LEAGUES, SUGGESTED_LEAGUES
from fbi.customer import bot_teams as bt
from fbi.customer.bot_texts import EN, ES

NEXT = {
    "Cuanod juega nacional?": "nacional", "¿Cuándo juega el Nacional?": "el nacional", "a qué hora juega millonarios hoy": "millonarios", "contra quien juega el america": "el america",
    "juega hoy santa fe?": "santa fe", "¿Juega el Real Madrid mañana?": "el real madrid", "proximo partido de river plate": "river plate", "partido del medellin": "medellin",
    "cuándo vuelve a jugar Colombia": "colombia", "cuando juega la selección colombia": "colombia", "hola, buenas, cuando juega nacional?": "nacional", "nacional cuando juega?": "nacional",
    "cuando juega atletico de madrid": "atletico de madrid", "cuando juega defensa y justicia": "defensa y justicia", "cuando juega la equidad": "la equidad",
    "cuando juega independiente del valle": "independiente del valle", "dime cuando juega el pereira por favor": "el pereira", "cuando juega al nassr": "al nassr",
    "partidos del barcelona": "barcelona", "por donde dan el partido de nacional": "nacional", "proximo rival de nacional": "nacional", "donde juega nacional el sabado": "nacional",
    "cuando jugea nacional": "nacional", "que dia juega el once caldas": "el once caldas", "when do arsenal play": "arsenal", "when does real madrid play next": "real madrid",
    "next arsenal match": "arsenal", "what time is the liverpool game": "liverpool",
}
LAST = {"como quedo nacional": "nacional", "cómo quedó el partido del América": "america", "resultado de millonarios": "millonarios", "gano el junior?": "el junior",
        "marcador del junior": "junior", "cuanto quedo el nacional ayer": "el nacional", "how did chelsea do": "chelsea", "did barcelona win?": "barcelona"}
TWO = ("nacional vs junior", "a que hora es nacional vs junior", "nacional contra junior", "Nacional v Junior")
NONE = (
    # PrediGol's own, which the menu, the help or a person answers
    "cuando termina mi membresia", "como va mi pago", "como quedo mi parlay", "como va la polla", "cuando publican los picks", "a que hora salen los picks", "como se juega el reto",
    "cual es el pick de nacional", "cuando me renuevan", "cuando juega mi equipo", "donde estan mis partidos", "mis equipos", "when is my membership over", "cuanto cuesta",
    # who will win, and a mistake
    "quien gana hoy", "quien gana nacional vs junior", "nacional le gana a junior?", "who will win today", "el resultado de nacional esta mal", "the score is wrong", "nacional juega muy mal",
    # nobody's name
    "cuando se juega la final", "cuando empieza la liga", "resultados de ayer", "partidos de hoy", "que partidos hay hoy", "quien juega hoy", "cuando hay clasico", "que hora es",
    "donde veo el partido", "por donde dan el partido", "a que hora es el partido", "cuando juegan todos", "como va todo", "when is the final", "where can i watch the match", "hola", "gracias", "",
)


@pytest.mark.parametrize(("text", "name"), NEXT.items())
def test_when_a_team_plays(text: str, name: str) -> None:
    q = bt.asked(text)
    assert q is not None and q.names == (name,) and not q.last, q


@pytest.mark.parametrize(("text", "name"), LAST.items())
def test_how_it_ended(text: str, name: str) -> None:
    q = bt.asked(text)
    assert q is not None and q.names == (name,) and q.last, q


def test_a_match_of_two() -> None:
    for text in TWO:
        q = bt.asked(text)
        assert q is not None and q.names == ("nacional", "junior"), text
    assert bt.halves("nacional y junior") == ("nacional", "junior") and bt.halves("defensa y justicia") == ("defensa", "justicia"), "looked for whole first (``about``)"
    assert bt.halves("nacional") is None


@pytest.mark.parametrize("text", NONE)
def test_what_is_not_about_a_team(text: str) -> None:
    assert bt.asked(text) is None


def test_the_place_is_said_when_it_is_asked() -> None:
    where, when = bt.asked("dónde juega nacional"), bt.asked("cuando juega nacional")
    assert where is not None and where.where and when is not None and not when.where


def test_a_message_that_is_only_a_name() -> None:
    assert bt.only_a_name("Millonarios") == "millonarios" and bt.only_a_name("el Junior") == "el junior"
    for text in ("mi membresía", "picks", "la final", "hola", "no me llegan los avisos del partido de ayer"):
        assert bt.only_a_name(text) is None, text


def test_a_day_is_said_as_it_is_said_today() -> None:
    zone = ZoneInfo("America/Bogota")
    at = datetime(2026, 12, 28, 13, 0, tzinfo=UTC).astimezone(zone)

    def said(day: int, month: int = 12, year: int = 2026) -> tuple[str, str]:
        moment = datetime(year, month, day, 20, 0, tzinfo=zone)
        return bt.day_words(moment, at, "es"), bt.day_words(moment, at, "en")

    assert said(28) == ("hoy", "today") and said(29) == ("mañana", "tomorrow") and said(27) == ("ayer", "yesterday")
    assert said(23, 1, 2027) == ("el sábado 23 de enero", "on Saturday 23 January") and said(9) == ("el miércoles 9 de diciembre", "on Wednesday 9 December")


def test_both_languages_say_the_same_things() -> None:
    mine = {k for k in ES if k.startswith(("e_", "k_e_", "day"))}
    assert len(mine) > 25 and mine == {k for k in EN if k.startswith(("e_", "k_e_", "day"))}
    for k in mine:
        assert ES[k].count("{") == EN[k].count("{"), k
        assert not any(w in ES[k].lower() for w in ("cuota", "probabilidad", "pronóstico", "gana ")), k


def test_the_leagues_a_reader_knows_are_the_ones_the_owner_put_first() -> None:
    """``KNOWN_LEAGUES`` is written by hand: each one is once, and is one of the competitions of the owner's editorial priority, never of its last group."""
    listed = yaml.safe_load((Path(__file__).resolve().parents[2] / "config" / "coverage" / "prioridad_editorial.yaml").read_text(encoding="utf-8"))["competiciones"]
    assert KNOWN_LEAGUES[:len(SUGGESTED_LEAGUES)] == SUGGESTED_LEAGUES and len(set(KNOWN_LEAGUES)) == len(KNOWN_LEAGUES)
    missing = [league for league in KNOWN_LEAGUES if league not in listed or listed[league]["prioridad"] == "P4"]
    assert not missing, missing
