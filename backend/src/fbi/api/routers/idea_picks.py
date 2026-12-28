"""C-19, the picks born from the reading of their match (IA-635). For the owner alone: a reader sees none until he decides it, and has no route."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.intelligence.idea_picks import IdeaPicksPrivate
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import idea_picks

admin_router = APIRouter(tags=["admin: picks"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


@admin_router.get("/intelligence/idea-picks", response_model=Envelope[IdeaPicksPrivate])
def get_idea_picks(conn: Db, hours: Annotated[int, Query(ge=1, le=72)] = 48) -> Envelope[IdeaPicksPrivate]:
    """C-19, private projection: the picks of the matches of the next ``hours`` and of the ones that started in the last day and a half, in the order of their reasons,
    with their ten answers and their life; and, apart, the ones over 3,00 kept to be studied. 404 while ``FBI_PICK_IDEAS`` is off."""
    return idea_picks.private_list(conn, hours=hours)


@admin_router.get("/intelligence/matches/{fixture_id}/idea-picks", response_model=Envelope[IdeaPicksPrivate])
def get_match_idea_picks(conn: Db, fixture_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[IdeaPicksPrivate]:
    """C-19, private projection, of one match: its picks and what its reading said of each idea, with why there is no pick where there is none."""
    return idea_picks.private_match(conn, fixture_id)


@admin_router.get("/intelligence/idea-picks/{pick_id}", response_model=Envelope[IdeaPicksPrivate])
def get_idea_pick(conn: Db, pick_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[IdeaPicksPrivate]:
    """C-19, private projection, looked up by one of its picks, of any day: the same answer as its match's, with that pick among the ``picks`` or the ``studied``."""
    return idea_picks.private_pick(conn, pick_id)
