"""The news of a match for the reader (plan UX, A10; section 27): what PrediGol Intelligence already found and verified outside
the numbers, as cards - PrediGol's own summary, the source and its standing, the time, the relevance for the match, the status
the server decided and the link to the original. Never an article's text, title or picture."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import COMPETITION_COUNTRY, Contract
from fbi.api.contracts.today import FollowReason

NewsStatus = Literal["CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR", "OUTDATED"]
NewsKind = Literal["injury", "suspension", "doubtful", "lineup", "coach", "news", "transfer", "motivation", "weather",
                   "travel", "schedule", "other"]
Assertion = Literal["out", "doubtful", "available", "starts", "info"]
NewsType = Literal["statement", "coach", "rotation", "discipline", "schedule", "transfer", "institutional", "stakes", "opinion", "other"]
"""The types of ``news-items-v1`` (``fbi.ai.news_reader.TYPES``, IA-555): a test holds the two lists together."""
Tier = Literal["official", "competition", "club", "provider", "journalist", "media", "aggregator", "social", "unknown"]


class NewsTeam(Contract):
    id: int
    name: str
    side: Literal["home", "away"]


class NewsSource(Contract):
    name: str = Field(description="The outlet as the search named it (often its address, without www.).")
    tier: Tier = Field(description="Its standing, as PrediGol Intelligence classifies sources: official, competition, club, "
                                   "provider, journalist, media, aggregator, social or unknown (the web says it in words).")
    url: str | None = Field(description="The original page, to open in a new tab. Null: the source has no public page.")
    published_at: datetime | None = Field(description="When the source published it, as it said; null when it did not say.")
    published_day_only: bool = Field(description="True: the source gave only the day (the time reads 00:00 UTC) - say the "
                                                 "day, never an hour.")


class NewsClaim(Contract):
    text: str | None = Field(description="PrediGol's own one-sentence summary of what the source asserts, in Spanish - never "
                                         "the article's words or title. Null when the stored summary does not read as "
                                         "Spanish or repeats the source's title: the web words it from kind, assertion, "
                                         "player and team.")
    lang: Literal["es"] = Field(description="The language of text: Spanish (the English is text_en).")
    text_en: str | None = Field(default=None, description=(
        "The same summary in English (plan UX, A11), written with the readers' narrative and checked against the Spanish - its "
        "numbers, no title, no link. Null when there is none, or while the owner keeps the narrative off: the English page then "
        "shows the Spanish, labelled."))
    assertion: Assertion = Field(description="What it asserts about who plays: out, doubtful, available, starts, or info.")
    sources: list[NewsSource] = Field(description="Where it was read, newest first (at most four).")


class NewsItem(Contract):
    id: str = Field(description="Stable within the match: changes only if the item itself changes.")
    kind: NewsKind
    news_type: NewsType | None = Field(default=None, description=(
        "UX-496: what kind of news it is when the reader of the news wrote it (IA-555) - a statement of a coach, a change on the bench, a "
        "signing or a contract. Null: an item about who plays, which kind and assertion already say. The web names the item by it and gives "
        "it its own section, after who plays."))
    status: NewsStatus = Field(description="Decided by the server from the sources, never by a model: CONFIRMED (an "
                                           "official source with a date, the confirmed line-up, two independent media - or, "
                                           "for an absence, the official matchday list that does not name the player), "
                                           "PROBABLE (one outlet or journalist; for who plays, IA-554: any source whose measured "
                                           "record has not failed - a good record or none yet), CONTRADICTORY (sources of "
                                           "comparable standing disagree), RUMOR (only aggregators, social posts or unknown "
                                           "sites; for who plays: only sources whose measured record fails - 20 or more "
                                           "judged against the official matchday lists of 30 days, under 80 % held - and "
                                           "social posts) or OUTDATED (superseded, too old for the match, or the absence of "
                                           "a player the official matchday list names).")
    confirmed_by: Literal["official", "media", "list"] | None = Field(default=None, description=(
        "UX, 25-dic-2026 (IA-589): only of a CONFIRMED item, what confirms it - official: an official source with a date (the club, the "
        "competition) or the confirmed line-up; list: the official matchday list of the match, which does not name the player; media: two "
        "independent outlets or more. Null for every other status."))
    relevance: Literal["high", "medium", "low"] = Field(description=(
        "For this match, from what the item is about: high - who plays or does not (an absence, a doubt, a return or a "
        "line-up, of a named player or the team's eleven); medium - the same without naming a player, or the coach; low - "
        "the rest of the context."))
    team: NewsTeam | None
    player: str | None = Field(description="The player as the source wrote him; null for the team as a whole.")
    person: str | None = Field(default=None, description=(
        "UX-496: with news_type, who speaks (a statement) or whom the news is about (a change on the bench, a signing), as the reader of "
        "the news wrote the name. Null when it names nobody, and for an item about who plays (see player)."))
    claims: list[NewsClaim] = Field(description="One; two or more when the sources contradict each other (CONTRADICTORY), "
                                                "each with its own sources.")
    headline_es: str | None = Field(default=None, description=(
        "PrediGol's own headline of the item in Spanish, at most 80 characters (A11) - never the source's. Null for a "
        "contradiction (it would take a side), when there is none, or while the owner keeps the narrative off: the web words "
        "the headline from the kind and the player."))
    headline_en: str | None = Field(default=None, description="The same headline in English (A11); null as headline_es.")
    published_at: datetime | None = Field(description="The newest publication among its sources.")
    published_day_only: bool
    seen_at: datetime = Field(description="When PrediGol last read it.")


class NewsSearch(Contract):
    """Whether PrediGol Intelligence searched the web for this match's news, and when (IA-016): «not searched yet» and «searched, nothing
    found» are not the same answer."""
    searched: Literal["yes", "no", "unknown"] = Field(description=(
        "yes: the web was searched for this match (a search paid for it, or a pass answered by a search still fresh); no: no search for it "
        "is recorded - a match is searched only on its day, and only with a market; unknown: the record could not be read."))
    last_searched_at: datetime | None = Field(default=None, description="The newest search of this match; null unless searched is yes.")
    searches: int | None = Field(default=None, description="Web searches paid for this match; null when unknown.")
    sources_read: int | None = Field(default=None, description=(
        "Pages PrediGol read for this match (each one once). Null when unknown - a pass recorded before this count existed, or research "
        "that does not count it."))
    plan: Literal["scheduled", "outside_coverage", "budget", "no_market", "not_tracked", "kicked_off"] | None = Field(
        default=None, description=(
            "IA-263, only while searched is no: why, exactly. scheduled - it will be searched (from planned_from); outside_coverage - it "
            "is not in today's news coverage of PrediGol (the statistical reading is still there); budget - the month's search budget "
            "is spent or near its limit; no_market - no market for it today; not_tracked - its competition is not followed; kicked_off - "
            "it started without a search. Null when not known."))
    planned_from: datetime | None = Field(default=None, description="With plan scheduled: from when its first search may run.")


class CarriedAbsence(Contract):
    """«Sin noticia nueva» (IA-572): a player told out for an EARLIER match of his team whom nobody has spoken of again. It is not news of this
    match and has no status: measured, four of five of these players are still out, seven of ten of the ones the team usually names. The web
    shows it apart from the items, with this label and never «confirmed», «probable» or «rumour»."""
    team: NewsTeam
    player: str = Field(description="The player as the last source wrote him.")
    kind: Literal["injury", "doubtful"] = Field(description="injury: told out injured; doubtful: told out, with no cause told.")
    last_word_on: date = Field(description="The day of the match of the last word about him (Colombia's).")
    rival: str = Field(description="Against whom that match was.")
    missed_squads: int = Field(ge=0, description="The official matchday squads of the team known since that did not name him.")
    sources: list[NewsSource] = Field(description="Who told it then, newest first (at most four); empty when no outlet did: say nothing of it.")
    text_es: str = Field(description="The two sentences to show under the name, in Spanish; the name and the team are not in them.")
    text_en: str = Field(description="The same in English.")


class MatchNews(Contract):
    fixture_id: int
    items: list[NewsItem] = Field(description="Confirmed and most relevant first, then probable, contradictions, rumours and "
                                              "the outdated last.")
    counts: dict[NewsStatus, int] = Field(description="How many items of each status.")
    search: NewsSearch | None = Field(default=None, description="Whether and when the web was searched for this match (IA-016).")
    carried: list[CarriedAbsence] | None = Field(default=None, description=(
        "IA-572: the absences of an earlier match with no news since, home side first, the players the team names most first; also with no "
        "items (status empty). Empty: none. Null while FBI_NEWS_CARRIED is off, once the match has started or when it could not be read."))


class TodayNewsMatch(Contract):
    fixture_id: int
    kickoff_at: datetime
    status_group: str
    home: str
    away: str
    competition: str
    competition_country: str | None = Field(default=None, description=COMPETITION_COUNTRY)
    home_id: int | None = Field(default=None, description="The home team's id (core.teams): the web links its crest and page by it, never by name.")
    away_id: int | None = Field(default=None, description="The away team's id (core.teams).")
    home_logo: str | None = Field(default=None, description="The provider's crest URL of the home team, as stored (common.TeamRef.logo_url). Null: not told - the web draws its own mark then.")
    away_logo: str | None = Field(default=None, description="The provider's crest URL of the away team, as stored. Null: not told.")
    followed: FollowReason | None = Field(default=None, description="Why the match is the reader's (plan UX, B2): a team "
                                                                    "they follow plays it, or it belongs to a league they "
                                                                    "follow - the suggested ones while they chose none.")


class TodayNewsItem(Contract):
    match: TodayNewsMatch
    item: NewsItem


class TodayNews(Contract):
    items: list[TodayNewsItem] = Field(description="Home's «Noticias» as a summary (plan de Inicio, 3.3): the best confirmed or "
                                                   "probable news of the matches not yet over - and, with room left, one "
                                                   "rumour (status RUMOR, the web labels it) - from three hours ago to 36 hours "
                                                   "ahead. Two at most for the reader's own leagues and teams, three for the "
                                                   "suggested ones; at most two per match. «CONFIRMED» means an official source "
                                                   "or two distinct outlets; any other reads PROBABLE.")
    suggested: bool = Field(default=True, description="The matches are the suggested ones for Colombia (the reader chose "
                                                      "none, or FBI_PERSONALIZATION=0): labelled so.")


FeedStatus = Literal["CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR"]
FeedBy = Literal["item", "match"]


class NewsFeed(Contract):
    """The Noticias section (plan maestro UX/UI 2026, decision 2): the items the matches' news already show, of the matches not
    yet over, newest first - read only. An outdated item is never listed."""

    items: list[TodayNewsItem] = Field(description="A page of the list, each item with its match. With ``by=match``, every item of a "
                                                   "page of matches: the reader's own matches first, then by day, league and hour.")
    total: int = Field(description="How many items the filters leave.")
    matches: int = Field(default=0, description="How many matches those items are of (UX-509).")
    counts: dict[FeedStatus, int] = Field(description="How many items of each status BEFORE the status filter: the figures "
                                                      "on the filters themselves.")
    next_offset: int | None = Field(description="The offset of the next page, in items or, with ``by=match``, in matches; null on "
                                                "the last one.")
    suggested: bool = Field(default=True, description="With ``mine`` or ``by=match``: the reader chose no team and no league, so what "
                                                      "the matches carry as ``followed`` are the suggested ones for Colombia.")


# ── the owner's diagnosis of a match's news (IA-019) ─────────────────────────────────────────────────────────────────

PassKind = Literal["first", "pre", "final"]
DiagnosisCode = Literal["searched", "not_tracked", "no_market", "kicked_off", "day_not_open", "exa_spent", "first_pending",
                        "near_budget", "covered_not_searched", "not_covered"]


class DiagnosisMatch(Contract):
    fixture_id: int
    kickoff_at: datetime
    status_group: str
    home: str
    away: str
    competition: str
    provider_league_id: int | None = Field(description="The competition's API-Football id: what decides its priority group.")
    priority_group: int = Field(description="The owner's priority group of the competition (``fbi.intel.day_priority``): 1 to 4.")
    tracked: bool = Field(description="The competition is one PrediGol follows: only those enter the AI's day.")


class DiagnosisCoverage(Contract):
    covered: bool = Field(description="Searched at its first and pre passes whatever the day's caps say (IA-016): the switch on and a "
                                      "competition of the guaranteed groups.")
    switch_on: bool = Field(description="FBI_AI_NEWS_PRIORITY.")
    groups: list[int] = Field(description="The priority groups the guaranteed coverage takes.")


class DiagnosisDay(Contract):
    day: date = Field(description="The match's day for the AI (America/Bogota).")
    opens_at: datetime = Field(description="When that day opens for the AI: 00:05 in Bogotá.")
    opened: bool
    has_market: bool | None = Field(description="Whether the match has a market by the AI's own rule (a consensus price of the last 36 "
                                                "hours). Null: the match is not in the AI's day (its competition is not followed).")
    odds_at: datetime | None = Field(default=None, description="The newest consensus price the rule saw.")


class DiagnosisPass(Contract):
    kind: PassKind
    day: date
    started_at: datetime
    finished_at: datetime
    status: str = Field(description="ok, partial, skipped or failed, as the pass recorded it.")
    web: dict[str, int] = Field(description="The pass's web counts (every ``web_*`` key it recorded): web_asked, web_searches, "
                                            "web_priority, web_read, web_items, web_new, web_press...")
    near_budget: bool = Field(description="The pass saved its paid depth near the budget (``marginal_saved``): no web for it.")


class DiagnosisNextPass(Contract):
    kind: PassKind
    window_from: datetime = Field(description="The earliest moment the pass may run (the worker looks every 15 minutes).")
    window_until: datetime = Field(description="The last moment it may run.")
    lineups_until: datetime | None = Field(default=None, description="The final pass: without confirmed line-ups it waits until then.")
    due_now: bool = Field(description="The window has opened: the next cycle runs it.")


class DiagnosisSearches(Contract):
    searches: int = Field(description="Web searches paid for this match (``ai.usage``, purpose web_search, status ok).")
    failed: int = Field(description="Searches tried that did not answer (never paid).")
    first_at: datetime | None = None
    last_at: datetime | None = None
    cost_usd: Decimal
    sources_read: int | None = Field(default=None, description="Pages read across the passes; null when a pass did not count them.")


class DiagnosisExa(Contract):
    allowed: bool = Field(description="Exa's envelope still allows a search now.")
    reason: str = Field(description="ok, month_spent, day_cap or no_envelope.")
    budget_usd: Decimal = Field(description="FBI_AI_EXA_MONTHLY_BUDGET_USD.")
    spent_month_usd: Decimal
    spent_today_usd: Decimal
    daily_cap_usd: Decimal


class DiagnosisVerdict(Contract):
    code: DiagnosisCode = Field(description="Why the match has news or not, the first reason that applies.")
    at: datetime | None = Field(default=None, description="searched: the newest search.")
    searches: int | None = None
    pages: int | None = Field(default=None, description="searched: pages read; null when not known.")
    items: int | None = Field(default=None, description="searched: web items kept for the match.")
    next_pass: PassKind | None = None
    next_at: datetime | None = Field(default=None, description="When the next pass may run, when there is one.")
    exa_reason: str | None = None


class NewsDiagnosis(Contract):
    """Why a match has news or not (IA-019), for the owner alone: what the AI's day, its passes, the ledger and Exa's envelope say."""
    as_of: datetime
    match: DiagnosisMatch
    coverage: DiagnosisCoverage
    day: DiagnosisDay
    passes: list[DiagnosisPass] = Field(description="Every pass of the match, oldest first.")
    next_pass: DiagnosisNextPass | None = Field(description="The pass the match is waiting for; null when none is left or it has no market.")
    searches: DiagnosisSearches
    exa: DiagnosisExa | None = Field(description="Null when the envelope could not be read.")
    evidence: dict[NewsStatus, int] = Field(description="The web items kept for the match (``ai.evidence``, origin web), by status.")
    evidence_newest_at: datetime | None = None
    verdict: DiagnosisVerdict
