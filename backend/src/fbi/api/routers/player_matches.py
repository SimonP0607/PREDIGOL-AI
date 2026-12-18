"""A player's matches of one competition season, sheet by sheet, and their sums (fase 0 del módulo Jugadores; BE-126). Read only; 404
while ``FBI_PROFILES`` is off, like the player's page."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.player_matches import PlayerMatchesOut
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import player_matches as svc

router = APIRouter(tags=["player matches"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/players/{player_id}/matches", response_model=Envelope[PlayerMatchesOut])
def get_player_matches(conn: Db, player_id: Id,
                       competition_id: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                       season: Annotated[int | None, Query(ge=1900, le=2100)] = None) -> Envelope[PlayerMatchesOut]:
    """Every appearance of the player in a competition season (the latest one he played, or the one asked) with all its figures, read
    with PrediGol's rule for the provider's NULL, and the sums of those sheets (season, last 5 and 10, home, away, starter, bench).
    404 while ``FBI_PROFILES`` is off, for a player that does not exist or a competition season he has no appearance in."""
    return svc.public(conn, player_id, competition_id=competition_id, season=season)
