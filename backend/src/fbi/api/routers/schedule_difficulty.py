"""The difficulty of a team's coming matches (plan PM, PM-08-05; BE-123). Read only; 404 while ``FBI_SCHEDULE_DIFFICULTY`` is off (the
default)."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.schedule_difficulty import ScheduleDifficultyOut
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import schedule_difficulty as svc

router = APIRouter(tags=["schedule difficulty"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/teams/{team_id}/schedule-difficulty", response_model=Envelope[ScheduleDifficultyOut])
def get_team_schedule_difficulty(conn: Db, team_id: Id) -> Envelope[ScheduleDifficultyOut]:
    """How strong the team's next 5 rivals (60 days) are rated: the mean Elo as the team faces them, at home and away, with its 95 % margin,
    and the mean of its league to compare. Never a forecast of results. 404 while ``FBI_SCHEDULE_DIFFICULTY`` is off."""
    return svc.team(conn, team_id)
