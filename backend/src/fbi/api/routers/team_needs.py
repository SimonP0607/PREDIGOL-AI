"""«Qué le sirve» (UX-532): what a result of its next match does to a club's place, and what it needs of the others.

* ``GET /teams/{team_id}/needs`` - a club's next league match.
* ``GET /matches/{fixture_id}/needs`` - the two clubs of a match.
* ``GET /me/needs`` - the clubs the reader follows.

Points and places, not prices: open too in «Solo fútbol».
"""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.team_needs import MatchNeeds, TeamNeeds
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.security import require_app
from fbi.api.services import team_needs as svc
from fbi.auth.service import Principal

router = APIRouter(tags=["team needs"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
App = Annotated[Principal, Depends(require_app)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/teams/{team_id}/needs", response_model=Envelope[TeamNeeds | None])
def get_team_needs(conn: Db, team_id: Id) -> Envelope[TeamNeeds | None]:
    """Where each result of its next league match can leave a club when the round is over; null when it has none in eight days, or nothing to tell."""
    return svc.of_team(conn, team_id)


@router.get("/matches/{fixture_id}/needs", response_model=Envelope[MatchNeeds])
def get_match_needs(conn: Db, fixture_id: Id) -> Envelope[MatchNeeds]:
    """The same for the two clubs of a match."""
    return svc.of_match(conn, fixture_id)


@router.get("/me/needs", response_model=Envelope[list[TeamNeeds]])
def get_my_needs(conn: Db, principal: App) -> Envelope[list[TeamNeeds]]:
    """The clubs the reader follows that have something to tell, the first to play first."""
    return svc.of_reader(conn, principal.user_id)
