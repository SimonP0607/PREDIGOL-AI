"""The leaders of a competition season computed from the match sheets (fase 0 del módulo Jugadores; BE-127). Read only; 404 while
``FBI_PROFILES`` is off, like the competition's page."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.player_leaders import PlayerLeadersOut
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import player_leaders as svc

router = APIRouter(tags=["player leaders"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/competitions/{competition_id}/player-leaders", response_model=Envelope[PlayerLeadersOut])
def get_player_leaders(conn: Db, competition_id: Id, season: Annotated[int | None, Query(ge=1900, le=2100)] = None,
                       limit: Annotated[int, Query(ge=1, le=50)] = svc.DEFAULT_LIMIT) -> Envelope[PlayerLeadersOut]:
    """The season's leaders the provider does not list - shots, shots on target, key passes and dribbles in total and per 90, and the
    provider's mean rating - from PrediGol's sheets read with the rule for the provider's NULL. Per 90 and the mean need 450 minutes.
    404 while ``FBI_PROFILES`` is off, or without a season with player statistics."""
    return svc.public(conn, competition_id, season=season, limit=limit)
