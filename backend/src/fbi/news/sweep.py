"""The sweep of GENERAL football news (IA-585, fifth axis, step 6): ``news-sweep-v1``. Born OFF.

WHAT IT DOES. ``FBI_NEWS_SWEEP``: ``off`` (default, and any other word) - nothing; ``on`` - inside the news pass (``fbi.news.pipeline``, every 30
minutes) and when ``EVERY`` has gone by since the last one, it makes the six searches the sample measured (``general.QUERIES``), gives the new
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

WHAT THE CODE CHECKS THAT THE READER CANNOT. Football, by the squad: an absence whose player is in none of the squads of the teams it names is
dropped when those teams are known (in the sample the only pages that were not football and got through were of a basketball player of a club that
also plays football). The names, by the catalogue: a team is linked when exactly one team of the tracked competitions has that name - or that
name in that country -, and two homonyms are both left out.

ITS TEAM'S NEXT MATCH (the owner's fifth axis: «y que también influya a la hora de hacer las crónicas»). What a page tells in words of our own of a
club that plays within ``NEAR`` is also told in that match: the same fact in the form of the match's own reader (``for_match``: a statement, a change on
the bench, a signing; who plays is the match's own search to say, with its checks), under the key that reader gives it, so that what the two find of one
thing is one story with the sources of both. From there it is news of the match like any other: its certainty, its level, its tab and its chronicle. A
story the owner withdraws leaves the match too (``fbi.ai.gates.STANDS_SQL``).

WHAT IT NEVER DOES: store or show a text, a title, an author or a picture of a third party; read a site that is excluded or reserves its text from
AI; move a probability or a pick. A page is read once (``ai.research_cache``, ten days). A failure never stops the news pass: it is counted."""

from __future__ import annotations

import hashlib
import os
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final, Literal
from urllib.parse import urlparse

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.ai import cache, collectors, evidence, fact_writer, mentions, news_reader, source_policy
from fbi.ai import capability_budget as caps
from fbi.ai import source_select as ss
from fbi.ai.budget_v3 import exa_budget
from fbi.ai.config import AiSettings
from fbi.ai.pricing import search_cost
from fbi.ai.usage import CallOutcome, UsageLedger, call_json
from fbi.analyst import search as web
from fbi.competitions import country_names as countries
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
MAX_PAGES: Final = len(general.QUERIES) * general.RESULTS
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
    SELECT f.home_team_id, f.away_team_id
      FROM core.fixtures f
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
     WHERE c.is_tracked AND f.kickoff_at BETWEEN %(since)s AND %(until)s)
SELECT t.id, t.name, t.short_name, t.country, t.is_national FROM core.teams t
 WHERE t.id IN (SELECT home_team_id FROM near UNION SELECT away_team_id FROM near)
"""
SQUAD_SQL: Final = """
SELECT m.team_id, m.provider_player_id, coalesce(m.player_id, p.id) AS player_id, m.player_name, p.name, p.firstname, p.lastname
  FROM core.squad_members m LEFT JOIN core.players p ON p.provider_player_id = m.provider_player_id
 WHERE m.team_id = ANY(%(teams)s) AND m.provider_player_id IS NOT NULL
 ORDER BY m.team_id, m.provider_player_id
"""
STARTS_SQL: Final = """
WITH lists AS (
    SELECT f.id, CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END AS side
      FROM core.fixtures f
     WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.kickoff_at BETWEEN %(since)s AND %(at)s
       AND EXISTS (SELECT 1 FROM core.fixture_lineup_players x WHERE x.fixture_id = f.id
                      AND x.team_side = CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END)
     ORDER BY f.kickoff_at DESC LIMIT %(lists)s)
SELECT count(*) AS lists,
       count(*) FILTER (WHERE EXISTS (SELECT 1 FROM core.fixture_lineup_players x WHERE x.fixture_id = l.id AND x.team_side = l.side
                                         AND x.provider_player_id = %(player)s AND x.is_starter)) AS started
  FROM lists l
"""


@dataclass(frozen=True, slots=True)
class World:
    """The teams a page may name: every one of the tracked competitions, by every name the database knows."""

    teams: Mapping[int, ss.Team]
    by_name: Mapping[str, frozenset[int]]
    by_words: Mapping[frozenset[str], frozenset[int]]

    @classmethod
    def of(cls, teams: Sequence[ss.Team]) -> World:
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
        return cls({t.team_id: t for t in teams if t.team_id is not None}, {k: frozenset(v) for k, v in names.items()},
                   {k: frozenset(v) for k, v in words.items()})

    def _one(self, found: frozenset[int], country: str | None) -> int | None:
        if len(found) == 1:
            return next(iter(found))
        if country and len(found) > 1:
            here = [i for i in found if countries.canonical(self.teams[i].country) == countries.canonical(country)]
            return here[0] if len(here) == 1 else None
        return None

    def team(self, name: str, country: str | None = None) -> int | None:
        """The one team of that name, or None: its whole name first; then its distinctive words, when the common ones do not contradict («Manchester
        United» is not «Manchester City»). Two teams of a name are told apart by the country, and left out when it does not."""
        whole = self.by_name.get(alias_key(name) or "", frozenset())
        if whole:
            return self._one(whole, country)
        same = frozenset(i for i in self.by_words.get(ss.club_key(name), frozenset()) if self.teams[i].is_club(name))
        return self._one(same, country)


def world_of(conn: psycopg.Connection[Any], *, at: datetime) -> World:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(TEAMS_SQL, {"since": at - TEAMS_AROUND, "until": at + TEAMS_AROUND})
        rows = cur.fetchall()
    aliases = ss.team_aliases(conn, [int(r["id"]) for r in rows]) if rows else {}
    return World.of([ss.Team(int(r["id"]), str(r["name"]), tuple(dict.fromkeys(str(n) for n in (r["short_name"], *aliases.get(int(r["id"]), ())) if n)),
                             r["country"], None, bool(r["is_national"])) for r in rows])


@dataclass(frozen=True, slots=True)
class Player:
    id: int | None
    """PrediGol's own id (``core.players``); None when the squad has him only by the provider's."""
    provider_id: int
    team_id: int
    name: str


def player_in(rows: Sequence[Mapping[str, Any]], person: str) -> Player | None:
    """The one player of these squads a name says, or None (nobody, or two)."""
    people: dict[int, mentions.Candidate] = {}
    own: dict[int, tuple[int | None, int, str]] = {}
    for r in rows:
        pid = int(r["provider_player_id"])
        first_last = f"{r.get('firstname') or ''} {r.get('lastname') or ''}".strip()
        names = tuple(dict.fromkeys(str(n).strip() for n in (r.get("name"), r.get("player_name"), first_last) if n and str(n).strip()))
        if names and pid not in people:
            people[pid] = mentions.Candidate("PLAYER", pid, int(r["team_id"]), names, "", ("squad",))
            own[pid] = (None if r.get("player_id") is None else int(r["player_id"]), int(r["team_id"]), names[0])
    found = {m.who.id for m in mentions.mentions_in(person, mentions.Catalogue.of(people.values()))}
    if len(found) != 1:
        return None
    pid = next(iter(found))
    return Player(own[pid][0], pid, own[pid][1], own[pid][2])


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


def named(conn: psycopg.Connection[Any], e: general.Entry, world: World) -> Named:
    found: dict[int, str] = {}
    for name in e.teams:
        tid = world.team(name, e.country)
        if tid is not None:
            found.setdefault(tid, name)
    if not found or not e.person or e.type == "coach":
        return Named(tuple(found.items()), None, False)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SQUAD_SQL, {"teams": list(found)})
        rows = cur.fetchall()
    return Named(tuple(found.items()), player_in(rows, e.person), bool(rows))


# ── the stories that are open ────────────────────────────────────────────────────────────────────────────────────────────────

OPEN_SQL: Final = """
SELECT s.story_key, s.headline_es, s.first_seen_at, s.status, s.status_reason, s.decided_by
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


@dataclass(slots=True)
class Story:
    key: str
    pages: list[general.Told]
    first_seen_at: datetime
    newest_at: datetime
    headline: str | None = None
    """The headline it shows now, so that it stays while no page states the news more firmly."""
    status: str = "activa"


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
        told = general.Told(general.outlet_of(str(r["source_domain"] or "")), entry_of(str(r["claim"]), r["attributes"] or {}),
                            str(r["source_tier"]) in OFFICIAL_TIERS, not (r["attributes"] or {}).get("copied"))
        s = out.get(key)
        if s is None:
            out[key] = Story(key, [told], heads[key]["first_seen_at"], moment, heads[key]["headline_es"], str(heads[key]["status"]))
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


def for_match(e: general.Entry, *, side: Literal["home", "away"]) -> news_reader.Item | None:
    """The same news in the form of the reader of a match (IA-555), of the types that reader keeps; None for the rest. A change on the bench that is a
    fact bears on the next match; a signing still being talked about is for later; anything else is about the team in general."""
    if e.type not in news_reader.READY or e.claim is None or e.stated_as is None:
        return None
    fact = e.stated_as in ("official", "reported")
    applies = "this_match" if e.type == "coach" and fact else "later" if e.type == "transfer" and not fact else "general"
    try:
        return news_reader.Item.model_validate({"result_id": e.result_id, "about": side, "person": e.person, "speaker": e.speaker, "claim": e.claim,
                                                "type": e.type, "stated_as": e.stated_as, "applies_to": applies, "event_date": e.day})
    except ValueError:
        return None


def tell_match(conn: psycopg.Connection[Any], page: Page, e: general.Entry, *, who: Named, story_key: str, at: datetime,
               policy: source_policy.SourcePolicy, report: Report) -> None:
    """What the page tells, told in the next match of each club it names - once in a match, also when it is of both."""
    told: set[int] = set()
    for tid, _ in who.teams:
        f = next_match(conn, tid, at=at)
        if f is None or f["id"] in told:
            continue
        told.add(f["id"])
        item = for_match(e, side="home" if f["home_team_id"] == tid else "away")
        if item is None:
            report.counts["match_of_another_type"] += 1
            continue
        why = news_reader.problem(item, texts={item.result_id: f"{page.title} {page.text}"})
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
                own_words: bool = True) -> evidence.EvidenceIn:
    """What a page tells, as the evidence table keeps it: with no match and no team, marked as general news - and as ``copied`` when the sentence is too
    near the page's own words to be shown."""
    head_en, claim_en = general.english(e)
    day = general.day_of(e)
    a: dict[str, Any] = {"news_type": e.type, "news_level": level, "level_version": news_reader.LEVEL_VERSION, "stated_as": e.stated_as,
                         "scope": "general", "extract_version": general.VERSION, "rules_version": general.RULES_VERSION, "headline": e.headline,
                         "item_id": item_id, "query": page.query, "teams": list(e.teams), "hook": e.hook}
    for key, value in (("headline_en", head_en), ("claim_en", claim_en), ("credited_to", e.credited_to), ("person", e.person), ("speaker", e.speaker),
                       ("competition", e.competition), ("country", e.country), ("event_day", None if day is None else day.isoformat()),
                       ("hook_why", e.hook_why), ("copied", not own_words)):
        if value:
            a[key] = value
    published = page.published
    return evidence.EvidenceIn(
        fixture_id=None, team_id=None, kind=KIND.get(str(e.type), "news"), claim=str(e.claim), origin="web", source_name=page.publisher or page.host,
        retrieved_at=at, source_url=page.url, published_at=published if published is not None and published <= at else None, story_key=story_key,
        confidence=0.5, relevance=news_reader.RELEVANCE[level], attributes=a)


def shown(s: Story, *, country: str | None) -> bool:
    """Whether a story gets PrediGol's headline, which is what puts it in a list: a type that has been read by hand, and striking enough for a fan of no
    club. One that has it keeps it: a headline does not come and go with the next page."""
    return bool(s.headline) or (general.type_of(s.pages) in general.READY and general.striking(s.pages, colombian=country == classify.COLOMBIA))


def lead_of(s: Story, *, country: str | None) -> general.Entry | None:
    """The page whose words the story shows; None when it is not ``shown``, or no page of it was told in words of our own."""
    if not shown(s, country=country):
        return None
    now = next((i for i, p in enumerate(s.pages) if s.headline and p.entry.headline == s.headline), None)
    at = general.leading(s.pages, now=now)
    return None if at is None else s.pages[at].entry


def story_row(s: Story, *, key: str, at: datetime, country: str | None, world: World, named_teams: Sequence[int]) -> store.Story:
    """The version of a story its pages give: how sure, of what, and - when it is ``shown`` - whose words it shows. A story that is not is kept with no
    headline: the next page that tells it finds it, and it gets one the day it earns it."""
    kind = general.type_of(s.pages)
    lead = lead_of(s, country=country)
    head_en, claim_en = general.english(lead) if lead is not None else (None, None)
    level: vocab.Level = general.certainty(s.pages)
    category: vocab.Category = general.CATEGORY[kind]
    if category == "actualidad" and any(world.teams[t].is_national for t in named_teams if t in world.teams):
        category = "selecciones"
    return store.Story(story_key=key, at=at, first_seen_at=min(s.first_seen_at, at), written_by=VERSION, claim_type=general.CLAIM_TYPE[kind],
                       category=category, level=level, lang="es", country=country, headline_es=lead.headline if lead is not None else None, headline_en=head_en,
                       summary_es=lead.claim if lead is not None else None, summary_en=claim_en, text_version=general.VERSION if lead is not None else None)


def country_of(pages: Sequence[general.Told], teams: Sequence[int], world: World) -> str | None:
    """The one country of the story: that of the teams the catalogue knows, else the one its pages say; None when they are several."""
    found = {countries.canonical(world.teams[t].country) for t in teams if t in world.teams} - {""}
    if not found:
        found = {countries.canonical(p.entry.country) for p in pages if p.entry.country} - {""}
    return next(iter(found))[:60] if len(found) == 1 else None


def keep(conn: psycopg.Connection[Any], page: Page, e: general.Entry, *, who: Named, stories: list[Story], world: World, at: datetime,
         policy: source_policy.SourcePolicy, report: Report) -> None:
    """One page that stands, written as a whole or not at all (the caller's savepoint)."""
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
    told = general.Told(general.outlet_of(page.host), e, evidence.tier_of(conn, page.host) in OFFICIAL_TIERS, ours)
    story = home_of(e, stories, moment=moment)
    is_new = story is None
    if story is None:
        story = Story(STORY_PREFIX + canonical.sha256_hex(f"{general.VERSION}:{page.key}")[:20], [], at, moment)
    pages = [*story.pages, told]
    kind = str(e.type)
    player = weight_of(conn, who.player, at=at) if kind == "absence" else "unknown"
    level = general.weight(general.type_of(pages), general.certainty(pages), player=player)
    _, created = evidence.store(conn, evidence_of(page, e, story_key=story.key, item_id=item.id, level=level, at=at, own_words=ours), at=at)
    report.counts["told_new" if created else "told_again"] += 1
    grown = Story(story.key, pages, story.first_seen_at, max(story.newest_at, moment), story.headline, story.status)
    teams = [t for t, _ in who.teams]
    row = story_row(grown, key=story.key, at=at, country=country_of(pages, teams, world), world=world, named_teams=teams)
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
    if ours and story.status == "activa":
        tell_match(conn, page, e, who=who, story_key=story.key, at=at, policy=policy, report=report)


# ── the sweep ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _search(conn: psycopg.Connection[Any], settings: AiSettings, *, at: datetime, ledger: UsageLedger, search: Search, report: Report,
            settle: Callable[[], None]) -> list[Page]:
    """The pages of the six searches, each once, in the order they came. Every search is in the ledger, made or given up. ``settle`` ends the
    transaction the reads opened: none is held while the web answers."""
    pages: dict[str, Page] = {}
    for name, query in general.QUERIES:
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
    """What the reader wrote of each page and stands the checks. A page that was read is not read again, whatever came of it."""
    out: list[tuple[Page, general.Entry]] = []
    for start in range(0, len(pages), general.PER_CALL):
        batch = {f"R{i}": p for i, p in enumerate(pages[start:start + general.PER_CALL], start=1)}
        piece = caps.piece_allows(READ_PIECE, spent(conn, general.VERSION, at=at))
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
            why = general.problem(e, title=p.title, text=p.text, seen=at.date()) if e.is_news else e.verdict
            remember(conn, p, why or "news", at=at)
            report.counts[f"read_{why}" if why else "read_news"] += 1
            if why is None:
                out.append((p, e))
    return out


def run(conn: psycopg.Connection[Any], *, at: datetime, env: Mapping[str, str] | None = None, policy: source_policy.SourcePolicy | None = None,
        settings: AiSettings | None = None, ledger: UsageLedger | None = None, search: Search | None = None, call: Call | None = None,
        commit: bool = True, force: bool = False) -> Report:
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

    def settle() -> None:
        if commit:
            conn.commit()

    pages = _search(conn, cfg, at=at, ledger=book, search=search or ask, report=report, settle=settle)
    new: list[Page] = []
    for p in pages:
        if already_read(conn, p, at=at):
            report.counts["read_before"] += 1
            continue
        why = general.before_the_model(title=p.title, published_at=p.published_at, standing=pol.standing(p.url))
        if why is not None:
            report.counts[f"held_{why}"] += 1
            remember(conn, p, why, at=at)
        else:
            new.append(p)
    kept = _read(conn, new, at=at, call=call or read, report=report, settle=settle)
    settle()
    if not kept:
        return report
    world = world_of(conn, at=at)
    stories = open_stories(conn, at=at)
    for p, e in sorted(kept, key=lambda x: (x[0].published or at, x[0].url)):
        try:
            with conn.transaction():
                who = named(conn, e, world)
                if e.type == "absence" and e.person and who.squad_known and who.player is None:
                    report.counts["player_in_no_squad"] += 1
                    continue
                keep(conn, p, e, who=who, stories=stories, world=world, at=at, policy=pol, report=report)
        except (psycopg.Error, ValueError) as exc:  # one page never loses the others
            report.counts[f"failed_{type(exc).__name__}"] += 1
            log.warning("news.sweep_page_failed", host=p.host, error=type(exc).__name__)
    settle()
    return report


__all__ = ["EVERY", "KEEP", "NEAR", "READ_PIECE", "SEARCH_PIECE", "STORY_PREFIX", "SWITCH", "VERSION", "Named", "Page", "Player", "Report", "Story", "World",
           "already_read", "country_of", "due", "entry_of", "evidence_of", "for_match", "home_of", "keep", "lead_of", "may_search", "mode", "named", "next_match",
           "open_stories", "page_of", "player_in", "remember", "run", "shown", "spent", "story_row", "tell_match", "weight_of", "world_of"]
