"""The picture of a shared match (PM-14-09): what it says. Who draws it is ``fbi.share.card``, which loads the drawing library."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Card:
    home: str
    away: str
    competition: str
    big: str
    """What is in the circle: the hour («3:00»), the score («1-0») or «vs»."""
    small: str
    """Under it: «p. m. en Colombia», «Final», «Aplazado»."""
    foot: str
    """The day and the round: «Sábado 26 de diciembre · Jornada 18»."""


__all__ = ["Card"]
