"""La polla (UX-563): what a score is worth and who goes ahead. Pure rules: no database, no clock.

Each player says the score of each match before it starts, at the ninety minutes with their added time. The exact score is worth
``EXACT`` points; who wins, or the draw, ``OUTCOME``; anything else and a match nobody said, nothing. Between two with the same points
goes first who has more exact ones; with the same of both they share the place («1.º, 2.º, 2.º, 4.º»).

A match that is not decided on the pitch - awarded, a walkover, abandoned - has no score to have guessed: it is worth nothing to anybody.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Final, Literal

EXACT: Final = 3
OUTCOME: Final = 1
MOST_GOALS: Final = 20
"""The most goals of one side a player can say: over it is a slip of the finger."""

Move = Literal["up", "down", "same"]


@dataclass(frozen=True, slots=True)
class Score:
    home: int
    away: int

    @property
    def sign(self) -> int:
        """1 when the home side wins, -1 when the away side does, 0 for a draw."""
        return (self.home > self.away) - (self.home < self.away)


@dataclass(frozen=True, slots=True)
class Tally:
    points: int = 0
    exact: int = 0

    def plus(self, other: Tally) -> Tally:
        return Tally(self.points + other.points, self.exact + other.exact)


NOTHING: Final = Tally()


def worth(said: Score | None, final: Score | None) -> Tally:
    """What a score is worth against the one of the ninety minutes; nothing without either of them."""
    if said is None or final is None:
        return NOTHING
    if said == final:
        return Tally(EXACT, 1)
    return Tally(OUTCOME) if said.sign == final.sign else NOTHING


def total(tallies: Iterable[Tally]) -> Tally:
    out = NOTHING
    for t in tallies:
        out = out.plus(t)
    return out


def places[Who](of: Mapping[Who, Tally]) -> dict[Who, int]:
    """The place of each player: by points and then by exact scores; who has the same of both shares it, and the next ones go after them all."""
    keys = sorted(((t.points, t.exact) for t in of.values()), reverse=True)
    first: dict[tuple[int, int], int] = {}
    for at, key in enumerate(keys, start=1):
        first.setdefault(key, at)
    return {who: first[(t.points, t.exact)] for who, t in of.items()}


def move(before: int | None, now: int) -> Move | None:
    """Whether a player went up or down; None for who was not there before, or when there was no table yet."""
    if before is None:
        return None
    return "same" if before == now else "up" if now < before else "down"


__all__ = ["EXACT", "MOST_GOALS", "NOTHING", "OUTCOME", "Move", "Score", "Tally", "move", "places", "total", "worth"]
