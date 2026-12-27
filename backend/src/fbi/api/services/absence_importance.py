"""Which absences weigh most (IA-275, second audit C-13): ``absence-importance-v2``. Pure.

The match centre's Bajas tab (UX-285) worked out in the browser which absences to put first: the first-choice goalkeeper, the absent player
with most goals and the regular starters, from the season each absence already carries. The rule lives here now, once, so the chronicle, the
picks and the match centre say the same: each ``Absence`` carries ``importance`` - ``keeper``, ``scorer``, ``starter``, in that order, or
none. Nothing is guessed: without a season a player gets no mark. Which season it is, ``center._weighed`` says (UX-408).

v2 (IA-589, UX 26-dic-2026: «Su goleador» with one goal): a scorer has ``SCORER_LEAST`` goals. Read on production on 27-dic-2026, over the 165 matches of
three days with a packet: 17 of the 27 marks of a scorer were of a player with one goal or two; 7 matches had an absence that weighed for nothing else.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final, Literal

VERSION: Final = "absence-importance-v2"
STARTER_SHARE: Final = 0.5
"""A regular starter: started at least half of the team's finished matches of the competition before this one."""
SCORER_LEAST: Final = 3
"""The fewest goals of the season that make an absent player a scorer: what the web asks for since UX-285 and the chronicle for its own sentence."""
Mark = Literal["keeper", "scorer", "starter"]
ORDER: Final[tuple[Mark, ...]] = ("keeper", "scorer", "starter")


def _get(season: Any, name: str) -> Any:
    return season.get(name) if isinstance(season, dict) else getattr(season, name, None)


def starter(season: Any) -> bool:
    lineups, matches = _get(season, "lineups"), _get(season, "team_matches")
    return season is not None and isinstance(lineups, int) and isinstance(matches, int) and matches > 0 and lineups / matches >= STARTER_SHARE


def marks(absences: Sequence[tuple[str | None, str | None, Any]]) -> list[list[Mark]]:
    """For each absence of ONE side, given as (type, position, season): its marks in ``ORDER``. ``scorer`` goes to the absent player with
    most goals of the side (``SCORER_LEAST`` at least; a tie gives it to each), ``keeper`` to a goalkeeper who is a regular starter."""
    goals = [g if isinstance(g := _get(s, "goals"), int) else 0 for _, _, s in absences]
    top = max(goals, default=0)
    out: list[list[Mark]] = []
    for (_, position, season), g in zip(absences, goals, strict=True):
        regular = starter(season)
        found: list[Mark] = []
        if regular and str(position or "").strip().lower().startswith("g"):
            found.append("keeper")
        if top >= SCORER_LEAST and g == top:
            found.append("scorer")
        if regular:
            found.append("starter")
        out.append(found)
    return out


__all__ = ["ORDER", "SCORER_LEAST", "STARTER_SHARE", "VERSION", "marks", "starter"]
