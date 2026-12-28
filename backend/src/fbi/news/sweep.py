"""The sweep of GENERAL football news (IA-585, fifth axis, step 6): ``news-sweep-v1``. Born OFF.

WHAT IT DOES. ``FBI_NEWS_SWEEP``: ``off`` (default, and any other word) - nothing; ``on`` - inside the news pass (``fbi.news.pipeline``, every 30
minutes) and when ``EVERY`` has gone by since the last one, it makes the eight searches of its turn (``general.searches``), gives the new
pages to the reader of general news (``general``: what the code decides first, one call per four pages, what an answer may not be) and writes
what stands in the news store: the article (``news.items``, its address and metadata, never its text), what it tells (``ai.evidence``, with no
match: its source, its dates, how the page states it, whom it credits), the story it belongs to (``news.stories``: how sure and of what, and
PrediGol's own headline and sentence when it is striking enough to be shown, ``shown``) and whom it names (``news.item_entities``: the teams and the player, PrediGol's own ids).

WHO SEES IT. Nobody while ``FBI_NEWS_V2`` is off: the front page, the search and the page of a story (C-06) are behind it. The owner's private
view shows it from the first sweep.

THE MONEY. The searches are Exa's and the reading is production's, both in the ledger under this module's own versions (``ai.usage``). Two limits
of its own (``fbi.ai.capability_budget``: ``news_general_search``, US$15 a month - the figure proposed to the owner with Muestra 3 - and
``news_general``) and one of precedence: a sweep leaves ``KEEP`` of the day's cap of Exa untouched, so that in a tight month the general news
stop before the research of the matches does. A sweep that is not made for money is written down once (status ``over_budget``, no cost): the
morning message of the research (``fbi.ai.exa_cuts``) can say it.

A SECOND LOOK. No headline is shown until another model, a better one, has compared it with its page (``general.CHECK_SYSTEM``). It sees every page whose
words a story could show (``general.may_lead``): one of another sport or old news is dropped; a wrong sentence or headline is put right - or the page is
dropped, or its headline never shown, though it still counts as an outlet that tells the story. A page whose check did not come is read again in the next sweep.
It also reads what other outlets say of the same matter (``others_of``): when two pages cannot both be true the story is shown to nobody, and leaves the list if
it was there, until the club, the league or the federation speaks (``general.disputed``).

WHAT THE CODE CHECKS THAT THE READER CANNOT. Football, by the squad: an absence whose player is in none of the squads of the teams it names is
dropped when those teams are known (in the sample the only pages that were not football and got through were of a basketball player of a club that
also plays football). The names, by the catalogue: a team is linked when exactly one team of the tracked competitions has that name, or when its squad, its
country or the other teams of the page tell which of its homonyms it is (``World.team``); two that nothing tells apart are both left out. The time, by
the line-ups and the calendar (IA-596): sites that stamp today's date on an old page tell of a coach who left years ago or of a match of another season,
and the page itself does not show it - a coach who leaves a team he has not led these months, or takes one he has led for a month, is dropped
(``of_another_time``), and a match moved is shown only when it is in our calendar around these days (``meeting``).

ITS TEAM'S NEXT MATCH (the owner's fifth axis: «y que también influya a la hora de hacer las crónicas»). What a page tells in words of our own of a
club that plays within ``NEAR`` is also told in that match: the same fact in the form of the match's own reader (``for_match``: a statement, a change on
the bench, a signing and, since IA-596, a decision of a federation, a club's trouble, the criticism of its fans and that very match when it is moved; who
plays is the match's own search to say, with its checks), under the key that reader gives it, so that what the two find of one
thing is one story with the sources of both. From there it is news of the match like any other: its certainty, its level, its tab and its chronicle. A
story the owner withdraws leaves the match too (``fbi.ai.gates.STANDS_SQL``).

WHAT IT NEVER DOES: store or show a text, a title, an author or a picture of a third party; read a site that is excluded or reserves its text from
AI; move a probability or a pick. A page is read once (``ai.research_cache``, ten days). A failure never stops the news pass: it is counted."""

from __future__ import annotations

import hashlib
import os
import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal
from urllib.parse import urlparse

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.ai import (
    cache,
    collectors,
    context,
    evidence,
    fact_writer,
    mentions,
    news_reader,
    source_policy,
    web_players,
)
from fbi.ai import capability_budget as caps
from fbi.ai import source_select as ss
from fbi.ai.budget_v3 import exa_budget
from fbi.ai.config import AiSettings
from fbi.ai.outlet_sources import publisher_of
from fbi.ai.pricing import search_cost
from fbi.ai.usage import CallOutcome, UsageLedger, call_json
from fbi.analyst import search as web
from fbi.competitions import country_names as countries
from fbi.core import sided
from fbi.news import canonical, classify, general, store, vocab
from fbi.people.identity.names import alias_key

VERSION: Final = "news-sweep-v1"
SWITCH: Final = "FBI_NEWS_SWEEP"
STORY_PREFIX: Final = "st-gen-"
"""The stories of the sweep: the title grouper of the pipeline (``stories-v1``) neither opens nor revises them."""
EVERY: Final = timedelta(hours=3)
SLACK: Final = timedelta(minutes=10)
"""The pass runs every 30 minutes and not to the second: a sweep is due when this much less than ``EVERY`` has gone by."""
KEEP: Final = Decimal("0.5")
SEARCH_PIECE: Final = "news_general_search"
READ_PIECE: Final = "news_general"
READ_TTL: Final = timedelta(days=10)
OPEN_FOR: Final = general.WINDOW + timedelta(days=1)
TEAMS_AROUND: Final = timedelta(days=60)
"""The teams the linker knows: those of the tracked competitions with a match this near, before or after (a league in its winter break is there)."""
LISTS: Final = 15
LISTS_BACK: Final = timedelta(days=150)
STARTER_SHARE: Final = 0.5
"""A regular of his team: he started half of its last matches with an official list (``absence_importance``'s own share)."""
MAX_PAGES: Final = len(general.searches(0)) * general.RESULTS
NEAR: Final = timedelta(days=7)
"""How far the next match of a club may be for its news to be told in it too."""

Mode = Literal["off", "on"]
Search = Callable[[str], web.SearchAnswer]
Call = Callable[[str, str], CallOutcome]
log = structlog.get_logger(__name__)


def mode(env: Mapping[str, str] | None = None) -> Mode:
    return "on" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() == "on" else "off"


@dataclass(slots=True)
class Report:
    mode: Mode
    skipped: str | None = None
    counts: Counter[str] = field(default_factory=Counter)
    cost_usd: Decimal = Decimal(0)

    def as_json(self) -> dict[str, Any]:
        return {"mode": self.mode, "skipped": self.skipped, "cost_usd": str(self.cost_usd), **dict(sorted(self.counts.items()))}


# ── when, and with what money ────────────────────────────────────────────────────────────────────────────────────────────────

LAST_SQL: Final = "SELECT max(at) FROM ai.usage WHERE prompt_version = %(v)s AND at > %(since)s AND at <= %(at)s"
SPENT_SQL: Final = "SELECT coalesce(sum(cost_usd), 0) FROM ai.usage WHERE prompt_version = %(v)s AND at >= %(since)s AND at <= %(at)s"


def due(conn: psycopg.Connection[Any], *, at: datetime) -> bool:
    """Whether ``EVERY`` has gone by since the last sweep - made, or given up for money."""
    row = conn.execute(LAST_SQL, {"v": VERSION, "since": at - EVERY + SLACK, "at": at}).fetchone()
    return row is None or tuple_of(row)[0] is None


def tuple_of(row: Any) -> tuple[Any, ...]:
    return tuple(row.values()) if isinstance(row, Mapping) else tuple(row)


def spent(conn: psycopg.Connection[Any], version: str, *, at: datetime) -> Decimal:
    since = at.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    row = conn.execute(SPENT_SQL, {"v": version, "since": since, "at": at}).fetchone()
    return Decimal(str(tuple_of(row)[0])) if row is not None else Decimal(0)


def spent_reading(conn: psycopg.Connection[Any], *, at: datetime) -> Decimal:
    """What reading the pages has cost this month: the reader and the second look, which are one piece of the budget."""
    return sum((spent(conn, v, at=at) for v in (general.VERSION, *general.CHECK_VERSIONS)), Decimal(0))


def may_search(conn: psycopg.Connection[Any], settings: AiSettings, *, at: datetime) -> str | None:
    """Why a search may not be made now, or None: its own month first, then what Exa's day has left once ``KEEP`` of it is put aside."""
    piece = caps.piece_allows(SEARCH_PIECE, spent(conn, VERSION, at=at), search_cost("exa", 1))
    if not piece.allowed:
        return piece.reason
    b = exa_budget(conn, at=at, settings=settings, keep=KEEP)
    return None if b.allowed else b.reason


# ── the pages ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Page:
    url: str
    key: str
    """The sha256 of its canonical address: the page is read once."""
    host: str
    title: str
    publisher: str
    published_at: str | None
    text: str
    query: str

    @property
    def published(self) -> datetime | None:
        try:
            out = datetime.fromisoformat((self.published_at or "").replace("Z", "+00:00"))
        except ValueError:
            return None
        return out if out.tzinfo is not None else None


@dataclass(frozen=True, slots=True)
class Stood:
    """A page that stands, with what the second look made of it."""

    page: Page
    entry: general.Entry
    outcome: general.Outcome | None = None
    """What the second look said (``stands``, ``put_right`` or ``headline_wrong``); None when it did not see it."""
    faults: Mapping[str, str] = field(default_factory=dict)
    """What it found wrong, the words the reader had written when they were put right, and how striking he had found it when the second look found it less:
    for the reading by hand."""

    against: bool = False
    """Whether another page of the same story says what cannot be true if this one is."""
    accused: bool = False
    """Whether the news is that somebody is accused of a crime (``general.worth_a_headline``)."""

    @property
    def right(self) -> bool:
        return self.outcome in ("stands", "put_right")


def page_of(r: web.SearchResult, query: str) -> Page | None:
    try:
        key = canonical.url_sha256(r.url)
    except ValueError:
        return None
    host = (urlparse(r.url).hostname or "").removeprefix("www.")
    return Page(r.url, key, host, r.title, (r.publisher or host).removeprefix("www."), r.published_at, r.snippet, query) if host else None


def _read_key(page: Page) -> str:
    return f"{general.VERSION}:{page.key}"


def already_read(conn: psycopg.Connection[Any], page: Page, *, at: datetime) -> bool:
    return cache.peek(conn, "url", _read_key(page), at=at) is not None


def remember(conn: psycopg.Connection[Any], page: Page, what: str, *, at: datetime) -> None:
    cache.put(conn, "url", _read_key(page), {"by": general.VERSION, "what": what, "host": page.host}, at=at, ttl=READ_TTL)


# ── who it names ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

TEAMS_SQL: Final = """
WITH near AS (
    SELECT f.home_team_id, f.away_team_id, c.provider_league_id AS league, c.gender = 'women' AS women
      FROM core.fixtures f
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
     WHERE c.is_tracked AND f.kickoff_at BETWEEN %(since)s AND %(until)s),
played AS (SELECT home_team_id AS id, league, women FROM near UNION SELECT away_team_id, league, women FROM near)
SELECT t.id, t.name, t.short_name, t.country, t.is_national, bool_or(p.women) AS women, array_agg(DISTINCT p.league) AS leagues
  FROM played p JOIN core.teams t ON t.id = p.id
 GROUP BY t.id, t.name, t.short_name, t.country, t.is_national
"""
BIG: Final = frozenset({39, 140, 135, 78, 61, 128, 71, 262, 239})
"""The first divisions whose clubs the press names with no country: England, Spain, Italy, Germany, France, Argentina, Brazil, Mexico and Colombia."""
SQUAD_SQL: Final = """
SELECT m.team_id, m.provider_player_id, coalesce(m.player_id, p.id) AS player_id, m.player_name, p.name, p.firstname, p.lastname, p.nationality
  FROM core.squad_members m LEFT JOIN core.players p ON p.provider_player_id = m.provider_player_id
 WHERE m.team_id = ANY(%(teams)s) AND m.provider_player_id IS NOT NULL
 ORDER BY m.team_id, m.provider_player_id
"""
STARTS_SQL: Final = f"""
WITH lists AS (
    SELECT f.id, CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END AS side
      FROM core.fixtures f
     WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.kickoff_at BETWEEN %(since)s AND %(at)s
       AND EXISTS (SELECT 1 FROM core.fixture_lineup_players x WHERE x.fixture_id = f.id
                      AND x.team_side = CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END)
     ORDER BY f.kickoff_at DESC LIMIT %(lists)s)
SELECT count(*) AS lists,
       count(*) FILTER (WHERE EXISTS (SELECT 1 FROM {sided.as_of(sided.PLAYERS, "at")} x WHERE x.fixture_id = l.id AND x.team_side = l.side
                                         AND x.provider_player_id = %(player)s AND x.is_starter)) AS started
  FROM lists l
"""


Side = Literal["first", "women", "second"]
_WOMEN: Final = re.compile(r"\b(?:femenin[oa]s?|femeni|feminin[aeo]?|women|ladies|frauen)\b|\sw$")
_YOUNG: Final = re.compile(r"\b(?:sub|u)[ -]?\d{2}\b|\b(?:juvenil(?:es)?|filial|reservas?)\b")
_SELECTION: Final = re.compile(r"^(?:la )?seleccion (?:nacional )?(?:de(?: la| los)? |del )?")


def side_of(name: str) -> Side:
    """Which side of a club or a country a name says: its women's, its second or youth side, or - with no such word - its first team."""
    low = general.fold(name).strip()
    if _WOMEN.search(low):
        return "women"
    return "second" if _YOUNG.search(low) or context.reserve_team(name) else "first"


@dataclass(frozen=True, slots=True)
class World:
    """The teams a page may name: every one of the tracked competitions, by every name the database knows."""

    teams: Mapping[int, ss.Team]
    by_name: Mapping[str, frozenset[int]]
    by_words: Mapping[frozenset[str], frozenset[int]]
    sides: Mapping[int, Side]
    big: frozenset[int]
    """Those of the ``BIG`` leagues."""

    @classmethod
    def of(cls, teams: Sequence[ss.Team], *, women: Iterable[int] = (), big: Iterable[int] = ()) -> World:
        names: dict[str, set[int]] = {}
        words: dict[frozenset[str], set[int]] = {}
        for t in teams:
            if t.team_id is None:
                continue
            for n in (t.name, *t.names):
                if key := alias_key(n):
                    names.setdefault(key, set()).add(t.team_id)
                if distinctive := ss.club_key(n):
                    words.setdefault(distinctive, set()).add(t.team_id)
        hers = frozenset(women)
        return cls({t.team_id: t for t in teams if t.team_id is not None}, {k: frozenset(v) for k, v in names.items()},
                   {k: frozenset(v) for k, v in words.items()},
                   {t.team_id: "women" if t.team_id in hers else side_of(t.name) for t in teams if t.team_id is not None}, frozenset(big))

    def all_of(self, name: str) -> frozenset[int]:
        """Every team a name may be: its whole name first; then its distinctive words, when the common ones do not contradict («Manchester United» is not
        «Manchester City»); then «selección de» a country. Of the side the name says: «Barcelona» is never its women's team, nor its second one."""
        side = side_of(name)
        whole = self.by_name.get(alias_key(name) or "", frozenset())
        if not whole:
            whole = frozenset(i for i in self.by_words.get(ss.club_key(name), frozenset()) if self.teams[i].is_club(name))
        if not whole:
            country = alias_key(countries.canonical(_SELECTION.sub("", general.fold(name))))
            whole = frozenset(i for i in self.by_name.get(country or "", frozenset()) if self.teams[i].is_national)
        return frozenset(i for i in whole if self.sides[i] == side)

    def team(self, name: str, country: str | None = None, *, having: Iterable[int] = (), beside: Iterable[str] = (), guess: bool = True) -> int | None:
        """The one team of that name, or None. Two teams of a name are told apart, in this order, by the player the page names (``having``: the teams whose
        squad has him), by the country of the news, by the country of the other teams of the page (``beside``) and, when none of them tells, the only one
        that is called just so and plays in a ``BIG`` league: «Liverpool» in a page about Barcelona is not the one of Montevideo. Else nobody."""
        found = self.all_of(name)
        if len(found) < 2:
            return next(iter(found), None)
        where = {i: countries.canonical(self.teams[i].country) for i in found}
        near = {countries.canonical(c) for c in beside}
        for some in (found & frozenset(having), {i for i in found if country and where[i] == countries.canonical(country)}, {i for i in found if where[i] in near}):
            if len(some) == 1:
                return next(iter(some))
        just_so = [i for i in found if i in self.big and alias_key(self.teams[i].name) == alias_key(name)]
        return just_so[0] if guess and len(just_so) == 1 else None


def world_of(conn: psycopg.Connection[Any], *, at: datetime) -> World:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(TEAMS_SQL, {"since": at - TEAMS_AROUND, "until": at + TEAMS_AROUND})
        rows = cur.fetchall()
    aliases = ss.team_aliases(conn, [int(r["id"]) for r in rows]) if rows else {}
    return World.of([ss.Team(int(r["id"]), str(r["name"]), tuple(dict.fromkeys(str(n) for n in (r["short_name"], *aliases.get(int(r["id"]), ())) if n)),
                             r["country"], None, bool(r["is_national"])) for r in rows],
                    women=[int(r["id"]) for r in rows if r["women"]], big=[int(r["id"]) for r in rows if BIG & set(r["leagues"])])


@dataclass(frozen=True, slots=True)
class Player:
    id: int | None
    """PrediGol's own id (``core.players``); None when the squad has him only by the provider's."""
    provider_id: int
    team_id: int
    name: str
    country: str | None = None
    """The one his record gives («Colombia»); None when it gives none."""


def _is_he(person: str, row: Mapping[str, Any]) -> bool:
    """Whether a name says the surname the player goes by: that of his short name («T. Palacios») or his first one («Hernández Cubas»). «Alexis Peña» is not
    Pablo Alexis Bennevendo Peña."""
    said = set(general.name_words(person))
    goes_by = [w[-1] for n in (row.get("name"), row.get("player_name")) if (w := general.name_words(n))]
    return bool(said & {*goes_by, *[w for w in general.name_words(row.get("lastname")) if len(w) > 2][:1]})


def player_in(rows: Sequence[Mapping[str, Any]], person: str) -> Player | None:
    """The one player of these squads a name says, or None (nobody, or two; or one whose given name says he is somebody else: IA-625)."""
    rows = [r for r in rows if _is_he(person, r)]
    people: dict[int, mentions.Candidate] = {}
    own: dict[int, tuple[int | None, int, str, str | None]] = {}
    for r in rows:
        pid = int(r["provider_player_id"])
        first_last = f"{r.get('firstname') or ''} {r.get('lastname') or ''}".strip()
        names = tuple(dict.fromkeys(str(n).strip() for n in (r.get("name"), r.get("player_name"), first_last) if n and str(n).strip()))
        if names and pid not in people:
            people[pid] = mentions.Candidate("PLAYER", pid, int(r["team_id"]), names, "", ("squad",))
            own[pid] = (None if r.get("player_id") is None else int(r["player_id"]), int(r["team_id"]), names[0], r.get("nationality"))
    found = {m.who.id for m in mentions.mentions_in(person, mentions.Catalogue.of(people.values())) if web_players.may_be(person, person, m.who)}
    if len(found) != 1:
        return None
    pid = next(iter(found))
    return Player(own[pid][0], pid, own[pid][1], own[pid][2], own[pid][3])


def weight_of(conn: psycopg.Connection[Any], player: Player | None, *, at: datetime) -> news_reader.Weight:
    """What the player is to his team: a regular, one of the squad, or nobody the code can tell."""
    if player is None:
        return "unknown"
    row = conn.execute(STARTS_SQL, {"team": player.team_id, "player": player.provider_id, "since": at - LISTS_BACK, "at": at, "lists": LISTS}).fetchone()
    lists, started = (int(x or 0) for x in tuple_of(row)) if row is not None else (0, 0)
    if lists < 3:
        return "unknown"
    return "regular" if started / lists >= STARTER_SHARE else "squad"


@dataclass(frozen=True, slots=True)
class Named:
    teams: tuple[tuple[int, str], ...]
    """The teams of the page the catalogue knows, the main one first, each with the name the page gave it."""
    player: Player | None
    squad_known: bool
    meeting: int | None = None
    """The match between its two first teams that our calendar has around these days (``meeting``), for a news of the calendar."""

    @property
    def known(self) -> bool:
        """Whether PrediGol knows anybody the page is about."""
        return bool(self.teams) or self.player is not None

    @property
    def colombian(self) -> bool:
        """Whether the player it is about is Colombian, wherever he plays (IA-611): what Luis Díaz tells of his life is news of here, and not of Germany."""
        return self.player is not None and countries.canonical(self.player.country or "") == countries.canonical(classify.COLOMBIA)


MEETING_SQL: Final = """
SELECT f.id FROM core.fixtures f
 WHERE ((f.home_team_id = %(a)s AND f.away_team_id = %(b)s) OR (f.home_team_id = %(b)s AND f.away_team_id = %(a)s))
   AND f.kickoff_at >= %(back)s AND f.kickoff_at < %(ahead)s
   AND (f.status_group IN ('postponed', 'cancelled') OR (f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s))
 ORDER BY abs(extract(epoch FROM f.kickoff_at - %(at)s)), f.id LIMIT 1
"""
MOVED_NEAR: Final = (timedelta(days=4), timedelta(days=21))
"""How far back and ahead a match that is moved, stopped or played behind closed doors may be: two clubs of a league meet twice a season, so a wide window
would find a match for any old page."""
MOVED_FAR: Final = (timedelta(days=30), timedelta(days=200))
"""The same for one our calendar already has as postponed or cancelled."""


def meeting(conn: psycopg.Connection[Any], teams: Sequence[int], *, at: datetime) -> int | None:
    """The match between two teams that our calendar has around these days, or None."""
    if len(teams) < 2:
        return None
    row = conn.execute(MEETING_SQL, {"a": teams[0], "b": teams[1], "at": at, "since": at - MOVED_NEAR[0], "until": at + MOVED_NEAR[1],
                                     "back": at - MOVED_FAR[0], "ahead": at + MOVED_FAR[1]}).fetchone()
    return None if row is None else int(tuple_of(row)[0])


LED_SQL: Final = f"""
SELECT DISTINCT ON (f.id) f.kickoff_at, l.coach_name
  FROM {sided.as_of(sided.LINEUPS, "at")} l JOIN core.fixtures f ON f.id = l.fixture_id
 WHERE ((l.team_side = 'home' AND f.home_team_id = %(team)s) OR (l.team_side = 'away' AND f.away_team_id = %(team)s))
   AND l.coach_name IS NOT NULL AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(at)s
 ORDER BY f.id, l.fetched_at DESC
"""
LED_BACK: Final = timedelta(days=200)
LED_ENOUGH: Final = 3
"""The matches with a coach on their official list a team needs before anybody is said not to be its coach."""
LEADS_ALREADY: Final = timedelta(days=30)
_LEAVES: Final = re.compile(r"\b(?:destitu\w+|ces(?:o|a|ado|ada|aron)|despid\w+|despedid[oa]|dimit\w+|dimision|renuncia\w*|deja|dejo|dejara|abandon\w+|se va|sale|salida|"
                            r"no (?:sigue|seguira|continua\w*)|rompe con|fuera del banquillo|echa a|prescind\w+|desvincul\w+)\b")
_TAKES: Final = re.compile(r"\b(?:asum\w+|nuevo tecnico|nuevo entrenador|nombra\w*|reemplaz\w+|sustitu\w+|ficha a|contrata a|llega al banquillo|sera el tecnico|presenta\w* a)\b")


def _one_of(person: str, coach: str) -> bool:
    """Whether two names may be one coach: they share a word of a name. Kinder than ``general.same_person``: our lists write «P. Vanoli» or «Luis Enrique»."""
    return bool({w for w in general.name_words(person) if len(w) >= 4} & {w for w in general.name_words(coach) if len(w) >= 4})


def of_another_time(conn: psycopg.Connection[Any], e: general.Entry, who: Named, *, at: datetime) -> bool:
    """Whether a page about the bench tells of another season than this one: a coach who leaves a team none of whose official lists of ``LED_BACK`` has him, or
    who takes one he already led more than ``LEADS_ALREADY`` ago. «Stefano Pioli leaves Fiorentina», of April 2019, came on 24 Dec 2026 with that day's date and
    both readers believed it. Nothing is said of a team with fewer than ``LED_ENOUGH`` lists."""
    if e.type != "coach" or not e.person or not who.teams:
        return False
    his: list[datetime] = []
    with conn.cursor(row_factory=dict_row) as cur:
        for n, (tid, _) in enumerate(who.teams):  # he may leave one of them for another
            cur.execute(LED_SQL, {"team": tid, "since": at - LED_BACK, "at": at})
            led = cur.fetchall()
            if n == 0 and len(led) < LED_ENOUGH:
                return False
            his += [r["kickoff_at"] for r in led if _one_of(e.person, str(r["coach_name"]))]
    said = general.fold(f"{e.headline or ''} {e.claim or ''}")
    if not his:
        return _LEAVES.search(said) is not None and _TAKES.search(said) is None
    return _LEAVES.search(said) is None and _TAKES.search(said) is not None and min(his) < at - LEADS_ALREADY


def named(conn: psycopg.Connection[Any], e: general.Entry, world: World, *, at: datetime | None = None) -> Named:
    """The teams and the player of a page, as PrediGol knows them. The squads tell two teams of a name apart; ``squad_known`` only when every team the page
    names is one the catalogue has, with its squad: a player who is in none of them is then not of that sport, and before that he may be of the other team."""
    asked = list(dict.fromkeys(e.teams))
    rows: list[dict[str, Any]] = []
    if e.person and e.type != "coach" and (maybe := sorted({i for n in asked for i in world.all_of(n)})):
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(SQUAD_SQL, {"teams": maybe})
            rows = cur.fetchall()
    his = [i for i in sorted({int(r["team_id"]) for r in rows}) if player_in([r for r in rows if r["team_id"] == i], str(e.person)) is not None]
    one: dict[str, int] = {n: tid for n in asked if (tid := world.team(n, e.country, having=his, guess=False)) is not None}
    there = [c for tid in one.values() if (c := world.teams[tid].country)]
    one |= {n: tid for n in asked if n not in one and (tid := world.team(n, e.country, having=his, beside=there)) is not None}
    found: dict[int, str] = {}
    for n in asked:
        if n in one:
            found.setdefault(one[n], n)
    mine = [r for r in rows if r["team_id"] in found]
    return Named(tuple(found.items()), player_in(mine, e.person) if mine and e.person else None,
                 bool(mine) and len(one) == len(asked) and {int(r["team_id"]) for r in mine} == set(found),
                 meeting(conn, list(found), at=at) if e.type == "schedule" and at is not None else None)


# ── the stories that are open ────────────────────────────────────────────────────────────────────────────────────────────────

OPEN_SQL: Final = """
SELECT s.story_key, s.headline_es, s.first_seen_at, s.status, s.status_reason, s.decided_by, s.country
  FROM (SELECT DISTINCT ON (story_key) * FROM news.stories
         WHERE story_key IN (SELECT story_key FROM news.stories WHERE at >= %(since)s AND at <= %(at)s AND story_key LIKE %(prefix)s)
         ORDER BY story_key, version DESC) s
"""
TOLD_SQL: Final = """
SELECT id, story_key, claim, source_domain, source_tier, published_at, retrieved_at, attributes
  FROM ai.evidence WHERE subject_type IS NULL AND story_key = ANY(%(keys)s)
 ORDER BY story_key, id
"""
OFFICIAL_TIERS: Final = frozenset({"official", "competition", "club"})
KNOWN_TIERS: Final = OFFICIAL_TIERS | {"media", "journalist"}
"""The tiers of an outlet somebody put in the directory (``ai.sources``); not an aggregator, a social network or a site only the search knows."""


def told_by(host: str, tier: str, e: general.Entry, *, own_words: bool, right: bool, against: bool = False, accused: bool = False,
            known_subject: bool = True, in_calendar: bool = False, colombian: bool = False, looked: bool = True) -> general.Told:
    """The page as the rules of a story read it."""
    return general.Told(general.outlet_of(host), e, tier in OFFICIAL_TIERS, own_words, right, tier in KNOWN_TIERS, against, publisher_of(host), accused,
                        known_subject, in_calendar, colombian, looked)


@dataclass(slots=True)
class Story:
    key: str
    pages: list[general.Told]
    first_seen_at: datetime
    newest_at: datetime
    headline: str | None = None
    """The headline it shows now, so that it stays while no page states the news more firmly."""
    status: str = "activa"
    country: str | None = None


def entry_of(claim: str, attributes: Mapping[str, Any]) -> general.Entry:
    """The entry a stored page was, from what the store kept of it."""
    a = attributes
    return general.Entry(result_id="stored", verdict="news", claim=claim, headline=a.get("headline"), claim_en=a.get("claim_en"),
                         headline_en=a.get("headline_en"), type=a.get("news_type"), stated_as=a.get("stated_as"), credited_to=a.get("credited_to"),
                         teams=tuple(a.get("teams") or ()), person=a.get("person"), speaker=a.get("speaker"), competition=a.get("competition"),
                         country=a.get("country"), day=a.get("event_day"), hook=a.get("hook"), hook_why=a.get("hook_why"))


def open_stories(conn: psycopg.Connection[Any], *, at: datetime) -> list[Story]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(OPEN_SQL, {"since": at - OPEN_FOR, "at": at, "prefix": STORY_PREFIX + "%"})
        heads = {str(r["story_key"]): r for r in cur.fetchall()}
        if not heads:
            return []
        cur.execute(TOLD_SQL, {"keys": list(heads)})
        rows = cur.fetchall()
    out: dict[str, Story] = {}
    for r in rows:
        key = str(r["story_key"])
        moment = r["published_at"] or r["retrieved_at"]
        a = r["attributes"] or {}
        told = told_by(str(r["source_domain"] or ""), str(r["source_tier"]), entry_of(str(r["claim"]), a), own_words=not a.get("copied"),
                       right=bool(a.get("headline_right")), against=bool(a.get("against")), accused=bool(a.get("accused")),
                       known_subject=not a.get("nobody_known"), in_calendar=bool(a.get("match_id")), colombian=bool(a.get("colombian")),
                       looked=bool(a.get("check_version")))
        s = out.get(key)
        if s is None:
            out[key] = Story(key, [told], heads[key]["first_seen_at"], moment, heads[key]["headline_es"], str(heads[key]["status"]), heads[key]["country"])
        else:
            s.pages.append(told)
            s.newest_at = max(s.newest_at, moment)
    return list(out.values())


def home_of(e: general.Entry, stories: Sequence[Story], *, moment: datetime) -> Story | None:
    """The open story a page tells, if there is one: every page of it is compared, and the window is counted from its newest page."""
    for s in sorted(stories, key=lambda s: s.newest_at, reverse=True):
        if abs(moment - s.newest_at) <= general.WINDOW and any(general.same_story(e, p.entry) for p in s.pages):
            return s
    return None


# ── the next match of its team ──────────────────────────────────────────────────────────────────────────────────────────────

NEXT_SQL: Final = """
SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id, h.name AS home_name, a.name AS away_name
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
 WHERE c.is_tracked AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND (f.home_team_id = %(team)s OR f.away_team_id = %(team)s)
 ORDER BY f.kickoff_at, f.id LIMIT 1
"""


def next_match(conn: psycopg.Connection[Any], team_id: int, *, at: datetime) -> dict[str, Any] | None:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(NEXT_SQL, {"team": team_id, "at": at, "until": at + NEAR})
        return cur.fetchone()


FOR_A_MATCH: Final = news_reader.READY | general.NEEDS_A_SUBJECT
"""The types told in a match. The match's own reader keeps only ``news_reader.READY``: the pages it reads are searched for who plays, and of the rest it was right
less than nine times in ten; the pages of the sweep are about them, and there they are (``general.NEEDS_A_SUBJECT``, IA-596)."""


def for_match(e: general.Entry, *, side: Literal["home", "away"], this_match: bool = False) -> news_reader.Item | None:
    """The same news in the form of the reader of a match (IA-555), of the types that are told in one; None for the rest. A change on the bench that is a
    fact, and a decision about this very match, bear on it; a signing still being talked about is for later; anything else is about the team in general."""
    if e.type not in FOR_A_MATCH or e.claim is None or e.stated_as is None:
        return None
    fact = e.stated_as in ("official", "reported")
    applies = ("this_match" if (e.type == "coach" and fact) or (e.type == "schedule" and this_match) else
               "later" if e.type == "transfer" and not fact else "general")
    try:
        return news_reader.Item.model_validate({"result_id": e.result_id, "about": side, "person": e.person, "speaker": e.speaker, "claim": e.claim,
                                                "type": e.type, "stated_as": e.stated_as, "applies_to": applies, "event_date": e.day})
    except ValueError:
        return None


def tell_match(conn: psycopg.Connection[Any], page: Page, e: general.Entry, *, who: Named, story_key: str, at: datetime,
               policy: source_policy.SourcePolicy, report: Report, accused: bool = False) -> None:
    """What the page tells, told in the next match of each club it names - once in a match, also when it is of both. A match moved is news of that match and of
    no other. That somebody is accused of a crime is never news of a match (``general.speaks_of_a_crime``: also in a page the second look did not see)."""
    if accused or general.speaks_of_a_crime(e):
        report.counts["match_no_crime"] += 1
        return
    told: set[int] = set()
    for tid, _ in who.teams:
        f = next_match(conn, tid, at=at)
        if f is None or f["id"] in told:
            continue
        told.add(f["id"])
        if e.type == "schedule" and who.meeting != f["id"]:
            report.counts["match_is_another"] += 1
            continue
        item = for_match(e, side="home" if f["home_team_id"] == tid else "away", this_match=who.meeting == f["id"])
        if item is None:
            report.counts["match_of_another_type"] += 1
            continue
        why = news_reader.problem(item, texts={item.result_id: f"{page.title} {page.text}"}, ready=FOR_A_MATCH)
        if why is not None:
            report.counts[f"match_{why}"] += 1
            continue
        found = web.SearchResult(page.url, page.title, page.publisher or page.host, page.published_at, at.isoformat(), page.text)
        created, _how = collectors.keep_news(conn, item, found, f, at=at, bucket="general", policy=policy, typed=fact_writer.web_mode() == "on",
                                             extra={"from_story": story_key})
        report.counts["match_told" if created else "match_told_again"] += 1


# ── writing ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────

KIND: Final[dict[str, str]] = {"coach": "coach", "transfer": "transfer", "schedule": "schedule", "discipline": "other"}
"""The word of ``ai.evidence.kind``; every other type - who is missing too - is ``news``: a fact with no match is nobody's availability."""


def evidence_of(page: Page, e: general.Entry, *, story_key: str, item_id: int, level: news_reader.Level, at: datetime,
                own_words: bool = True, stood: Stood | None = None, who: Named | None = None,
                policy: source_policy.SourcePolicy | None = None) -> evidence.EvidenceIn:
    """What a page tells, as the evidence table keeps it: with no match and no team, marked as general news - as ``copied`` when the sentence is too near
    the page's own words to be shown, and with what the second look said of its headline (``headline_right`` is what lets a story show it). ``policy``:
    whose rights are kept beside it, as with every other fact of the web (``source_policy.rights``)."""
    head_en, claim_en = general.english(e)
    kind = KIND.get(str(e.type), "news")
    day = general.day_of(e)
    a: dict[str, Any] = {"news_type": e.type, "news_level": level, "level_version": news_reader.LEVEL_VERSION, "stated_as": e.stated_as,
                         "scope": "general", "extract_version": general.VERSION, "rules_version": general.RULES_VERSION, "headline": e.headline,
                         "item_id": item_id, "query": page.query, "teams": list(e.teams), "hook": e.hook}
    for key, value in (("headline_en", head_en), ("claim_en", claim_en), ("credited_to", e.credited_to), ("person", e.person), ("speaker", e.speaker),
                       ("competition", e.competition), ("country", e.country), ("event_day", None if day is None else day.isoformat()),
                       ("hook_why", e.hook_why), ("copied", not own_words)):
        if value:
            a[key] = value
    if stood is not None and stood.outcome is not None:
        a |= {"check_version": general.CHECK_VERSION, "headline_right": stood.right, **({"against": True} if stood.against else {}),
              **({"accused": True} if stood.accused else {}), **stood.faults}
    if who is not None:
        a |= {**({} if who.known else {"nobody_known": True}), **({} if who.meeting is None else {"match_id": who.meeting}),
              **({"colombian": True} if who.colombian else {})}
    if policy is not None:
        a["rights"] = source_policy.rights(policy.standing(page.url), kind)
    published = page.published
    return evidence.EvidenceIn(
        fixture_id=None, team_id=None, kind=kind, claim=str(e.claim), origin="web", source_name=page.publisher or page.host,
        retrieved_at=at, source_url=page.url, published_at=published if published is not None and published <= at else None, story_key=story_key,
        confidence=0.5, relevance=news_reader.RELEVANCE[level], attributes=a)


def shown(s: Story, *, country: str | None) -> bool:
    """Whether a story gets PrediGol's headline, which is what puts it in a list: a type that has been read by hand, and striking enough for a fan of no
    club. One that has it keeps it: a headline does not come and go with the next page - unless that page contradicts it (``general.disputed``)."""
    if general.disputed(s.pages):
        return False
    return bool(s.headline) or general.worth_a_headline(s.pages, colombian=country == classify.COLOMBIA or any(p.colombian for p in s.pages))


def lead_of(s: Story, *, country: str | None) -> general.Shown | None:
    """The words the story shows, those of one of its pages; None when it is not ``shown``, or no page of it was told in words of our own that are right."""
    if not shown(s, country=country):
        return None
    now = next((i for i, p in enumerate(s.pages) if s.headline and (w := general.shown_words(p.entry)) is not None and w.headline == s.headline), None)
    at = general.leading(s.pages, now=now)
    return None if at is None else general.shown_words(s.pages[at].entry)


def story_row(s: Story, *, key: str, at: datetime, country: str | None, world: World, named_teams: Sequence[int]) -> store.Story:
    """The version of a story its pages give: how sure, of what, and - when it is ``shown`` - whose words it shows. A story that is not is kept with no
    headline: the next page that tells it finds it, and it gets one the day it earns it."""
    kind = general.type_of(s.pages)
    lead = lead_of(s, country=country)
    level: vocab.Level = general.certainty(s.pages)
    category: vocab.Category = general.CATEGORY[kind]
    if category == "actualidad" and any(world.teams[t].is_national for t in named_teams if t in world.teams):
        category = "selecciones"
    return store.Story(story_key=key, at=at, first_seen_at=min(s.first_seen_at, at), written_by=VERSION, claim_type=general.CLAIM_TYPE[kind],
                       category=category, level=level, lang="es", country=country, headline_es=None if lead is None else lead.headline,
                       headline_en=None if lead is None else lead.headline_en, summary_es=None if lead is None else lead.claim,
                       summary_en=None if lead is None else lead.claim_en, text_version=None if lead is None else general.VERSION)


def country_of(pages: Sequence[general.Told], teams: Sequence[int], world: World) -> str | None:
    """The one country of the story: that of the teams the catalogue knows, else the one its pages say; None when they are several."""
    found = {countries.canonical(world.teams[t].country) for t in teams if t in world.teams} - {""}
    if not found:
        found = {countries.canonical(p.entry.country) for p in pages if p.entry.country} - {""}
    return next(iter(found))[:60] if len(found) == 1 else None


def keep(conn: psycopg.Connection[Any], stood: Stood, *, who: Named, stories: list[Story], world: World, at: datetime,
         policy: source_policy.SourcePolicy, report: Report) -> None:
    """One page that stands, written as a whole or not at all (the caller's savepoint)."""
    page, e = stood.page, stood.entry
    published = page.published
    moment = published if published is not None and published <= at else at
    structured = not general.day_only(page.published_at)
    item = store.write_item(conn, store.Article(
        url=page.url, source_name=page.publisher or page.host, fingerprint_text=f"{page.title}\n{page.published_at or ''}", seen_at=at,
        found_via="search", written_by=VERSION, source_title=page.title or None, published_at=moment if moment is not at else None,
        published_day_only=moment is not at and not structured, published_structured=moment is not at and structured), policy, linked=True)
    if item.id is None:
        report.counts[f"item_{item.outcome}"] += 1
        return
    ours = general.own_words(e, title=page.title, text=page.text)
    report.counts["words_too_near_the_page"] += int(not ours)
    told = told_by(page.host, evidence.tier_of(conn, page.host), e, own_words=ours, right=stood.right, against=stood.against,
                   accused=stood.accused, known_subject=who.known, in_calendar=who.meeting is not None, colombian=who.colombian,
                   looked=stood.outcome is not None)
    story = home_of(e, stories, moment=moment)
    is_new = story is None
    if story is None:
        story = Story(STORY_PREFIX + canonical.sha256_hex(f"{general.VERSION}:{page.key}")[:20], [], at, moment)
    pages = [*story.pages, told]
    kind = str(e.type)
    player = weight_of(conn, who.player, at=at) if kind == "absence" else "unknown"
    level = general.weight(general.type_of(pages), general.certainty(pages), player=player)
    _, created = evidence.store(conn, evidence_of(page, e, story_key=story.key, item_id=item.id, level=level, at=at, own_words=ours, stood=stood, who=who,
                                                  policy=policy), at=at)
    report.counts["told_new" if created else "told_again"] += 1
    teams = [t for t, _ in who.teams]
    country = country_of(pages, teams, world)
    grown = Story(story.key, pages, story.first_seen_at, max(story.newest_at, moment), story.headline, story.status, country)
    row = story_row(grown, key=story.key, at=at, country=country, world=world, named_teams=teams)
    if is_new:
        report.counts[f"story_{store.write_story(conn, row).outcome}"] += 1
        stories.append(grown)
    else:  # its moderation stays: a story the owner withdrew does not come back because another outlet tells it
        fields = {n: getattr(row, n) for n in ("claim_type", "category", "level", "lang", "country", "headline_es", "headline_en", "summary_es",
                                               "summary_en", "text_version")}
        report.counts[f"story_{store.revise_story(conn, story.key, at=at, written_by=VERSION, **fields).outcome}"] += 1
        stories[stories.index(story)] = grown
    grown.headline = row.headline_es
    report.counts["page_of_a_shown_story" if row.headline_es else "page_of_a_story_not_shown"] += 1
    store.link_item_story(conn, item.id, story.key, at=at, method="entidades", grouper_version=general.RULES_VERSION)
    for n, (tid, name) in enumerate(who.teams):
        store.link_entity(conn, item.id, store.EntityLink("team", tid, "protagonista" if n == 0 else "mencionado", "alias", 0.8, VERSION, at, name))
    if who.player is not None and who.player.id is not None:
        store.link_entity(conn, item.id, store.EntityLink("player", who.player.id, "protagonista", "plantilla", 0.8, VERSION, at, e.person))
    if general.disputed(pages):
        report.counts["page_of_a_disputed_story"] += 1
    elif ours and story.status == "activa":
        tell_match(conn, page, e, who=who, story_key=story.key, at=at, policy=policy, report=report, accused=stood.accused)


TIED_SQL: Final = """
SELECT x.item_id, x.entity_id, x.name_seen, x.role, x.method, x.confidence, p.name, p.firstname, p.lastname,
       (SELECT array_agg(DISTINCT m.player_name) FROM core.squad_members m WHERE m.provider_player_id = p.provider_player_id) AS squads
  FROM (SELECT DISTINCT ON (item_id, entity_id) item_id, entity_id, name_seen, role, method, confidence, active
          FROM news.item_entities
         WHERE entity_type = 'player' AND item_id IN (SELECT item_id FROM news.item_story WHERE story_key = ANY(%(keys)s))
         ORDER BY item_id, entity_id, id DESC) x
  JOIN core.players p ON p.id = x.entity_id
 WHERE x.active AND x.method = 'plantilla' AND x.name_seen IS NOT NULL
 ORDER BY x.item_id, x.entity_id
"""


def tied_to_another(conn: psycopg.Connection[Any], stories: Sequence[Story], *, at: datetime, report: Report) -> None:
    """The players the pages of the open stories were tied to, by the rule of today: a tie to somebody whose given name is another one is taken back
    (IA-625). «Johan Rojas», of Monterrey, went out with the number of S. Rojas of Nacional, the only Rojas of the teams of the page. What is well writes nothing."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(TIED_SQL, {"keys": [s.key for s in stories]})
        rows = cur.fetchall()
    for r in rows:
        first_last = f"{r['firstname'] or ''} {r['lastname'] or ''}".strip()
        names = tuple(dict.fromkeys(str(n).strip() for n in (r["name"], first_last, *(r["squads"] or ())) if n and str(n).strip()))
        who = mentions.Candidate("PLAYER", int(r["entity_id"]), 0, names)
        if not web_players.may_be(r["name_seen"], r["name_seen"], who):
            store.link_entity(conn, int(r["item_id"]), store.EntityLink("player", who.id, r["role"], r["method"], r["confidence"], VERSION, at, r["name_seen"],
                                                                        active=False))
            report.counts["player_tied_to_another"] += 1


def said_again(conn: psycopg.Connection[Any], stories: Sequence[Story], *, at: datetime, report: Report) -> None:
    """The open stories no page of this sweep told: their words and how sure they are, by the rules of today. A rule that changes - who tells a headline,
    which stories are striking (IA-611), what counts as a fact (IA-626) - reaches the ones of these days too, and not only those of the next ones. What is
    the same writes nothing."""
    for s in stories:
        if s.status != "activa":
            continue
        lead = lead_of(s, country=s.country)
        words = {"headline_es": None, "headline_en": None, "summary_es": None, "summary_en": None, "text_version": None} if lead is None else {
            "headline_es": lead.headline, "headline_en": lead.headline_en, "summary_es": lead.claim, "summary_en": lead.claim_en,
            "text_version": general.VERSION}
        if (written := store.revise_story(conn, s.key, at=at, written_by=VERSION, level=general.certainty(s.pages), **words).outcome) != "unchanged":
            report.counts[f"said_again_{written}"] += 1


# ── the sweep ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _search(conn: psycopg.Connection[Any], settings: AiSettings, *, at: datetime, ledger: UsageLedger, search: Search, report: Report,
            settle: Callable[[], None]) -> list[Page]:
    """The pages of the searches of this turn, each once, in the order they came. Every search is in the ledger, made or given up. ``settle`` ends the
    transaction the reads opened: none is held while the web answers."""
    pages: dict[str, Page] = {}
    for name, query in general.searches(int(at.timestamp() // EVERY.total_seconds())):
        why = may_search(conn, settings, at=at)
        settle()
        key = "rk-sweep:" + hashlib.sha256(f"{VERSION}:{at.isoformat()}:{name}".encode()).hexdigest()[:40]
        if why is not None:
            ledger.record(at=at, purpose="web_search", tier="search", provider="exa", model="exa", usage=None, cost=Decimal(0), status="over_budget",
                          prompt_version=VERSION, input_hash=key, error=f"general news not searched: {why}")
            report.counts[f"cut_{why}"] += 1
            break
        try:
            answer = search(query)
        except Exception as exc:
            ledger.record(at=at, purpose="web_search", tier="search", provider="exa", model="exa", usage=None, cost=Decimal(0), status="failed",
                          prompt_version=VERSION, input_hash=key, error=f"search failed: {type(exc).__name__}")
            report.counts["search_failed"] += 1
            continue
        cost = answer.cost_usd if answer.cost_usd is not None else search_cost("exa", 1)
        ledger.record(at=at, purpose="web_search", tier="search", provider="exa", model="exa", usage=None, cost=cost, status="ok", prompt_version=VERSION,
                      input_hash=key)
        report.cost_usd += cost
        report.counts["searches"] += 1
        for r in answer.results:
            page = page_of(r, name)
            if page is None:
                report.counts["not_an_address"] += 1
            else:
                pages.setdefault(page.key, page)
    report.counts["pages"] = len(pages)
    return list(pages.values())


def _read(conn: psycopg.Connection[Any], pages: Sequence[Page], *, at: datetime, call: Call, report: Report,
          settle: Callable[[], None]) -> list[tuple[Page, general.Entry]]:
    """What the reader wrote of each page and stands the checks of the code. A page that says no news is not read again; one that does is remembered when
    the second look has seen it (``_look``)."""
    out: list[tuple[Page, general.Entry]] = []
    for start in range(0, len(pages), general.PER_CALL):
        batch = {f"R{i}": p for i, p in enumerate(pages[start:start + general.PER_CALL], start=1)}
        piece = caps.piece_allows(READ_PIECE, spent_reading(conn, at=at))
        settle()
        if not piece.allowed:
            report.counts[f"read_cut_{piece.reason}"] += len(batch)
            break
        user = general.user_message({rid: {"title": p.title, "publisher": p.publisher, "published_at": p.published_at, "text": p.text}
                                     for rid, p in batch.items()}, today=at.date())
        outcome = call(user, hashlib.sha256((general.VERSION + user).encode()).hexdigest())
        report.counts["calls"] += 1
        report.cost_usd += Decimal(outcome.cost)
        if outcome.result is None:
            report.counts[f"call_{outcome.error or 'failed'}"] += 1
            if outcome.error == "over_budget":
                break
            continue
        parsed = general.parse(outcome.result.data, results=batch)
        if parsed is None:
            report.counts["call_wrong_shape"] += 1
            continue
        entries, lost = parsed
        report.counts.update({f"answer_{k}": n for k, n in lost.items()})
        for rid, p in batch.items():
            e = entries.get(rid)
            if e is None:
                report.counts["answer_missing"] += 1
                continue
            e = general.in_its_year(e, title=p.title, text=p.text, seen=at.date())
            why = general.problem(e, title=p.title, text=p.text, seen=at.date()) if e.is_news else e.reason
            report.counts[f"read_{why}" if why else "read_news"] += 1
            if why is None:
                out.append((p, e))
            else:
                remember(conn, p, why, at=at)
    return out


def others_of(page: Page, e: general.Entry, told: Sequence[tuple[Page, general.Entry]], stories: Sequence[Story]) -> list[tuple[str, general.Entry]]:
    """What other outlets give as a FACT on the same matter, one entry each: the pages of this sweep and those of the stories that are open. Only facts can
    contradict each other: talks on Monday and the signing on Wednesday are one story (the second look took two such pairs of twenty for opposites)."""
    here = general.outlet_of(page.host)
    found: dict[str, general.Entry] = {}
    if e.stated_as not in general.FACTS:
        return []
    for outlet, o in [*((general.outlet_of(p.host), x) for p, x in told), *((p.outlet, p.entry) for s in stories for p in s.pages)]:
        if outlet != here and outlet not in found and o.stated_as in general.FACTS and general.same_story(e, o):
            found[outlet] = o
    return list(found.items())[:general.MAX_OTHERS]


def _checks(conn: psycopg.Connection[Any], ahead: Sequence[tuple[Page, general.Entry]], *, told: Sequence[tuple[Page, general.Entry]], stories: Sequence[Story],
            at: datetime, check: Call, report: Report, settle: Callable[[], None]) -> list[general.Check | None]:
    """The check of each page, in their order; None for one whose check did not come: the money stopped it, or the answer did not have it."""
    out: list[general.Check | None] = []
    for start in range(0, len(ahead), general.PER_CALL):
        batch = {f"C{i}": x for i, x in enumerate(ahead[start:start + general.PER_CALL], start=1)}
        piece = caps.piece_allows(READ_PIECE, spent_reading(conn, at=at))
        settle()
        if not piece.allowed:
            report.counts[f"look_cut_{piece.reason}"] += len(batch)
            break
        user = general.check_message({cid: ({"title": p.title, "publisher": p.publisher, "published_at": p.published_at, "text": p.text}, e)
                                      for cid, (p, e) in batch.items()}, today=at.date(),
                                     others={cid: others_of(p, e, told, stories) for cid, (p, e) in batch.items()})
        outcome = check(user, hashlib.sha256((general.CHECK_VERSION + user).encode()).hexdigest())
        report.counts["looks"] += 1
        report.cost_usd += Decimal(outcome.cost)
        checks = general.parse_checks(outcome.result.data, cases=batch) if outcome.result is not None else None
        if checks is None:
            report.counts[f"look_{outcome.error or 'wrong_shape'}"] += 1
            if outcome.error == "over_budget":
                break
        report.counts["look_missing"] += sum(cid not in checks for cid in batch) if checks is not None else 0
        out += [None if checks is None else checks.get(cid) for cid in batch]
    return out + [None] * (len(ahead) - len(out))


def _worth_a_look(conn: psycopg.Connection[Any], told: Sequence[tuple[Page, general.Entry]], *, whom: Mapping[str, Named], stories: Sequence[Story],
                  world: World, at: datetime) -> list[tuple[Page, general.Entry]]:
    """The pages the second look is worth its money for (``general.needs_a_look``), each with the open story it joins and the other pages of this sweep."""
    as_told = {p.key: told_by(p.host, evidence.tier_of(conn, p.host), e, own_words=True, right=True, known_subject=whom[p.key].known,
                              in_calendar=whom[p.key].meeting is not None, colombian=whom[p.key].colombian, looked=False) for p, e in told}
    out: list[tuple[Page, general.Entry]] = []
    for p, e in told:
        story = home_of(e, stories, moment=p.published if p.published is not None and p.published <= at else at)
        others = [*(story.pages if story is not None else ()), *(as_told[q.key] for q, x in told if q.key != p.key and general.same_story(e, x))]
        pages = [*others, as_told[p.key]]
        colombian = country_of(pages, [t for t, _ in whom[p.key].teams], world) == classify.COLOMBIA or any(x.colombian for x in pages)
        if general.needs_a_look(as_told[p.key], others, shown=story is not None and bool(story.headline), colombian=colombian):
            out.append((p, e))
    return out


def _look(conn: psycopg.Connection[Any], told: Sequence[tuple[Page, general.Entry]], *, ahead: Sequence[tuple[Page, general.Entry]], stories: Sequence[Story],
          at: datetime, check: Call, report: Report, settle: Callable[[], None]) -> list[Stood]:
    """The second look, on the pages ``ahead``: those whose words a story could show. The others stand as they were read and never lead. What does not stand
    is remembered and dropped; a page whose check did not come is neither - the next sweep reads it again. One told again in other words because ours followed
    the page too closely (``general.told_again``) is looked at once more, as the new text it is: it shows those words when they stand, and none when they do not."""
    out: list[Stood] = []
    keys = {p.key for p, _ in ahead}
    for p, e in told:
        if p.key not in keys:
            report.counts["look_not_needed_yet"] += int(general.may_lead(e))
            remember(conn, p, "news", at=at)
            out.append(Stood(p, e))
    looked: list[tuple[Page, general.Entry, general.Check, general.Outcome, general.Entry]] = []
    again: dict[str, general.Entry] = {}
    for (p, e), c in zip(ahead, _checks(conn, ahead, told=told, stories=stories, at=at, check=check, report=report, settle=settle), strict=True):
        if c is None:
            continue
        outcome_of, words = general.after_look(e, c, title=p.title, text=p.text, seen=at.date())
        if outcome_of not in ("stands", "put_right", "headline_wrong"):
            report.counts[f"look_{outcome_of}"] += 1
            remember(conn, p, outcome_of, at=at)
            continue
        looked.append((p, e, c, outcome_of, words))
        if (new := general.told_again(words, c, title=p.title, text=p.text, seen=at.date())) is not None:
            again[p.key] = new
    retold = [(p, again[p.key]) for p, *_ in looked if p.key in again]
    second = dict(zip((p.key for p, _ in retold), _checks(conn, retold, told=told, stories=stories, at=at, check=check, report=report, settle=settle), strict=True))
    for p, e, c, outcome_of, words in looked:
        if (new_check := second.get(p.key)) is not None:
            outcome_2, words_2 = general.after_look(again[p.key], new_check, title=p.title, text=p.text, seen=at.date())
            good = outcome_2 in ("stands", "put_right") and general.own_words(words_2, title=p.title, text=p.text)
            report.counts["told_again_stands" if good else "told_again_does_not"] += 1
            if good:
                outcome_of, words = "put_right", words_2
        report.counts[f"look_{outcome_of}"] += 1
        remember(conn, p, "news", at=at)
        against = c.others == "contradict"
        report.counts["look_against_another"] += int(against)
        faults = {} if outcome_of == "stands" else {"headline_fault": c.headline_fault, "sentence_fault": c.sentence_fault,
                                                    "headline_first": e.headline if words.headline != e.headline else None,
                                                    "claim_first": e.claim if words.claim != e.claim else None}
        lowered = words.hook != e.hook
        report.counts["look_less_striking"] += int(lowered)
        more = {"others_fault": c.others_fault if against else None, "hook_first": e.hook if lowered else None,
                "hook_doubt": c.hook_why if lowered else None, "left_open": c.left_open}
        report.counts["look_accused"] += int(c.accused)
        out.append(Stood(p, words, outcome_of, {k: v[:300] for k, v in (*faults.items(), *more.items()) if v}, against, c.accused))
    return out


def run(conn: psycopg.Connection[Any], *, at: datetime, env: Mapping[str, str] | None = None, policy: source_policy.SourcePolicy | None = None,
        settings: AiSettings | None = None, ledger: UsageLedger | None = None, search: Search | None = None, call: Call | None = None,
        check: Call | None = None, commit: bool = True, force: bool = False) -> Report:
    """One sweep, when it is due (see the module). ``force`` makes it now, for the command by hand."""
    report = Report(mode(env))
    if report.mode != "on":
        report.skipped = "off"
        return report
    if not force and not due(conn, at=at):
        report.skipped = "not_due"
        return report
    pol = policy if policy is not None else source_policy.load(conn)
    if pol is None:  # without the directory nobody can say which site may be read
        report.skipped = "no_policy"
        return report
    cfg = settings if settings is not None else AiSettings.from_env()
    book = ledger or UsageLedger()

    def ask(query: str) -> web.SearchAnswer:
        return web.search_answer(query, at=at, days=1, plan=web.SearchPlan(name="news-sweep", results=general.RESULTS))

    def read(user: str, input_hash: str) -> CallOutcome:
        return call_json(conn, cfg, tier="bulk", purpose="evidence_extraction", request=general.request(user), at=at, prompt_version=general.VERSION,
                         input_hash=input_hash, ledger=book)

    def look(user: str, input_hash: str) -> CallOutcome:
        return call_json(conn, cfg, tier=general.CHECK_TIER, purpose="evidence_extraction", request=general.check_request(user), at=at,
                         prompt_version=general.CHECK_VERSION, input_hash=input_hash, ledger=book)

    def settle() -> None:
        if commit:
            conn.commit()

    pages = _search(conn, cfg, at=at, ledger=book, search=search or ask, report=report, settle=settle)
    new: list[Page] = []
    for p in pages:
        if already_read(conn, p, at=at):
            report.counts["read_before"] += 1
            continue
        why = general.before_the_model(title=p.title, published_at=p.published_at, standing=pol.standing(p.url), text=p.text, seen=at.date())
        if why is not None:
            report.counts[f"held_{why}"] += 1
            remember(conn, p, why, at=at)
        else:
            new.append(p)
    told = _read(conn, new, at=at, call=call or read, report=report, settle=settle)
    stories = open_stories(conn, at=at)
    world = world_of(conn, at=at) if told else World.of(())
    whom = {p.key: named(conn, e, world, at=at) for p, e in told}
    ahead = _worth_a_look(conn, told, whom=whom, stories=stories, world=world, at=at)
    settle()
    kept = _look(conn, told, ahead=ahead, stories=stories, at=at, check=check or look, report=report, settle=settle)
    settle()
    before = {s.key: len(s.pages) for s in stories}
    for x in sorted(kept, key=lambda x: (x.page.published or at, x.page.url)):
        e = x.entry
        try:
            with conn.transaction():
                who = whom[x.page.key]
                if of_another_time(conn, e, who, at=at):
                    report.counts["of_another_time"] += 1
                    remember(conn, x.page, "old", at=at)
                    continue
                if e.type == "absence" and e.person and who.squad_known and who.player is None:
                    report.counts["player_in_no_squad"] += 1
                    continue
                keep(conn, x, who=who, stories=stories, world=world, at=at, policy=pol, report=report)
        except (psycopg.Error, ValueError) as exc:  # one page never loses the others
            report.counts[f"failed_{type(exc).__name__}"] += 1
            log.warning("news.sweep_page_failed", host=x.page.host, error=type(exc).__name__)
    said_again(conn, [s for s in stories if before.get(s.key) == len(s.pages)], at=at, report=report)
    tied_to_another(conn, stories, at=at, report=report)
    settle()
    return report


__all__ = ["BIG", "EVERY", "KEEP", "KNOWN_TIERS", "NEAR", "READ_PIECE", "SEARCH_PIECE", "STORY_PREFIX", "SWITCH", "VERSION", "Named", "Page", "Player",
           "Report", "Stood", "Story", "World", "already_read", "country_of", "due", "entry_of", "evidence_of", "for_match", "home_of", "keep", "lead_of",
           "may_search", "mode", "named", "next_match", "open_stories", "others_of", "page_of", "player_in", "remember", "run", "said_again", "shown", "side_of", "spent",
           "spent_reading", "story_row", "tell_match", "tied_to_another", "told_by", "weight_of", "world_of"]
