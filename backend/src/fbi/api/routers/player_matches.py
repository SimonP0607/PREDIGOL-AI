"""A player's matches of one competition season, sheet by sheet, and their sums (fase 0 del módulo Jugadores; BE-126), and every season of his career (BE-152). Read only;
404 while ``FBI_PROFILES`` is off, like the player's page."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.player_career import PlayerCareerOut
from fbi.api.contracts.player_matches import PlayerMatchesOut, Scope
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import player_career
from fbi.api.services import player_matches as svc

router = APIRouter(tags=["player matches"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/players/{player_id}/matches", response_model=Envelope[PlayerMatchesOut])
def get_player_matches(conn: Db, player_id: Id,
                       competition_id: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                       season: Annotated[int | None, Query(ge=1900, le=2100)] = None,
                       scope: Annotated[Scope, Query(description="`all`: his latest matches of every competition (BE-133).")] = "season",
                       limit: Annotated[int, Query(ge=1, le=svc.ALL_LIMIT_MAX, description="With `scope=all`: how many (10).")]
                       = svc.ALL_LIMIT) -> Envelope[PlayerMatchesOut]:
    """Every appearance of the player in a competition season (the latest one he played, or the one asked) with all its figures, read
    with PrediGol's rule for the provider's NULL, and the sums of those sheets (season, last 5 and 10, home, away, starter, bench).
    404 while ``FBI_PROFILES`` is off, for a player that does not exist or a competition season he has no appearance in. With
    ``scope=all`` (BE-133): his latest ``limit`` matches of every competition, each with its competition and season, and the splits of
    the latest 5 and 10; 422 with a competition or a season."""
    return svc.public(conn, player_id, competition_id=competition_id, season=season, scope=scope, limit=limit)


@router.get("/players/{player_id}/career", response_model=Envelope[PlayerCareerOut])
def get_player_career(conn: Db, player_id: Id) -> Envelope[PlayerCareerOut]:
    """What he did in each season of his career, club by club and competition by competition, wherever he played (BE-152), and the seasons nobody has a figure of. 404 while
    ``FBI_PROFILES`` is off and for a player that does not exist."""
    return player_career.public(conn, player_id)
