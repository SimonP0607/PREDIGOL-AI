"""A match's block «Árbitro designado» (plan PM, PM-08-02; BE-122). Read only; 404 while ``FBI_REFEREE_BLOCK`` is off (the default)."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.referees import RefereeBlockOut
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import referee_block as svc

router = APIRouter(tags=["referee block"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/matches/{fixture_id}/referee", response_model=Envelope[RefereeBlockOut])
def get_match_referee(conn: Db, fixture_id: Id) -> Envelope[RefereeBlockOut]:
    """The referee the provider has named for the match and three figures of his last 400 days (cards per match, matches with a red card,
    matches with a penalty awarded), each with its sample, its 95 % interval and his league's figure. A figure whose data the matrix
    does not grade B or better comes without its numbers. 404 while ``FBI_REFEREE_BLOCK`` is off."""
    return svc.match(conn, fixture_id)
