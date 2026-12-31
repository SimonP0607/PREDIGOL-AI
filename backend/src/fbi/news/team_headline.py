"""Which news is the headline of a team that day (IA-685): the rule and its writing (``fbi.newsdesk.team_headline`` is its form and how it is read).

WHAT IT CHOOSES FROM. Only what the front page of the news lists already: a story of the sweep of general news with a headline of PrediGol's own - striking for a
fan of no club (``fbi.news.general.striking``: the owner's «que sean bien llamativas y no cualquier noticia básica de fútbol»), read twice, with an article that may
be shown. If a team has none that day it has no headline: nothing smaller takes its place.

OF WHICH TEAM A STORY IS NEWS (``about``). Of the one it is about: the first its pages name, when the headline names it, or its sentence does, or the headline names the
man of the story. And of a transfer, also of the other clubs its headline names - whoever follows Tottenham wants to know who leaves. The rival of a match somebody misses
is named by the page, and it is no news of his; nor is it news of the country Pochettino coached before that his club signs nobody in January, though a page says so first.

WHAT IS NEVER A HEADLINE. A rumour. That somebody is accused of a crime: the page tells it when the club, the league or two origins do, and nobody is woken by a
phone with it. News first told more than ``FRESH`` ago. One that does not fit in ``LONGEST`` characters: a headline cut in two is not one.

ONCE. A story is told to a team once - or again, another day, when it was only probable and is confirmed. And a team has one headline a day: a second takes its place
only when it is bigger (``step``: of the front page of the world, then confirmed) or when the first no longer stands; its own words, when they are put right, are
written again. Every row stays (``news.team_headlines`` is append-only): the newest version of a team and day is the one in force.

It asks no model, searches nothing and moves no figure. It runs after each sweep, on its connection."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any, Final, cast
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from fbi.ai import evidence, source_policy
from fbi.ai.outlet_sources import name_of
from fbi.core.said_here import said_here
from fbi.news import general
from fbi.newsdesk import reads
from fbi.newsdesk.team_headline import LONGEST, VERSION, Certainty, Headline, row_of

FRESH: Final = timedelta(hours=24)
"""How old a story may be, by the first of its articles: a day later whoever follows the team knows it."""
OFFICIAL: Final = frozenset({"official", "competition", "club"})
BOGOTA: Final = ZoneInfo("America/Bogota")


@dataclass(frozen=True, slots=True)
class Candidate:
    """A story that may be a headline: what it would say, since when it is told and of whom it is news."""

    said: Headline
    first_at: datetime
    teams: frozenset[int]


def certainty_of(level: str | None, outlets: int) -> Certainty | None:
    """The certainty of a story in the two words of a headline; None for a rumour and for a level nobody gave. What somebody said is confirmed when two outlets
    carry it, as in the news of a match."""
    if level in ("oficial", "dos_origenes"):
        return "CONFIRMED"
    if level == "declaracion":
        return "CONFIRMED" if outlets >= 2 else "PROBABLE"
    return "PROBABLE" if level == "un_medio" else None


def about(b: reads.Bundle) -> frozenset[int]:
    """The teams a story is news of (see the module)."""
    shown = {i.id for i in b.shown()}
    goes_by: dict[int, set[str | None]] = {}
    first: set[int] = set()
    men: set[str] = set()
    for e in b.entities:
        if e.item_id not in shown:
            continue
        if e.type == "team":
            goes_by.setdefault(e.id, set()).update((e.name, e.seen_as))
        if e.role == "protagonista":
            if e.type == "team":
                first.add(e.id)
            elif e.type in ("player", "coach"):
                men |= {n for n in (e.name, e.seen_as) if n}
    title = b.story.headline_es or ""
    named = general.clubs_named(title, goes_by)
    mine = first & named or first & general.clubs_named(b.story.summary_es or "", goes_by) or (first if any(_named(title, man) for man in men) else set())
    return frozenset(mine | named if b.labels is not None and b.labels.news_type == "transfer" else mine)


def _named(title: str, man: str) -> bool:
    """Whether a headline names a man, by a surname of his: «Falcao» is Radamel Falcao García."""
    words, said = general.name_words(man), set(general.name_words(title))
    return any(len(w) >= 4 and w in said for w in words[1:] or words)


def candidate(b: reads.Bundle, *, at: datetime, official: Mapping[str, bool]) -> Candidate | None:
    """A story of the front page as a headline, or None when it cannot be one. ``official``: of the hosts of its articles, which are of a club, a league or a
    federation. Pure."""
    s, labels = b.story, b.labels
    if labels is None or labels.news_type not in general.TYPES or not b.listed() or not s.headline_es:
        return None
    shown = b.shown()
    first_at = min((i.published_at or i.seen_at for i in shown), default=s.first_seen_at)
    certainty = certainty_of(s.level, b.outlets())
    es = said_here(s.headline_es)
    words = general.Entry(result_id="stored", verdict="news", headline=s.headline_es, claim=s.summary_es)
    if certainty is None or at - first_at > FRESH or len(es) > LONGEST or general.speaks_of_a_crime(words):
        return None
    teller = min(shown, key=lambda i: (not official.get(host_of(i.canonical_url), False), i.published_at or i.seen_at, i.id))
    en = s.headline_en if s.headline_en and len(s.headline_en) <= LONGEST else None
    source = name_of(teller.source_name) or teller.source_name.removeprefix("www.") or teller.source_name
    return Candidate(Headline(0, at.astimezone(BOGOTA).date(), at, s.key, es, en, str(labels.news_type), certainty, source, b.outlets(), labels.highlight),
                     first_at, about(b))


def host_of(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.")


def step(h: Headline) -> tuple[bool, bool]:
    """How big a headline is, in the two steps that let one take the place of another the same day."""
    return h.front_page, h.certainty == "CONFIRMED"


def order(c: Candidate) -> tuple[bool, bool, int, float, str]:
    """The biggest first: of the front page, confirmed, told by more outlets, the newest."""
    front, sure = step(c.said)
    return not front, not sure, -c.said.outlets, -c.first_at.timestamp(), c.said.news_id


def choose(candidates: Iterable[Candidate], *, today: Mapping[int, Headline], before: Mapping[tuple[int, str], Certainty]) -> list[Headline]:
    """What there is to write now, a team each. ``today``: the headline each team has had since the day began; ``before``: how sure the stories told to a team on
    earlier days were then. Pure."""
    ranked = sorted(candidates, key=order)
    stands = {c.said.news_id: c for c in ranked}
    out: list[Headline] = []
    for team in sorted({t for c in ranked for t in c.teams}):
        mine = [replace(c.said, team_id=team) for c in ranked if team in c.teams and (
            (team, c.said.news_id) not in before or (before[team, c.said.news_id] == "PROBABLE" and c.said.certainty == "CONFIRMED"))]
        now = today.get(team)
        if now is not None and now.news_id in stands:
            again = replace(stands[now.news_id].said, team_id=team)
            bigger = [h for h in mine if step(h) > step(again)]
            if bigger:
                out.append(bigger[0])
            elif (again.es, again.en, again.certainty) != (now.es, now.en, now.certainty):
                out.append(again)
        elif mine:
            out.append(mine[0])
    return out


TODAY_SQL: Final = """
SELECT DISTINCT ON (team_id) team_id, day, at, story_key, headline_es, headline_en, kind, certainty, source, outlets, front_page
  FROM news.team_headlines WHERE day = %(day)s ORDER BY team_id, version DESC
"""
BEFORE_SQL: Final = """
SELECT DISTINCT ON (team_id, story_key) team_id, story_key, certainty
  FROM news.team_headlines WHERE story_key = ANY(%(keys)s) AND day < %(day)s ORDER BY team_id, story_key, certainty, id DESC
"""
"""«CONFIRMED» sorts first: a story told as confirmed once is never told to that team again."""
WRITE_SQL: Final = """
INSERT INTO news.team_headlines (team_id, day, version, at, story_key, headline_es, headline_en, kind, certainty, source, outlets, front_page, written_by)
SELECT %(team)s, %(day)s, coalesce(max(version), 0) + 1, %(at)s, %(key)s, %(es)s, %(en)s, %(kind)s, %(certainty)s, %(source)s, %(outlets)s, %(front)s, %(by)s
  FROM news.team_headlines WHERE team_id = %(team)s AND day = %(day)s
"""


def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def candidates(conn: psycopg.Connection[Any], *, at: datetime, policy: source_policy.SourcePolicy | None = None) -> list[Candidate]:
    """The stories of the last day that may be a headline, with what may be shown of them by the policy in force."""
    pol = policy if policy is not None else source_policy.load(conn)

    def publish(i: reads.Item) -> str:
        return reads.stricter(i.publish_level, source_policy.level_now(pol, i.canonical_url, general=i.written_by.startswith(reads.SWEEP)))

    bundles = reads.bundles(conn, reads.recent(conn, since=at - FRESH, until=at, titled=True), publish)
    hosts = {host_of(i.canonical_url) for b in bundles for i in b.shown()}
    official = {h: evidence.tier_of(conn, h) in OFFICIAL for h in hosts}
    return [c for c in (candidate(b, at=at, official=official) for b in bundles) if c is not None]


def run(conn: psycopg.Connection[Any], *, at: datetime, policy: source_policy.SourcePolicy | None = None) -> list[Headline]:
    """Choose and write the headlines there are now; what was written. The caller commits."""
    found = candidates(conn, at=at, policy=policy)
    if not found:
        return []
    day: date = at.astimezone(BOGOTA).date()
    today = {int(r["team_id"]): row_of(r) for r in _rows(conn, TODAY_SQL, {"day": day})}
    before = {(int(r["team_id"]), str(r["story_key"])): cast(Certainty, str(r["certainty"]))
              for r in _rows(conn, BEFORE_SQL, {"keys": sorted({c.said.news_id for c in found}), "day": day})}
    new = choose(found, today=today, before=before)
    write(conn, new)
    return new


def write(conn: psycopg.Connection[Any], headlines: Sequence[Headline]) -> None:
    with conn.cursor() as cur:
        for h in headlines:
            cur.execute(WRITE_SQL, {"team": h.team_id, "day": h.day, "at": h.at, "key": h.news_id, "es": h.es, "en": h.en, "kind": h.kind,
                                    "certainty": h.certainty, "source": h.source[:200], "outlets": h.outlets, "front": h.front_page, "by": VERSION})


__all__ = ["FRESH", "Candidate", "about", "candidate", "candidates", "certainty_of", "choose", "order", "run", "step", "write"]
