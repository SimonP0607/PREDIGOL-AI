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
  its league's rules say (``fbi.ai.context.cannot_go_up``).

WHAT
----
``OWN_NAMES`` - those names, in small letters; and the provider's «Austria Vienna (Am)» and «Sevilla Atletico», for a row stored before its
correction. ``has_own_name`` - whether a name is one of them. The words of the others are read where they were: ``fbi.ai.context.reserve_team``
and ``fbi.competitions.card``.
"""

from __future__ import annotations

from typing import Final

OWN_NAMES: Final = frozenset({
    "atlético madrileño", "austria vienna (am)", "betis deportivo", "bilbao athletic", "celta fortuna", "deportivo fabril", "fc liefering",
    "juventus next gen", "osasuna promesas", "real madrid castilla", "sevilla atletico", "sevilla atlético", "young violets austria wien"})


def has_own_name(name: str | None) -> bool:
    """A second team whose name does not say it is one (pure)."""
    return " ".join((name or "").lower().split()) in OWN_NAMES


__all__ = ["OWN_NAMES", "has_own_name"]
