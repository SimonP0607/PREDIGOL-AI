"""The headline of a team against PostgreSQL (IA-685): chosen after a real sweep, written once, read by whoever sends it, and taken back with its story. The rule itself is
``tests/unit/test_team_headline_ia685.py``."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.news import team_headline as rule
from fbi.newsdesk import team_headline
from fbi.newsroom import moderation
from tests.integration.test_news_sweep_ia585 import (  # noqa: F401  (fixtures: the club, its database and the open envelope)
    AT,
    FIRST,
    POLICY,
    Web,
    _money,
    club,
    conn,
    go,
    hit,
    key_of,
)

pytestmark = pytest.mark.integration
NIGHT = timedelta(hours=14)
"""How far back whoever sends it in the morning may look."""


def tell(c: psycopg.Connection[Any], hours: float = 0.1) -> list[team_headline.Headline]:
    return rule.run(c, at=AT + timedelta(hours=hours), policy=POLICY)


def standing(c: psycopg.Connection[Any], *teams: int, hours: float = 1) -> list[tuple[int, str, str]]:
    at = AT + timedelta(hours=hours)
    return [(h.team_id, h.es, h.certainty) for h in team_headline.standing(c, teams, since=at - NIGHT, until=at)]


def test_after_a_sweep_the_team_of_the_story_has_its_headline_and_a_second_pass_writes_nothing(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    go(conn, FIRST)
    (h,) = tell(conn)
    assert (h.team_id, h.news_id, h.kind, h.certainty, h.outlets, h.front_page) == (club["home"], key_of(conn), "absence", "CONFIRMED", 2, True)
    assert h.es == "Tomás Palacios, operado: baja para la pretemporada" and h.en == "Tomás Palacios undergoes surgery and misses pre-season"
    assert tell(conn, 0.2) == [], "the coach of the other club has no headline of ours yet, and what was told is told"
    row = conn.execute("SELECT version, day, written_by, source FROM news.team_headlines").fetchall()
    assert row == [(1, h.day, "team-headline-v1", h.source)]
    assert standing(conn, club["home"], club["away"]) == [(club["home"], h.es, "CONFIRMED")]
    assert standing(conn) == [] and standing(conn, club["away"]) == []


def test_the_next_day_it_is_not_told_again_and_what_is_new_is(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    go(conn, FIRST)
    tell(conn)
    later = AT + timedelta(hours=15)
    again = Web({"es_ultima_hora": [hit("radio.ejemplo.invalid", "zielinski-hoy", "Zielinski, presentado", hours=1, at=later, text="Quilmes Ejemplo presentó a Ricardo Zielinski, su "
                                        "nuevo técnico, que firmó hasta 2028.")]},
                {"Zielinski, presentado": {**FIRST.entries["Nuevo entrenador"], "headline": "Quilmes Ejemplo presenta a Ricardo Zielinski", "hook": "front_page"}})
    go(conn, again, at=later)
    got = tell(conn, 15.1)
    assert {(h.team_id, h.day.isoformat()) for h in got} == {(club["away"], "2027-03-17")}, "the surgery was told yesterday; the bench is today's news of the other club"
    seen = team_headline.standing(conn, [club["home"], club["away"]], since=AT, until=AT + timedelta(hours=16))
    assert {(h.team_id, h.day.isoformat()) for h in seen} == {(club["home"], "2027-03-16"), (club["away"], "2027-03-17")}


def test_a_story_the_owner_withdraws_is_told_to_nobody_from_that_moment(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    go(conn, FIRST)
    tell(conn)
    key = key_of(conn)
    moderation.withdraw(conn, key, reason="lo pidió el club", requested_by="club", at=AT + timedelta(minutes=20))
    assert standing(conn, club["home"]) == [], "before any other pass"
    assert conn.execute("SELECT count(*) FROM news.team_headlines").fetchone() == (1,), "what was told stays written"
    assert tell(conn, 0.5) == [], "and no pass writes it again"


def test_nothing_of_it_is_changed_or_deleted_and_the_day_is_the_one_of_bogota(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:  # noqa: F811
    go(conn, FIRST)
    tell(conn)
    for sql in ("UPDATE news.team_headlines SET headline_es = 'Otra cosa'", "DELETE FROM news.team_headlines"):
        with pytest.raises(psycopg.errors.Error), conn.transaction():
            conn.execute(sql)
    with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
        conn.execute("INSERT INTO news.team_headlines (team_id, day, version, at, story_key, headline_es, kind, certainty, source, outlets, front_page, written_by) "
                     "VALUES (%s, '2027-03-17', 1, '2027-03-17 03:00Z', 'st-gen-x123', 'De la noche anterior', 'other', 'CONFIRMED', 'x', 1, false, 'team-headline-v1')",
                     (club["away"],))
