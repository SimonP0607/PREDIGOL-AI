"""What each man of the official line-ups will do in the match (IA-600). Read only; 404 while ``FBI_STARTERS_READERS`` is off (the default)."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.starters import MatchStarters
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import starters as svc

router = APIRouter(tags=["starters"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/matches/{fixture_id}/starters", response_model=Envelope[MatchStarters])
def get_match_starters(conn: Db, fixture_id: Id) -> Envelope[MatchStarters]:
    """The chance that each man who starts scores, gives an assist, has shots on target, commits fouls or sees a card, as said before the kick-off with the two
    official line-ups. Without them, ``empty``. 404 while ``FBI_STARTERS_READERS`` is off."""
    return svc.match(conn, fixture_id)
