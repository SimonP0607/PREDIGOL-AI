"""The second teams of clubs, told by their name (IA-312, IA-498, IA-510, IA-609, IA-614).

WHY
---
A club's second team plays in a league below its first and cannot go up to it: the promotion place is the next side's (IA-316), and nothing of a
promotion is told of it (IA-312). Most carry it in their name - «Sporting CP B», «Jong Ajax», «KAA Gent II» -, and the two places that ask read
its words. Three clubs of the leagues read on 22-dic-2026 do not:

* FC Liefering, of Red Bull Salzburg, and Young Violets Austria Wien, of Austria Wien. The 2. Liga of Austria has four second teams in 2026-27
  (tips.at, 26-may-2026: «Mit FC Liefering, den Young Violets, Rapid Wien II und Sturm Graz II gehen zudem vier Zweitvertretungen an den Start»)
  and its champion goes up only if it is not one of them (https://en.wikipedia.org/wiki/2._Liga_(Austria)).
* Celta Fortuna, of Celta de Vigo, in the Segunda División of Spain (``club_names.yaml``: the provider writes «Celta de Vigo II»).
* IA-609 (27-dic-2026): and seven more of Spain, which the provider files as «Real Madrid II» and the like: Atlético Madrileño, Betis Deportivo,
  Bilbao Athletic, Deportivo Fabril, Osasuna Promesas, Real Madrid Castilla and Sevilla Atlético.
* IA-614 (28-dic-2026): and Juventus Next Gen, in the Serie C of Italy, which the provider files as «Juventus U23». It can go up from there, as
  its league's rules say (``cannot_go_up``).

WHAT
----
``OWN_NAMES`` - those names, in small letters; and the provider's «Austria Vienna (Am)» and «Sevilla Atletico», for a row stored before its
correction. ``has_own_name`` - whether a name is one of them. ``reserve_team`` - whether a club is a second team, by its name or by one of these;
``cannot_go_up`` - whether it takes no promotion place in a league season (IA-699: here, where the calculation of how a season ends reads them
too; ``fbi.ai.context`` had them). ``fbi.competitions.card`` keeps its own words, in the capitals of the names.
"""

from __future__ import annotations

import re
from typing import Final

OWN_NAMES: Final = frozenset({
    "atlético madrileño", "austria vienna (am)", "betis deportivo", "bilbao athletic", "celta fortuna", "deportivo fabril", "fc liefering",
    "juventus next gen", "osasuna promesas", "real madrid castilla", "sevilla atletico", "sevilla atlético", "young violets austria wien"})


def has_own_name(name: str | None) -> bool:
    """A second team whose name does not say it is one (pure)."""
    return " ".join((name or "").lower().split()) in OWN_NAMES


_RESERVE: Final = re.compile(r"^jong\s+\S|\s(?:b|ii|u19|u21|u23|reserves?)$")
NOT_RESERVES: Final = frozenset({"willem ii"})
"""Club names that only look like a reserve side («Willem II» is a club of its own)."""


def reserve_team(name: str | None) -> bool:
    """IA-312: a club's second team - «Sporting CP B», «Real Sociedad II», «Jong Ajax», «KAA Gent II», «Chelsea U21» - by the words its
    name carries, or by the name when it carries none («FC Liefering», IA-510: ``OWN_NAMES``). Pure."""
    n = " ".join((name or "").lower().split())
    return bool(n) and n not in NOT_RESERVES and (_RESERVE.search(n) is not None or has_own_name(n))


RESERVES_GO_UP: Final[frozenset[tuple[int, int]]] = frozenset({(435, 2026), (436, 2026), (138, 2026), (942, 2026), (943, 2026)})
"""IA-605: the league seasons whose reserve sides take a promotion place as any other side: a third division whose reserve sides are all of
clubs of the first, so that going up still leaves them below their first team. Primera Federación 2026-27 (RFEF, rules of the competition,
art. 11: a reserve side does not go up when its first team is in the Segunda or falling to it; the first teams of its five are in LaLiga)
and Serie C 2026-27 (FIGC, C.U. 222/A: a second team may go up to Serie B and never to its first team's division; the three are of Serie A
clubs). Read on 27-dic-2026; the first teams' divisions, from their matches of the season."""


def cannot_go_up(name: str | None, league_season: tuple[int, int]) -> bool:
    """Whether a side takes no promotion place in that league season: a reserve side (``reserve_team``), except where it may go up
    (``RESERVES_GO_UP``). Pure."""
    return league_season not in RESERVES_GO_UP and reserve_team(name)


__all__ = ["NOT_RESERVES", "OWN_NAMES", "RESERVES_GO_UP", "cannot_go_up", "has_own_name", "reserve_team"]
