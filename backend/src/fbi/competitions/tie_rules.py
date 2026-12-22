"""What the rules say of a knock-out tie besides its name (IA-505; the owner's second axis, «qué se juega cada partido», 22-dic-2026: «Copas:
qué pasa si empatan, qué da ganar y la división de cada equipo»).

WHY
---
Of the 71 chronicles of cup ties read on 22-dic-2026, 2 said what happens when the match ends level, and the rule was known for 30 of the 34 ties
to come: a reader of a single-match tie was not told whether a draw goes to extra time, straight to penalties or to another match. What the
winner plays next was left to the model, which wrote «el ganador avanza».

WHAT
----
``rule_of`` reads it in the season's rulebook (``config/rules``), by the provider's label of the match's round: how many matches the tie has,
what decides it once its goals are level (``Knockout.level``: goals over the legs, away goals, extra time, penalties, a replay, the place in the
league) and the label of the round its winner plays next (``next_label``: the phase after it, or the next round of a phase that holds
several). A competition with no rulebook for the season, or a round its rulebook does not have, gives None: nothing is told.

Pure: the repository's rulebooks in, facts out. No database, no clock, no model.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from fbi.competitions import rules as rl
from fbi.competitions.context import reading_of

VERSION: Final = "tie-rules-v1"

GOALS: Final = frozenset({"points_over_legs", "aggregate"})
"""What compares the goals of the tie: over two legs, the points of the legs and then the goal difference name the same side as the goals do.
What comes after them in ``Knockout.level`` decides a tie whose goals are level."""
NOT_NEXT: Final = ("_replays", "third_place")
"""Phases no winner goes to: the replays of a round and the match for the third place."""


@dataclass(frozen=True, slots=True)
class TieRule:
    phase: str
    """``tournament.phase`` of the season's rules."""
    legs: int
    level: tuple[str, ...]
    """What decides the tie, in order, once its goals are level; empty when the rules read do not say."""
    next_label: str | None
    """The provider's label of the round the winner plays next; None when no knock-out round comes after it."""
    last: bool
    """Whether nothing comes after the tie: a final or a match for the third place."""


def _sizes(phase: rl.Phase) -> list[tuple[str, int | None, int | None]]:
    """The labels of a phase with the clubs their round starts with and its number, when the label says them."""
    out = []
    for label in phase.rounds:
        reading = reading_of(label)
        out.append((label, None if reading is None else reading.teams, None if reading is None else reading.round_no))
    return out


def _next_in(phase: rl.Phase, label: str) -> str | None:
    """The round after ``label`` inside a phase that holds several (UEFA's knock-out phase, its qualifying rounds)."""
    rounds = _sizes(phase)
    size, number = next(((s, n) for x, s, n in rounds if x == label), (None, None))
    sized = sorted({s for _x, s, _n in rounds if s is not None}, reverse=True)
    if number is not None:
        after = [x for x, _s, n in rounds if n == number + 1]
        if after:
            return after[0]
        numbers = [n for _x, _s, n in rounds if n is not None]
        rest = [x for x, s, n in rounds if s is None and n is None]
        return rest[0] if number == max(numbers) and rest else None
    if size is None:  # «Knockout Round Play-offs», another label of the first round of the phase
        size = sized[0] if sized and label in phase.rounds and phase.rounds.index(label) == 0 else None
    smaller = [s for s in sized if size is not None and s < size]
    return next(x for x, s, _n in rounds if s == smaller[0]) if smaller else None


def _next(tournament: rl.Tournament, phase: rl.Phase, label: str) -> str | None:
    """The label of the round the winner of a tie plays next, when the rulebook has it as the round that follows."""
    inside = _next_in(phase, label)
    if inside is not None:
        return inside
    later = next((p for p in tournament.phases[tournament.phases.index(phase) + 1:] if not p.key.endswith(NOT_NEXT)), None)
    return later.rounds[0] if later is not None and later.format == "knockout" else None


def rule_of(league: int | None, season: int | None, label: str | None, *, on: date | None = None, library: rl.Library | None = None
            ) -> TieRule | None:
    """What the rulebook in force says of the tie of a round. ``league`` and ``season`` are the provider's."""
    if league is None or season is None or not label or not label.strip():
        return None
    answer = (library or rl.library()).rules_for(int(league), int(season), on=on)
    found = answer.rules.phase_of_round(label) if isinstance(answer, rl.Coded) else None
    if found is None or found[1].knockout is None:
        return None
    tournament, phase = found
    knockout, reading = found[1].knockout, reading_of(label)
    last = reading is not None and reading.role in ("final", "third_place")
    return TieRule(phase=f"{tournament.key}.{phase.key}", legs=knockout.legs, level=tuple(x for x in knockout.level if x not in GOALS),
                   next_label=None if last else _next(tournament, phase, label.strip()), last=last)


__all__ = ["GOALS", "VERSION", "TieRule", "rule_of"]
