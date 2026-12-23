"""How a competition is played (UX-392). Read only."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.competition_format import CompetitionFormatOut
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import competition_format as svc

router = APIRouter(tags=["competitions"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


@router.get("/competitions/{competition_id}/format", response_model=Envelope[CompetitionFormatOut | None])
def get_competition_format(conn: Db, competition_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[CompetitionFormatOut | None]:
    """The phases of its season in order, what each place gives, what tells level teams apart, what it leads to and what changes, from the
    regulation PrediGol read and the competition's sheet. Codes for the web to word; ``data`` is null for a competition without either."""
    return svc.competition(conn, competition_id)
