"""Whether a man on the provider's list of absences is out, in doubt or plays - one answer for the chronicle, the picks and the page (IA-647):
``absence-word-v1``.

WHY. The list files nearly everybody as «Missing Fixture», and the chronicle told each of them as certain. Aston Villa - Liverpool, 30 Dec 2026: «No cuenta
con B. Barcola, M. Kerkez ni V. van Dijk», with the two clubs, the BBC and three more outlets, read by PrediGol for that match, giving van Dijk, Barcola,
Gakpo, Gravenberch, Lindelof and Alysson as doubts. The page of news said so, and so did the picks (IA-642); the chronicle beside them did not.

Of the 1,043 men the list had out in the last chronicle before kick-off of the matches of 14 to 30 Dec 2026 whose official squads are whole, 89 were in the squad
(9 %) - 24 of them on the official sheet PrediGol already had, K. Yildiz of Juventus among them. With this rule:

    told as out                                                                 944     32 in the squad (3 %)
    in doubt: the press of the match only doubts him                             25     10 (40 %)
    in doubt: it names three or more absent men of his team, and not him         45     20 (44 %)
    in doubt: the list fails in his competition                                   2      0
    not told: he is on the official sheet, or back from his ban                  27     27

WHAT. In this order, for each man listed:

1. THE OFFICIAL SQUAD HAS THE LAST WORD. In the eleven or on the bench, he is nobody's absence; not in it, when it is whole (``evidence.WHOLE_LIST``), he is out
   and there is no doubt left.
2. THE PRESS OF THE MATCH, of that very player (``squad_player_id``, IA-553), held as confirmed or probable. Somebody gives him out: he is what the list says,
   and out when it is confirmed, whatever the list doubts. Nobody does, and it is told that he may miss it: a doubt. Confirmed that he can play: a ban is
   over and he plays; an injury the list still has is a doubt, for the two do not agree (the rule of the picks, IA-642).
3. HE IS NOT ON THE PRESS'S LIST: it names ``NAMED_LEAST`` or more absent men of his team and not him. A doubt.
4. THE LIST'S OWN RECORD, judged as the record of any other source (``source_record``: four in five held, twenty judged) and apart for bans, for «Inactive»
   and for everything else: where it fails in this competition, its word alone is a doubt. On 30 Dec 2026, of 60 days: the bans of England's League One (35 of
   48 held) and the «Inactive» of Turkey (36 of 47). It is counted again every day: nobody keeps a list of leagues.

What is stored does not change: it is read again each time, with what is known by then. Pure but for its queries, which only read.

AND THE NEWS SAY THE SAME (IA-654). Aston Villa - Liverpool again, its chronicle written once the official squads were in: «V. van Dijk por una lesión de rodilla;
C. Gakpo y R. Gravenberch también están fuera» and, two paragraphs below, «Virgil van Dijk es duda e Iraola no lo descarta». The list had been read with the squad and
the news had not. ``agrees`` is what a piece of news has to pass to be told beside the list: with the official squad of his team in, that he is out of a man
who is not in it or that he is back of one who is; and before it, of a man told as out, that he is out."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.ai import statement_word
from fbi.ai.absence_cause import NO_CAUSE
from fbi.ai.evidence import WHOLE_LIST
from fbi.ai.gates import typed_visible
from fbi.ai.source_record import MIN_JUDGED, MIN_RATE
from fbi.people.identity.names import alias_key
from fbi.people.two_numbers import in_match

VERSION: Final = "absence-word-v1"
NAMED_LEAST: Final = 3
"""How many absent men of a team the press must name for its silence about another to say something. Of the ones it named one or two of, too few were
measured to tell."""

Side = Literal["home", "away"]
Word = Literal["out", "doubtful", "plays"]
Why = Literal["listed", "official", "press", "unnamed", "record"]
Kind = Literal["ban", "inactive", "other"]
OUT_TYPE, DOUBT_TYPE = "Missing Fixture", "Questionable"
"""The provider's own two words: what a reader of the list is given is always one of them."""
WINDOW: Final = timedelta(days=60)
"""The matches the record of the list is counted over: in thirty days a league has too few of one kind to judge."""
_BAN: Final = re.compile(r"card|suspen|doping|\bban(ned)?\b", re.I)


def kind_of(reason: str | None) -> Kind:
    """What the list's reason is, for its record: a ban, a word that says nothing («Inactive»), or anything else."""
    return "ban" if _BAN.search(reason or "") else "inactive" if (reason or "").strip().lower() in NO_CAUSE else "other"


@dataclass(frozen=True, slots=True)
class Known:
    """What is known, by a moment, of who plays a match besides the provider's list. Players by the provider's id."""

    confirmed: frozenset[int] = frozenset()
    """Given out by a confirmed fact."""
    out: frozenset[int] = frozenset()
    """Given out by a confirmed or a probable one."""
    doubt: frozenset[int] = frozenset()
    back: frozenset[int] = frozenset()
    """A confirmed fact says that he can play."""
    named: Mapping[str, int] = field(default_factory=dict)
    """How many men of each side the press gives out or in doubt."""
    unplaced: frozenset[str] = frozenset()
    """The words of the names it gives that nobody could tell whose they are: a man who goes by one of them may be on its list."""
    squad: Mapping[str, frozenset[int]] = field(default_factory=dict)
    """The official squad of each side that has one: the eleven and the bench."""
    called: Mapping[str, frozenset[str]] = field(default_factory=dict)
    """The words of the names of each squad (``called``): for a man of the news nobody could tell which of them he is."""
    teams: Mapping[int, str] = field(default_factory=dict)
    """Which side each team with an official squad is, by PrediGol's own number of the team."""
    failed: frozenset[Kind] = frozenset()
    """What the record of the list fails in, in the match's competition."""
    same: Mapping[int, int] = field(default_factory=dict)
    """IA-679: the number the official squad has of a man the list reports under another one of the provider (``fbi.people.two_numbers``): he is in the squad."""

    def has(self, player: int | None, side: str) -> bool:
        """Whether a man is in the official squad of a side."""
        return player is not None and self.same.get(player, player) in self.squad.get(side, frozenset())


def word(player: int, name: str | None, side: str | None, reason: str | None, *, doubtful: bool, known: Known, over: bool = False) -> tuple[Word, Why]:
    """What a man on the list is, and why (see the module). ``doubtful``: the list itself has him in doubt. ``over``: the match has been played, and only the
    official squad says anything else than the list. Pure."""
    listed: Word = "doubtful" if doubtful else "out"
    if known.has(player, side or ""):
        return "plays", "official"
    if len(known.squad.get(side or "", ())) >= WHOLE_LIST:
        return "out", "official"
    if over:
        return listed, "listed"
    if player in known.out:
        return ("out", "press") if player in known.confirmed else (listed, "listed")
    kind = kind_of(reason)
    if player in known.doubt:
        return "doubtful", "press"
    if player in known.back:
        return ("plays" if kind == "ban" else "doubtful"), "press"
    if doubtful:
        return "doubtful", "listed"
    if known.named.get(side or "", 0) >= NAMED_LEAST and not called(name) & known.unplaced:
        return "doubtful", "unnamed"
    return ("doubtful", "record") if kind in known.failed else ("out", "listed")


def called(name: str | None) -> frozenset[str]:
    """The words of a name that tell whose it is: neither the initials nor the particles («V. van Dijk»: dijk), unless there is nothing else («H. Son»)."""
    words = alias_key(name or "").split()
    return frozenset(w for w in words if len(w) > 3) or frozenset(w for w in words if len(w) > 1)


PRESS_SQL: Final = """
SELECT CASE e.team_id WHEN f.home_team_id THEN 'home' WHEN f.away_team_id THEN 'away' END AS side, e.status, e.attributes->>'assertion' AS assertion,
       (e.attributes->>'squad_player_id')::bigint AS player, e.attributes->>'player_name' AS name
  FROM ai.evidence e JOIN core.fixtures f ON f.id = e.fixture_id
 WHERE e.fixture_id = %(fixture)s AND e.origin = 'web' AND (e.subject_type IS NULL OR %(typed)s) AND e.retrieved_at <= %(at)s
   AND e.kind IN ('injury', 'suspension', 'doubtful', 'lineup') AND e.attributes->>'assertion' IN ('out', 'doubtful', 'available', 'starts')
   AND e.status IN ('CONFIRMED', 'PROBABLE', 'CONTRADICTORY')
"""
SQUAD_SQL: Final = """
SELECT lp.fixture_id, lp.team_side AS side, CASE lp.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END AS team,
       array_agg(DISTINCT lp.provider_player_id) AS players, array_agg(DISTINCT lp.player_name) AS names,
       jsonb_object_agg(lp.provider_player_id, lp.player_name) FILTER (WHERE lp.provider_player_id > 0) AS men
  FROM core.fixture_lineup_players_sided lp JOIN core.fixtures f ON f.id = lp.fixture_id
 WHERE lp.fixture_id = ANY(%(fixtures)s) AND lp.source = 'api-football'
   AND EXISTS (SELECT 1 FROM core.fixture_lineups l
                WHERE l.fixture_id = lp.fixture_id AND l.source = lp.source AND coalesce(l.first_seen_at, l.fetched_at) <= %(at)s)
 GROUP BY 1, 2, 3
"""
"""The official squads of some matches, once PrediGol has seen them (``first_seen_at``: they are asked for again after it)."""
REPORTED_SQL: Final = """
SELECT o.fixture_id, o.provider_team_id = th.provider_team_id AS at_home, o.provider_player_id AS man, max(o.player_name) AS name
  FROM core.player_availability_obs o JOIN core.fixtures f ON f.id = o.fixture_id JOIN core.teams th ON th.id = f.home_team_id
 WHERE o.fixture_id = ANY(%(fixtures)s) AND o.observed_at <= %(at)s AND o.provider_player_id > 0 GROUP BY 1, 2, 3
"""
"""The men the list has reported of some matches."""
SAID_SQL: Final = """
SELECT e.fixture_id, CASE e.team_id WHEN f.home_team_id THEN 'home' WHEN f.away_team_id THEN 'away' END AS side,
       coalesce(e.provider_player_id, CASE WHEN e.attributes->>'squad_player_id' ~ '^[0-9]{1,9}$' THEN (e.attributes->>'squad_player_id')::int END) AS man,
       e.attributes->>'player_name' AS name, min(e.retrieved_at) AS at
  FROM ai.evidence e JOIN core.fixtures f ON f.id = e.fixture_id
 WHERE e.fixture_id = ANY(%(fixtures)s) AND (e.subject_type IS NULL OR %(typed)s) AND e.kind IN ('injury', 'suspension', 'doubtful')
   AND coalesce(e.attributes->>'assertion', 'out') IN ('out', 'doubtful')
 GROUP BY 1, 2, 3, 4
UNION ALL
SELECT o.fixture_id, CASE o.provider_team_id WHEN th.provider_team_id THEN 'home' WHEN ta.provider_team_id THEN 'away' END, o.provider_player_id, max(o.player_name), min(o.observed_at)
  FROM core.player_availability_obs o JOIN core.fixtures f ON f.id = o.fixture_id JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE o.fixture_id = ANY(%(fixtures)s) AND o.source = 'api-football' AND o.status = 'LISTED'
 GROUP BY 1, 2, 3
 ORDER BY 1, 5, 3
"""
"""The men the press or the list had out of some matches or in doubt for them, each with the hour it was first said. What was thought of a report later is not told: its status changes."""
RECORD_SQL: Final = """
WITH m AS MATERIALIZED (
  SELECT f.id, f.kickoff_at, th.provider_team_id AS home, ta.provider_team_id AS away
    FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
   WHERE f.competition_season_id = %(season)s AND f.status_group = 'finished' AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(until)s
), o AS (
  SELECT DISTINCT ON (x.fixture_id, x.provider_player_id) x.fixture_id, x.provider_player_id AS player, x.provider_team_id AS team, x.status, x.absence_type, x.reason
    FROM core.player_availability_obs x JOIN m ON m.id = x.fixture_id
   WHERE x.source = 'api-football' AND x.observed_at <= m.kickoff_at
   ORDER BY x.fixture_id, x.provider_player_id, x.observed_at DESC
), l AS MATERIALIZED (
  SELECT lp.fixture_id, lp.team_side, lp.provider_player_id AS player
    FROM core.fixture_lineup_players_sided lp WHERE lp.fixture_id IN (SELECT id FROM m) AND lp.source = 'api-football' GROUP BY 1, 2, 3
), w AS (
  SELECT fixture_id, team_side FROM l GROUP BY 1, 2 HAVING count(*) >= %(whole)s
)
SELECT o.reason, count(*) AS judged, count(*) FILTER (WHERE l.player IS NULL) AS held
  FROM o JOIN m ON m.id = o.fixture_id
  JOIN w ON w.fixture_id = o.fixture_id AND w.team_side = CASE o.team WHEN m.home THEN 'home' WHEN m.away THEN 'away' END
  LEFT JOIN l ON l.fixture_id = w.fixture_id AND l.team_side = w.team_side AND l.player = o.player
 WHERE o.status = 'LISTED' AND o.absence_type NOT LIKE 'Quest%%'
 GROUP BY 1
"""
"""How the list held in the matches of a season already played: of the men it had out when the match began, by its reason, how many were not in the official
squad of their team - of the squads that are whole."""


def failed(rows: Iterable[tuple[str | None, int, int]]) -> frozenset[Kind]:
    """What the list fails in, from its record by reason (reason, judged, held). Pure."""
    judged: dict[Kind, list[int]] = {}
    for reason, n, held in rows:
        of = judged.setdefault(kind_of(reason), [0, 0])
        of[0] += n
        of[1] += held
    return frozenset(k for k, (n, held) in judged.items() if n >= MIN_JUDGED and held * MIN_RATE[1] < n * MIN_RATE[0])


def record(conn: psycopg.Connection[Any], season_id: int, *, at: datetime) -> frozenset[Kind]:
    """What the list fails in, in a season of a competition, over the ``WINDOW`` before the day of ``at``: the same answer the whole day."""
    until = at.replace(hour=0, minute=0, second=0, microsecond=0)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(RECORD_SQL, {"season": season_id, "since": until - WINDOW, "until": until, "whole": WHOLE_LIST})
        return failed((r["reason"], int(r["judged"]), int(r["held"])) for r in cur.fetchall())


def squads_of(conn: psycopg.Connection[Any], fixtures: Collection[int], *, at: datetime) -> dict[int, Known]:
    """The matches of ``fixtures`` with an official squad by ``at``, each with what it says and nothing else."""
    if not fixtures:
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SQUAD_SQL, {"fixtures": sorted(fixtures), "at": at})
        found: dict[int, list[Mapping[str, Any]]] = {}
        for r in cur.fetchall():
            found.setdefault(int(r["fixture_id"]), []).append(r)
        reported: dict[tuple[int, str], dict[int, str | None]] = {}
        if found:
            cur.execute(REPORTED_SQL, {"fixtures": sorted(found), "at": at})
            for r in cur.fetchall():
                reported.setdefault((int(r["fixture_id"]), "home" if r["at_home"] else "away"), {})[int(r["man"])] = r["name"]
    same = {fid: {man: number for r in rows for number, man in in_match(conn, {int(k): v for k, v in (r["men"] or {}).items()}, reported.get((fid, str(r["side"])), {})).items()}
            for fid, rows in found.items()}
    return {fid: Known(same=same[fid], squad={str(r["side"]): frozenset(int(p) for p in r["players"] if p is not None) for r in rows},
                       called={str(r["side"]): frozenset(w for name in r["names"] for w in called(name)) for r in rows},
                       teams={int(r["team"]): str(r["side"]) for r in rows}) for fid, rows in found.items()}


def said_out(conn: psycopg.Connection[Any], fixtures: Collection[int]) -> list[tuple[int, str | None, int | None, str | None, datetime]]:
    """Of some matches, who was said to be out or in doubt: the match, his side, his number and his name when it was said with them, and when it was first said. For what is asked of
    matches already played (EXP-E10): it is as true of them the day after as a year later."""
    if not fixtures:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SAID_SQL, {"fixtures": sorted(fixtures), "typed": typed_visible(conn)})
        return [(int(r["fixture_id"]), r["side"], None if not r["man"] else int(r["man"]), r["name"], r["at"]) for r in cur.fetchall()]


def known_of(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime, failed: frozenset[Kind] = frozenset()) -> Known:
    """What the press and the official squads say of a match by ``at``."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PRESS_SQL, {"fixture": fixture_id, "at": at, "typed": typed_visible(conn)})
        told: list[Mapping[str, Any]] = list(cur.fetchall())
    return replace(squads_of(conn, (fixture_id,), at=at).get(fixture_id, Known()), failed=failed, **press_of(told))


def press_of(told: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The part of ``Known`` that the press's facts of a match give. Pure."""
    confirmed, out, doubt, back = set(), set(), set(), set()
    named: dict[str, set[int]] = {}
    unplaced: set[str] = set()
    for t in told:
        misses = t["assertion"] in ("out", "doubtful")
        if t["player"] is None:
            if misses:
                unplaced |= called(t["name"])
            continue
        man = int(t["player"])
        if t["status"] == "CONTRADICTORY":
            doubt.add(man)
        elif t["assertion"] == "out":
            out.add(man)
            if t["status"] == "CONFIRMED":
                confirmed.add(man)
        elif t["assertion"] == "doubtful":
            doubt.add(man)
        elif t["status"] == "CONFIRMED":
            back.add(man)
        if misses and t["side"] is not None:
            named.setdefault(str(t["side"]), set()).add(man)
    return {"confirmed": frozenset(confirmed), "out": frozenset(out), "doubt": frozenset(doubt), "back": frozenset(back),
            "named": {side: len(men) for side, men in named.items()}, "unplaced": frozenset(unplaced)}


def agrees(assertion: str | None, player: int | None, name: str | None, side: str | None, *, known: Known, listed: Mapping[int, Word]) -> bool:
    """Whether what a piece of news says of who plays goes with the one answer that is given of that man (IA-654). ``assertion``: «out», «doubtful», «available»,
    «starts» or «info»; None for what nobody holds as true (a rumour, a contradiction). ``listed``: what the list of absences tells of each man (``read``). Pure.

    With the official squad of his team in, two things may still be told: that a man who is not in it is out, and that one who is in it is back. Before it,
    of a man who is told as out - by the list, or by a confirmed fact when the list does not have him -, only that he is out."""
    sides = (side,) if side in ("home", "away") else ("home", "away")
    squads = [known.squad.get(s, frozenset()) for s in sides]
    named = called(name) & frozenset(w for s in sides for w in known.called.get(s, ()))
    if any(known.has(player, s) for s in sides) if player is not None else bool(named):
        return assertion == "available"
    if all(len(squad) >= WHOLE_LIST for squad in squads):
        return assertion == "out"
    out = player is not None and (listed.get(player) == "out" or (player not in listed and player in known.confirmed))
    return not out or assertion == "out"


OF_WHO_PLAYS: Final = re.compile(
    r"\b(?:(?:in)?disponib\w*|bajas?|dudas?|lesi[oó]n\w*|lesionad\w*|ausen\w*|convoca\w*|alineaci\w*|titular\w*|suplen\w*|banquillo|enferm\w*|gripe|fiebre|virus|recuper\w*|"
    r"reaparec\w*|reincorpor\w*|sanci\w*|sancionad\w*|suspen\w*|descart\w*|molesti\w*|evaluad\w*|cont(?:ar|ar[aá]|amos) con|cuenta con|(?:poder|podr[aá]n?|podr[ií]an?) jugar|"
    r"no jugar\w*|entrenamientos?|entren(?:a|an|ó|aron|ado|ados|ar)|forma f[ií]sica|problemas? f[ií]sicos?)\b", re.I)
"""The words of a statement about who plays, in the Spanish the reader of the news writes: wider than the ones that decide what it may write (``news_reader``),
for all it decides is what is left out once the official squad has answered."""


def answered(claim: str, side: str | None, *, known: Known) -> bool:
    """Whether the official squad of the team a statement is told under - of the two, when nobody said whose it is - has already answered it (IA-654): «es imposible
    saber si van Dijk estará disponible», with the squad on the next tab. IA-657: only what was still to be seen, or what the squad denies - a man told as out who is in
    it, or as back who is not (``statement_word``). That one will miss several weeks is as true with the squad as without it. Pure."""
    sides = (side,) if side in ("home", "away") else ("home", "away")
    if any(len(known.squad.get(s, ())) < WHOLE_LIST for s in sides):
        return False
    said = statement_word.of(claim)
    if said is None or said == "pending":
        return said is not None
    of_the_squad = not called(claim).isdisjoint(w for s in sides for w in known.called.get(s, ()))
    return of_the_squad if said == "out" else not of_the_squad


CITED_SQL: Final = """
SELECT e.id, e.status, e.attributes->>'assertion' AS assertion, (e.attributes->>'squad_player_id')::bigint AS player, e.attributes->>'player_name' AS name,
       CASE e.team_id WHEN f.home_team_id THEN 'home' WHEN f.away_team_id THEN 'away' END AS side
  FROM ai.evidence e LEFT JOIN core.fixtures f ON f.id = e.fixture_id
 WHERE e.id = ANY(%(ids)s) AND e.origin = 'web' AND (e.subject_type IS NULL OR %(typed)s) AND e.kind IN ('injury', 'suspension', 'doubtful', 'lineup')
"""


def cited(conn: psycopg.Connection[Any], ids: Collection[int]) -> list[Mapping[str, Any]]:
    """What the facts about who plays that a chronicle cites say, and of whom."""
    if not ids:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CITED_SQL, {"ids": sorted(ids), "typed": typed_visible(conn)})
        return list(cur.fetchall())


def listed_of(absences: Any) -> dict[int, Word]:
    """What a packet's list of absences tells of each man (``content.absences``), once it has been read (``read``). Pure."""
    out: dict[int, Word] = {}
    for side in ("home", "away"):
        found = absences.get(side) if isinstance(absences, Mapping) else None
        for p in (found.get("players") if isinstance(found, Mapping) else None) or ():
            if isinstance(p, Mapping) and isinstance(p.get("player_id"), int):
                out[int(p["player_id"])] = "doubtful" if is_doubt(p.get("type")) else "out"
    return out


def is_doubt(absence_type: str | None) -> bool:
    return (absence_type or "").startswith("Quest")


def not_told(absence_type: Any, reason: Any) -> bool:
    """Whether an entry says a ban is in doubt: nothing a reader is told in words. A man is banned or he is not, and «es duda por sanción» says neither."""
    return is_doubt(None if absence_type is None else str(absence_type)) and kind_of(None if reason is None else str(reason)) == "ban"


def told_type(absence_type: str | None, said: Word) -> str | None:
    """The provider's word for what he is: its own where the two agree."""
    return absence_type if said == ("doubtful" if is_doubt(absence_type) else "out") else DOUBT_TYPE if said == "doubtful" else OUT_TYPE


def read(rows: Collection[Mapping[str, Any]], known: Known, *, over: bool = False) -> list[tuple[Mapping[str, Any], str | None, Why]]:
    """The rows of a list (``provider_player_id``, ``player``: his name, ``side``, ``type``, ``reason``) without the ones of a man who plays, each with the type to
    tell and why. A row with no player keeps its own."""
    out: list[tuple[Mapping[str, Any], str | None, Why]] = []
    for r in rows:
        if r["provider_player_id"] is None:
            out.append((r, r["type"], "listed"))
            continue
        said, why = word(int(r["provider_player_id"]), r["player"], r["side"], r["reason"], doubtful=is_doubt(r["type"]), known=known, over=over)
        if said != "plays":
            out.append((r, told_type(r["type"], said), why))
    return out


__all__ = ["DOUBT_TYPE", "NAMED_LEAST", "OUT_TYPE", "VERSION", "WINDOW", "Kind", "Known", "Why", "Word", "agrees", "answered", "called", "cited", "failed", "is_doubt",
           "kind_of", "known_of", "listed_of", "not_told", "press_of", "read", "record", "said_out", "squads_of", "told_type", "word"]
