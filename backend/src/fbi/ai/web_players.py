"""Who the player of a web fact is, and which of the two teams of the match he plays for (IA-553, fifth axis «Noticias, investigación y
fuentes», step 2).

WHY. The web extractor of production (``fbi.ai.collectors``) writes the player of a fact as a NAME and its team as a SIDE («home» /
«away»), and the collector stored both as they came. Measured in production on 24 Dec 2026:

* None of the 11,499 absences of 14 days carried who the player is: a fact that names «Gerard Gumbau» could not be set against the
  provider's report, against the official matchday list, or against the same player told by another page under «Gumbau».
* In a week, 154 facts named a player who is in the squad of the OTHER team of the match and of nobody in the team they were stored
  under - «Neuer figura como baja del Bayern» kept as an absence of Werder Bremen, three players of Granada as absences of Castellón.
  The reader saw the absence on the wrong team, and so did the chronicle and the news of a pick.
* It can be told by code. The dry run of this module over the 13,896 facts of 14 days that name a player told who he is in 11,547
  (83.1 %) and moved 163 to the other team; of the 93 of those that said «out» in a match already played, none of the players was in
  the matchday list of the team the fact had been written under, and 82 were not in the list of their own team either: they were out.

WHAT IT DOES. ``load`` reads the two squads of the match (``core.squad_members``, with the names ``core.players`` has of each player)
into the catalogue the linker of the code already uses (``fbi.ai.mentions``, ``name-match-v2``: a whole name, a distinctive surname, two
words in a row; a homonym without a second signal links nobody). ``place`` says, of the name an item wrote:

* ``own``    one player, of the squad of the team the item was written under: the fact is his.
* ``both``   one player, in both squads (a loan between the two clubs, a squad not yet updated): the fact stays where it was written.
* ``moved``  one player, of the squad of the other team only, in a sentence that does not name the team it was written under: the fact
             is stored under HIS team. («Yannis Hör no está disponible para el Waldhof Mannheim», written under Viktoria Köln.)
* ``named``  the same, but the sentence names the team it was written under («Weslley Patati (Excelsior) está de nuevo disponible»,
             a player the squads still list at AZ): the sentence may know better than a squad list. Nothing is moved and nobody is told.
* ``seen``   nobody of the two squads, but one player whom the provider itself has put in the team the item was written under - in its
             report of absences in the last year, or in its official list for a match of the last two (IA-570). The stored squad of a
             club leaves out who has been injured for months, and those are the ones the news speaks of: Tzimas at Brighton, Odobert at
             Tottenham, Bradley and Leoni at Liverpool on Boxing Day. Such a player never moves a fact to the other team: what he was
             there last season says nothing of where he plays today. Since IA-622 also whom our own history of clubs (``core.player_spells``)
             has there today: the provider gives no squad of Farnham Town, but it does give the transfer that took Josh Tobin there. And since IA-625 who
             scored, was booked or came on for the team: of the clubs with no squad it is all there is of their players.
* ``called`` nobody by the rules a sentence is read with, but the name of the item IS a name, and it is one player's of the team it was written under
             (IA-625). In prose «Paz», «King» or «Neto» name nobody and «Ng» is too short to be looked for; written as the player of a fact, «Nico
             Paz» is N. Paz of Como, «Perry Ng» P. Ng of Cardiff and «Alisson» the only Alisson of Liverpool. The same last word and a given name
             that may be his or, of a single word, one that nobody else in the two teams has in his name. It never moves a fact either.
* ``spelt``  nobody by the name as written, but one player of the two teams, and of the one the item was written under, whose surname is that
             one but for ONE letter - one more, one less, another one, or two swapped - with the same given name (IA-622): «Dean Bosjnak» is
             Dean Bosnjak, «Yehor Yarmoliuk» Yehor Yarmolyuk. Without it the reader saw the same absence twice, as the provider writes him
             and as the page did. It never moves a fact to the other team.
* ``rival``  the sentence names the team it was written under, and only as the one the match is against («Reece James no jugará contra el Ipswich», written
             under Ipswich): whoever he is, he does not play for it, so the fact goes to the other team (IA-646). When that team's squad has him he is
             told and it is a ``moved``. Until then such a sentence counted as one that «names his team», and four absences of Chelsea were told of
             Ipswich too on 30 Dec 2026: 13 facts of three matches in ten days.
* ``several`` / ``nobody`` / ``no_squad`` / ``no_name``: nobody is told. Abstaining is worth more than guessing.

Measured in production on 26 Dec 2026 (the 1,926 absences and doubts of the web written since the 25th): the squads alone told who the
player was in 1,689 (87.7 %), and with ``seen`` in 1,770 (91.9 %). Of the ones left, sixteen name nobody, a dozen are written in Thai, and
the rest are players the provider does not have or names it does not write.

And on 28 Dec 2026, over the 14,136 facts of 14 days: 1,935 told nobody and 1,827 do with ``spelt`` (78 facts of 54 names, read one by one: the 54
are who it says) and the history of clubs (34 more, and five told of the right man of a surname). Of those that said «out» in a match with its
official list, none was in it. What is left: names in another alphabet (787), the clubs of the sixth to the eighth division of England, whose
squad the provider does not give, and names of one word.

WHAT IT NEVER DOES. It never changes what a fact says, its status or its source; it never tells a player from a name the linker finds
ambiguous; and it writes no rule: the id it finds is kept beside the fact (``attributes.squad_player_id``). IA-554 reads it: the official
matchday list decides the absence of that player (``fbi.ai.evidence.classify``), and what each source said of him is set against that
list to measure the source (``fbi.ai.source_record``).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.ai import mentions
from fbi.core.clock import now

SQUADS_SQL: Final = """
SELECT m.team_id, m.provider_player_id, m.player_name, p.name, p.firstname, p.lastname
  FROM core.squad_members m LEFT JOIN core.players p ON p.provider_player_id = m.provider_player_id
 WHERE m.team_id = ANY(%(teams)s) AND m.provider_player_id IS NOT NULL
 ORDER BY m.team_id, m.provider_player_id
"""

NAMES_SQL: Final = """
SELECT l.provider_player_id, l.player_name, count(*) AS times
  FROM (SELECT DISTINCT provider_player_id AS id FROM core.squad_members WHERE team_id = ANY(%(teams)s) AND provider_player_id IS NOT NULL) m
 CROSS JOIN LATERAL (SELECT provider_player_id, player_name FROM core.fixture_lineup_players
                      WHERE provider_player_id = m.id ORDER BY fixture_id DESC LIMIT %(lists)s) l
 WHERE l.player_name IS NOT NULL
 GROUP BY l.provider_player_id, l.player_name
"""
"""IA-625: the names the provider writes each player of the two squads by in its official lists, wherever he played: «Jesús Santiago» in the squad
of Marítimo is «Yellu Santiago» in the lists, and that is what the news call him."""

SEEN_SQL: Final = """
WITH teams AS (SELECT id, provider_team_id FROM core.teams WHERE id = ANY(%(teams)s)),
     games AS (
    SELECT t.id AS team_id, f.id AS fixture_id, 'home' AS side, f.kickoff_at
      FROM teams t JOIN core.fixtures f ON f.home_team_id = t.id
     WHERE f.kickoff_at >= %(lists_since)s
    UNION ALL
    SELECT t.id, f.id, 'away', f.kickoff_at
      FROM teams t JOIN core.fixtures f ON f.away_team_id = t.id
     WHERE f.kickoff_at >= %(lists_since)s),
     seen AS (
    SELECT g.team_id, w.id, w.called, count(*) AS times, max(g.kickoff_at) AS last_seen
      FROM games g CROSS JOIN LATERAL (
            SELECT p.provider_player_id AS id, p.player_name AS called
              FROM core.fixture_lineup_players_sided p WHERE p.fixture_id = g.fixture_id AND p.team_side = g.side
            UNION ALL
            SELECT who.id, who.called
              FROM core.fixture_events_sided e
             CROSS JOIN LATERAL (VALUES (e.provider_player_id, e.player_name), (e.provider_assist_id, e.assist_name)) AS who(id, called)
             WHERE e.fixture_id = g.fixture_id AND e.team_side = g.side AND e.detail IS DISTINCT FROM 'Own Goal') AS w
     WHERE w.id IS NOT NULL AND w.called IS NOT NULL
     GROUP BY g.team_id, w.id, w.called
    UNION ALL
    SELECT t.id, a.provider_player_id, a.player_name, count(*), max(a.fetched_at)
      FROM teams t JOIN core.player_absences a ON a.provider_team_id = t.provider_team_id
     WHERE a.fetched_at >= %(reports_since)s AND a.provider_player_id IS NOT NULL
     GROUP BY t.id, a.provider_player_id, a.player_name
    UNION ALL
    SELECT t.id, h.provider_player_id, NULL, 0, NULL
      FROM teams t JOIN core.player_spells h ON h.provider_team_id = t.provider_team_id
     WHERE h.valid_to IS NULL AND h.last_evidence >= %(lists_since)s::timestamptz::date)
SELECT s.team_id, s.id AS provider_player_id, s.called AS player_name, s.times, s.last_seen, p.name, p.firstname, p.lastname
  FROM seen s LEFT JOIN core.players p ON p.provider_player_id = s.id
 ORDER BY s.team_id, s.id, s.called
"""
"""IA-570: whom the provider has put in each of the two teams: its official lists of a team's matches and its reports of absences. IA-622: and whom
our own history of clubs has there today (an open streak with a proof of the last two years). IA-625: and who scored, was booked or came on for it
(an own goal is the other team's player). One row of each name he is written by, with the times and the last one."""
LAST_LISTS: Final = 60
"""IA-625: the lists of a player his names are read from: his last ones."""
OFTEN, SHARE = 2, 0.05
"""IA-625: the times, and the part of all of them, the provider has written a name of a player for it to be one of his: in some event of a match the
name is somebody else's (Omar Achouitar under the number of Denis Abdullahu, Isaiah Noel-Williams under that of Zac Williams)."""
LISTS: Final = timedelta(days=730)
REPORTS: Final = timedelta(days=365)

How = Literal["own", "both", "moved", "seen", "called", "spelt", "rival", "named", "several", "nobody", "no_squad", "no_name"]
OUTCOMES: Final[tuple[How, ...]] = ("own", "both", "moved", "seen", "called", "spelt", "rival", "named", "several", "nobody", "no_squad", "no_name")
TOLD: Final[frozenset[How]] = frozenset({"own", "both", "moved", "seen", "called", "spelt"})
"""The outcomes that say who the player is."""
MIN_ALONE: Final = 4
"""IA-625: the letters a name of a single word has at least to be somebody's."""
_LIST: Final = re.compile(r"[,;/&]|\s(?:y|e|o|u|and|or|und|oder|et|ou|en|ve)\s", re.IGNORECASE)
SUFFIXES: Final = frozenset({"junior", "jr", "ii", "iii"})
"""Words after a name that say nothing of who he is («Junior Quitirna» is Armando Quitirna)."""
MIN_SPELT: Final = 5
"""IA-622: the letters a surname has at least for one of them to be wrong: in a shorter one, a letter makes another surname."""
ABOUT_A_PLAYER: Final = frozenset({"injury", "suspension", "doubtful", "lineup"})
"""The kinds of a fact whose player field names a player of the match. In «coach» and «news» the name is often a coach's, or of someone
who has just signed («Mitch Roberts ha disputado 14 partidos con Worcester City», the day Redditch announced him): a squad list says
nothing safe about them, and the collector asks nothing of it."""


@dataclass(frozen=True, slots=True)
class Squads:
    """The two squads of a match: the catalogue the linker reads, and who is in which."""

    home: int
    away: int
    catalogue: mentions.Catalogue
    members: Mapping[int, frozenset[int]] = field(default_factory=dict)
    """Team id -> the provider's ids of the players of its squad."""
    wider: mentions.Catalogue | None = None
    """IA-570: the same catalogue with who the provider has put in each team and neither squad has; None when there is nobody."""
    seen: Mapping[int, frozenset[int]] = field(default_factory=dict)
    """Team id -> the ids of those players: of neither squad, put in this team by the provider."""

    def other(self, team_id: int) -> int:
        return self.away if team_id == self.home else self.home


@dataclass(frozen=True, slots=True)
class Placed:
    """Where a fact goes and who it is about."""

    side: str
    team_id: int
    player_id: int | None
    how: How

    @property
    def moved(self) -> bool:
        """Whether the fact goes to the other team: with its player, or without him (``rival``)."""
        return self.how in ("moved", "rival")


def _his_names(rows: Sequence[Mapping[str, Any]]) -> dict[int, list[str]]:
    """Of each player, the names the provider writes him by, the most written first (``OFTEN``, ``SHARE``)."""
    written: dict[int, Counter[str]] = {}
    for r in rows:
        if r.get("player_name"):
            written.setdefault(int(r["provider_player_id"]), Counter())[str(r["player_name"])] += int(r.get("times") or 1)
    return {pid: [n for n, times in c.most_common() if times >= max(OFTEN, SHARE * c.total())] for pid, c in written.items()}


def _players(rows: Sequence[Mapping[str, Any]], home: int, away: int, source: str, called: Mapping[int, Sequence[str]]) -> list[mentions.Candidate]:
    """Each player of the rows in his team, once, by every name he has; a row of another team or without a name is left out. The name of a row
    counts for a player of the squad, and for another one when it is all there is of him. One of the lists has to share a word with the others:
    «M. Shalaby», thirty-six times under the number of Karim Tarek, is another man."""
    out: dict[tuple[int, int], mentions.Candidate] = {}
    for r in rows:
        team, pid = int(r["team_id"]), int(r["provider_player_id"])
        first_last = f"{r.get('firstname') or ''} {r.get('lastname') or ''}".strip()
        of_the_row = r.get("player_name") if source == "squad" or not r.get("name") else None
        own = [str(n).strip() for n in (r.get("name"), of_the_row, first_last) if n and str(n).strip()]
        words = {w for n in own for w in mentions.words(n)}
        of_the_lists = [n for n in called.get(pid, ()) if not words or not words.isdisjoint(mentions.words(n))]
        before = out[team, pid].names if (team, pid) in out else ()
        names = tuple(dict.fromkeys([*before, *own, *of_the_lists]))
        if team in (home, away) and names:
            out[team, pid] = mentions.Candidate("PLAYER", pid, team, names, "home" if team == home else "away", (source,))
    return list(out.values())


def _one_each(players: Sequence[mentions.Candidate], bare: Collection[int]) -> list[mentions.Candidate]:
    """The players without the same man twice (IA-625): the provider opens a new number for somebody it already had, with no more than a name in it
    (``bare``), and two of a team with the same whole name are then nobody's. The first one stays, with the names of both; two men with their own
    names and surnames in the register («Mohamed Hamdy» and «Mohamed Hamdy», of Pyramids) are two."""
    out: list[mentions.Candidate] = []
    owner: dict[tuple[int, str], int] = {}
    for p in players:
        whole = [(p.team_id, " ".join(w)) for n in p.names if len(w := mentions.words(n)) >= 2 and len(w[0]) >= 3]
        same = next((k for name in whole if (k := owner.get(name)) is not None and out[k].id != p.id and (p.id in bare or out[k].id in bare)), None)
        at = len(out) if same is None else same
        if same is None:
            out.append(p)
        else:
            out[same] = replace(out[same], names=tuple(dict.fromkeys([*out[same].names, *p.names])))
        for name in whole:
            owner.setdefault(name, at)
    return out


def _by_team(players: Sequence[mentions.Candidate], home: int, away: int) -> dict[int, frozenset[int]]:
    return {t: frozenset(p.id for p in players if p.team_id == t) for t in (home, away)}


def squads(home: tuple[int, str], away: tuple[int, str], rows: Sequence[Mapping[str, Any]], *, competition: str | None = None,
           seen: Sequence[Mapping[str, Any]] = (), names: Sequence[Mapping[str, Any]] = ()) -> Squads:
    """The squads of a match from the rows of ``SQUADS_SQL`` (pure): each team by its name, each player by every name he has. ``seen``: the
    rows of ``SEEN_SQL``; one of a player either squad has only adds the names he is written by - the squad says where he plays. ``names``: the rows
    of ``NAMES_SQL``."""
    teams = [mentions.Candidate("TEAM", home[0], home[0], (home[1],), "home"),
             mentions.Candidate("TEAM", away[0], away[0], (away[1],), "away")]
    called = _his_names([*names, *seen])
    last = {(int(r["team_id"]), int(r["provider_player_id"])): r["last_seen"].timestamp() for r in sorted(
        (r for r in seen if r.get("last_seen") is not None), key=lambda r: r["last_seen"])}
    listed = _players(rows, home[0], away[0], "squad", called)
    known = {p.id for p in listed}
    others = [p for p in _players(seen, home[0], away[0], "seen", called) if p.id not in known]
    latest = [sorted(some, key=lambda p: -last.get((p.team_id, p.id), 0.0)) for some in (listed, others)]
    bare = {int(r["provider_player_id"]) for r in (*rows, *seen) if not r.get("firstname") and not r.get("lastname")}
    everybody = _one_each([p for some in latest for p in some], bare)
    players, also = [p for p in everybody if p.sources == ("squad",)], [p for p in everybody if p.sources == ("seen",)]
    context = [competition or ""]
    return Squads(home[0], away[0], mentions.Catalogue.of([*teams, *players], context_names=context), _by_team(players, home[0], away[0]),
                  mentions.Catalogue.of([*teams, *players, *also], context_names=context) if also else None,
                  _by_team(also, home[0], away[0]) if also else {})


def load(conn: psycopg.Connection[Any], *, home: tuple[int, str], away: tuple[int, str], competition: str | None = None,
         at: datetime | None = None) -> Squads:
    """The two squads of a match as they are stored now, and whom else the provider has put in each team. Reads; writes nothing."""
    moment = at or now()
    teams = [home[0], away[0]]
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SQUADS_SQL, {"teams": teams})
        rows = [dict(r) for r in cur.fetchall()]
        cur.execute(SEEN_SQL, {"teams": teams, "lists_since": moment - LISTS, "reports_since": moment - REPORTS})
        seen = [dict(r) for r in cur.fetchall()]
        cur.execute(NAMES_SQL, {"teams": teams, "lists": LAST_LISTS})
        names = [dict(r) for r in cur.fetchall()]
    return squads(home, away, rows, competition=competition, seen=seen, names=names)


def _found(player: str, claim: str, catalogue: mentions.Catalogue) -> set[int]:
    """The players of the catalogue the name written may be of, by the rules a sentence is read with (``mentions.mentions_in``)."""
    return {m.who.id for m in mentions.mentions_in(player, catalogue) if m.who.kind == "PLAYER" and may_be(player, claim, m.who)}


def _seen(player: str, claim: str, own: int, known: Squads) -> int | None:
    """The one player neither squad has and the provider has put in the team ``own`` under this name; None when there is none, or two."""
    if known.wider is None:
        return None
    found = _found(player, claim, known.wider)
    return next(iter(found)) if len(found) == 1 and found <= known.seen.get(own, frozenset()) else None


def one_letter(a: str, b: str) -> bool:
    """Whether two words differ in one letter: one more, one less, another one, or two next to each other the other way round."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        apart = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
        return len(apart) == 1 or (len(apart) == 2 and apart[1] == apart[0] + 1 and a[apart[0]] == b[apart[1]] and a[apart[1]] == b[apart[0]])
    short, long = sorted((a, b), key=len)
    return any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def _bones(word: str) -> str:
    """The consonants of a word as they sound, once each in a row: «Christian» and «Kristian», «Mohamed» and «Muhammad»."""
    for a, b in (("ph", "f"), ("ch", "k"), ("c", "k"), ("q", "k"), ("z", "s"), ("x", "ks")):
        word = word.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouyhw]", "", word))


def _alike(a: str, b: str) -> bool:
    """Whether two words may be the same given name: the same first letter («Tom», «Thomas»; an initial), all but a letter, one inside the other
    («Dapo», «Oladapo»), or the same consonants."""
    short, long = sorted((a, b), key=len)
    return a[0] == b[0] or one_letter(a, b) or (len(short) >= 3 and short in long) or (len(_bones(a)) >= 2 and _bones(a) == _bones(b))


def may_be(player: str, claim: str, who: mentions.Candidate) -> bool:
    """IA-625: whether nothing of the name written says it is somebody else's. A sentence names a player by ONE word that is only his; a NAME says
    more than that word: «Dylan Jones» of Chippenham is not Eddie Jones of Taunton, nor «Ali Fawzi» Mohamed Samir Saad Ali. With two words of his
    names in it, it is his. With one, what is left of it has to be like something of what is left of his («Dapo Afolayan», Oladapo); where the
    sentence says that one word and not the rest («Raspadori entrenó», of a «Jack Raspadori»), the rest was added by whoever filled the field."""
    his = {w for n in who.names for w in mentions.words(n) if w not in mentions.PARTICLES}
    written = [w for w in mentions.words(player) if w not in mentions.PARTICLES and w not in SUFFIXES and w.isascii()]
    shared = his.intersection(written)
    if len(shared) >= 2:
        return True
    told = mentions.words(claim)
    said = {w for w in written if any(t.startswith(w) for t in told)}
    left, others = [w for w in written if w not in his and (w in said or said.isdisjoint(shared))], his.difference(written)
    return not left or not others or any(_alike(a, b) for a in left for b in others)


def _of_several(player: str, everybody: Iterable[mentions.Candidate]) -> bool:
    """Whether the field names more than one («Ugrinic o Pepelu», «Kamous, Richter»): a list no single player has all the parts of. A part in another
    alphabet is not one: «Eliel Peretz / אליאל פרץ» is one man."""
    parts = [frozenset(w for w in mentions.words(p) if len(w) >= 2 and w.isascii()) for p in _LIST.split(player)]
    parts = [p for p in parts if p]
    return len(parts) >= 2 and not any(all(not p.isdisjoint(c.tokens) for p in parts) for c in everybody)


def _same_given(written: str, who: mentions.Candidate) -> bool:
    """Whether the given name written may be his: his own (whole, cut short, or but for a letter), or its initial when only the initial is known."""
    firsts = {w[0] for n in who.names if len(w := mentions.words(n)) >= 2}
    whole = {f for f in firsts if len(f) >= 3}
    if len(written) == 1 or not whole:
        return any(f[0] == written[0] for f in firsts)
    return any(f.startswith(written) or written.startswith(f) or one_letter(f, written) for f in whole)


def _in_latin(player: str) -> str:
    """A name written in two alphabets by its Latin half («우에다 유타 (Ueda Yuta)»); any other as it is."""
    latin = [w for w in mentions.words(player) if w.isascii()]
    return " ".join(latin) if latin else player


def _called(player: str, own: int, known: Squads) -> int | None:
    """IA-625: the one player of the team ``own`` whose name this is, read as the name it is and not as a sentence; None when there is none, or two.
    Of a single word, one that nobody else of the two teams has in his names; of more, the same last word with the same given name in full or, when
    nobody has it, with one that may be his."""
    seq = mentions.words(_in_latin(player))
    if not seq:
        return None
    everybody = {(c.id, c.team_id): c for cat in (known.catalogue, known.wider) if cat is not None for c in cat.players}.values()
    if len(seq) == 1:
        found = {(c.id, c.team_id) for c in everybody if len(seq[0]) >= MIN_ALONE and any(seq[0] in mentions.words(n) for n in c.names)}
        ids = {i for i, _ in found}
        return next(iter(ids)) if len(ids) == 1 and any(team == own for _, team in found) else None
    mine = [(c, [w for n in c.names if len(w := mentions.words(n)) >= 2 and w[-1] == seq[-1]]) for c in everybody if c.team_id == own]
    whole = {c.id for c, names in mine if len(seq[0]) >= 3 and any(w[0] == seq[0] for w in names)}
    ids = whole or {c.id for c, names in mine if names and _same_given(seq[0], c)}
    return next(iter(ids)) if len(ids) == 1 else None


def _same_sound(a: str, b: str) -> bool:
    """Whether two surnames have the same consonants in the same order and only their vowels, or a doubled letter, change: «Belamri» and «Belammari». Four
    consonants at least: with three, «Moreno» is «Marino»."""
    x, y = (re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouyhw]", "", w)) for w in (a, b))
    return x == y and len(x) >= 4 and abs(len(a) - len(b)) <= 2


def _spelt(player: str, own: int, known: Squads) -> int | None:
    """IA-622: the one player of the two teams whose surname is the one written but for a letter, with the same given name; None when there is
    none, when there are two, or when he is not of the team ``own``."""
    written = _in_latin(player)
    seq, surname = mentions.words(written), mentions.surname_of(written)
    if len(seq) < 2 or len(surname) < MIN_SPELT or seq[0] == surname:
        return None
    found = {c.id for cat in (known.catalogue, known.wider) if cat is not None for c in cat.players
             if any(s[0] == surname[0] and (one_letter(s, surname) or _same_sound(s, surname)) for s in c.surnames) and _same_given(seq[0], c)}
    return next(iter(found)) if len(found) == 1 and found <= known.members.get(own, frozenset()) | known.seen.get(own, frozenset()) else None


AGAINST: Final = frozenset({
    "contra", "ante", "frente", "enfrenta", "enfrentan", "enfrentar", "enfrentara", "enfrentaran", "enfrentarse", "recibe", "recibir", "recibira", "visita", "visitan",
    "visitar", "visitara", "viaja", "viajar", "viajara", "viaje", "desplazamiento", "against", "versus", "vs", "v", "facing", "visit", "visits", "trip", "contre", "gegen", "contro",
    "diante", "tegen", "mot"})
"""IA-646: the words that, right before the name of a team, make it the one a match is against."""
BETWEEN: Final = frozenset({"el", "la", "los", "las", "al", "a", "un", "the", "to", "o", "os", "as", "ao", "il", "lo", "le", "les", "den", "dem", "der"})
"""The words that may stand between them: «frente al», «visita a», «contra o»."""
MATCH: Final = frozenset({"partido", "encuentro", "duelo", "choque", "juego", "match", "game", "clash", "fixture"})
AT: Final = frozenset({"en", "at", "in"})
"""«el partido en Ipswich»: it is played there, and nobody says so of the team that is at home. «En el Ipswich», with its article, is the club."""


def only_as_the_rival(claim: str, team: int, catalogue: mentions.Catalogue) -> bool:
    """IA-646: whether a sentence names a team, and each time as the one the match is against (pure). «James (Ipswich) no jugará contra el Chelsea» does so with
    Chelsea and not with Ipswich; one that does not name the team says nothing of it."""
    who = catalogue.by_key("TEAM", team)
    if who is None:
        return False
    seq = mentions.words(claim)
    places = [i for i in mentions.every_place(claim, who, catalogue) if i == 0 or seq[i - 1] not in who.tokens]  # «Viktoria Köln» is one mention
    return bool(places) and all(_against(seq, i) for i in places)


def _against(seq: Sequence[str], at: int) -> bool:
    before = at - 1
    if before >= 1 and seq[before] in AT and seq[before - 1] in MATCH:
        return True
    while before >= 0 and seq[before] in BETWEEN:
        before -= 1
    return before >= 0 and seq[before] in AGAINST


def _by_his_name(player: str, claim: str, team: int, known: Squads) -> int | None:
    """The player of a team a name is of when no sentence would tell him: ``seen``, ``called`` or ``spelt``."""
    return next((told for told in (_seen(player, claim, team, known), _called(player, team, known), _spelt(player, team, known)) if told is not None), None)


def _of_the_other(player: str, claim: str, found: Collection[int], own: int, known: Squads) -> Placed | None:
    """Where a fact goes whose sentence names the team it was written under only as the rival; None when the squad of that team has him today: then it is his, and the
    sentence speaks of something else (IA-646)."""
    other = known.other(own)
    side = "home" if other == known.home else "away"
    told = next(iter(found)) if len(found) == 1 else None if found else _by_his_name(player, claim, other, known)
    if told is not None and told in known.members.get(other, frozenset()) | known.seen.get(other, frozenset()):
        return Placed(side, other, told, "moved")
    mine = known.members.get(own, frozenset())
    if not mine.isdisjoint(found) or (not found and _by_his_name(player, claim, own, known) in mine):
        return None
    return Placed(side, other, None, "rival")


def place(player: str | None, claim: str, *, side: str, known: Squads) -> Placed:
    """Where the fact of an item goes and who its player is (pure): see the module's docstring. ``side`` is the item's own («home» or
    «away»); ``claim`` is its sentence."""
    own = known.home if side == "home" else known.away
    as_written = Placed(side, own, None, "no_name")
    if not player or not player.strip():
        return as_written
    if _of_several(player, (known.wider or known.catalogue).players):
        return Placed(side, own, None, "several")
    found = _found(player, claim, known.catalogue)
    if only_as_the_rival(claim, own, known.catalogue) and (elsewhere := _of_the_other(player, claim, found, own, known)) is not None:
        return elsewhere
    if len(found) != 1:
        told = None if found else _seen(player, claim, own, known)
        if told is not None:
            return Placed(side, own, told, "seen")
        told = None if found else _called(player, own, known)
        if told is not None:
            return Placed(side, own, told, "called")
        told = None if found else _spelt(player, own, known)
        if told is not None:
            return Placed(side, own, told, "spelt")
        return Placed(side, own, None, "several" if found else "nobody" if known.members.get(own) else "no_squad")
    pid = next(iter(found))
    other = known.other(own)
    if pid in known.members.get(own, ()):
        return Placed(side, own, pid, "both" if pid in known.members.get(other, ()) else "own")
    told = _called(player, own, known)
    if told is not None and told != pid:
        return Placed(side, own, told, "called")  # the team it was written under has somebody of that name: he is not the other team's
    if not known.members.get(own):
        return Placed(side, own, None, "no_squad")  # nobody knows who plays for the team it was written under
    if any(m.who.kind == "TEAM" and m.who.id == own for m in mentions.mentions_in(claim, known.catalogue)):
        return Placed(side, own, None, "named")
    return Placed("away" if side == "home" else "home", other, pid, "moved")


TEAMS_SQL: Final = """
SELECT f.id, f.home_team_id, th.name AS home, f.away_team_id, ta.name AS away
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id WHERE f.id = ANY(%(fixtures)s)
"""


def of_the_rival(conn: psycopg.Connection[Any], rows: Iterable[Mapping[str, Any]]) -> frozenset[int]:
    """IA-646: of the facts already stored (rows of ``ai.evidence`` with ``id``, ``fixture_id``, ``team_id``, ``kind``, ``origin``, ``subject_type``, ``claim`` and
    ``attributes``), the ones about a player nobody told that are under the team their own sentence is against. What a fact says never changes (the guard of the
    table), so they are set aside and the ones of the other team stay. Reads the names of the two teams, and only when there is something to ask."""
    asked = [r for r in rows if r["origin"] == "web" and r.get("subject_type") is None and r["kind"] in ABOUT_A_PLAYER and r["fixture_id"] is not None and r["team_id"] is not None
             and r.get("claim") and (r["attributes"] or {}).get("player_name") and (r["attributes"] or {}).get("squad_player_id") is None]
    if not asked:
        return frozenset()
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(TEAMS_SQL, {"fixtures": sorted({int(r["fixture_id"]) for r in asked})})
        teams = {int(f["id"]): squads((int(f["home_team_id"]), str(f["home"])), (int(f["away_team_id"]), str(f["away"])), []).catalogue for f in cur.fetchall()}
    return frozenset(int(r["id"]) for r in asked if int(r["fixture_id"]) in teams and only_as_the_rival(str(r["claim"]), int(r["team_id"]), teams[int(r["fixture_id"])]))


__all__ = ["ABOUT_A_PLAYER", "AGAINST", "LAST_LISTS", "LISTS", "MIN_ALONE", "MIN_SPELT", "NAMES_SQL", "OFTEN", "OUTCOMES", "REPORTS", "SEEN_SQL", "SHARE", "SQUADS_SQL", "SUFFIXES", "TOLD", "How", "Placed", "Squads",
           "load", "may_be", "of_the_rival", "one_letter", "only_as_the_rival", "place", "squads"]
