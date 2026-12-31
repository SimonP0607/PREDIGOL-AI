"""C-21 and C-22, the memory of a club (IA-673). For the owner alone: a reader has no route."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.intelligence.club_memory import ClubMemory, MatchMemory
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import club_memory

admin_router = APIRouter(tags=["admin: teams"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


@admin_router.get("/intelligence/teams/{team_id}/memory", response_model=Envelope[ClubMemory])
def get_club_memory(conn: Db, team_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[ClubMemory]:
    """C-21, private projection: the sheet of a club in each competition it plays, with the sample of each line, what is usual in its league and whether it is a tendency."""
    return club_memory.private_team(conn, team_id)


@admin_router.get("/intelligence/matches/{fixture_id}/memory", response_model=Envelope[MatchMemory])
def get_match_memory(conn: Db, fixture_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[MatchMemory]:
    """C-22, private projection: what the memory of the two sides leaves for the chronicle of a match: their last one, their tendencies and, as plain counts, what touches it."""
    return club_memory.private_match(conn, fixture_id)
