"""The news of a match for the reader (plan UX, A10; section 27 of the plan): what PrediGol Intelligence already found and
verified outside the numbers (``ai.evidence``, read only), as cards - PrediGol's own summary, the source and its standing,
the time, the relevance for the match, the status the server decided and the link to the original.

Reading only: no search is made for a reader, no model is called, nothing is written and no status is raised here - the status of
every item is the one ``fbi.ai.evidence`` decided (that module is neither imported nor touched), and it is the same on the page of
the match, on the front page of the news and on Home (IA-631). Only the
match's own items reach a reader: ``fixture_id`` is the match, never another one of the same teams, and never generic news to
fill the space. (IA-585: what the sweep of general news learnt of a club in the days before is stored as an item of its next match, in the
form of the match's own reader; it leaves the match with its story, ``STANDS_SQL``.)

What never leaves this module:

* an article's text, title or picture - the research cache (``ai.research_cache``) is never read, and the result's title kept
  with an item is used only to make sure the summary does not repeat it;
* the owner's own notes (``origin = 'owner'``) and the data provider's reports (``origin = 'provider'``: the injury report and
  the confirmed line-ups are the match's own data, shown in Alineaciones with their source, not news);
* a summary that does not read as Spanish (the extraction is asked for Spanish and once in a while answers in the source's
  language): the card keeps its kind, player, team, sources and status, and the web words it from them.

**The order** (section 27): confirmed first, then probable, contradictions, rumours and the outdated last; within a status the
most relevant first, then the newest. **Relevance** is said from what the item is about, because the stored number is the same
for every item the web search finds: high - who plays or does not (an absence, a doubt, a return or a line-up, of a named player
or the team's eleven); medium - the same without a name, or the coach; low - the rest of the context.

**A contradiction is shown as such, with both sources**: the items of one subject (the same player of the same team) that
contradict each other become one card with each claim and its own sources.

**Who was out for an earlier match and has had no news since** (``carried``, IA-572; ``FBI_NEWS_CARRIED``): apart from the items, with no
status of its own - it is no news of this match (``fbi.ai.team_bank``).

**Whether it was searched** (IA-016): the match's answer says whether PrediGol Intelligence searched the web for it, when it last did, how
many searches it paid and how many pages it read - from the ledger (``ai.usage``) and the passes of the day (``ai.fixture_passes``), read
only - so «not searched yet» is never said as «nothing found».

``FBI_NEWS_USERS`` (on since A10; ``=0`` hides the news again without a deploy, ``fbi.api.switches``).

**The other language** (plan UX, A11): an item's own headline in Spanish and English and its summary in English, written by the
readers' narrative in the worker and checked there one by one (``ai.evidence_translations``, keyed by the item's unchanging
content). Read here, never written; shown only while the owner has the narrative on (``FBI_USER_NARRATIVE=on``).
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Final, Literal, cast, get_args
from zoneinfo import ZoneInfo

import psycopg
import structlog

from fbi.ai import absence_word, claim_text, team_bank
from fbi.ai.gates import STANDS_SQL, typed_visible
from fbi.ai.news_certainty import NOT_LISTED, OF_THE_RIVAL, OFFICIAL_SOURCE, why
from fbi.ai.one_man import OTHER_ALPHABET, called, men_of, one_name
from fbi.ai.outlet_sources import name_of, named, publisher_of
from fbi.api.cache import STALE_DAY, shared
from fbi.api.contracts.news import (
    Assertion,
    CarriedAbsence,
    FeedBy,
    FeedStatus,
    MatchNews,
    NewsClaim,
    NewsFeed,
    NewsItem,
    NewsKind,
    NewsSearch,
    NewsSource,
    NewsStatus,
    NewsTeam,
    NewsType,
    Tier,
    TodayNews,
    TodayNewsItem,
    TodayNewsMatch,
)
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.follows import Follows, follow_reason
from fbi.api.services.reading import narrative_mode
from fbi.api.switches import news_carried_on, user_switch
from fbi.core import one_language
from fbi.core.clock import now
from fbi.core.said_here import said_here
from fbi.core.spanish import reads_as_spanish
from fbi.intel.day_priority import group_of
from fbi.people.identity.names import alias_key, names_compatible

log = structlog.get_logger(__name__)

USERS_SWITCH: Final = "FBI_NEWS_USERS"
"""Every signed-in account sees the news: on since plan UX A10, ``FBI_NEWS_USERS=0`` hides them again without a deploy (the
API needs a restart to read it)."""

STATUS_ORDER: Final[tuple[NewsStatus, ...]] = ("CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR", "OUTDATED")
Relevance = Literal["high", "medium", "low"]
RELEVANCE_ORDER: Final[tuple[Relevance, ...]] = ("high", "medium", "low")
KINDS: Final = frozenset({"injury", "suspension", "doubtful", "lineup", "coach", "news", "transfer", "motivation",
                          "weather", "travel", "schedule", "other"})
ASSERTIONS: Final = frozenset({"out", "doubtful", "available", "starts", "info"})
TIERS: Final = frozenset({"official", "competition", "club", "provider", "journalist", "media", "aggregator", "social",
                          "unknown"})
NEWS_TYPES: Final = frozenset(get_args(NewsType))
"""UX-496: the types of a piece of news the contract knows; one it does not know yet is sent as none, never as a word the web cannot read."""
AVAILABILITY: Final = frozenset({"injury", "suspension", "doubtful", "lineup"})
"""What says who plays: the kinds PrediGol Intelligence compares to outdate or contradict an item."""
OFFICIAL_OUTLETS: Final = frozenset({"official", "competition", "club"})
OUTLETS: Final = OFFICIAL_OUTLETS | {"journalist", "media"}
"""The standings that count as an outlet: an aggregator, a social post or an unknown site never corroborates."""
MAX_READ: Final = 400
"""Items read per match, newest first: far above what one match gathers (the busiest had nine sources on one story)."""
MAX_SOURCES: Final = 4
TITLE_MIN: Final = 20
"""A stored result title this long found inside a summary means the summary repeats the source: it is not sent."""
URL: Final = re.compile(r"^https?://[^\s\"'<>]+$")
TODAY_BEFORE: Final = timedelta(hours=3)
TODAY_AFTER: Final = timedelta(hours=36)
TODAY_PER_MATCH: Final = 3
HOME_STATUSES: Final = frozenset({"CONFIRMED", "PROBABLE", "RUMOR"})
"""What Home may carry from a match: a rumour only as the one labelled exception (``digest``)."""
GENERAL_NEWS_MAX: Final = 3
"""Inicio's general «Noticias» (plan de Inicio, 3.3): a summary of three at most, the same for everyone."""
OWN_NEWS_MAX: Final = 2
"""The news of the reader's own teams and leagues («Para ti»): two at most."""
RUMORS_MAX: Final = 1
PER_MATCH_MAX: Final = 2
"""A match fills no more than two of the summary's places, so one busy match does not become the whole block."""
"""Home's block 4 shows only what is confirmed or probable (plan section 24)."""

def own_summary(claim: str | None, title: str | None, *, info: bool = False, player: str | None = None, outlets: Sequence[str] = ()) -> str | None:
    """The summary a reader may get (pure): PrediGol's own sentence when it reads as Spanish, carries no link and does not
    repeat the source's title; otherwise nothing (the web words the card from its kind, player and team).

    IA-552: and it never names a search result by the number the server gave it («Según R4, ...») nor ends on what the page «does not
    say»: ``fbi.ai.claim_text.tidy`` takes both out of a sentence stored before the collector did it itself, and a sentence it cannot
    mend is not shown. The sentence is judged AS IT WAS WRITTEN - its language is not that of what is left of it («Según R5, Rahul
    Bheke está lesionado» reads as Spanish; three words of it no longer say so) - so nothing is shown now that was not shown before.

    IA-593: ``info``, a fact that does not say whether anybody plays, goes without the notes about it that its page did not have; ``player`` is named
    when the sentence only points at him; and what ``outlets`` agree on does not open with the name of one of them.

    IA-595: an outlet it does name is told by its name and not by its address («según La Nazione», never «según lanazione.it»).

    IA-601: and it does not talk of its page - the day it came out, that it has none, what its table writes - (``claim_text.undated``).

    IA-640: nor is it shown half in another language, or with a player told in his own alphabet and no other (``fbi.core.one_language``)."""
    if not claim:
        return None
    written = " ".join(claim.split())
    if len(written) < 5 or "http://" in written.lower() or "https://" in written.lower() or "www." in written.lower():
        return None
    if title:
        heading = " ".join(title.split()).lower()
        if len(heading) >= TITLE_MIN and heading in written.lower():
            return None
    text = claim_text.undated(claim_text.tidy(written, info=info)) if reads_as_spanish(written) else None
    text = claim_text.plainly(claim_text.undated(claim_text.naming(claim_text.unsourced(text, outlets), player)))
    return None if text is None or one_language.half_told(text) else said_here(named(text))


# ── one item as read, and its card ───────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Row:
    id: int
    fixture_id: int
    team_id: int | None
    kind: str
    claim: str
    source_name: str
    source_url: str | None
    tier: str
    published_at: datetime | None
    retrieved_at: datetime
    last_seen_at: datetime | None
    story_key: str
    status: str
    assertion: str
    player: str | None
    title: str | None
    headline_es: str | None = None
    headline_en: str | None = None
    claim_en: str | None = None
    listed: bool = False
    """IA-554: the official matchday list of the match confirms it - the player it says is out is not in a whole list
    (``fbi.ai.news_certainty.NOT_LISTED``)."""
    official: bool = False
    """IA-631: what confirms it is an official source with a date - the player's own club, the competition, a federation
    (``fbi.ai.news_certainty.OFFICIAL_SOURCE``)."""
    news_type: str | None = None
    """IA-555: the reader of the news wrote it (``fbi.ai.news_reader``) and this is its type - a statement, a change on the bench, a
    signing. None for everything else. Only the match's own news carry these rows (``_read``)."""
    level: str | None = None
    """IA-555: ...and how much it can weigh on the match (``news-level-v1``): alta, media, baja, sin_efecto."""
    person: str | None = None
    """UX-496: ...and who speaks, or whom it is about when nobody does: what the title of its card names."""
    man: int | None = None
    """IA-601: who its player is, by the id the two squads told (``attributes.squad_player_id``, IA-553). None: nobody was told."""
    unread: bool = False
    """IA-601: its player is named only in letters a reader cannot read, and nothing in the item says them in ours (``fbi.ai.one_man.called``)."""

    @property
    def when(self) -> datetime:
        return self.published_at or self.retrieved_at

    @property
    def seen(self) -> datetime:
        return max(self.retrieved_at, self.last_seen_at or self.retrieved_at)


def _text(value: Any) -> str | None:
    return " ".join(str(value).split()) or None if value else None


def _row(r: Mapping[str, Any], *, translated: bool = False) -> Row:
    assertion = str(r.get("assertion") or "info")
    player = called(r.get("player"), str(r["claim"]))
    return Row(id=int(r["id"]), fixture_id=int(r["fixture_id"]), team_id=None if r["team_id"] is None else int(r["team_id"]),
               kind=str(r["kind"]), claim=str(r["claim"]), source_name=str(r["source_name"]), source_url=r["source_url"],
               tier=str(r["source_tier"]), published_at=r["published_at"], retrieved_at=r["retrieved_at"],
               last_seen_at=r["last_seen_at"], story_key=str(r["story_key"]), status=str(r["status"]),
               assertion=assertion if assertion in ASSERTIONS else "info", player=player, title=r.get("title"),
               headline_es=said_here(named(_headline(r.get("headline_es")) or "")) or None if translated else None,
               headline_en=_headline(r.get("headline_en")) if translated else None,
               claim_en=claim_text.tidy_en(_text(r.get("claim_en"))) if translated else None,
               listed=why(r.get("status_reason")) == NOT_LISTED, official=why(r.get("status_reason")).startswith(OFFICIAL_SOURCE), news_type=_text(r.get("news_type")), level=_text(r.get("news_level")),
               person=(_text(r.get("speaker")) or _text(r.get("person")) or "")[:80] or None,
               man=int(r["told"]) if r.get("told") else None, unread=player is None and _text(r.get("player")) is not None)


def _headline(value: Any) -> str | None:
    """An item's own headline as stored, unless it names a search result by its number (IA-552: 33 of 9,776 in 14 days) - then none,
    and the web words the card itself."""
    text = _text(value)
    return None if claim_text.names_result(text) else text


def day_only(moment: datetime | None) -> bool:
    """A publication the source dated only by its day: it reads 00:00:00 UTC (pure)."""
    return moment is not None and moment.astimezone(UTC).time() == time(0, 0)


def source_name(raw: str) -> str:
    """What a reader is told the outlet is called: its name (``fbi.ai.outlet_sources.name_of``, IA-595), or its address without the «www.»."""
    known = name_of(raw)
    if known is not None:
        return known
    name = raw.strip()
    if name.lower().startswith("www."):
        name = name[4:]
    return name[:80] or "?"


LEVEL_RELEVANCE: Final[dict[str, Relevance]] = {"alta": "high", "media": "medium", "baja": "low", "sin_efecto": "low"}
"""IA-555: the level of a piece of news (``fbi.ai.news_reader.level``) in the three words the reader's page already has."""


def relevance_of(kind: str, player: str | None, level: str | None = None) -> Relevance:
    """How much the item matters for this match, from what it is about (pure): see the module's docstring. A piece of news the reader
    of the news wrote says it itself (``level``, IA-555): a coach named three days before the match is not the «medium» of every row
    about a bench, and a statement about who plays is not the «low» of every other piece of news."""
    if level in LEVEL_RELEVANCE:
        return LEVEL_RELEVANCE[level]
    if kind in AVAILABILITY:
        return "high" if player or kind == "lineup" else "medium"
    if kind == "coach":
        return "medium"
    return "low"


def name_key(name: str | None) -> str:
    """A player's name to compare sources by: no accents, no case, no punctuation («Luis Suárez» is «Luis Suarez»)."""
    if not name:
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _sources(rows: Sequence[Row]) -> list[NewsSource]:
    out: list[NewsSource] = []
    seen: set[str] = set()
    for r in sorted(rows, key=lambda x: (x.when, x.id), reverse=True):
        url = r.source_url if r.source_url and URL.match(r.source_url) else None
        key = url or source_name(r.source_name)
        if key in seen:
            continue
        seen.add(key)
        out.append(NewsSource(name=source_name(r.source_name), tier=cast(Tier, r.tier if r.tier in TIERS else "unknown"),
                              url=url, published_at=r.published_at, published_day_only=day_only(r.published_at)))
        if len(out) == MAX_SOURCES:
            break
    return out


@dataclass(frozen=True)
class Story:
    """The items about one thing (one ``story_key``): one source each."""
    rows: tuple[Row, ...]
    told_by: int | None = None
    """IA-601: of two that tell the same thing (``told_once``), the item whose sentence is told: the one that names more people."""

    @property
    def status(self) -> NewsStatus:
        statuses = {r.status for r in self.rows}
        if "CONTRADICTORY" in statuses:
            return "CONTRADICTORY"
        return min((s for s in statuses if s in STATUS_ORDER), key=STATUS_ORDER.index, default="RUMOR")

    @property
    def chosen(self) -> tuple[Row, ...]:
        """The items that carry the story's status (the others are older sources it already superseded)."""
        own = tuple(r for r in self.rows if r.status == self.status)
        return own or self.rows

    @property
    def newest(self) -> Row:
        return max(self.chosen, key=self._first)

    def _first(self, r: Row) -> tuple[bool, datetime, int]:
        return r.id == self.told_by, r.when, r.id

    def claim(self) -> NewsClaim:
        text = text_en = None
        newest_first = sorted(self.chosen, key=self._first, reverse=True)
        # what is confirmed is told by the item, not by the first of the outlets that agree (IA-593)
        outlets = tuple({n for r in newest_first for n in (r.source_name, source_name(r.source_name))}) if self.status == "CONFIRMED" else ()
        teller = newest_first[0]
        for r in newest_first:
            text = own_summary(r.claim, r.title, info=r.assertion == "info" and r.news_type is None, player=r.player, outlets=outlets)
            if text:
                text_en, teller = r.claim_en, r
                break
        if text is None and self.status != "CONTRADICTORY":
            # a sentence that cannot be shown - it came in the language of its page: the item's own headline (A11), which says the same in Spanish
            lead = next((r for r in newest_first if r.headline_es), None)
            if lead is not None and lead.headline_es is not None:
                text, text_en, teller = _sentence(lead.headline_es), lead.claim_en or _sentence(lead.headline_en), lead
        text_en = text_en or newest_first[0].claim_en
        if self.status == "RUMOR":
            who = source_name(teller.source_name)
            text = None if text is None else claim_text.as_somebody_tells(text, who)
            text_en = None if text_en is None else claim_text.as_somebody_tells(text_en, who, english=True)
        return NewsClaim(text=text, lang="es", text_en=text_en,
                         assertion="info" if _of_the_squad(self.newest) else cast(Assertion, self.newest.assertion),
                         sources=_sources(self.chosen))


def _sentence(headline: str | None) -> str | None:
    return None if not headline else headline if headline[-1] in ".!?…»\"" else headline + "."


def is_news(row: Row) -> bool:
    """Whether an item is worth a line of a reader's page (pure; IA-593, what UX read on 26 Dec 2026: «a un lector no le dicen nada»). Whoever says that
    somebody is out, in doubt, back or starting always is, and so is what the reader of the news wrote - but a statement that tells that somebody spoke and
    not what he said (``claim_text.only_spoke``, IA-596). A fact that says none of that (``info``) is when its sentence tells something
    (``claim_text.tells_nothing``) or, when that sentence cannot be shown, when it has a headline of its own.

    IA-601: one whose player is named only in letters a reader cannot read is no line of his page unless its sentence says who («Kojima será el
    portero titular» does, «... en este jugador como parte del once titular» does not)."""
    if row.unread and not _names_somebody(row.claim):
        return False
    if row.news_type == "statement":
        return not claim_text.only_spoke(row.claim)
    if row.assertion != "info" or row.news_type is not None:
        return True
    written = " ".join(row.claim.split())
    if _told_in_spanish(written):
        return not claim_text.tells_nothing(written, row.kind)
    return row.headline_es is not None


def _told_in_spanish(written: str) -> bool:
    """Whether the sentence of a fact is one a reader is shown, by its language alone (``own_summary``)."""
    return reads_as_spanish(written) and not one_language.half_told(one_language.in_spanish(written))


_POINTS_AT_HIM: Final = re.compile(r"\b(?:este|ese|dicho|el citado|el mismo) (?:jugador|futbolista|portero|delantero|defensa|centrocampista|extremo)\b|^[^,;]{2,40}?\s(?:lo|la)\s", re.I)


def _names_somebody(claim: str) -> bool:
    """Whether the sentence of a fact says by itself, in Spanish, whom it is about."""
    written = " ".join(claim.split())
    return _told_in_spanish(written) and _POINTS_AT_HIM.search(written) is None


def confirmed_by(rows: Sequence[Row], status: NewsStatus) -> Literal["official", "media", "list"] | None:
    """What confirms a CONFIRMED item (pure; UX, 25-dic-2026: the web was working it out from the sources it could see): an official source
    first - it needs nobody else -, then the official matchday list of the match (``Row.listed``), then the outlets that agree. IA-631: the
    statement of the player's own club is one («siempre va a ser oficial», the owner, 15-dic-2026), and it read «two outlets»."""
    if status != "CONFIRMED":
        return None
    if any(r.official or r.tier == "official" for r in rows):
        return "official"
    return "list" if any(r.listed for r in rows) else "media"


def _person(row: Row) -> str | None:
    """Whom an item of the reader of the news is about, when his name can be read: not «คาร์ลอส เนโต้» (IA-596), whose claim says «Carlos Neto»."""
    return row.person if row.news_type in NEWS_TYPES and row.person and OTHER_ALPHABET.search(row.person) is None else None


def _of_the_squad(row: Row) -> bool:
    """IA-601: a fact on who plays that names nobody and says nobody is out - «Arsenal no tiene jugadores sancionados», «Al Khor tiene la plantilla
    completa» -: news of the line-up. As the kind its page was read for, its label said the opposite: «Disponible tras su sanción», «Recuperado»."""
    return row.kind in ("injury", "suspension", "doubtful") and not row.player and not row.unread and row.assertion not in ("out", "doubtful")


def _card(stories: Sequence[Story], status: NewsStatus, teams: Mapping[int, NewsTeam], men: dict[str, int] | None = None) -> NewsItem:
    ordered = sorted(stories, key=lambda s: (s.newest.when, s.newest.id), reverse=True)
    lead = ordered[0].newest
    rows = [r for s in ordered for r in s.chosen]
    published = max((r.published_at for r in rows if r.published_at is not None), default=None)
    relevance = min((relevance_of(s.newest.kind, s.newest.player, s.newest.level) for s in ordered), key=RELEVANCE_ORDER.index)
    player = next((s.newest.player for s in ordered if s.newest.player), None)
    own = status != "CONTRADICTORY"  # a headline of one side would take that side
    key = f"n{min(r.id for s in ordered for r in s.rows)}"
    if men is not None and (man := next((r.man for s in ordered for r in s.rows if r.man is not None), None)) is not None:
        men[key] = man
    return NewsItem(
        id=key,
        kind="lineup" if _of_the_squad(lead) else cast(NewsKind, lead.kind if lead.kind in KINDS else "other"),
        status=status, confirmed_by=confirmed_by(rows, status), relevance=relevance,
        team=teams.get(lead.team_id) if lead.team_id is not None else None,
        news_type=cast(NewsType, lead.news_type) if lead.news_type in NEWS_TYPES else None,
        player=player, person=_person(lead), claims=[s.claim() for s in ordered],
        published_at=published, published_day_only=day_only(published), seen_at=max(r.seen for r in rows),
        headline_es=lead.headline_es if own else None, headline_en=lead.headline_en if own else None)


def _order(item: NewsItem) -> tuple[int, int, float, str]:
    moment = item.published_at or item.seen_at
    return STATUS_ORDER.index(item.status), RELEVANCE_ORDER.index(item.relevance), -moment.timestamp(), item.id


def one_man(rows: Sequence[Row]) -> list[Row]:
    """IA-601: the items of one match with each man called one way, and what two outlets say of him as one story, however each writes him («Jørgen» and
    «Jorgen Strand Larsen», «Murillo» and «Murillo Santiago Costa dos Santos»): who he is comes from the two squads (``fbi.ai.one_man``), as in the
    statuses. An item whose man nobody knows stays as it was. Pure."""
    about = [r for r in rows if r.kind in AVAILABILITY and r.news_type is None and (r.player or r.man is not None)]
    men = men_of((r.id, r.team_id, alias_key(r.player or ""), r.man) for r in about)
    written: dict[tuple[int | None, int], list[str]] = defaultdict(list)
    for r in sorted(about, key=lambda r: (r.when, r.id), reverse=True):
        if r.id in men and r.player:
            written[(r.team_id, men[r.id])].append(r.player)
    names = {key: one_name(ways) for key, ways in written.items()}
    return [r if r.id not in men else
            replace(r, player=names.get((r.team_id, men[r.id])), story_key=f"man:{r.team_id}:{men[r.id]}:{r.kind}:{r.assertion}") for r in rows]


def _same_news(a: Story, b: Story) -> bool:
    """Whether two stories that say nothing of one player tell the same thing in other words: of one side and one kind, by one speaker, and with the same
    said (``claim_text.says_the_same``)."""
    x, y = a.newest, b.newest
    if (x.team_id, x.kind, x.news_type) != (y.team_id, y.kind, y.news_type) or "CONTRADICTORY" in (a.status, b.status):
        return False
    if x.person and y.person and not names_compatible([x.person], [y.person]):
        return False
    return claim_text.says_the_same(x.claim, y.claim)


def told_once(stories: Sequence[Story]) -> list[Story]:
    """The stories with the ones that tell the same thing made one (pure; IA-601): the same words of a coach read in two outlets were two cards, one
    under the other. The one that stays has the firmer status and every outlet that carries it, and tells it with the sentence that names more people
    («Mark Kitching y Ollie Banks volverán…», not «Ollie Banks volverá…»). Who plays is told by player (``one_man``)."""
    out: list[Story] = []
    for story in stories:
        lead = story.newest
        same = None if lead.kind in AVAILABILITY and lead.player else next(
            (i for i, s in enumerate(out) if not (s.newest.kind in AVAILABILITY and s.newest.player) and _same_news(s, story)), None)
        if same is None:
            out.append(story)
        else:
            both = Story(out[same].rows + story.rows)
            out[same] = replace(both, told_by=max(both.chosen, key=lambda r: (len(claim_text.names_in(r.claim)), r.when, r.id)).id)
    return out


def somebody_misses(stories: Sequence[Story]) -> list[Story]:
    """The stories without the ones that say nobody is missing and tell a reader nothing (pure; IA-627). On the front page of Noticias, 28 Dec 2026: under
    the three absences of Arouca, «Previsión sin lesiones ni sanciones en el Arouca»; and, of two teams of the second division of Saudi Arabia, «Rumor · Al
    Jandal tiene su nómina completa», from a site of forecasts nobody knows. What another story of the same team denies goes, and so does what no outlet
    of the directory says, unless it is what its coach said. What the club or the league says stays."""
    missing = {(s.newest.team_id, "suspended" if s.newest.kind == "suspension" else "injured") for s in stories
               if s.newest.assertion in ("out", "doubtful") and s.status in ("CONFIRMED", "PROBABLE")}
    kept: list[Story] = []
    for story in stories:
        lead, tiers = story.newest, {r.tier for r in story.chosen}
        of_the_team = lead.news_type is None and lead.assertion not in ("out", "doubtful") and (not lead.player or claim_text.whole_squad(lead.claim))
        nobody = claim_text.nobody_misses(claim_text.tidy(lead.claim, info=True) or "") if of_the_team and not tiers & OFFICIAL_OUTLETS else frozenset()
        unknown = not tiers & OUTLETS and story.status != "CONFIRMED" and not claim_text.a_man_says(lead.claim)
        if nobody and (unknown or any((lead.team_id, of) in missing for of in nobody)):
            continue
        kept.append(story)
    return kept


def cards(rows: Iterable[Row], teams: Mapping[int, NewsTeam], men: dict[str, int] | None = None) -> list[NewsItem]:
    """The cards of one match's items (pure), in the order of section 27. In ``men``, when it is given, who each card's player is (``Row.man``): no reader is told an id,
    and the picks of a match ask for it (``fbi.picks.ideas.sheet``)."""
    by_story: dict[str, list[Row]] = defaultdict(list)
    for r in one_man(list(rows)):
        by_story[r.story_key].append(r)
    stories = somebody_misses(told_once([Story(tuple(items)) for items in by_story.values()]))
    out: list[NewsItem] = []
    against: dict[tuple[int | None, str], list[Story]] = defaultdict(list)
    for story in stories:
        lead = story.newest
        if story.status == "CONTRADICTORY" and name_key(lead.player):
            against[(lead.team_id, name_key(lead.player))].append(story)
        else:
            out.append(_card([story], story.status, teams, men))
    for group in against.values():
        out.append(_card(group, "CONTRADICTORY", teams, men))
    return sorted(out, key=_order)


# ── Home's summary (plan de Inicio, 3.3) ─────────────────────────────────────────────────────────────────────────────



def outlet_key(source: NewsSource) -> str:
    """The outlet behind a source, so two pages of one site - or its subdomains, or two papers of one house (IA-595) - are one outlet: who publishes
    the address (``fbi.ai.outlet_sources.publisher_of``: ``es.marca.com`` is ``marca.com``'s), else the name the search gave."""
    host = source.name.lower()
    if source.url and URL.match(source.url):
        host = re.sub(r"^https?://", "", source.url).split("/", 1)[0].split(":", 1)[0].lower()
    return publisher_of(host) or host


def digest(items: Sequence[TodayNewsItem], limit: int) -> list[TodayNewsItem]:
    """Home's summary of the news of several matches (pure), at most ``limit``: confirmed first, then probable, each the most
    relevant and the newest first; at most two from one match; and, only if there is room left, one rumour (never one of low
    relevance) - the web labels it «Rumor».

    IA-631: «confirmed» is the one of the match's own page, decided once (``fbi.ai.evidence``). Home and the front page had a rule of
    their own from before that ladder - an official source or two outlets IN SIGHT -, and of the 52 confirmed items of 28-dic-2026 it
    called 28 «Probable»: 25 were a club's own statement."""
    shaped = [i for i in items if i.item.status in HOME_STATUSES]

    def rank(i: TodayNewsItem) -> tuple[int, int, float, int, str]:
        moment = i.item.published_at or i.item.seen_at
        return (STATUS_ORDER.index(i.item.status), RELEVANCE_ORDER.index(i.item.relevance), -moment.timestamp(),
                i.match.fixture_id, i.item.id)

    ordered = sorted(shaped, key=rank)
    firm = [i for i in ordered if i.item.status != "RUMOR"]
    rumors = [i for i in ordered if i.item.status == "RUMOR" and i.item.relevance != "low"]
    chosen: list[TodayNewsItem] = []
    per_match: dict[int, int] = defaultdict(int)
    for i in firm:
        if len(chosen) == limit:
            break
        if per_match[i.match.fixture_id] < PER_MATCH_MAX:
            per_match[i.match.fixture_id] += 1
            chosen.append(i)
    for i in rumors[:RUMORS_MAX]:
        if len(chosen) < limit and per_match[i.match.fixture_id] < PER_MATCH_MAX:
            chosen.append(i)
    return chosen


def counts(items: Sequence[NewsItem]) -> dict[NewsStatus, int]:
    found: dict[NewsStatus, int] = dict.fromkeys(STATUS_ORDER, 0)
    for item in items:
        found[item.status] += 1
    return found


def users_may_see() -> bool:
    return user_switch(USERS_SWITCH, default=True)


# ── the database ─────────────────────────────────────────────────────────────────────────────────────────────────────

FIXTURE_SQL = """
SELECT f.id, f.kickoff_at, f.status_group, f.home_team_id, th.name AS home_name, f.away_team_id, ta.name AS away_name
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.id = %(f)s
"""

EVIDENCE_SQL = f"""
SELECT x.*, tes.headline AS headline_es, ten.headline AS headline_en, ten.claim AS claim_en FROM (
  SELECT e.id, e.fixture_id, e.team_id, e.kind, e.claim, e.source_name, e.source_url, e.source_tier, e.published_at,
         e.retrieved_at, e.last_seen_at, e.story_key, e.status, e.status_reason, e.content_hash,
         e.attributes->>'assertion' AS assertion, e.attributes->>'player_name' AS player, e.attributes->>'result_title' AS title,
         e.attributes->>'news_type' AS news_type, e.attributes->>'news_level' AS news_level,
         e.attributes->>'speaker' AS speaker, e.attributes->>'person' AS person, e.attributes->>'squad_player_id' AS told,
         row_number() OVER (PARTITION BY e.fixture_id ORDER BY e.retrieved_at DESC, e.id DESC) AS n
    FROM ai.evidence e
   WHERE e.fixture_id = ANY(%(fixtures)s) AND e.origin = 'web' AND e.retrieved_at <= %(at)s
     AND (e.subject_type IS NULL OR %(typed)s) AND {STANDS_SQL}
) x
LEFT JOIN LATERAL (SELECT t.headline FROM ai.evidence_translations t
                    WHERE t.evidence_id = x.id AND t.content_hash = x.content_hash AND t.lang = 'es'
                      AND t.headline IS NOT NULL AND %(translated)s
                    ORDER BY t.created_at DESC, t.id DESC LIMIT 1) tes ON true
LEFT JOIN LATERAL (SELECT t.headline, t.claim FROM ai.evidence_translations t
                    WHERE t.evidence_id = x.id AND t.content_hash = x.content_hash AND t.lang = 'en' AND %(translated)s
                    ORDER BY t.created_at DESC, t.id DESC LIMIT 1) ten ON true
WHERE x.n <= %(limit)s
"""
"""Only the web's items of the matches asked for (the data provider's reports and the owner's notes stay out), as of a moment -
and the claims of research v2 (``subject_type``) only while it is ``on`` (``fbi.ai.gates.typed_visible``, the IA plan's phase 2): in
``off`` and ``shadow`` they are written for the comparison and no reader sees them."""

FOLLOWED_MATCHES_SQL = """
SELECT f.id, f.kickoff_at, f.status_group, f.home_team_id, th.name AS home_name, th.logo_url AS home_logo,
       f.away_team_id, ta.name AS away_name, ta.logo_url AS away_logo,
       c.id AS competition_id, c.name AS competition, c.country AS competition_country
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
   AND f.status_group IN ('scheduled', 'live')
   AND (c.id = ANY(%(leagues)s) OR f.home_team_id = ANY(%(teams)s) OR f.away_team_id = ANY(%(teams)s))
 ORDER BY f.kickoff_at, f.id
"""
"""The reader's matches not yet over (plan UX, B2): their leagues and teams, as ids - the suggested ones while they chose none."""


SEARCH_SQL = """
SELECT (SELECT max(u.at) FROM ai.usage u
         WHERE u.fixture_id = %(f)s AND u.purpose = 'web_search' AND u.status = 'ok' AND u.at <= %(at)s) AS paid_at,
       (SELECT count(*) FROM ai.usage u
         WHERE u.fixture_id = %(f)s AND u.purpose = 'web_search' AND u.status = 'ok' AND u.at <= %(at)s) AS searches,
       (SELECT max(p.finished_at) FROM ai.fixture_passes p
         WHERE p.fixture_id = %(f)s AND p.finished_at <= %(at)s
           AND (COALESCE((p.counts->>'web_asked')::int, 0) > 0 OR COALESCE((p.counts->>'web_searches')::int, 0) > 0)) AS pass_at,
       (SELECT sum((p.counts->>'web_read')::int) FROM ai.fixture_passes p
         WHERE p.fixture_id = %(f)s AND p.finished_at <= %(at)s AND p.counts ? 'web_read') AS sources_read,
       (SELECT count(*) FROM ai.fixture_passes p
         WHERE p.fixture_id = %(f)s AND p.finished_at <= %(at)s AND COALESCE((p.counts->>'web_searches')::int, 0) > 0
           AND NOT p.counts ? 'web_read') AS untracked
"""
"""What the cycle recorded about searching one match, as of a moment (IA-016): the searches paid for it (``ai.usage``, one row per search,
with the match), the newest pass that read the web - a search paid now, or answered by the cache (``web_asked``) - and the pages read
(``web_read``), with the passes that searched before that count existed (``untracked``: then the number of pages is not known)."""


def search_state(row: Mapping[str, Any] | None) -> NewsSearch:
    """Whether the match was searched, from ``SEARCH_SQL``'s row (pure). Searched when a search was paid for it or a pass read the web; the
    newest of the two is the last search. The pages read are said only when every pass that searched counted them."""
    if row is None:
        return NewsSearch(searched="unknown")
    moments = [m for m in (row.get("paid_at"), row.get("pass_at")) if m is not None]
    searches = int(row.get("searches") or 0)
    if not moments:
        return NewsSearch(searched="no", searches=searches, sources_read=0)
    read = row.get("sources_read")
    known = None if read is None or int(row.get("untracked") or 0) else int(read)
    return NewsSearch(searched="yes", last_searched_at=max(moments), searches=searches, sources_read=known)


def _search(conn: Conn, fixture_id: int, at: datetime) -> NewsSearch:
    """The match's search state; ``unknown`` when the record cannot be read (in a savepoint: a failure here never breaks the news)."""
    try:
        with conn.transaction():
            return search_state(fetch_one(conn, SEARCH_SQL, {"f": fixture_id, "at": at}))
    except psycopg.Error:
        return NewsSearch(searched="unknown")


def match_search(conn: Conn, fixture_id: int, at: datetime) -> NewsSearch:
    """The match's search state for another reader of it (C-06 1.1, ``news_v2``): the same answer as ``/matches/{id}/news``."""
    return _search(conn, fixture_id, at)


PLAN_OF: Final[dict[str, str]] = {
    "day_not_open": "scheduled", "first_pending": "scheduled", "covered_not_searched": "scheduled", "not_covered": "outside_coverage",
    "exa_spent": "budget", "near_budget": "budget", "no_market": "no_market", "not_tracked": "not_tracked", "kicked_off": "kicked_off"}
"""IA-263: the owner's diagnosis (``fbi.api.services.news_diagnosis``) told to a reader in one word: «not searched yet» was always said
as «we search on the day of the match», also for the matches that day's coverage leaves out (54 % of the followed matches of 30 Nov -
2 Dec, measured on 3 Dec), which then never were."""


def _with_plan(conn: Conn, fixture_id: int, at: datetime, search: NewsSearch) -> NewsSearch:
    """The search state with why a match not searched is not (``plan``); unchanged when that cannot be read (a failure here never breaks
    the news)."""
    from fbi.api.services import news_diagnosis  # lazy: it reads this module

    try:
        with conn.transaction():
            v = news_diagnosis.diagnosis(conn, fixture_id, at=at).data
    except (psycopg.Error, ApiError, ValueError) as exc:
        log.warning("news.plan_unreadable", fixture_id=fixture_id, error=type(exc).__name__)
        return search
    if v is None:
        return search
    plan = PLAN_OF.get(v.verdict.code)
    planned = v.verdict.next_at if plan == "scheduled" else None
    return search.model_copy(update={"plan": plan, "planned_from": planned})


def empty_reason(search: NewsSearch) -> str:
    """What an empty answer says (pure): not searched yet is not the same as nothing found."""
    if search.searched == "no":
        return "This match has not been searched for news yet."
    if search.searched == "yes":
        return "The web was searched for this match and no relevant news was found."
    return "No news relevant to this match."


def _teams(f: Mapping[str, Any]) -> dict[int, NewsTeam]:
    return {int(f["home_team_id"]): NewsTeam(id=int(f["home_team_id"]), name=f["home_name"], side="home"),
            int(f["away_team_id"]): NewsTeam(id=int(f["away_team_id"]), name=f["away_name"], side="away")}


def translations_shown() -> bool:
    """The items' own headlines and English summaries (A11) reach readers only while the narrative is on."""
    return narrative_mode() == "on"


def by_the_squad(row: Row, known: absence_word.Known) -> Row:
    """IA-655: an item once the official squads of its match are in. What it says of who plays and the squad has answered is outdated - a doubt, who was expected to start,
    what the coach did not know yet -, and so is what the squad denies; that a man it does not name is out, or that one it names is back, stays as it was. Aston Villa -
    Liverpool, 30 Dec 2026: «En duda: van Dijk, Gravenberch, Gakpo» with the match under way and the three out of the squad on the next tab. Pure."""
    side = known.teams.get(row.team_id or 0)
    if row.news_type is not None:
        holds = row.news_type != "statement" or not absence_word.answered(row.claim, side, known=known)
    else:
        said = row.assertion if row.status in ("CONFIRMED", "PROBABLE") else None
        holds = row.kind not in AVAILABILITY or absence_word.agrees(said, row.man, row.player, side, known=known, listed={})
    return row if holds else replace(row, status="OUTDATED")


def _read(conn: Conn, fixtures: Sequence[int], at: datetime, *, news: bool = False) -> dict[int, list[Row]]:
    """The web's items of each match. ``news`` (IA-555): with what the reader of the news wrote (``Row.news_type``) - the match's own
    Noticias tab asks for it, by the owner's yes of 25 Dec 2026. Inicio, the feed and the page of the analysis do not, until the web
    has a place and an order for a statement beside an absence: there a confirmed statement would be told before a probable absence.
    IA-655: with the official squads in, what they have answered comes as outdated, wherever the news are read."""
    found: dict[int, list[Row]] = defaultdict(list)
    if not fixtures:
        return found
    translated = translations_shown()
    for r in fetch_all(conn, EVIDENCE_SQL, {"fixtures": list(fixtures), "at": at, "limit": MAX_READ,
                                            "translated": translated, "typed": typed_visible(conn)}):
        row = _row(r, translated=translated)
        if (news or row.news_type is None) and is_news(row) and why(r["status_reason"]) != OF_THE_RIVAL:  # IA-646: of a team it never was of
            found[int(r["fixture_id"])].append(row)
    for fid, known in absence_word.squads_of(conn, found, at=at).items():
        found[fid] = [by_the_squad(row, known) for row in found[fid]]
    return found


def stored_items(conn: Conn, fixture_id: int, *, at: datetime, news: bool = False) -> list[Row]:
    """The web's items of one match exactly as its news read them (``EVIDENCE_SQL``): what the owner's diagnosis (IA-019) counts by status
    (``news=True``: the match's tab carries what the reader of the news wrote) and what the page of the analysis cites (without it)."""
    return _read(conn, [fixture_id], at, news=news).get(fixture_id, [])


CARRIED_PER_TEAM: Final = 6
"""The most absences of an earlier match told of each team: the players it names most first."""
CARRIED_SECONDS: Final = 300
MONTHS: Final = (("enero", "January"), ("febrero", "February"), ("marzo", "March"), ("abril", "April"), ("mayo", "May"), ("junio", "June"),
                 ("julio", "July"), ("agosto", "August"), ("septiembre", "September"), ("octubre", "October"), ("noviembre", "November"),
                 ("diciembre", "December"))


def carried_text(day: date, kind: str, missed: int) -> tuple[str, str]:
    """What is said under the name, in Spanish and in English (IA-572; the owner approved it on 26 Dec 2026): when he was told out, the
    squads since that did not name him, and that nothing new is known. Never «es baja»: one in five is back, three in ten of the ones
    the team was naming (``fbi.ai.team_bank``). Pure."""
    es, en = MONTHS[day.month - 1]
    injured = kind == "injury"
    was = f"Fue baja{' por lesión' if injured else ''} el {day.day} de {es}."
    was_en = f"Out{' injured' if injured else ''} on {day.day} {en}."
    if not missed:
        return f"{was} Desde entonces no hay noticia nueva sobre su estado.", f"{was_en} No new word since."
    lists = "la única convocatoria conocida" if missed == 1 else f"ninguna de las {missed} convocatorias conocidas"
    squads = "the team's only known matchday squad" if missed == 1 else f"any of the team's {missed} known matchday squads"
    return (f"{was} Desde entonces no figura en {lists} de su equipo y no hay noticia nueva sobre su estado.",
            f"{was_en} Not in {squads} since, and no new word.")


@shared(CARRIED_SECONDS)
def _carried(conn: Conn, fixture_id: int, teams: tuple[tuple[int, str, str], ...]) -> list[CarriedAbsence]:
    """The absences of an earlier match with no news since, of the two teams of a match not started yet (``teams``: id, name, side)."""
    moment = now()
    out: list[CarriedAbsence] = []
    got = team_bank.read(conn, [t for t, _, _ in teams], at=moment)
    told_in: dict[int, list[Row]] = {}
    for team, name, side in teams:
        if all(m.fixture_id != fixture_id for m in got.matches.get(team, ())):
            continue  # further ahead than the bank looks: it carries nothing to that match yet
        rivals = {m.fixture_id: m.rival for m in got.matches[team]}
        for e in team_bank.unheard(got, team, fixture_id, at=moment)[:CARRIED_PER_TEAM]:
            if e.fixture_id not in told_in:
                told_in[e.fixture_id] = stored_items(conn, e.fixture_id, at=moment)
            day, kind = e.told_at.astimezone(DAY_TZ).date(), "injury" if "injury" in e.kinds else "doubtful"
            es, en = carried_text(day, kind, e.missed)
            out.append(CarriedAbsence(
                team=NewsTeam(id=team, name=name, side=cast(Literal["home", "away"], side)), player=e.name, kind=cast(Literal["injury", "doubtful"], kind),
                last_word_on=day, rival=rivals.get(e.fixture_id, ""), missed_squads=e.missed,
                sources=_sources([r for r in told_in[e.fixture_id] if r.id in e.evidence]), text_es=es, text_en=en))
    return out


def carried_absences(conn: Conn, fixture: Mapping[str, Any]) -> list[CarriedAbsence] | None:
    """What ``MatchNews.carried`` says: None while the switch is off, once the match has started - its own line-ups speak then - or when it
    cannot be read (in a savepoint: a failure here never breaks the news)."""
    if not news_carried_on() or fixture["status_group"] != "scheduled" or fixture["kickoff_at"] <= now():
        return None
    teams = tuple((t.id, t.name, t.side) for t in _teams(fixture).values())
    try:
        with conn.transaction():
            return _carried(conn, int(fixture["id"]), teams)
    except psycopg.Error as exc:
        log.warning("news.carried_unreadable", fixture_id=int(fixture["id"]), error=type(exc).__name__)
        return None


def match_news(conn: Conn, fixture_id: int, *, at: datetime | None = None, men: dict[str, int] | None = None) -> Envelope[MatchNews | None]:
    fixture = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fixture is None:
        raise ApiError(404, "not_found", "no such fixture")
    if not users_may_see():
        return unavailable(None, "The news are not shown to users at the moment.")
    moment = at or now()
    items = cards(_read(conn, [fixture_id], moment, news=True).get(fixture_id, []), _teams(fixture), men)
    search = _search(conn, fixture_id, moment)
    if search.searched == "no":
        search = _with_plan(conn, fixture_id, moment, search)
    body = MatchNews(fixture_id=fixture_id, items=items, counts=counts(items), search=search, carried=carried_absences(conn, fixture))
    if not items:
        return unavailable(body, empty_reason(search), status=DataStatus.EMPTY, count=0)
    return ok(body, count=len(items), data_as_of=max(i.seen_at for i in items))


@shared(120, stale=STALE_DAY)
def news_for(conn: Conn, follows: Follows, *, at: datetime | None = None) -> Envelope[TodayNews | None]:
    """Home's «Noticias» as a summary (plan UX, B2; plan de Inicio, 3.3): the best few confirmed or probable news - and, with
    room left, one rumour - of the matches of the leagues and teams ``follows`` names, not yet over, each match saying why it
    is theirs: three for the general layer (``follows.suggested``, the same for everyone), two for the reader's own («Para ti»).
    Kept two minutes per set of favourites; the items are the same for every reader who sees them."""
    if not users_may_see():
        return unavailable(None, "The news are not shown to users at the moment.")
    moment = at or now()
    fixtures = fetch_all(conn, FOLLOWED_MATCHES_SQL, {"since": moment - TODAY_BEFORE, "until": moment + TODAY_AFTER,
                                                      "leagues": list(follows.leagues), "teams": list(follows.teams)})
    rows = _read(conn, [int(f["id"]) for f in fixtures], moment)
    items: list[TodayNewsItem] = []
    for f in fixtures:
        fid = int(f["id"])
        if fid not in rows:
            continue
        reason = follow_reason((int(f["home_team_id"]), str(f["home_name"])), (int(f["away_team_id"]), str(f["away_name"])),
                               (int(f["competition_id"]), str(f["competition"])), follows)
        match = TodayNewsMatch(fixture_id=fid, kickoff_at=f["kickoff_at"], status_group=str(f["status_group"]),
                               home=f["home_name"], away=f["away_name"], competition=f["competition"], competition_country=f["competition_country"],
                               home_id=int(f["home_team_id"]), away_id=int(f["away_team_id"]),
                               home_logo=f.get("home_logo"), away_logo=f.get("away_logo"), followed=reason)
        shown = [c for c in cards(rows[fid], _teams(f)) if c.status in HOME_STATUSES][:TODAY_PER_MATCH]
        items.extend(TodayNewsItem(match=match, item=c) for c in shown)
    body = TodayNews(items=digest(items, GENERAL_NEWS_MAX if follows.suggested else OWN_NEWS_MAX),
                     suggested=follows.suggested)
    if not body.items:
        return unavailable(body, "No confirmed or probable news of the reader's matches.", status=DataStatus.EMPTY,
                           count=0)
    return ok(body, count=len(body.items), data_as_of=max(i.item.seen_at for i in body.items))


# ── /news: the Noticias section (plan maestro UX/UI 2026, decision 2; BE-040) ────────────────────────────────────────

FEED_BEFORE: Final = timedelta(hours=3)
FEED_AFTER: Final = timedelta(hours=72)
FEED_MATCHES: Final = 300
FEED_STATUSES: Final[tuple[FeedStatus, ...]] = ("CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR")
DAY_TZ: Final = ZoneInfo("America/Bogota")

FEED_MATCHES_SQL = """
SELECT f.id, f.kickoff_at, f.status_group, f.home_team_id, th.name AS home_name, th.logo_url AS home_logo,
       f.away_team_id, ta.name AS away_name, ta.logo_url AS away_logo,
       c.id AS competition_id, c.name AS competition, c.country AS competition_country, c.provider_league_id, c.tier
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
   AND f.status_group IN ('scheduled', 'live')
   AND EXISTS (SELECT 1 FROM ai.evidence e WHERE e.fixture_id = f.id AND e.origin = 'web'
                  AND (e.subject_type IS NULL OR %(typed)s) AND NOT (e.attributes ? 'news_type'))
 ORDER BY f.kickoff_at, f.id
 LIMIT %(limit)s
"""
"""The followed competitions' matches not yet over that have any item of the web, from three hours ago to 72 hours ahead."""


@shared(120)
def _feed_items(conn: Conn, *, at: datetime) -> list[tuple[Mapping[str, Any], NewsItem]]:
    """Every listed item with its match's row, newest first. The same for every reader; kept two minutes."""
    fixtures = fetch_all(conn, FEED_MATCHES_SQL, {"since": at - FEED_BEFORE, "until": at + FEED_AFTER,
                                                  "limit": FEED_MATCHES, "typed": typed_visible(conn)})
    rows = _read(conn, [int(f["id"]) for f in fixtures], at)
    found: list[tuple[Mapping[str, Any], NewsItem]] = []
    for f in fixtures:
        for card in cards(rows.get(int(f["id"]), []), _teams(f)):
            if card.status in FEED_STATUSES:
                found.append((f, card))
    found.sort(key=lambda pair: (-(pair[1].published_at or pair[1].seen_at).timestamp(), pair[1].id))
    return found


def _match_order(f: Mapping[str, Any], match: TodayNewsMatch, follows: Follows) -> tuple[int, date, int, int, str, datetime, int]:
    """Where a match goes in the page by match (UX-509): the reader's own teams first, then their leagues; then by day and, in a day, the
    leagues in Partidos' order (``priority_group``, then their division), each one's matches by the hour. The suggested leagues of a reader
    who chose none are not theirs."""
    mine = 2 if match.followed is None or follows.suggested else 0 if match.followed.kind == "team" else 1
    return (mine, match.kickoff_at.astimezone(DAY_TZ).date(), group_of(f["provider_league_id"]), int(f["tier"] or 99),
            f"{match.competition} {f['competition_id']}", match.kickoff_at, match.fixture_id)


def feed(conn: Conn, follows: Follows, *, mine: bool = False, status: FeedStatus | None = None, kind: str | None = None,
         team: int | None = None, by: FeedBy = "item", limit: int = 20, offset: int = 0,
         at: datetime | None = None) -> Envelope[NewsFeed | None]:
    """The Noticias section: the items of the matches not yet over, newest first, with the filters of the page - the reader's
    own matches (``mine``), a status, a kind, a team. ``by=match`` pages over the matches instead (UX-509): each with every item of
    its own, so a page never says «1 baja» of a team that has eight. Read only: nothing is searched and nothing of PrediGol
    Intelligence changes. ``not_available`` while the owner keeps the news from readers (FBI_NEWS_USERS=0)."""
    if not users_may_see():
        return unavailable(None, "The news are not shown to users at the moment.")
    moment = at or now()
    listed: list[tuple[TodayNewsMatch, NewsItem]] = []
    order: dict[int, tuple[int, date, int, int, str, datetime, int]] = {}
    for f, card in _feed_items(conn, at=moment.replace(second=0, microsecond=0)):
        reason = follow_reason((int(f["home_team_id"]), str(f["home_name"])), (int(f["away_team_id"]), str(f["away_name"])),
                               (int(f["competition_id"]), str(f["competition"])), follows)
        if mine and reason is None:
            continue
        if kind is not None and card.kind != kind:
            continue
        if team is not None and team not in (int(f["home_team_id"]), int(f["away_team_id"])):
            continue
        match = TodayNewsMatch(fixture_id=int(f["id"]), kickoff_at=f["kickoff_at"], status_group=str(f["status_group"]),
                               home=f["home_name"], away=f["away_name"], competition=f["competition"],
                               competition_country=f["competition_country"], home_id=int(f["home_team_id"]),
                               away_id=int(f["away_team_id"]), home_logo=f.get("home_logo"), away_logo=f.get("away_logo"),
                               followed=reason)
        order.setdefault(match.fixture_id, _match_order(f, match, follows))
        listed.append((match, card))
    by_status: dict[FeedStatus, int] = dict.fromkeys(FEED_STATUSES, 0)
    for _, card in listed:
        by_status[cast(FeedStatus, card.status)] += 1
    shown = [pair for pair in listed if status is None or pair[1].status == status]
    matches: dict[int, list[tuple[TodayNewsMatch, NewsItem]]] = defaultdict(list)
    for pair in shown:
        matches[pair[0].fixture_id].append(pair)
    if by == "match":
        ids = sorted(matches, key=lambda i: order[i])
        page = [pair for i in ids[offset:offset + limit] for pair in matches[i]]
        length = len(ids)
    else:
        page = shown[offset:offset + limit]
        length = len(shown)
    body = NewsFeed(items=[TodayNewsItem(match=m, item=c) for m, c in page], total=len(shown), matches=len(matches),
                    counts=by_status, next_offset=offset + limit if offset + limit < length else None,
                    suggested=follows.suggested if mine or by == "match" else False)
    if not shown:
        return unavailable(body, "No news of the matches not yet over.", status=DataStatus.EMPTY, count=0)
    return ok(body, count=len(page), data_as_of=max((c.seen_at for _, c in page), default=None))
