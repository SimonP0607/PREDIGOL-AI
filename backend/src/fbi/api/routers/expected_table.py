"""The expected table of a competition (plan PM, PM-09-06; BE-124). Read only; 404 while ``FBI_EXPECTED_TABLE`` is off (the default)."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.expected_table import ExpectedTableOut
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import expected_table as svc

router = APIRouter(tags=["expected table"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/competitions/{competition_id}/expected-table", response_model=Envelope[ExpectedTableOut])
def get_competition_expected_table(
    conn: Db, competition_id: Id, season: Annotated[int | None, Query(ge=1900, le=2100)] = None
) -> Envelope[ExpectedTableOut]:
    """The points each team would have from the provider's xG of its matches already played, with a 95 % margin, next to the points it
    got; rows only for a league whose xG the matrix grades B or better. The season asked, else the newest with a finished match. Never a
    forecast nor a signal of value. 404 while ``FBI_EXPECTED_TABLE`` is off."""
    return svc.competition(conn, competition_id, season=season)
