"""How a competition is played, served to readers (UX-392): ``GET /competitions/{id}/format``.

PrediGol has read the regulation of more than a hundred competitions phase by phase (``fbi.competitions.rules``) and keeps a sheet of every one
it follows (``fbi.competitions.sheet``): who runs it, how the season is decided, what it leads to and what changes. The engine used them and the
reader did not see them. This module only turns them into codes for the web to word:

* **The regulation** is the one of the competition's newest season, or of the one before while nobody has read the new one (the provider opens
  a season weeks before its first match). ``rules_for`` never answers a version in shadow.
* **Where a place goes on to** (``enters``) and **which competition it leads to** (``league_named``) come from the words of the regulation; what
  a knock-out phase is played for (``stake_of``), from the places its tables give and its name. Anything they do not tell stays null.
* **Without a regulation**, what the sheet says: the format, the matches of a tie and one sentence on how it ends. A field of the sheet
  nobody could confirm (``unconfirmed``) is not told.
* **When each phase is played** (``when``) is read from the matches of the regulation's season: the first and the last kick-off of the rounds
  the phase covers, and whether it is being played now.

The files change with a deploy only; the season, the names and the calendar come from the database, so the answer is kept ten minutes.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from itertools import chain
from typing import Final, Literal, cast

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.competition_format import (
    CompetitionFormatOut,
    FormatChange,
    FormatCompetition,
    FormatLink,
    FormatName,
    FormatPlace,
    FormatPoints,
    FormatSource,
    FormatSpots,
    FormatStep,
    FormatTable,
    FormatTaker,
    FormatTournament,
    FormatVenue,
    FormatWindow,
    Stake,
)
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.round_names import LEAGUE, NO_NAME, round_name
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh
from fbi.competitions.document_notes import title_es
from fbi.core.said_here import said_here

CACHE_SECONDS: Final = 600

COMPETITION_SQL: Final = """
SELECT c.id, c.provider_league_id, c.name,
       (SELECT cs.season FROM core.competition_seasons cs WHERE cs.competition_id = c.id ORDER BY cs.is_current DESC, cs.season DESC LIMIT 1) AS season
  FROM core.competitions c WHERE c.id = %(id)s
"""

NAMES_SQL: Final = """
SELECT c.id, c.provider_league_id, c.name, c.country FROM core.competitions c WHERE c.is_tracked AND c.provider_league_id = ANY(%(ids)s)
"""

CALENDAR_SQL: Final = """
SELECT f.round, min(f.kickoff_at) AS first, max(f.kickoff_at) AS last, count(*) AS matches,
       count(*) FILTER (WHERE f.status_group = 'finished') AS played, min(f.venue_name) AS venue, min(f.venue_city) AS city
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE cs.competition_id = %(id)s AND cs.season = %(season)s AND f.round IS NOT NULL AND f.status_group <> 'cancelled'
 GROUP BY f.round
"""
"""The matches of each round of a season, as the calendar has them today: a round still to be drawn has none."""

MATCHDAY: Final = re.compile(r"\s*-\s*[\[\d*].*$|\*$")
"""What a pattern of round labels has after its name: «Regular Season - *», «Apertura - [0-9]*», «Relegation Play-offs*»."""


def round_names(patterns: Iterable[str]) -> list[str]:
    """The names of a phase's rounds, each once, in order: «Clausura - Quadrangular - *» is «Clausura - Quadrangular». Pure."""
    return list(dict.fromkeys(name for p in patterns if (name := MATCHDAY.sub("", p).strip())))


WORLD: Final = "World"
"""The provider's country of the competitions between countries."""

YEAR: Final = re.compile(r"^\d{4}\s+|\s+\d{4}(?:/\d{2})?$")


@lru_cache(maxsize=1)
def _names() -> dict[str, tuple[sh.CompetitionEntry, ...]]:
    """The followed competitions by each name of their sheets, the ones it is official for before the ones it is not."""
    entries = tuple(sh.loaded().by_id.values())
    found: dict[str, dict[int, sh.CompetitionEntry]] = {}
    for name, entry in chain(((e.official, e) for e in entries), ((also, e) for e in entries for also in (e.name, *e.aka))):
        found.setdefault(name.casefold(), {}).setdefault(entry.league_id, entry)
    return {name: tuple(his.values()) for name, his in found.items()}


@lru_cache(maxsize=1)
def _between_countries() -> tuple[tuple[str, sh.CompetitionEntry], ...]:
    """The names of the competitions between countries, the longest first."""
    his = {name.casefold(): e for e in sh.loaded().by_id.values() if e.country == WORLD for name in (e.name, e.official)}
    return tuple(sorted(his.items(), key=lambda x: -len(x[0])))


def league_named(name: str | None, *, country: str | None) -> int | None:
    """The provider's id of the followed competition of that name, of the same country or between countries: «Superliga» is Denmark's in
    Denmark, and nobody's where there is none. A regulation says more beside the name of one between countries: «CONMEBOL Libertadores 2028
    group stage», «2027 Concacaf Gold Cup Prelims». None when PrediGol does not follow it, or when the text names two. Pure."""
    said = YEAR.sub("", (name or "").casefold())
    if " / " in said:  # «UEFA Europa League / UEFA Conference League»: one or the other
        return None
    his = [e for e in _names().get(said, ()) if e.country in (country, WORLD)]
    his.sort(key=lambda e: e.country != country)
    if his:
        return his[0].league_id
    return next((e.league_id for its, e in _between_countries() if said.startswith(its)), None)


ROUNDS: Final = tuple((name, re.compile(said)) for name, said in (
    ("Quadrangular", r"cuadrangulares"),
    ("Play-offs", r"^knockout phase play-offs|playoffs de octavos"),
    ("Round of 32", r"round of 32"),
    ("Round of 16", r"round of 16|octavos de final"),
    ("Quarter-finals", r"quarter-?finals|cuartos de final"),
    ("Semi-finals", r"semi-?finals"),
    ("Finals", r"^league \w finals$"),
    ("Final", r"^final$")))
"""A round as the regulations read write it, in Spanish or in English, and the provider's name of it."""

BEFORE_THE_REST: Final = re.compile(r"preliminary (?:phase|stage)|qualifying round|prelims")
BETWEEN_LEAGUES: Final = re.compile(r"^league (\w/\w) play-offs")


def enters(z: rl.Zone) -> str | None:
    """The round a place goes on to (``FormatPlace.enters``), from the words of the regulation: «quarter-finals», «Fase II - Octavos de
    final», «CONMEBOL Libertadores 2028 preliminary phase». None when they name none, or the competition's main phase. Pure."""
    said = (z.target or "").casefold()
    if z.kind == "continental":
        return "Qualifying Rounds" if BEFORE_THE_REST.search(said) else "Play-offs" if "playoffs de octavos" in said else None
    if z.kind not in ("next_phase", "playoff_place"):
        return None
    if m := BETWEEN_LEAGUES.match(said):
        return f"Play-offs {m[1].upper()}"
    return next((name for name, words in ROUNDS if words.search(said)), None)


@dataclass(frozen=True, slots=True)
class Round:
    """The matches of one round in the season's calendar (``CALENDAR_SQL``)."""

    first: datetime
    last: datetime
    matches: int
    played: int
    venue: str | None = None
    """The ground of its match, of a round of one."""
    city: str | None = None


STILL_ON: Final = timedelta(hours=36)
"""A phase is still being played this long after the kick-off of its last match: one put off with no new day does not keep it open."""


def when(p: rl.Phase, calendar: Mapping[str, Round], now: datetime) -> tuple[datetime | None, datetime | None, bool]:
    """The first and the last kick-off of a phase's matches, and whether it is being played (``FormatStep.first``, ``last``, ``now``): its
    first match has kicked off, one is still to be played and the last is not long over. Nothing while the calendar has none of its
    rounds. Pure."""
    its = [r for label, r in calendar.items() if p.covers(label)]
    if not its:
        return None, None, False
    first, last = min(r.first for r in its), max(r.last for r in its)
    return first, last, first <= now < last + STILL_ON and sum(r.played for r in its) < sum(r.matches for r in its)


def ground(p: rl.Phase, calendar: Mapping[str, Round]) -> FormatVenue | None:
    """Where a single match is played (``FormatStep.venue``): of a phase of one-match ties that has one match in the calendar, the final.
    Not of the first leg of a tie of two, nor of a round with several grounds. Pure."""
    its = [r for label, r in calendar.items() if p.covers(label)]
    if p.knockout is None or p.knockout.legs != 1 or sum(r.matches for r in its) != 1:
        return None
    one = next(r for r in its if r.matches == 1)
    return FormatVenue(name=one.venue, city=one.city) if one.venue else None


STAY_UP: Final = re.compile(r"relegation|barrage|baraz|playout|transition|jfl|league_(?:one|two)")
CONTINENTAL: Final = re.compile(r"^ec_|europ|conference|umisteni")
"""The names (``Phase.key``) of the phases that decide who stays up and who takes a continental place, in the regulations read."""


def stake_of(t: rl.Tournament, p: rl.Phase, rules: rl.CompetitionRules, division: int | None) -> Stake | None:
    """What a knock-out phase is played for (``FormatStep.stake``). Pure.

    Where no table gives the champion, the title. Where one does, it is one of the places the tables send to a play-off: the relegation
    one, a continental one, or, below the first division, promotion. The phase's name tells them apart; None when it cannot be told."""
    if p.format != "knockout":
        return None
    if "ascenso" in t.key:  # Colombia's second division: a tie of its own, after both tournaments
        return "promotion"
    if t.titled_by is None:
        return "title"
    kinds = {z.kind for zones in (*(x.zones for x in t.phases), *(x.zones for x in rules.tables)) for z in zones}
    if CONTINENTAL.search(p.key):
        return "continental"
    if "relegation_playoff" in kinds and ("playoff_place" not in kinds or STAY_UP.search(p.key)):
        return "stay_up"
    return "promotion" if division is not None and division > 1 else None


def called(p: rl.Phase, rules: rl.CompetitionRules, season: int, entry: sh.CompetitionEntry | None) -> list[FormatName | None]:
    """What each round of a knock-out phase is called (``FormatStep.names``): the name the header of its matches carries (IA-504,
    ``fbi.api.services.round_names.round_name``), so that the tab and the match say the same. None for a round whose label says it, and for one
    nobody named."""
    if p.format != "knockout":
        return []
    kind = LEAGUE if entry is not None and entry.kind == "league" else None
    told = [round_name(rules.league_id, season, label, kind) for label in rounds_of(p)]
    return [None if n is None or n == NO_NAME else FormatName(es=n.es, en=n.en) for n in told]


def rounds_of(p: rl.Phase) -> list[str]:
    """The provider's names of a phase's rounds, without the matchday (``FormatStep.rounds``)."""
    return [p.stage_called] if p.stage_called else round_names(p.rounds)


def head_to_head(r: rl.Ranking | None) -> tuple[Literal["all_played", "equal_played"] | None, int | None]:
    """When the matches between level teams count, and among how many (``FormatStep.h2h``, ``h2h_up_to``); nothing of a list that looks at
    none of them. Pure."""
    chains = () if r is None else (r.tiebreakers, r.tiebreakers_if_two or (), r.in_progress or ())
    if r is None or not any(t.criterion in rl.H2H_CRITERIA for c in chains for t in c):
        return None, None
    return "all_played" if r.h2h.requires_all_played else "equal_played" if r.h2h.requires_equal_played else None, r.h2h.max_teams


def _step(t: rl.Tournament, p: rl.Phase, rules: rl.CompetitionRules, entry: sh.CompetitionEntry | None,
          followed: Mapping[int, FormatCompetition], calendar: Mapping[str, Round], now: datetime, season: int) -> FormatStep:
    ranking, ko, country = p.ranking, p.knockout, None if entry is None else entry.country
    (first, last, on), (h2h, up_to) = when(p, calendar, now), head_to_head(ranking)
    return FormatStep(
        kind=p.format, stake=stake_of(t, p, rules, None if entry is None else entry.division),
        rounds=rounds_of(p), names=called(p, rules, season, entry), teams=p.teams, groups=p.groups, group_size=p.group_size,
        matches=p.matches_per_team, twice=p.schedule == "double_round_robin", carries=bool(p.carries), halved=p.halved is not None,
        places=[_place(z, country, followed) for z in p.zones],
        ties=[] if ranking is None else [criterion_code(t) for t in ranking.tiebreakers],
        ties_of_two=[] if ranking is None else [criterion_code(t) for t in ranking.tiebreakers_if_two or ()],
        ties_live=[] if ranking is None else [criterion_code(t) for t in ranking.in_progress or ()], h2h=h2h, h2h_up_to=up_to,
        legs=None if ko is None else ko.legs, pairing=None if ko is None else ko.pairing, home=None if ko is None else ko.home,
        decides=[] if ko is None else list(ko.level), first=first, last=last, now=on, venue=ground(p, calendar))


def _place(z: rl.Zone, country: str | None, followed: Mapping[int, FormatCompetition]) -> FormatPlace:
    return FormatPlace(kind=z.kind, first=z.from_, last=z.to, bottom=z.last, per_group=z.per_group, conditional=z.conditional, enters=enters(z),
                       to=followed.get(league_named(z.target, country=country) or 0))


def _spots(p: rl.Places, rules: rl.CompetitionRules, country: str | None, followed: Mapping[int, FormatCompetition]) -> FormatSpots:
    tournaments, takers = [t.key for t in rules.tournaments], list[FormatTaker]()
    for s in p.slots:
        if s.source == "table_rank" and takers and takers[-1].source == "table_rank":
            takers[-1] = takers[-1].model_copy(update={"places": takers[-1].places + 1})
        else:
            cup = None if s.source != "cup_winner" else followed.get(s.league or 0) or FormatCompetition(id=None, name=s.of or "", country=None)
            takers.append(FormatTaker(source=s.source, places=1, cup=cup,
                                      tournament=tournaments.index(s.of) if s.source == "champion" and s.of in tournaments else None))
    return FormatSpots(kind=p.kind, to=followed.get(league_named(p.competition, country=country) or 0), takers=takers)


def adds_up(t: rl.Table, rules: rl.CompetitionRules) -> Literal["everything", "tables", "first"] | None:
    """What a table adds up of the tournaments it counts (``FormatTable.adds``): all their matches, the ones of their tables, or the first
    phase of each alone. None when it is another part, or when they have nothing else to add. Pure."""
    his = [x for x in rules.tournaments if any(c.split(".")[0] == x.key for c in t.counts)]
    counted = {(x.key, p.key) for x in his for p in x.phases if f"{x.key}.{p.key}" in t.counts or f"{x.key}.*" in t.counts}
    every, ranked = {(x.key, p.key) for x in his for p in x.phases}, {(x.key, p.key) for x in his for p in x.phases if p.ranking is not None}
    if counted == every:
        return "everything" if every != ranked else None
    if counted == ranked:
        return "tables"
    return "first" if counted == {(x.key, x.phases[0].key) for x in his} else None


def _table(kind: Literal["final", "year", "average"], t: rl.Table, rules: rl.CompetitionRules, country: str | None,
           followed: Mapping[int, FormatCompetition]) -> FormatTable:
    """A zone that only says how far down the places of ``Table.places`` can reach is not told beside them."""
    told = {p.kind for p in t.places}
    return FormatTable(kind=kind, seasons=t.seasons, per_match=t.metric == "points_per_match", adds=adds_up(t, rules), halves=bool(t.within),
                       ties=[criterion_code(x) for x in t.ranking.tiebreakers], ties_over=t.ties_over if t.kind == "average" else None,
                       clubs=[FormatWindow(name=w.name, seasons=sorted(w.seasons)) for w in t.windows],
                       spots=[_spots(p, rules, country, followed) for p in t.places],
                       places=[_place(z, country, followed) for z in t.zones if not (z.conditional and z.kind in told)])


def tables_of(rules: rl.CompetitionRules, country: str | None, followed: Mapping[int, FormatCompetition]) -> list[FormatTable]:
    """The tables that give places over several tournaments or seasons. One that adds up a single tournament is no other table for the
    reader, and what the first of it wins is another title (the Supporters' Shield). Pure."""
    kinds: list[tuple[Literal["year", "average"], rl.Table]] = [
        ("average" if t.kind == "average" else "year", t) for t in rules.tables
        if (t.zones or t.places) and len({c.split(".")[0] for c in t.counts}) > 1]
    return [_table(kind, t, rules, country, followed) for kind, t in sorted(kinds, key=lambda x: x[0] == "average")]


def criterion_code(t: rl.Tiebreak) -> str:
    """``goal_difference``; ``goal_difference:earlier`` on the matches of the phase before, ``:own`` on this phase's alone;
    ``playoff:decisive`` only when something is at stake, ``:complete`` once the phase is over, ``:h2h_complete`` once the level teams have
    played each other every match."""
    return t.criterion + ("" if t.matches == "all" else f":{t.matches}") + ("" if t.when == "always" else f":{t.when}")


def named_leagues(entry: sh.CompetitionEntry | None, rules: rl.CompetitionRules | None) -> set[int]:
    """The provider's ids of the competitions the sheet and the regulation name. Pure."""
    country = None if entry is None else entry.country
    names = [f.to for f in (() if entry is None else entry.feeds)]
    if rules is None:
        return {i for name in names if (i := league_named(name, country=country)) is not None}
    said = [z.target for zones in (*(p.zones for _t, p in rules.phases()), *(t.zones for t in rules.tables)) for z in zones]
    places = [p for t in rules.tables for p in t.places]
    return ({i for name in (*names, *said, *(p.competition for p in places)) if (i := league_named(name, country=country)) is not None}
            | {s.league for p in places for s in p.slots if s.league is not None})


def _tournament(t: rl.Tournament, rules: rl.CompetitionRules, entry: sh.CompetitionEntry | None,
                followed: Mapping[int, FormatCompetition], calendar: Mapping[str, Round], now: datetime, season: int) -> FormatTournament:
    final = next((x for x in rules.tables if x.key == t.titled_by), None)
    return FormatTournament(name=t.name, steps=[_step(t, p, rules, entry, followed, calendar, now, season) for p in t.phases],
                            table=None if final is None else _table("final", final, rules, None if entry is None else entry.country, followed))


def main_source(sources: tuple[rl.Source, ...]) -> rl.Source:
    """The regulation itself, which the file lists first; of two editions of the same document, the newest. Pure."""
    def words(s: rl.Source) -> tuple[str, str]:
        return s.publisher, re.sub(r"\d", "", s.title)
    return max((s for s in sources if words(s) == words(sources[0])), key=lambda s: s.title)


def _source(s: rl.Source) -> FormatSource:
    """IA-592: the note PrediGol wrote beside a document's title, in Spanish; and the title as it was, when it said it in English."""
    title = title_es(s.title)
    return FormatSource(title=title, title_en=None if title == s.title else s.title, publisher=s.publisher, url=s.url, read_on=s.checked_at)


def documents_of(sources: tuple[rl.Source, ...]) -> list[FormatSource]:
    """The documents read beside the regulation, each address once, in the file's order. Pure."""
    main, seen, out = main_source(sources), set[str](), list[FormatSource]()
    for s in sources:
        if s.url != main.url and s.url not in seen:
            seen.add(s.url)
            out.append(_source(s))
    return out


def format_of(competition_id: int, current: int | None, entry: sh.CompetitionEntry | None, coded: rl.Coded | None,
              followed: Mapping[int, FormatCompetition], *, shown: str | None = None, calendar: Mapping[str, Round] | None = None,
              now: datetime | None = None) -> CompetitionFormatOut | None:
    """The contract from the sheet and the regulation; ``followed``: the followed competitions they name, by the provider's id; ``shown``:
    the name the catalogue gives the competition; ``calendar``: the matches of each round of the regulation's season. None when neither
    the sheet nor the regulation says anything. Pure."""
    if entry is None and coded is None:
        return None
    if entry is not None and entry.unconfirmed:  # a field nobody could confirm is not told
        entry = entry.model_copy(update={f: () if f in ("aka", "feeds") else None for f in entry.unconfirmed if f not in ("official", "kind")})
    country, rules = None if entry is None else entry.country, None if coded is None else coded.rules
    season, calendar, now = None if coded is None else coded.season, calendar or {}, now or datetime.now(UTC)
    names = {x.casefold() for x in (shown, None if entry is None else entry.name) if x}
    links = [FormatLink(via=f.via, competition=followed.get(league_named(f.to, country=country) or 0)
                        or FormatCompetition(id=None, name=f.to, country=None)) for f in (() if entry is None else entry.feeds)]
    since = season if season is not None else current
    changes = [c for c in (() if entry is None else entry.changes) if since is None or c.season >= since]
    source = None if entry is None or entry.source is None else FormatSource(
        title=None, publisher=entry.source.publisher, url=entry.source.url, read_on=None)
    if rules is not None:
        source = _source(main_source(rules.sources))
    official = None if entry is None or "official" in entry.unconfirmed or entry.official.casefold() in names else entry.official
    return CompetitionFormatOut(
        version="competition-format-v1", competition_id=competition_id, season=season, current_season=current,
        format=None if entry is None else entry.format, legs=None if entry is None else entry.legs,
        aggregate=None if entry is None else entry.aggregate, text=None if entry is None or rules is not None or entry.final_phase is None else said_here(entry.final_phase),
        organiser=None if entry is None else entry.organiser, official=official,
        aka=[] if entry is None else [x for x in entry.aka if x.casefold() not in {*names, entry.official.casefold()}],
        confederation=None if entry is None else entry.confederation, division=None if entry is None else entry.division,
        reserves=None if entry is None or entry.reserves == "none_playing" else entry.reserves,
        points=None if rules is None else FormatPoints(win=rules.points.win, draw=rules.points.draw, loss=rules.points.loss,
                                                       shootout=rules.points.shootout),
        tournaments=[] if rules is None or season is None else [_tournament(t, rules, entry, followed, calendar, now, season)
                                                                for t in rules.tournaments],
        tables=[] if rules is None else tables_of(rules, country, followed),
        links=links, changes=[FormatChange(season=c.season, text=said_here(c.what), text_en=c.what_en, official=c.official, url=c.source)
                              for c in sorted(changes, key=lambda c: c.season)], source=source,
        documents=[] if rules is None else documents_of(rules.sources))


def regulation(league_id: int, season: int | None) -> rl.Coded | None:
    """The regulation of the season, or of the one before while the new one has none. Pure."""
    for s in () if season is None else (season, season - 1):
        found = rl.rules_for(league_id, s)
        if isinstance(found, rl.Coded):
            return found
    return None


@shared(CACHE_SECONDS, stale=STALE_LONG)
def competition(conn: Conn, competition_id: int) -> Envelope[CompetitionFormatOut | None]:
    row = fetch_one(conn, COMPETITION_SQL, {"id": competition_id})
    if row is None:
        raise ApiError(404, "not_found", "not found")
    league, season = int(row["provider_league_id"]), cast(int | None, row["season"])
    entry, coded = sh.entry_of(league), regulation(league, season)
    named = sorted(named_leagues(entry, None if coded is None else coded.rules))
    followed = {int(r["provider_league_id"]): FormatCompetition(id=r["id"], name=r["name"], country=r["country"])
                for r in fetch_all(conn, NAMES_SQL, {"ids": named})}
    rounds = () if coded is None else fetch_all(conn, CALENDAR_SQL, {"id": competition_id, "season": coded.season})
    calendar = {str(r["round"]): Round(first=r["first"], last=r["last"], matches=int(r["matches"]), played=int(r["played"]),
                                       venue=r["venue"], city=r["city"]) for r in rounds}
    return ok(format_of(int(row["id"]), season, entry, coded, followed, shown=row["name"], calendar=calendar))
