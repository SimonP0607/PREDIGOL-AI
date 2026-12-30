"""The bank of a team (IA-561: the owner's fifth axis «Noticias, investigación y fuentes», step 5 - 8.2 «procedencia y vigencia» and 8.3
«banco permanente de conocimiento»): what is known of who can play for a team ACROSS its matches, read from what is already stored.
``team-bank-v1``. Of all it knows, a reader is told ONE thing: the absences carried from an earlier match that nobody has spoken of again
(``unheard``) - in the chronicle since IA-569, in the news of the match since IA-572, each behind its switch and by the owner's yes of 26
Dec 2026 -, as what they are and never as an absence of the new match. Nothing of it reaches a packet, a probability, a decision or a pick.

WHY. The research of production (v1, ``fbi.ai.collectors``) researches a MATCH: every fact it writes is tied to that match, and the
next match of the same team starts from nothing. A player a club gave as injured for six weeks is known for the match the page was read
for and, three days later, only if a page of the new match happens to say it again. The owner asked for research that can be used
again: «un banco que reutilice los hechos vigentes y detecte cuándo deben actualizarse», without duplicates and with the history of
its changes. The facts are already kept for good (``ai.evidence``: the content of a row never changes); what was missing is to read
them BY TEAM AND PLAYER instead of by match, and to know which of them still hold.

MEASURED, BY THIS VERY CODE (``python -m scripts.ia_team_bank measure``; production, 26 Dec 2026, read only). Every «he is out» the web
or the provider's report told for a match of a team, carried to the team's later matches while no official matchday list of the team
named the player, and set against the official list of each later match: the facts of 60 days, the matches of the last 35 whose team
named 18 players or more, 2,509 teams.

    what the research of the NEW match says of him         cases   not in the new list
    «out» again                                            5,143   90.5 %
    nothing                                                3,001   81.7 %
        ... he has missed 0 / 1 / 2 or more lists since    1,643 / 735 / 623      78.0 % / 84.6 % / 88.1 %
        ... he was in half or more of the lists before       847   69.4 %   (in under half: 211, 79.1 %; in none: 959, 90.7 %)
        ... the last word was over 30 days old               157   84.7 %   (30 days or less: 2,844, 81.6 %)
    «doubtful»                                               255   57.6 %
    «available»                                              182    6.6 %
    a SUSPENSION told for an earlier match                   499   27.5 %
    an absence nobody had told before this match           3,186   85.5 %

(Any player of a squad, any match: 38.2 % - 114,600 cases of 35 days.) So an injury nobody has spoken of again is not a fact of the new
match - one in five of those players is back, three in ten of the ones the team was naming - and it is not nothing either: it tells
four times out of five. A suspension is of its match. A newer «available» ends the absence. The bank says each of these as what it is,
and never raises one to what it is not.

THE RULES (each is one of those lines; a change of any of them is ``team-bank-v2``):

* **What enters.** A fact of v1 - the web's or the provider's report - that says a player of the team is OUT, read before the kick-off
  of the match it was read for, whose player is told: the one the fact carries (``attributes.squad_player_id``, IA-553; the provider's
  own id) or, for a fact stored before IA-553, the one the two squads of its match tell from the name (``fbi.ai.web_players.place``).
  A fact that names nobody the squads know stays what it was: a fact of its match.
* **What ends it.** The official matchday list of a later match of the team that names him (the eleven or the bench); a newer word
  that says he is available. Until then every official list of the team that does not name him is one more match missed.
* **What is carried to a match** (``carried``): an injury whose last word is of an earlier match, at most ``CARRY`` before (as far as
  the measure reaches) - never a suspension (``expired``), never against a newer word of the match itself (``superseded``).
* **What a match says itself** is ``current``, whatever the bank carried: «out» when any of its words says so, else «available», else
  «doubtful».
* **One line per player.** However many pages said it, for however many matches: the last word, since when, who said it, how many
  lists he has missed and the last list it was checked against (``Entry``); what came before is his history (``history``).

AS OF A MOMENT, STRICTLY. Nothing read after ``at`` counts: a fact is read with ``retrieved_at <= at`` (and before the kick-off of its
own match), an official list with ``fetched_at <= at``. The bank of a match that has been played, asked as of its kick-off, is what it
was then.

WHAT IT NEVER DOES. It writes nothing; it calls no model and no search; it changes no status, no probability and no pick; it tells no
player from a name the linker finds ambiguous. ``scripts/ia_team_bank.py`` shows it and measures it again (``measure``).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.ai import web_players
from fbi.ai.evidence import WHOLE_LIST
from fbi.core import match_state, sided

VERSION: Final = "team-bank-v1"
HISTORY: Final = timedelta(days=60)
"""How far back the matches of a team are read: its words, and the official lists that say who usually plays."""
CARRY: Final = timedelta(days=60)
"""An absence is carried at most this long after the kick-off of the match of its last word: as far as the measure reaches. The ones
whose last word was 30 to 60 days old held no less than the newer ones (module docstring), so nothing ends them sooner."""
NEWS_DAYS: Final = timedelta(days=14)

State = Literal["out", "doubtful", "available"]
Validity = Literal["current", "carried", "superseded", "expired"]
Regular = Literal["usual", "sometimes", "never", "unknown"]
ORDER: Final[tuple[State, ...]] = ("out", "available", "doubtful")
"""When the words of ONE match disagree about a player: «out» when any says so, else «available», else «doubtful» (as measured)."""
STATES: Final[dict[str, State]] = {"out": "out", "doubtful": "doubtful", "available": "available", "starts": "available"}
KINDS: Final = ("injury", "suspension", "doubtful")
REASONS: Final = ("said_for_this_match", "nothing_new_since", "newer_word", "suspension_of_another_match", "too_old")


@dataclass(frozen=True, slots=True)
class Word:
    """One stored fact of who plays, as the bank reads it: who, what, for which match, who said it."""

    id: int
    fixture_id: int
    player: int
    name: str
    kind: str
    state: State
    origin: str
    source: str
    retrieved_at: datetime


@dataclass(frozen=True, slots=True)
class Match:
    """A match of the team: when, against whom, and its official matchday list when it is known and whole."""

    fixture_id: int
    kickoff: datetime
    rival: str = ""
    listed: frozenset[int] | None = None
    """The players the team named for it (the eleven and the bench); None while it is not known, or not whole (``WHOLE_LIST``)."""
    ahead: bool = False
    """It has not been played as of the moment the bank was asked for."""


@dataclass(frozen=True, slots=True)
class Said:
    """What the words of ONE match say of one player."""

    player: int
    name: str
    state: State
    kinds: tuple[str, ...]
    sources: tuple[str, ...]
    by_provider: bool
    evidence: tuple[int, ...]
    web: tuple[tuple[int, str], ...] = ()
    """(fact, outlet) of each word of the web, in the order they were read: ``sources`` says who, not which fact each one told."""


@dataclass(slots=True)
class Absence:
    """An absence the bank carries: its last word, and what the official lists of the team have said since."""

    said: Said
    since: datetime
    """The kick-off of the match of the FIRST word of this run of absences."""
    told_at: datetime
    """The kick-off of the match of the last word."""
    fixture_id: int
    missed: int = 0
    """The official lists of the team since the last word that did not name him."""
    checked_at: datetime | None = None
    """The kick-off of the last official list it was set against (the one of its own match included); None: none yet."""
    before: tuple[int, int] = (0, 0)
    """(official lists of the team read before the first word, how many of them named him)."""


@dataclass(frozen=True, slots=True)
class Entry:
    """One line of the bank: what is known of one player of the team for a match (or as of a moment)."""

    player: int
    name: str
    state: State
    kinds: tuple[str, ...]
    validity: Validity
    reason: str
    since: datetime | None
    told_at: datetime
    fixture_id: int
    """The match of the last word."""
    sources: tuple[str, ...]
    by_provider: bool
    missed: int
    checked_at: datetime | None
    regular: Regular
    evidence: tuple[int, ...]
    web: tuple[tuple[int, str], ...] = ()
    """(fact, outlet) of each word of the web it rests on, the first one first (``Said.web``); empty when only the provider told it."""


@dataclass(frozen=True, slots=True)
class Change:
    """One step of a player's history: what a match's words said of him, or what its official list did."""

    at: datetime
    fixture_id: int
    what: Literal["told_out", "told_doubtful", "told_available", "listed", "not_listed"]
    sources: int = 0


def said(words: Iterable[Word]) -> dict[int, Said]:
    """What the words of ONE match say of each player (``ORDER``), with every source that said it and every fact it rests on. Pure."""
    by_player: dict[int, list[Word]] = defaultdict(list)
    for w in words:
        by_player[w.player].append(w)
    out: dict[int, Said] = {}
    for player, rows in by_player.items():
        state = next(s for s in ORDER if any(w.state == s for w in rows))
        mine = sorted((w for w in rows if w.state == state), key=lambda w: (w.retrieved_at, w.id))
        out[player] = Said(player, mine[-1].name, state, tuple(sorted({w.kind for w in mine})),
                           tuple(sorted({w.source for w in mine if w.origin == "web" and w.source})),
                           any(w.origin == "provider" for w in mine), tuple(w.id for w in mine),
                           tuple((w.id, w.source) for w in mine if w.origin == "web" and w.source))
    return out


@dataclass(frozen=True, slots=True)
class Step:
    """One match of the walk of a team: what the bank carried TO it, what its own words say, and the official lists read before it."""

    match: Match
    carried: Mapping[int, Absence]
    own: Mapping[int, Said]
    lists: tuple[frozenset[int], ...]

    def before(self, player: int) -> tuple[int, int]:
        """(official lists of the team read before this match, how many of them named the player)."""
        return len(self.lists), sum(player in one for one in self.lists)


def walk(matches: Sequence[Match], words: Mapping[int, Sequence[Word]]) -> Iterator[Step]:
    """Each match of a team in the order they are played, with what the bank CARRIED to it - the absences told at earlier matches that
    no official list and no newer word has ended, before a word of this match is read - and what its own words say. Pure: the one
    walk the bank shows and the measure counts."""
    state: dict[int, Absence] = {}
    lists: list[frozenset[int]] = []
    for m in sorted(matches, key=lambda x: (x.kickoff, x.fixture_id)):
        own = said(words.get(m.fixture_id, ()))
        yield Step(m, {p: replace(a) for p, a in state.items()}, own, tuple(lists))
        if m.listed is not None:
            for player in [p for p in state if p in m.listed]:
                del state[player]  # he was named: the absence is over
            for a in state.values():
                a.missed += 1
                a.checked_at = m.kickoff
        for player, s in own.items():
            if s.state == "available":
                state.pop(player, None)  # a newer word ends it
            elif s.state == "out" and not (m.listed is not None and player in m.listed):
                old = state.get(player)
                state[player] = Absence(s, old.since if old else m.kickoff, m.kickoff, m.fixture_id, 0,
                                        m.kickoff if m.listed is not None else None,
                                        old.before if old else (len(lists), sum(player in one for one in lists)))
        if m.listed is not None:
            lists.append(m.listed)


def regular(before: tuple[int, int]) -> Regular:
    """How often the team named him before the first word of his absence: of at least two official lists, in half or more (``usual``),
    in fewer (``sometimes``) or in none (``never``); with fewer than two lists nobody knows (``unknown``). Pure."""
    seen, was_in = before
    if seen < 2:
        return "unknown"
    return "never" if was_in == 0 else "usual" if 2 * was_in >= seen else "sometimes"


def carries(absence: Absence, *, when: datetime) -> tuple[Validity, str]:
    """Is an absence of an earlier match carried to a match kicked off at ``when``, with no word of that match about the player? Pure."""
    if absence.said.kinds == ("suspension",):
        return "expired", "suspension_of_another_match"
    if when - absence.told_at > CARRY:
        return "expired", "too_old"
    return "carried", "nothing_new_since"


_VALIDITY: Final[dict[str, int]] = {"current": 0, "carried": 1, "superseded": 2, "expired": 3}
_REGULAR: Final[dict[str, int]] = {"usual": 0, "sometimes": 1, "unknown": 2, "never": 3}


def entries(step: Step) -> list[Entry]:
    """The lines of the bank for the match of a step: what the match says itself (``current``), what is carried to it, and what was
    carried and no longer is (``superseded``, ``expired``) - one line per player and state. Pure."""
    when, here, carried, own = step.match.kickoff, step.match.fixture_id, step.carried, step.own
    out: list[Entry] = []
    for player, s in own.items():
        old = carried.get(player)
        absent = s.state == "out"
        out.append(Entry(player, s.name, s.state, s.kinds, "current", "said_for_this_match", (old.since if old else when) if absent else None,
                         when, here, s.sources, s.by_provider, old.missed if old and absent else 0, old.checked_at if old and absent else None,
                         regular(old.before if old else step.before(player)), s.evidence, s.web))
    for player, a in carried.items():
        newer = own.get(player)
        if newer is not None and newer.state == "out":
            continue  # said again for this match: its line is the current one
        validity, reason = carries(a, when=when) if newer is None else ("superseded", "newer_word")
        out.append(Entry(player, a.said.name, "out", a.said.kinds, validity, reason, a.since, a.told_at, a.fixture_id, a.said.sources,
                         a.said.by_provider, a.missed, a.checked_at, regular(a.before), a.said.evidence, a.said.web))
    return sorted(out, key=lambda e: (_VALIDITY[e.validity], ORDER.index(e.state), _REGULAR[e.regular], -e.missed, e.name, e.player))


def history(matches: Sequence[Match], words: Mapping[int, Sequence[Word]]) -> dict[int, list[Change]]:
    """The history of every player somebody spoke of, oldest first: what each match's words said of him and, from his first word on,
    whether each official list of the team named him. Pure."""
    out: dict[int, list[Change]] = {}
    for m in sorted(matches, key=lambda x: (x.kickoff, x.fixture_id)):
        own = said(words.get(m.fixture_id, ()))
        for player, s in own.items():
            what: Literal["told_out", "told_doubtful", "told_available"] = (
                "told_out" if s.state == "out" else "told_available" if s.state == "available" else "told_doubtful")
            out.setdefault(player, []).append(Change(m.kickoff, m.fixture_id, what, len(s.sources) + int(s.by_provider)))
        if m.listed is not None:
            for player, steps in out.items():
                steps.append(Change(m.kickoff, m.fixture_id, "listed" if player in m.listed else "not_listed"))
    return out


# ── the measure: the same walk, set against the official lists ──────────────────────────────────────────────────────────────

Tally = dict[tuple[str, str], list[int]]
"""(what is counted, its value) -> [cases, the ones in which the player was NOT in the official list of the match]."""


def judge(matches: Sequence[Match], words: Mapping[int, Sequence[Word]], *, since: datetime, into: Tally) -> None:
    """Add to ``into`` what the walk of ONE team says against the official lists of its matches kicked off after ``since``: every
    absence the bank carried to a match with a whole list, by what the match's own research said of the player. Pure but for ``into``."""

    def count(what: str, value: str, held: bool) -> None:
        got = into.setdefault((what, value), [0, 0])
        got[0] += 1
        got[1] += int(held)

    for step in walk(matches, words):
        m = step.match
        if m.listed is None or m.kickoff <= since:
            continue
        for e in entries(step):
            held = e.player not in m.listed
            if e.validity == "current":
                if e.state == "out":  # a doubt or a return said for this match is counted with the absence it replaces, below
                    count("carried_and_said_again" if e.player in step.carried else "new_at_this_match", "out", held)
            elif e.validity == "superseded":
                count("carried_and_newer_word", step.own[e.player].state, held)
            elif e.reason == "suspension_of_another_match":
                count("suspension_of_another_match", "all", held)
            elif e.validity == "carried":
                count("carried_nothing_new", "all", held)
                count("carried_by_lists_missed", "0" if e.missed == 0 else "1" if e.missed == 1 else "2+", held)
                count("carried_by_regular", e.regular, held)
                count("carried_by_age", "30 days or less" if m.kickoff - e.told_at <= timedelta(days=30) else "more than 30 days", held)
            else:
                count("expired", e.reason, held)


# ── reading ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

MATCHES_SQL: Final = """
SELECT f.id, f.kickoff_at, f.status_short, f.home_team_id, f.away_team_id, th.name AS home, ta.name AS away
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE (%(every)s OR f.home_team_id = ANY(%(teams)s) OR f.away_team_id = ANY(%(teams)s))
   AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(until)s
 ORDER BY f.kickoff_at, f.id
"""
LISTS_SQL: Final = f"""
SELECT lp.fixture_id, lp.team_side, array_agg(DISTINCT lp.provider_player_id) AS players
  FROM {sided.as_of(sided.LINEUPS, "at")} l
  JOIN {sided.as_of(sided.PLAYERS, "at")} lp ON lp.fixture_id = l.fixture_id AND lp.team_side = l.team_side AND lp.source = l.source
 WHERE l.fixture_id = ANY(%(fixtures)s) AND l.fetched_at <= %(at)s
 GROUP BY 1, 2
"""
WORDS_SQL: Final = """
SELECT e.id, e.fixture_id, e.team_id, e.origin, e.kind, e.attributes->>'assertion' AS assertion, e.source_domain, e.retrieved_at,
       e.attributes->>'player_name' AS player_name, e.attributes->>'squad_player_id' AS told, e.provider_player_id,
       COALESCE(e.attributes->>'claim_as_written', e.claim) AS written
  FROM ai.evidence e JOIN core.fixtures f ON f.id = e.fixture_id
 WHERE e.fixture_id = ANY(%(fixtures)s) AND e.subject_type IS NULL AND e.origin IN ('web', 'provider')
   AND e.kind IN ('injury', 'suspension', 'doubtful') AND NOT (e.attributes ? 'news_type')
   AND e.retrieved_at <= %(at)s AND e.retrieved_at <= f.kickoff_at
 ORDER BY e.retrieved_at, e.id
"""
"""Who plays, as v1 keeps it (untyped rows only: what research v2 writes is another bank, read apart): never what the reader of the
news wrote, never a fact read after the kick-off of its own match or after the moment that is asked."""
NEWS_SQL: Final = """
SELECT e.id, e.fixture_id, f.kickoff_at, e.attributes->>'news_type' AS news_type, e.attributes->>'news_level' AS news_level,
       e.attributes->>'person' AS person, e.attributes->>'event_day' AS event_day, e.status, e.source_domain, e.published_at,
       e.retrieved_at, e.claim
  FROM ai.evidence e JOIN core.fixtures f ON f.id = e.fixture_id
 WHERE e.team_id = %(team)s AND e.fixture_id = ANY(%(fixtures)s) AND e.subject_type IS NULL AND e.origin = 'web'
   AND e.attributes ? 'news_type' AND e.retrieved_at <= %(at)s AND e.retrieved_at > %(since)s AND e.status <> 'OUTDATED'
 ORDER BY e.retrieved_at DESC, e.id DESC
"""
"""The news of the team's matches (``fbi.ai.news_reader``, IA-555), newest first: its own sentence in Spanish, never a page's text."""


@dataclass(frozen=True, slots=True)
class Read:
    """What was read for one or several teams, as of a moment: each team's matches and the words of each match, by team."""

    at: datetime
    matches: Mapping[int, tuple[Match, ...]]
    words: Mapping[int, Mapping[int, tuple[Word, ...]]]
    left: Mapping[str, int]
    """The facts that entered no bank, and why: nobody the squads know, or a player of neither team."""


def read(conn: psycopg.Connection[Any], teams: Sequence[int] | None, *, at: datetime, ahead: timedelta = timedelta(days=10),
         back: timedelta = HISTORY) -> Read:
    """The matches of ``teams`` (None: every team with a match in the window) from ``back`` before ``at`` to ``ahead`` after it, their
    official lists as known at ``at`` and what was said of who plays for each. Reads only, in four statements whatever the teams."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(MATCHES_SQL, {"every": teams is None, "teams": [int(t) for t in teams or ()], "since": at - back, "until": at + ahead})
        fixtures = {int(r["id"]): dict(r) for r in cur.fetchall()}
        ids = sorted(fixtures)
        cur.execute(LISTS_SQL, {"fixtures": ids, "at": at})
        listed = {(int(r["fixture_id"]), str(r["team_side"])): frozenset(int(x) for x in r["players"] or []) for r in cur.fetchall()}
        cur.execute(WORDS_SQL, {"fixtures": ids, "at": at})
        rows = [dict(r) for r in cur.fetchall()]
        every = sorted({int(t) for f in fixtures.values() for t in (f["home_team_id"], f["away_team_id"])})
        untold = any(r["origin"] == "web" and not _digits(r["told"]) and r["player_name"] for r in rows)
        members: dict[int, list[dict[str, Any]]] = defaultdict(list)
        if untold:
            cur.execute(web_players.SQUADS_SQL, {"teams": every})
            for r in cur.fetchall():
                members[int(r["team_id"])].append(dict(r))
    wanted = None if teams is None else frozenset(int(t) for t in teams)
    matches: dict[int, list[Match]] = defaultdict(list)
    for fid, f in fixtures.items():
        for side, other in (("home", "away"), ("away", "home")):
            team = int(f[f"{side}_team_id"])
            if wanted is not None and team not in wanted:
                continue
            names = listed.get((fid, side))
            matches[team].append(Match(fid, f["kickoff_at"], str(f[other]), names if names is not None and len(names) >= WHOLE_LIST else None,
                                       f["kickoff_at"] > at and match_state.is_scheduled(f["status_short"])))
    known: dict[int, web_players.Squads] = {}
    words: dict[int, dict[int, list[Word]]] = defaultdict(lambda: defaultdict(list))
    left: dict[str, int] = defaultdict(int)
    for r in rows:
        fid = int(r["fixture_id"])
        f = fixtures[fid]
        state = STATES.get(str(r["assertion"]))
        if r["team_id"] not in (f["home_team_id"], f["away_team_id"]) or state is None:
            left["says nothing of who plays" if state is None else "of neither team"] += 1
            continue
        side = "home" if r["team_id"] == f["home_team_id"] else "away"
        player = r["provider_player_id"] if r["origin"] == "provider" else int(r["told"]) if _digits(r["told"]) else None
        if player is None and r["origin"] == "web" and r["player_name"]:
            if fid not in known:
                squad = members.get(int(f["home_team_id"]), []) + members.get(int(f["away_team_id"]), [])
                known[fid] = web_players.squads((int(f["home_team_id"]), str(f["home"])), (int(f["away_team_id"]), str(f["away"])), squad)
            placed = web_players.place(str(r["player_name"]), str(r["written"] or ""), side=side, known=known[fid])
            player, side = placed.player_id, placed.side
        if player is None:
            left["player not told"] += 1
            continue
        team = int(f[f"{side}_team_id"])
        if wanted is not None and team not in wanted:
            continue
        words[team][fid].append(Word(int(r["id"]), fid, int(player), str(r["player_name"] or ""), str(r["kind"]), state, str(r["origin"]),
                                     str(r["source_domain"] or ""), r["retrieved_at"]))
    return Read(at, {t: tuple(rows) for t, rows in matches.items()},
                {t: {fid: tuple(ws) for fid, ws in per.items()} for t, per in words.items()}, dict(left))


def _digits(value: Any) -> bool:
    return value is not None and str(value).isdigit() and len(str(value)) <= 12


@dataclass(frozen=True, slots=True)
class Sheet:
    """The bank of one team as of a moment: the match it is read for (its next one; None when it has none ahead), one line per
    player, and each player's history."""

    team: int
    at: datetime
    match: Match | None
    lines: tuple[Entry, ...]
    history: Mapping[int, tuple[Change, ...]]
    last_list_at: datetime | None
    """The kick-off of the last official list of the team that was read: what every line was last checked against."""


def sheet(got: Read, team: int, *, fixture_id: int | None = None) -> Sheet:
    """The bank of ``team`` from what was read: for the match ``fixture_id`` - what the bank said for it before its kick-off - or, left
    out, for its next match; with none ahead, what it carries as of the moment of the read. Pure."""
    matches = got.matches.get(team, ())
    words = got.words.get(team, {})
    if fixture_id is not None:
        target = next((m for m in matches if m.fixture_id == fixture_id), None)
    else:
        target = next((m for m in matches if m.ahead), None)
    if target is None:  # no match ahead: the walk closes at the moment of the read, on a match nobody plays
        target = Match(0, got.at, ahead=True)
        scope = [m for m in matches if m.kickoff <= got.at and not m.ahead]
    else:
        scope = [m for m in matches if (m.kickoff, m.fixture_id) < (target.kickoff, target.fixture_id)]
    last = next(step for step in walk([*scope, target], words) if step.match is target)
    lists = [m.kickoff for m in scope if m.listed is not None]
    return Sheet(team, got.at, target if target.fixture_id else None, tuple(entries(last)),
                 {p: tuple(steps) for p, steps in history([*scope, target], words).items()}, max(lists) if lists else None)


def unheard(got: Read, team: int, fixture_id: int, *, at: datetime) -> list[Entry]:
    """The absences carried to a match that may be told to a reader (IA-569 in the chronicle, IA-572 in the news of the match): still out
    for all the bank knows, nobody has spoken of him again, a player the team was naming before - never one it was not -, and the last
    word is of a match that has been PLAYED: «fue baja el…» of a match still ahead is not true yet. The ones the team named most first,
    then the newest word. Pure."""
    found = [e for e in sheet(got, team, fixture_id=fixture_id).lines
             if e.validity == "carried" and e.state == "out" and e.regular in ("usual", "sometimes") and e.evidence and e.told_at < at]
    return sorted(found, key=lambda e: (e.regular != "usual", -e.told_at.timestamp()))


def news(conn: psycopg.Connection[Any], team: int, fixtures: Sequence[int], *, at: datetime) -> list[dict[str, Any]]:
    """The news of the team's matches of the last ``NEWS_DAYS`` as the reader of the news kept them, newest first. Reads only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(NEWS_SQL, {"team": team, "fixtures": list(fixtures), "at": at, "since": at - NEWS_DAYS})
        return [dict(r) for r in cur.fetchall()]


AHEAD_SQL: Final = """
SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id FROM core.fixtures f
 WHERE f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s AND f.status_short = ANY(%(scheduled)s)
 ORDER BY f.kickoff_at, f.id
"""
NAMES_SQL: Final = "SELECT id, name FROM core.teams WHERE id = ANY(%(teams)s)"


def ahead(conn: psycopg.Connection[Any], *, at: datetime, within: timedelta) -> list[dict[str, Any]]:
    """The matches still to be played that kick off within ``within`` of ``at``, soonest first. Reads only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(AHEAD_SQL, {"at": at, "until": at + within, "scheduled": sorted(match_state.SCHEDULED)})
        return [dict(r) for r in cur.fetchall()]


def names(conn: psycopg.Connection[Any], teams: Iterable[int]) -> dict[int, str]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(NAMES_SQL, {"teams": sorted({int(t) for t in teams})})
        return {int(r["id"]): str(r["name"]) for r in cur.fetchall()}


def due(got: Read, fixtures: Iterable[Mapping[str, Any]]) -> list[tuple[int, int, Entry]]:
    """WHAT SHOULD BE ASKED AGAIN: for each match ahead, the absences the bank carries to it of players the team was naming before
    - (match, team, line). The research of the match has said nothing of them yet; one in five is back by then, three in ten of the
    ones who usually play (module docstring), so they are the first thing a search of the match should settle. Pure."""
    out: list[tuple[int, int, Entry]] = []
    for f in fixtures:
        for team in (int(f["home_team_id"]), int(f["away_team_id"])):
            for line in sheet(got, team, fixture_id=int(f["id"])).lines:
                if line.validity == "carried" and line.regular in ("usual", "sometimes"):
                    out.append((int(f["id"]), team, line))
    return out


PROVENANCE: Final = ("source", "link", "published", "event", "event_day", "match", "team", "about", "names_player", "player_told", "status", "rights",
                     "may_be_shown", "checked_again")
PROVENANCE_SQL: Final = """
SELECT e.origin, (e.attributes ? 'news_type') AS news, COALESCE(e.attributes->>'scope' = 'general', false) AS general, count(*) AS facts,
       count(*) FILTER (WHERE COALESCE(e.source_name, '') <> '') AS source,
       count(*) FILTER (WHERE e.source_url IS NOT NULL OR e.payload_hash IS NOT NULL) AS link,
       count(*) FILTER (WHERE e.published_at IS NOT NULL) AS published,
       count(*) FILTER (WHERE e.event_at IS NOT NULL) AS event,
       count(*) FILTER (WHERE e.attributes ? 'event_day') AS event_day,
       count(*) FILTER (WHERE e.fixture_id IS NOT NULL) AS match,
       count(*) FILTER (WHERE e.team_id IS NOT NULL) AS team,
       count(*) FILTER (WHERE e.fixture_id IS NOT NULL OR e.team_id IS NOT NULL OR e.attributes->>'person' IS NOT NULL
                          OR e.attributes->>'competition' IS NOT NULL
                          OR (jsonb_typeof(e.attributes->'teams') = 'array' AND e.attributes->'teams' <> '[]'::jsonb)) AS about,
       count(*) FILTER (WHERE e.attributes->>'player_name' IS NOT NULL) AS names_player,
       count(*) FILTER (WHERE e.attributes->>'player_name' IS NOT NULL
                          AND (e.attributes ? 'squad_player_id' OR e.provider_player_id IS NOT NULL)) AS player_told,
       count(*) FILTER (WHERE e.status IS NOT NULL) AS status,
       count(*) FILTER (WHERE e.attributes ? 'rights') AS rights,
       count(*) FILTER (WHERE e.attributes->'rights'->>'publish' IN ('summary', 'link')) AS may_be_shown,
       count(*) FILTER (WHERE e.last_seen_at > e.retrieved_at) AS checked_again
  FROM ai.evidence e
 WHERE e.subject_type IS NULL AND e.origin IN ('web', 'provider') AND e.retrieved_at > %(since)s AND e.retrieved_at <= %(at)s
 GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
"""
"""What each fact of v1 written in a window keeps of what the owner asked every fact to keep (8.2), by who wrote it: the provider's
report, the reader of who plays, the reader of the news of a match and the one of the general news, which is of no match: ``about`` is
whether it says who it is about - a match, a team, a person or a competition. Counts only: no sentence is read."""


def provenance(conn: psycopg.Connection[Any], *, at: datetime, days: int) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PROVENANCE_SQL, {"at": at, "since": at - timedelta(days=days)})
        return [dict(r) for r in cur.fetchall()]


__all__ = ["AHEAD_SQL", "CARRY", "HISTORY", "KINDS", "LISTS_SQL", "MATCHES_SQL", "NAMES_SQL", "NEWS_DAYS", "NEWS_SQL", "ORDER", "PROVENANCE",
           "PROVENANCE_SQL", "REASONS", "STATES", "VERSION", "WORDS_SQL", "Absence", "Change", "Entry", "Match", "Read", "Regular", "Said",
           "Sheet", "State", "Step", "Tally", "Validity", "Word", "ahead", "carries", "due", "entries", "history", "judge", "names", "news",
           "provenance", "read", "regular", "said", "sheet", "walk"]
