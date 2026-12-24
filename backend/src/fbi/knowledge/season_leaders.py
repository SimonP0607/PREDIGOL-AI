"""The scorers, the assists and the cards of a competition season, counted from its matches (``season-leaders-v1``; IA-503).

The provider publishes a season's top scorers, assists and cards (``core.season_leaders``), and until IA-503 the competition's page showed
them as they came. It makes them from its players' sheets, so they only count the matches it wrote a sheet of. On 22-dec-2026, of the 118
running seasons with a list, 72 had a wrong figure: the second division of Colombia showed Montero with 3 goals (he has 30), the one of
Sweden its two best scorers with 10 and 8 (19 each), the one of Argentina a best scorer with 2 (21). The goals of each match, on the other
hand, are in its list of events or in its sheet, and the score says whether they are all there: the events of 14,593 of the 14,612 sides
of the last 60 days add up to it. Counted from them, the totals are the ones the leagues and their press publish: Messi 26 in the MLS (the
provider's list: 25), Batalla 13, Pons 12 and Guzmán 11 in Colombia's second tournament, Zampedri 30 in Chile (27), Hoffmann 13 in Austria
(10), Lora 18 in Mexico's Expansión before its play-offs (he was not in the list). Every match of the season counts, the play-offs too.

HOW A MATCH IS READ. For each side, the first source that gives its goals whole:

1. the events (``fbi.knowledge.events``), when they add up to the score and name every scorer. Where both are whole and name different men
   (one side in six hundred), the events are the ones that give the published totals: Messi's 26, Calvert-Lewin's 10;
2. the players' sheet of that side, when its goals and the own goals in its favour (which only the events tell) add up to the score;
3. otherwise the scorers the events do name, and the rest of the score is ``unnamed``: a goal of nobody. Events that give more goals than
   the score say nothing (which one is not a goal is not known).

The assists come from the same source as the goals. A yellow card is one per man and match (the second one of a dismissal is the
dismissal); a red is any dismissal, ``second_yellows`` how many of them were for two yellows. The kicks of a shoot-out are no goals.

ONE MAN, TWO IDS. The provider gives many players a second id, without a profile, and uses one in some matches and the other in the rest
(Szendrei 8 goals and 4, S. Lora 13 and 6), or no id at all (0). ``unify`` counts them together when a match shows both sources giving the
same goals to the two ids, or when they are of one club and their names agree (``fbi.people.identity.names.names_agree``); never when
their birth dates differ or a line-up of the season has both. In doubt they stay two. A man with no id takes the one of the only member of
his club's squad his name agrees with.

WHEN A LIST IS GIVEN (``given``). A season that does not record something has no list of it, never a short one passed off as whole:

* scorers: at most ``UNNAMED_GOALS`` of the goals have no known scorer, and how many is told beside the list;
* assists: the same, and at least ``ASSISTED_GOALS`` of the goals that are not penalties have one. Leagues either record them (seven in
  ten goals or more; the lowest of the ones with sheets, 0.54) or do not (0.00 to 0.06): there is nothing in between but the cups where
  only the big clubs' matches have them;
* cards: at least ``CARDED_MATCHES`` of the matches have one (0.87 or more where they are recorded, 0.35 or less where not).

Read only; 0 requests to the provider.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from itertools import combinations
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.knowledge import events as ev
from fbi.people.identity.names import alias_key, names_agree, names_share_word, telling_words

VERSION: Final = "season-leaders-v1"
Kind = Literal["topscorers", "topassists", "topyellowcards", "topredcards"]
KINDS: Final[tuple[Kind, ...]] = ("topscorers", "topassists", "topyellowcards", "topredcards")
"""The provider's names of the lists: the contract's (``fbi.api.contracts.center.LeaderListName``)."""
LIMIT: Final = 20
"""The rows of a list, as many as the provider gives."""
UNNAMED_GOALS: Final = 0.05
ASSISTED_GOALS: Final = 0.55
CARDED_MATCHES: Final = 0.85
SIDES: Final = ("home", "away")

MISREAD: Final = re.compile("[\u00c2-\u00df][\u0080-\u00bf]|[\u00e0-\u00ef][\u0080-\u00bf]{2}")
"""A letter outside ASCII stored as its UTF-8 bytes read one by one (IA-364, ``fbi.narrative.basic``)."""

Key = int | str
"""A man of the count: the provider's id, or the club and the name of one it gives no id."""


@dataclass(frozen=True, slots=True)
class Match:
    """A finished match of the season with its score (``core.fixture_results``: extra time in it, the shoot-out not)."""

    id: int
    home: int
    away: int
    goals_home: int
    goals_away: int
    extra_time: bool
    kickoff_at: datetime

    def team(self, side: str) -> int:
        return self.home if side == "home" else self.away

    def score(self, side: str) -> int:
        return self.goals_home if side == "home" else self.goals_away


@dataclass(frozen=True, slots=True)
class SheetLine:
    """A player's line of a match sheet with a goal or an assist."""

    side: str
    player: int
    name: str | None
    goals: int = 0
    penalties: int = 0
    assists: int = 0


@dataclass(slots=True)
class Tally:
    """What a player adds up to in the season."""

    key: Key
    ids: set[int] = field(default_factory=set)
    """The provider's ids counted here: his own and the ones ``unify`` joins to it."""
    names: set[str] = field(default_factory=set)
    teams: set[int] = field(default_factory=set)
    team: int | None = None
    name: str | None = None
    last: datetime | None = None
    goals: int = 0
    penalties: int = 0
    assists: int = 0
    yellows: int = 0
    reds: int = 0
    second_yellows: int = 0

    @property
    def player(self) -> int | None:
        return self.key if isinstance(self.key, int) else None

    def value(self, kind: Kind) -> int:
        return {"topscorers": self.goals, "topassists": self.assists, "topyellowcards": self.yellows, "topredcards": self.reds}[kind]

    def add(self, other: Tally) -> None:
        """The other id of the same man, counted here; the club and the name are the ones of his last match."""
        self.ids |= other.ids
        self.names |= other.names
        self.teams |= other.teams
        if other.last is not None and (self.last is None or other.last > self.last):
            self.last, self.team = other.last, other.team
        self.name = self.name or other.name
        for f in ("goals", "penalties", "assists", "yellows", "reds", "second_yellows"):
            setattr(self, f, getattr(self, f) + getattr(other, f))


@dataclass(slots=True)
class Season:
    """The count of a season and what it is missing."""

    matches: int = 0
    seen: int = 0
    """The matches with an event or a sheet: with none of them there is nothing to count and nothing to judge."""
    goals: int = 0
    unnamed: int = 0
    open_goals: int = 0
    """The goals whose assist would be told: neither penalties nor own goals."""
    assists: int = 0
    carded: int = 0
    players: dict[Key, Tally] = field(default_factory=dict)
    proven: set[frozenset[Key]] = field(default_factory=set)
    """Pairs of ids that one match shows to be one man: the sheet and the events, both whole, give the same goals to the one and the other."""
    crossed: dict[tuple[int, int], list[int]] = field(default_factory=dict)
    """(id of the events, id of the sheet) -> goals and penalties, where the name the events write is the one of the sheet's man: his goals,
    should the two ids be two men (the events gave Hjalte Rasmussen's to the id of Milan Rasmussen)."""

    def given(self, kind: Kind) -> bool:
        """Whether the season records what the list counts (the module's text says why each figure)."""
        if not self.matches or not self.seen:
            return False
        if kind in ("topyellowcards", "topredcards"):
            return self.carded >= CARDED_MATCHES * self.matches
        whole = self.unnamed <= UNNAMED_GOALS * self.goals
        return whole and (kind == "topscorers" or (self.open_goals > 0 and self.assists >= ASSISTED_GOALS * self.open_goals))


@dataclass(frozen=True, slots=True)
class Row:
    """A place of a list: equal values share it."""

    rank: int
    tally: Tally


# ── a match ─────────────────────────────────────────────────────────────────────────────────────────────────────────


def _add(season: Season, match: Match, side: str, player: int | None, name: str | None) -> Tally | None:
    """The player's tally, with the name and the club of the last match he appears in; None for a man with neither id nor name."""
    team = match.team(side)
    key: Key = player if player else f"{team}|{alias_key(name)}"
    if not player and not alias_key(name):
        return None
    t = season.players.setdefault(key, Tally(key, {key} if isinstance(key, int) else set()))
    if name:
        t.names.add(name)
    t.teams.add(team)
    if t.last is None or match.kickoff_at >= t.last:
        t.last, t.team, t.name = match.kickoff_at, team, name or t.name
    return t


def _named(e: ev.Event) -> bool:
    return bool(e.player_id or alias_key(e.player_name))


def _proven(season: Season, men: Sequence[ev.Event], sheet: Sequence[SheetLine]) -> None:
    """Both sources whole: what one gives to an id the other does not have and the other to one the first does not, when it is one man
    each, the same goals and names that share a word, is the same man under two ids."""
    a, names = Counter(e.player_id for e in men if e.player_id), {e.player_id: e.player_name for e in men}
    b, lines = Counter({s.player: s.goals for s in sheet if s.goals and s.player}), {s.player: s.name for s in sheet}
    only_a, only_b = [p for p in a if p not in b], [p for p in b if p not in a]
    if len(only_a) == len(only_b) == 1 and a[only_a[0]] == b[only_b[0]] and names_share_word(names[only_a[0]], lines[only_b[0]]):
        pair = (only_a[0], only_b[0])
        season.proven.add(frozenset(pair))
        if names_agree(names[pair[0]], lines[pair[1]]):
            told = season.crossed.setdefault(pair, [0, 0])
            told[0] += a[pair[0]]
            told[1] += sum(e.kind == ev.PENALTY_GOAL for e in men if e.player_id == pair[0])


def _side(season: Season, match: Match, side: str, read: Sequence[ev.Event], sheet: Sequence[SheetLine]) -> None:
    """The goals and the assists of one side, from the first source that gives its goals whole; what none gives is ``unnamed``."""
    score = match.score(side)
    lines = [e for e in read if e.kind in ev.SCORING and e.side == side]
    men = [e for e in lines if e.kind != ev.OWN_GOAL]
    own = len(lines) - len(men)
    season.open_goals += max(0, score - own - sum(e.kind == ev.PENALTY_GOAL for e in men))
    events_whole = len(lines) == score and all(_named(e) for e in men)
    if score and sum(s.goals for s in sheet) + own == score:
        if not events_whole:
            for s in sheet:
                if (t := _add(season, match, side, s.player, s.name)) is not None:
                    t.goals += s.goals
                    t.penalties += min(s.penalties, s.goals)
                    t.assists += s.assists
                    season.assists += s.assists
                else:
                    season.unnamed += s.goals
            return
        _proven(season, men, sheet)
    if len(lines) > score:
        season.unnamed += score
        return
    told = 0
    for e in men:
        if (t := _add(season, match, side, e.player_id, e.player_name)) is not None:
            t.goals += 1
            t.penalties += e.kind == ev.PENALTY_GOAL
        else:
            season.unnamed += 1
        if e.kind == ev.GOAL and (t := _add(season, match, side, e.assist_id, e.assist_name)) is not None:
            t.assists += 1
            told += 1
    if not told:  # the events name no assist: the sheet's, where there is one
        for s in sheet:
            if s.assists and (t := _add(season, match, side, s.player, s.name)) is not None:
                t.assists += s.assists
                told += s.assists
    season.assists += told
    season.unnamed += score - len(lines)


def _cards(season: Season, match: Match, read: Sequence[ev.Event]) -> None:
    cards = [e for e in read if e.kind in (ev.YELLOW, ev.RED, ev.SECOND_YELLOW)]
    season.carded += bool(cards)
    booked: set[Key] = set()
    for e in cards:
        if e.side not in SIDES or not e.player_id:  # a coach, or a man the provider does not name
            continue
        t = _add(season, match, e.side, e.player_id, e.player_name)
        assert t is not None
        if e.kind != ev.YELLOW:
            t.reds += 1
            t.second_yellows += e.kind == ev.SECOND_YELLOW
        elif t.key not in booked:
            booked.add(t.key)
            t.yellows += 1


def count(matches: Iterable[Match], events: Mapping[int, Sequence[ev.RawEvent]], sheets: Mapping[int, Sequence[SheetLine]]) -> Season:
    """The season of these matches, each man under the id each match gives him (``unify`` joins them). Pure."""
    season = Season()
    for match in sorted(matches, key=lambda m: (m.kickoff_at, m.id)):
        read = ev.normalize(events.get(match.id, ()), extra_time=match.extra_time)
        sheet = sheets.get(match.id, ())
        season.matches += 1
        season.seen += bool(read or sheet)
        season.goals += match.goals_home + match.goals_away
        for side in SIDES:
            _side(season, match, side, read, [s for s in sheet if s.side == side])
        _cards(season, match, read)
    return season


# ── one man, two ids ────────────────────────────────────────────────────────────────────────────────────────────────


def _agree(a: Collection[str], b: Collection[str]) -> bool:
    """The names of two ids fit: some pair agrees, and no pair that shares a surname contradicts it."""
    pairs = [(names_agree(x, y), names_share_word(x, y)) for x in a for y in b]
    return any(ok for ok, _ in pairs) and all(ok for ok, shared in pairs if shared)


def adopt(season: Season, squads: Mapping[int, Mapping[int, Collection[str]]]) -> Season:
    """The men with a name and no id take the id of the only member of their club's squad (``squads``: club -> id -> his names) their name
    agrees with. Changes the season it is given."""
    for key in [k for k in season.players if isinstance(k, str)]:
        t = season.players[key]
        assert t.team is not None
        fits = [i for i, names in squads.get(t.team, {}).items() if _agree(t.names, names)]
        if len(fits) == 1:
            del season.players[key]
            season.players.setdefault(fits[0], Tally(fits[0], {fits[0]})).add(t)
    return season


def doubles(season: Season, names: Mapping[int, Collection[str]]) -> set[frozenset[Key]]:
    """The pairs of one club whose names agree. ``names``: what the players' table calls each id, besides the names of the matches."""
    known = {t.key: {*t.names, *(names.get(t.key, ()) if isinstance(t.key, int) else ())} for t in season.players.values()}
    namesakes: dict[tuple[int, str], set[Key]] = defaultdict(set)
    for t in season.players.values():
        for word in {w for n in known[t.key] for w in telling_words(n)}:
            for team in t.teams:
                namesakes[(team, word)].add(t.key)
    pairs = {frozenset(p) for keys in namesakes.values() for p in combinations(keys, 2)}
    return {p for p in pairs if _agree(*(known[k] for k in p))}


def unify(season: Season, same: Collection[frozenset[Key]], *, apart: Collection[frozenset[Key]] = (), profiles: Collection[int] = ()) -> Season:
    """The season with each man once. ``same``: the pairs whose names agree; ``apart``: the ones who are two for certain (their birth dates
    differ, a line-up has both). They are joined only when everybody they reach fits everybody else («Santos» fits Bruno Santos and Igor
    Santos, who are two: nobody is joined); a pair a match proves is joined without that. He keeps the id of the players' table
    (``profiles``), then the one with the most goals. Changes the season it is given."""
    for (wrong, right), (goals, penalties) in season.crossed.items():
        if frozenset((wrong, right)) in apart and wrong in season.players:
            giver, taker = season.players[wrong], season.players.setdefault(right, Tally(right, {right}))
            taker.add(replace(giver, key=right, ids=set(), names=set(), name=None, goals=goals, penalties=penalties, assists=0, yellows=0,
                              reds=0, second_yellows=0))
            giver.goals -= goals
            giver.penalties -= penalties
    proven = {p for p in season.proven if p not in apart}
    fits = {p for p in same if p not in apart} | proven
    near: dict[Key, set[Key]] = defaultdict(set)
    for a, b in ((*p,) for p in fits if len(p) == 2 and all(k in season.players for k in p)):
        near[a].add(b)
        near[b].add(a)
    done: set[Key] = set()
    for start in list(near):
        if start in done:
            continue
        group, todo = {start}, [start]
        while todo:
            for k in near[todo.pop()] - group:
                group.add(k)
                todo.append(k)
        done |= group
        whole = all(frozenset(p) in fits for p in combinations(group, 2))
        for men in ([group] if whole else [set(p) for p in proven if p <= group]):
            alive = [season.players[k] for k in men if k in season.players]
            if len(alive) < 2:
                continue
            keep, *rest = sorted(alive, key=lambda t: (t.player is None, t.player not in profiles, -t.goals, -t.assists, str(t.key)))
            for t in rest:
                keep.add(t)
                del season.players[t.key]
    return season


# ── the list ────────────────────────────────────────────────────────────────────────────────────────────────────────


def rows(season: Season, kind: Kind, limit: int = LIMIT) -> list[Row]:
    """The list, or nothing where the season does not record it. Equal values share a place; among them, fewer penalties and then the
    name decide the order. Pure."""
    if not season.given(kind):
        return []
    kept = [t for t in season.players.values() if t.value(kind) > 0]
    kept.sort(key=lambda t: (-t.value(kind), t.penalties if kind == "topscorers" else 0, alias_key(t.name), str(t.key)))
    out: list[Row] = []
    for i, t in enumerate(kept[:limit]):
        shared = out[-1].rank if out and out[-1].tally.value(kind) == t.value(kind) else i + 1
        out.append(Row(shared, t))
    return out


# ── the season, read ────────────────────────────────────────────────────────────────────────────────────────────────

MATCHES_SQL: Final = """
SELECT f.id, f.home_team_id, f.away_team_id, r.goals_home, r.goals_away, f.status_short, f.kickoff_at
  FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = %(cs)s AND f.status_group = 'finished' AND r.goals_home IS NOT NULL AND r.goals_away IS NOT NULL
"""
EVENTS_SQL: Final = """
SELECT e.fixture_id, e.seq, e.minute, e.extra_minute, e.team_side, e.event_type, e.detail, e.comments, e.provider_player_id, e.player_name,
       e.provider_assist_id, e.assist_name, e.fetched_at
  FROM core.fixture_events_sided e
 WHERE e.fixture_id = ANY(%(ids)s) AND e.source = 'api-football' AND e.event_type IN ('Goal', 'Card')
"""
SHEETS_SQL: Final = """
SELECT p.fixture_id, p.team_side, p.provider_player_id, p.player_name, coalesce(p.goals, 0) AS goals,
       coalesce(p.penalties_scored, 0) AS penalties, coalesce(p.assists, 0) AS assists
  FROM core.fixture_player_stats_sided p
 WHERE p.fixture_id = ANY(%(ids)s) AND p.source = 'api-football' AND (p.goals > 0 OR p.assists > 0)
"""
PLAYERS_SQL: Final = """
SELECT p.provider_player_id AS id, p.name, nullif(btrim(concat_ws(' ', p.firstname, p.lastname)), '') AS full_name, p.birth_date
  FROM core.players p WHERE p.provider_player_id = ANY(%(ids)s)
"""
SQUADS_SQL: Final = """
SELECT m.team_id, m.provider_player_id AS id, m.player_name, p.name, nullif(btrim(concat_ws(' ', p.firstname, p.lastname)), '') AS full_name
  FROM core.squad_members m LEFT JOIN core.players p ON p.provider_player_id = m.provider_player_id
 WHERE m.team_id = ANY(%(teams)s) AND m.last_seen_at >= %(since)s
"""
TOGETHER_SQL: Final = """
SELECT DISTINCT x.provider_player_id AS a, y.provider_player_id AS b
  FROM core.fixture_lineup_players x
  JOIN core.fixture_lineup_players y ON y.fixture_id = x.fixture_id AND y.team_side = x.team_side AND y.source = x.source
   AND y.provider_player_id > x.provider_player_id
 WHERE x.fixture_id = ANY(%(ids)s) AND x.provider_player_id = ANY(%(men)s) AND y.provider_player_id = ANY(%(men)s)
"""


def _text(name: str) -> str:
    """A name as it is written, to compare it: some of the players' table have their accents read byte by byte («OcÃ©ane» is Océane)."""
    def whole(m: re.Match[str]) -> str:
        try:
            return m.group().encode("latin-1").decode("utf-8")
        except UnicodeError:
            return m.group()
    return MISREAD.sub(whole, name)


def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def read(conn: psycopg.Connection[Any], competition_season_id: int) -> tuple[Season, datetime | None]:
    """The count of a season, from what is stored, and when its newest event was read."""
    matches = [Match(id=int(r["id"]), home=int(r["home_team_id"]), away=int(r["away_team_id"]), goals_home=int(r["goals_home"]),
                     goals_away=int(r["goals_away"]), extra_time=r["status_short"] in ("AET", "PEN"), kickoff_at=r["kickoff_at"])
               for r in _rows(conn, MATCHES_SQL, {"cs": competition_season_id})]
    ids = [m.id for m in matches]
    if not ids:
        return Season(), None
    events: dict[int, list[ev.RawEvent]] = defaultdict(list)
    newest: datetime | None = None
    for r in _rows(conn, EVENTS_SQL, {"ids": ids}):
        events[int(r["fixture_id"])].append(ev.RawEvent(
            seq=int(r["seq"]), minute=int(r["minute"]), extra_minute=r["extra_minute"], side=r["team_side"], event_type=r["event_type"],
            detail=r["detail"], comments=r["comments"], player_id=r["provider_player_id"], player_name=r["player_name"],
            assist_id=r["provider_assist_id"], assist_name=r["assist_name"]))
        newest = r["fetched_at"] if newest is None else max(newest, r["fetched_at"])
    sheets: dict[int, list[SheetLine]] = defaultdict(list)
    for r in _rows(conn, SHEETS_SQL, {"ids": ids}):
        sheets[int(r["fixture_id"])].append(SheetLine(
            side=r["team_side"], player=int(r["provider_player_id"]), name=r["player_name"], goals=int(r["goals"]),
            penalties=int(r["penalties"]), assists=int(r["assists"])))
    return joined(conn, count(matches, events, sheets), ids, min(m.kickoff_at for m in matches)), newest


def joined(conn: psycopg.Connection[Any], season: Season, ids: Sequence[int], since: datetime) -> Season:
    """The count of some matches (``ids``, the first of them at ``since``) with each man once: who is who, by what is stored of the players, of
    their clubs' squads and of the line-ups of those matches. Changes the season it is given."""
    if nameless := sorted({t.team for k, t in season.players.items() if isinstance(k, str) and t.team is not None}):
        squads: dict[int, dict[int, list[str]]] = defaultdict(dict)
        for r in _rows(conn, SQUADS_SQL, {"teams": nameless, "since": since}):
            squads[int(r["team_id"])][int(r["id"])] = [_text(n) for n in (r["player_name"], r["name"], r["full_name"]) if n]
        adopt(season, squads)
    known = {int(r["id"]): r for r in _rows(conn, PLAYERS_SQL, {"ids": [k for k in season.players if isinstance(k, int)]})}
    births = {i: r["birth_date"] for i, r in known.items() if r["birth_date"] is not None}
    same = doubles(season, {i: [_text(n) for n in (r["name"], r["full_name"]) if n] for i, r in known.items()})
    pairs = {*same, *season.proven}
    men = sorted({k for pair in pairs for k in pair if isinstance(k, int)})
    apart: set[frozenset[Key]] = {frozenset((int(r["a"]), int(r["b"]))) for r in _rows(conn, TOGETHER_SQL, {"ids": ids, "men": men})} if men else set()
    apart |= {pair for pair in pairs if len({births[k] for k in pair if isinstance(k, int) and k in births}) > 1}
    return unify(season, same, apart=apart, profiles=births.keys())


__all__ = ["KINDS", "LIMIT", "VERSION", "Kind", "Match", "Row", "Season", "SheetLine", "Tally", "adopt", "count", "doubles", "joined", "read", "rows", "unify"]
