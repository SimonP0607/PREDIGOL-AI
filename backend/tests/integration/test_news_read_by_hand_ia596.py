"""What the reading by hand of the first sweeps changed (IA-596), against PostgreSQL: a match moved is news only when our calendar has it, and of that match alone;
a decision of a federation or a club's trouble is told in the club's next match, a crime never; a coach who left years ago is dropped; what nobody we know is in, and
an accusation of one outlet, is kept with no headline - and gets one when a second origin tells it."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.news import sweep

from .test_news_sweep_ia585 import AT, Web, _money, club, conn, go, hit, next_of, one  # noqa: F401  (the world, its fixtures and its scripted web)

pytestmark = pytest.mark.integration
HOST = "radio.ejemplo.invalid"  # the outlet the directory knows


def news(kind: str, headline: str, claim: str, *teams: str, **more: Any) -> dict[str, Any]:
    return {"claim": claim, "headline": headline, "type": kind, "stated_as": "official", "teams": list(teams), "country": "Argentina", "hook": "front_page",
            "hook_why": "Lo comenta todo el país.", **more}


def web(*pages: tuple[str, dict[str, Any]], looks: dict[str, Any] | None = None, host: str = HOST, at: Any = AT) -> Web:
    text = ("Lo dice la página: Estudiantes Ejemplo, Quilmes Ejemplo, Tomás Palacios, Ricardo Zielinski, Ramón Ejemplo, Atlético Nadie Ejemplo; seis puntos, "
            "tres meses, sin público.")
    return Web({"es_ultima_hora": [hit(host, f"p{i}-{host[:4]}", title, text=text, at=at, hours=2) for i, (title, _) in enumerate(pages)]}, dict(pages), looks)


def heads(c: psycopg.Connection[Any]) -> list[str | None]:
    return [r[0] for r in c.execute("SELECT DISTINCT ON (story_key) headline_es FROM news.stories WHERE story_key LIKE 'st-gen-%%' AND at >= %s "
                                    "ORDER BY story_key, version DESC", (AT,)).fetchall()]


def told_in(c: psycopg.Connection[Any], fixture: int) -> dict[str, tuple[Any, ...]]:
    return {r[0]: r[1:] for r in c.execute("SELECT attributes->>'news_type', team_id, attributes->>'news_level', attributes->>'applies_to' FROM ai.evidence "
                                           "WHERE fixture_id = %s", (fixture,)).fetchall()}


MOVED = news("schedule", "Estudiantes Ejemplo y Quilmes Ejemplo jugarán sin público", "La liga decidió que el partido entre Estudiantes Ejemplo y Quilmes Ejemplo "
             "se juegue sin público.", "Estudiantes Ejemplo", "Quilmes Ejemplo")


def test_a_match_moved_is_news_of_that_match_and_only_when_our_calendar_has_it(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    conn.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at - interval '60 days' WHERE home_team_id = %s", (club["home"],))
    far = next_of(conn, club, days=40)
    c = go(conn, web(("Sin público", MOVED))).counts
    assert heads(conn) == [None] and not told_in(conn, far) and not c["match_told"], "two clubs that meet in forty days: the page is of another year"
    assert one(conn, "SELECT attributes ? 'match_id' FROM ai.evidence WHERE attributes->>'scope' = 'general' AND retrieved_at = %s", AT) is False
    near = next_of(conn, club, days=3)
    later = AT + timedelta(hours=4)
    go(conn, web(("A puertas cerradas", MOVED), at=later, host="diario.ejemplo.invalid"), at=later)
    assert heads(conn) == [MOVED["headline"]], "the same story, once the calendar has the match"
    assert told_in(conn, near) == {"schedule": (club["home"], "alta", "this_match")}


def test_a_postponed_match_is_found_wherever_the_calendar_left_it(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    conn.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at - interval '60 days' WHERE home_team_id = %s", (club["home"],))
    far = next_of(conn, club, days=40)
    pair = [club["away"], club["home"]]
    assert sweep.meeting(conn, pair, at=AT) is None
    conn.execute("UPDATE core.fixtures SET status_group = 'postponed', status_short = 'PST' WHERE id = %s", (far,))
    assert sweep.meeting(conn, pair, at=AT) == far and sweep.meeting(conn, pair[:1], at=AT) is None


def test_the_trouble_of_a_club_is_told_in_its_next_match_and_a_crime_never(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    f = next_of(conn, club)
    c = go(conn, web(
        ("La sanción", news("discipline", "La liga le quita seis puntos a Quilmes Ejemplo", "La liga le quitó seis puntos a Quilmes Ejemplo por deudas.", "Quilmes Ejemplo", hook="routine")),
        ("La deuda", news("institutional", "Estudiantes Ejemplo debe tres meses a su nómina", "Estudiantes Ejemplo reconoció que les debe tres meses a sus jugadores.",
                          "Estudiantes Ejemplo", hook="routine")),
        ("La protesta", news("opinion", "La hinchada de Quilmes Ejemplo pide cambios", "Los hinchas de Quilmes Ejemplo protestaron contra la directiva.", "Quilmes Ejemplo",
                             stated_as="reported", hook="routine")),
        ("El caso", news("discipline", "La fiscalía pide juzgar a Ramón Ejemplo", "La fiscalía pidió juzgar a Ramón Ejemplo, de Quilmes Ejemplo, por una agresión.",
                         "Quilmes Ejemplo", person="Ramón Ejemplo", hook="routine")))).counts
    assert told_in(conn, f) == {"discipline": (club["away"], "baja", "general"), "institutional": (club["home"], "baja", "general"),
                                "opinion": (club["away"], "sin_efecto", "general")}, dict(c)
    assert (c["match_told"], c["match_no_crime"]) == (3, 1) and heads(conn) == [None] * 4, "routine for the world: in no list"


def test_what_nobody_we_know_is_in_has_no_headline(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    far_away = news("discipline", "Atlético Nadie Ejemplo pierde seis puntos", "La federación le quitó seis puntos a Atlético Nadie Ejemplo.", "Atlético Nadie Ejemplo")
    ours = news("discipline", "Quilmes Ejemplo pierde seis puntos por sus deudas", "La federación le quitó seis puntos a Quilmes Ejemplo.", "Quilmes Ejemplo")
    go(conn, web(("Uno", far_away), ("Otro", ours)))
    assert sorted(heads(conn), key=str) == [None, ours["headline"]]
    kept = {r[0]: r[1] for r in conn.execute("SELECT attributes->>'headline', attributes->>'nobody_known' FROM ai.evidence WHERE attributes->>'scope' = 'general' "
                                             "AND retrieved_at = %s", (AT,)).fetchall()}
    assert kept == {far_away["headline"]: "true", ours["headline"]: None}


def test_an_accusation_waits_for_a_second_origin(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    case = news("discipline", "La fiscalía pide juzgar a Ramón Ejemplo", "La fiscalía pidió juzgar a Ramón Ejemplo, de Quilmes Ejemplo, por una agresión.",
                "Quilmes Ejemplo", person="Ramón Ejemplo", stated_as="reported")
    look = {"El caso": {"accused": True, "left_open": "No hay juicio todavía."}, "El caso, otra vez": {"accused": True}}
    c = go(conn, web(("El caso", case), looks=look)).counts
    assert c["look_accused"] == 1 and heads(conn) == [None]
    later = AT + timedelta(hours=4)
    go(conn, web(("El caso, otra vez", case), looks=look, host="diario.desconocido.invalid", at=later), at=later)
    assert heads(conn) == [case["headline"]], "two origins that do not depend on each other; and what the store kept of the first says it is an accusation"
    kept = conn.execute("SELECT attributes->>'accused', attributes->>'left_open' FROM ai.evidence WHERE attributes->>'scope' = 'general' ORDER BY id").fetchall()
    assert kept[-2:] == [("true", "No hay juicio todavía."), ("true", None)]


def test_a_coach_who_left_years_ago_is_dropped_and_not_read_again(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    old = news("coach", "Ramón Ejemplo deja Estudiantes Ejemplo en plena crisis", "Ramón Ejemplo renunció como técnico de Estudiantes Ejemplo.", "Estudiantes Ejemplo",
               person="Ramón Ejemplo")
    now = news("coach", "Estudiantes Ejemplo despide a Ricardo Zielinski", "Estudiantes Ejemplo despidió a su técnico, Ricardo Zielinski.", "Estudiantes Ejemplo",
               person="Ricardo Zielinski")
    assert not go(conn, web(("Sin listas", old))).counts["of_another_time"], "without lists that name a coach nothing is said"
    conn.execute("UPDATE core.fixture_lineups SET coach_name = 'R. Zielinski' WHERE team_side = 'home' AND fixture_id IN "
                 "(SELECT id FROM core.fixtures WHERE home_team_id = %s)", (club["home"],))
    later = AT + timedelta(hours=4)
    w = web(("Se va el técnico", old), ("Despedido", now), at=later, host="diario.ejemplo.invalid")
    c = go(conn, w, at=later).counts
    assert c["of_another_time"] == 1 and c["told_new"] == 1
    much = later + timedelta(hours=4)
    again = web(("Se va el técnico", old), at=later, host="diario.ejemplo.invalid")
    assert go(conn, again, at=much).counts["read_before"] == 1 and not again.read
