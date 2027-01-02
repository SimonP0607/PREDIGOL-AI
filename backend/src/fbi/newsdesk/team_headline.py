"""The news of a team, one a day at most (IA-685): ``team-headline-v1``. What is told on the phone of whoever follows it («Noticias de tu equipo, una al día», the
owner's yes of 30 Dec 2026): the headline, who tells it and the page it opens (``/news/{news_id}``).

``fbi.news.team_headline`` writes it from the stories of the front page - the striking ones, in words of PrediGol's own, never a rumour - for every team a story
is about: nobody asks who follows whom. This module is its form and its one reading, for whoever sends it: ``news.team_headlines`` and, of ``news.stories``, only
whether the story still stands. One the owner withdrew, or whose outlets contradict each other since, is told to nobody from that moment, whatever was
written.

Read only, of those two tables and nothing else: the messenger's user of the database reads no more of the news than this (``deploy/vps/db/grants.sql``)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Final, Literal, cast

import psycopg
from psycopg.rows import dict_row

VERSION: Final = "team-headline-v1"
LONGEST: Final = 90
"""What a phone shows of a notice without cutting it, agreed with UX (31 Dec 2026)."""
Certainty = Literal["CONFIRMED", "PROBABLE"]
"""The two words of ``NewsStatus`` a headline may have: a rumour is no headline, and what outlets contradict is told to nobody."""


@dataclass(frozen=True, slots=True)
class Headline:
    team_id: int
    day: date
    """The day of Bogotá it is the headline of."""
    at: datetime
    """When it was written: whoever sends it in the morning may ask for the ones of the night before."""
    news_id: str
    """The story: ``/news/{news_id}``."""
    es: str
    en: str | None
    """None: there is no English headline that can be shown; the page of the story says it in Spanish too."""
    kind: str
    """What kind of news it is: the words of ``news_type`` (``fbi.news.general.TYPES``)."""
    certainty: Certainty
    source: str
    """Who tells it, as the page names the outlet: the club's or the league's own page when it is one of them, else the first that told it."""
    outlets: int
    """How many outlets tell it, that one included."""
    front_page: bool = False
    """Whether it is news of the front page of the world, and not only of its country or its fans."""


STANDING_SQL: Final = """
SELECT h.team_id, h.day, h.at, h.story_key, h.headline_es, h.headline_en, h.kind, h.certainty, h.source, h.outlets, h.front_page
  FROM (SELECT DISTINCT ON (team_id, day) * FROM news.team_headlines
         WHERE team_id = ANY(%(teams)s) AND at >= %(since)s AND at <= %(until)s
         ORDER BY team_id, day, version DESC) h
  JOIN LATERAL (SELECT s.status, s.headline_es, s.level FROM news.stories s WHERE s.story_key = h.story_key ORDER BY s.version DESC LIMIT 1) s
    ON s.status = 'activa' AND s.headline_es IS NOT NULL AND s.level <> 'rumor'
 ORDER BY h.team_id, h.day DESC
"""


def row_of(r: dict[str, Any]) -> Headline:
    return Headline(int(r["team_id"]), r["day"], r["at"], str(r["story_key"]), str(r["headline_es"]), r["headline_en"], str(r["kind"]),
                    cast(Certainty, str(r["certainty"])), str(r["source"]), int(r["outlets"]), bool(r["front_page"]))


def standing(conn: psycopg.Connection[Any], teams: Iterable[int], *, since: datetime, until: datetime) -> list[Headline]:
    """The headlines of these teams written between ``since`` and ``until`` that still stand: one a team and day at most, the newest day of each team first."""
    ids = sorted(set(teams))
    if not ids:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(STANDING_SQL, {"teams": ids, "since": since, "until": until})
        return [row_of(r) for r in cur.fetchall()]


__all__ = ["LONGEST", "VERSION", "Certainty", "Headline", "row_of", "standing"]
