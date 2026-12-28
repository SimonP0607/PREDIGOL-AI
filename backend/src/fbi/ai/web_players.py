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
             has there today: the provider gives no squad of Farnham Town, but it does give the transfer that took Josh Tobin there.
* ``spelt``  nobody by the name as written, but one player of the two teams, and of the one the item was written under, whose surname is that
             one but for ONE letter - one more, one less, another one, or two swapped - with the same given name (IA-622): «Dean Bosjnak» is
             Dean Bosnjak, «Yehor Yarmoliuk» Yehor Yarmolyuk. Without it the reader saw the same absence twice, as the provider writes him
             and as the page did. It never moves a fact to the other team.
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

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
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

SEEN_SQL: Final = """
WITH teams AS (SELECT id, provider_team_id FROM core.teams WHERE id = ANY(%(teams)s)),
     seen AS (
    SELECT t.id AS team_id, p.provider_player_id, p.player_name
      FROM teams t JOIN core.fixtures f ON f.home_team_id = t.id
      JOIN core.fixture_lineup_players p ON p.fixture_id = f.id AND p.team_side = 'home'
     WHERE f.kickoff_at >= %(lists_since)s
    UNION ALL
    SELECT t.id, p.provider_player_id, p.player_name
      FROM teams t JOIN core.fixtures f ON f.away_team_id = t.id
      JOIN core.fixture_lineup_players p ON p.fixture_id = f.id AND p.team_side = 'away'
     WHERE f.kickoff_at >= %(lists_since)s
    UNION ALL
    SELECT t.id, a.provider_player_id, a.player_name
      FROM teams t JOIN core.player_absences a ON a.provider_team_id = t.provider_team_id
     WHERE a.fetched_at >= %(reports_since)s
    UNION ALL
    SELECT t.id, h.provider_player_id, NULL
      FROM teams t JOIN core.player_spells h ON h.provider_team_id = t.provider_team_id
     WHERE h.valid_to IS NULL AND h.last_evidence >= %(lists_since)s::timestamptz::date)
SELECT s.team_id, s.provider_player_id, max(s.player_name) AS player_name, max(p.name) AS name, max(p.firstname) AS firstname,
       max(p.lastname) AS lastname
  FROM seen s LEFT JOIN core.players p ON p.provider_player_id = s.provider_player_id
 WHERE NOT EXISTS (SELECT 1 FROM core.squad_members m WHERE m.team_id = ANY(%(teams)s) AND m.provider_player_id = s.provider_player_id)
 GROUP BY s.team_id, s.provider_player_id
 ORDER BY s.team_id, s.provider_player_id
"""
"""IA-570: whom the provider has put in each of the two teams and neither stored squad has: its official lists of a team's matches and its
reports of absences. IA-622: and whom our own history of clubs has there today (an open streak with a proof of the last two years)."""
LISTS: Final = timedelta(days=730)
REPORTS: Final = timedelta(days=365)

How = Literal["own", "both", "moved", "seen", "spelt", "named", "several", "nobody", "no_squad", "no_name"]
OUTCOMES: Final[tuple[How, ...]] = ("own", "both", "moved", "seen", "spelt", "named", "several", "nobody", "no_squad", "no_name")
TOLD: Final[frozenset[How]] = frozenset({"own", "both", "moved", "seen", "spelt"})
"""The outcomes that say who the player is."""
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
        return self.how == "moved"


def _players(rows: Sequence[Mapping[str, Any]], home: int, away: int, source: str) -> list[mentions.Candidate]:
    """Each row as a player of its team, by every name he has; a row of another team or without a name is left out."""
    out: list[mentions.Candidate] = []
    for r in rows:
        team = int(r["team_id"])
        first_last = f"{r.get('firstname') or ''} {r.get('lastname') or ''}".strip()
        names = tuple(dict.fromkeys(str(n).strip() for n in (r.get("name"), r.get("player_name"), first_last) if n and str(n).strip()))
        if team in (home, away) and names:
            out.append(mentions.Candidate("PLAYER", int(r["provider_player_id"]), team, names, "home" if team == home else "away", (source,)))
    return out


def _by_team(players: Sequence[mentions.Candidate], home: int, away: int) -> dict[int, frozenset[int]]:
    return {t: frozenset(p.id for p in players if p.team_id == t) for t in (home, away)}


def squads(home: tuple[int, str], away: tuple[int, str], rows: Sequence[Mapping[str, Any]], *, competition: str | None = None,
           seen: Sequence[Mapping[str, Any]] = ()) -> Squads:
    """The squads of a match from the rows of ``SQUADS_SQL`` (pure): each team by its name, each player by every name he has. ``seen``: the
    rows of ``SEEN_SQL``; one of a player either squad has is left out - the squad says where he plays."""
    teams = [mentions.Candidate("TEAM", home[0], home[0], (home[1],), "home"),
             mentions.Candidate("TEAM", away[0], away[0], (away[1],), "away")]
    players = _players(rows, home[0], away[0], "squad")
    known = {p.id for p in players}
    also = [p for p in _players(seen, home[0], away[0], "seen") if p.id not in known]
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
    return squads(home, away, rows, competition=competition, seen=seen)


def _seen(player: str, own: int, known: Squads) -> int | None:
    """The one player neither squad has and the provider has put in the team ``own`` under this name; None when there is none, or two."""
    if known.wider is None:
        return None
    found = {m.who.id for m in mentions.mentions_in(player, known.wider) if m.who.kind == "PLAYER"}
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


def _same_given(written: str, who: mentions.Candidate) -> bool:
    """Whether the given name written may be his: his own (whole, cut short, or but for a letter), or its initial when only the initial is known."""
    firsts = {w[0] for n in who.names if len(w := mentions.words(n)) >= 2}
    whole = {f for f in firsts if len(f) >= 3}
    if len(written) == 1 or not whole:
        return any(f[0] == written[0] for f in firsts)
    return any(f.startswith(written) or written.startswith(f) or one_letter(f, written) for f in whole)


def _spelt(player: str, own: int, known: Squads) -> int | None:
    """IA-622: the one player of the two teams whose surname is the one written but for a letter, with the same given name; None when there is
    none, when there are two, or when he is not of the team ``own``."""
    seq, surname = mentions.words(player), mentions.surname_of(player)
    if len(seq) < 2 or len(surname) < MIN_SPELT or seq[0] == surname:
        return None
    found = {c.id for cat in (known.catalogue, known.wider) if cat is not None for c in cat.players
             if any(s[0] == surname[0] and one_letter(s, surname) for s in c.surnames) and _same_given(seq[0], c)}
    return next(iter(found)) if len(found) == 1 and found <= known.members.get(own, frozenset()) | known.seen.get(own, frozenset()) else None


def place(player: str | None, claim: str, *, side: str, known: Squads) -> Placed:
    """Where the fact of an item goes and who its player is (pure): see the module's docstring. ``side`` is the item's own («home» or
    «away»); ``claim`` is its sentence."""
    own = known.home if side == "home" else known.away
    as_written = Placed(side, own, None, "no_name")
    if not player or not player.strip():
        return as_written
    found = {m.who.id for m in mentions.mentions_in(player, known.catalogue) if m.who.kind == "PLAYER"}
    if len(found) != 1:
        told = None if found else _seen(player, own, known)
        if told is not None:
            return Placed(side, own, told, "seen")
        told = None if found else _spelt(player, own, known)
        if told is not None:
            return Placed(side, own, told, "spelt")
        return Placed(side, own, None, "several" if found else "nobody" if known.members.get(own) else "no_squad")
    pid = next(iter(found))
    other = known.other(own)
    if pid in known.members.get(own, ()):
        return Placed(side, own, pid, "both" if pid in known.members.get(other, ()) else "own")
    if not known.members.get(own):
        return Placed(side, own, None, "no_squad")  # nobody knows who plays for the team it was written under
    if any(m.who.kind == "TEAM" and m.who.id == own for m in mentions.mentions_in(claim, known.catalogue)):
        return Placed(side, own, None, "named")
    return Placed("away" if side == "home" else "home", other, pid, "moved")


__all__ = ["ABOUT_A_PLAYER", "LISTS", "MIN_SPELT", "OUTCOMES", "REPORTS", "SEEN_SQL", "SQUADS_SQL", "TOLD", "How", "Placed", "Squads", "load", "one_letter", "place", "squads"]
