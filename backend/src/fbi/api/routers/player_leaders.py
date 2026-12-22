"""The players of a competition season, computed from the match sheets, for «Jugadores» (lámina J01): its leaders (BE-127), the table of
all of them and the best rated of its latest round (UX-373). Read only; 404 while ``FBI_PROFILES`` is off, like the competition's page."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.player_leaders import PlayerLeadersOut, PlayerPosition
from fbi.api.contracts.season_players import PlayerHighlightsOut, SeasonPlayersOut, SeasonSort
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import player_highlights, season_players
from fbi.api.services import player_leaders as svc

router = APIRouter(tags=["player leaders"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]
Season = Annotated[int | None, Query(ge=1900, le=2100)]
Team = Annotated[int | None, Query(ge=1, le=2**62)]
Nationality = Annotated[str | None, Query(min_length=2, max_length=60)]


@router.get("/competitions/{competition_id}/player-leaders", response_model=Envelope[PlayerLeadersOut])
def get_player_leaders(conn: Db, competition_id: Id, season: Season = None,
                       limit: Annotated[int, Query(ge=1, le=50)] = svc.DEFAULT_LIMIT, team_id: Team = None,
                       position: PlayerPosition | None = None, nationality: Nationality = None) -> Envelope[PlayerLeadersOut]:
    """The season's leaders - goals, assists, shots, shots on target, key passes, dribbles and yellow cards in total and per 90, and the
    provider's mean rating - from PrediGol's sheets read with the rule for the provider's NULL. Per 90 and the mean need 450 minutes. Of
    one team, position or nationality when asked. 404 while ``FBI_PROFILES`` is off, or without a season with player statistics."""
    return svc.public(conn, competition_id, season=season, limit=limit, team_id=team_id, position=position, nationality=nationality)


@router.get("/competitions/{competition_id}/season-players", response_model=Envelope[SeasonPlayersOut])
def get_season_players(conn: Db, competition_id: Id, season: Season = None, team_id: Team = None, position: PlayerPosition | None = None,
                       nationality: Nationality = None, sort: SeasonSort = "shots_on_target",
                       limit: Annotated[int, Query(ge=1, le=50)] = season_players.DEFAULT_ROWS,
                       offset: Annotated[int, Query(ge=0, le=50_000)] = 0) -> Envelope[SeasonPlayersOut]:
    """Every player of the season, one row each - matches, minutes, goals, assists, shots, shots on target and their share, key passes,
    dribbles, yellow cards and the provider's mean rating -, the highest of the column asked first, page by page. 404 as the leaders."""
    return season_players.public(conn, competition_id, season=season, team_id=team_id, position=position, nationality=nationality,
                                 sort=sort, limit=limit, offset=offset)


@router.get("/competitions/{competition_id}/player-highlights", response_model=Envelope[PlayerHighlightsOut])
def get_player_highlights(conn: Db, competition_id: Id) -> Envelope[PlayerHighlightsOut]:
    """The best rated players of the competition's latest round, by the provider's rating of each match, with what they did in it. 404 as
    the leaders."""
    return player_highlights.public(conn, competition_id)
