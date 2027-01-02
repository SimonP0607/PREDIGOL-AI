"""C-20, the account of a match once it is over (IA-672). For the owner alone until he has looked at a sample: a reader has no route."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.intelligence.match_account import MatchAccount
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import match_account

admin_router = APIRouter(tags=["admin: matches"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


@admin_router.get("/intelligence/matches/{fixture_id}/account", response_model=Envelope[MatchAccount])
def get_match_account(conn: Db, fixture_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[MatchAccount]:
    """C-20, private projection: what was expected and what happened, the newest account there is. 404 until the match is over and an hour has passed."""
    return match_account.private_match(conn, fixture_id, record=match_account.page_record)
