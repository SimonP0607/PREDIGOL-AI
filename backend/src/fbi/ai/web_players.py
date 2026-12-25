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
* ``several`` / ``nobody`` / ``no_squad`` / ``no_name``: nobody is told. Abstaining is worth more than guessing.

WHAT IT NEVER DOES. It never changes what a fact says, its status or its source; it never tells a player from a name the linker finds
ambiguous; and it writes no rule: the id it finds is kept beside the fact (``attributes.squad_player_id``). IA-554 reads it: the official
matchday list decides the absence of that player (``fbi.ai.evidence.classify``), and what each source said of him is set against that
list to measure the source (``fbi.ai.source_record``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.ai import mentions

SQUADS_SQL: Final = """
SELECT m.team_id, m.provider_player_id, m.player_name, p.name, p.firstname, p.lastname
  FROM core.squad_members m LEFT JOIN core.players p ON p.provider_player_id = m.provider_player_id
 WHERE m.team_id = ANY(%(teams)s) AND m.provider_player_id IS NOT NULL
 ORDER BY m.team_id, m.provider_player_id
"""

How = Literal["own", "both", "moved", "named", "several", "nobody", "no_squad", "no_name"]
OUTCOMES: Final[tuple[How, ...]] = ("own", "both", "moved", "named", "several", "nobody", "no_squad", "no_name")
TOLD: Final[frozenset[How]] = frozenset({"own", "both", "moved"})
"""The outcomes that say who the player is."""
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


def squads(home: tuple[int, str], away: tuple[int, str], rows: Sequence[Mapping[str, Any]], *, competition: str | None = None) -> Squads:
    """The squads of a match from the rows of ``SQUADS_SQL`` (pure): each team by its name, each player by every name he has."""
    candidates = [mentions.Candidate("TEAM", home[0], home[0], (home[1],), "home"),
                  mentions.Candidate("TEAM", away[0], away[0], (away[1],), "away")]
    members: dict[int, set[int]] = {home[0]: set(), away[0]: set()}
    for r in rows:
        team, pid = int(r["team_id"]), int(r["provider_player_id"])
        first_last = f"{r.get('firstname') or ''} {r.get('lastname') or ''}".strip()
        names = tuple(dict.fromkeys(str(n).strip() for n in (r.get("name"), r.get("player_name"), first_last) if n and str(n).strip()))
        if team not in members or not names:
            continue
        members[team].add(pid)
        candidates.append(mentions.Candidate("PLAYER", pid, team, names, "home" if team == home[0] else "away", ("squad",)))
    return Squads(home[0], away[0], mentions.Catalogue.of(candidates, context_names=[competition or ""]),
                  {t: frozenset(ids) for t, ids in members.items()})


def load(conn: psycopg.Connection[Any], *, home: tuple[int, str], away: tuple[int, str], competition: str | None = None) -> Squads:
    """The two squads of a match as they are stored now. Reads; writes nothing."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SQUADS_SQL, {"teams": [home[0], away[0]]})
        rows = [dict(r) for r in cur.fetchall()]
    return squads(home, away, rows, competition=competition)


def place(player: str | None, claim: str, *, side: str, known: Squads) -> Placed:
    """Where the fact of an item goes and who its player is (pure): see the module's docstring. ``side`` is the item's own («home» or
    «away»); ``claim`` is its sentence."""
    own = known.home if side == "home" else known.away
    as_written = Placed(side, own, None, "no_name")
    if not player or not player.strip():
        return as_written
    found = {m.who.id for m in mentions.mentions_in(player, known.catalogue) if m.who.kind == "PLAYER"}
    if len(found) != 1:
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


__all__ = ["ABOUT_A_PLAYER", "OUTCOMES", "SQUADS_SQL", "TOLD", "How", "Placed", "Squads", "load", "place", "squads"]
