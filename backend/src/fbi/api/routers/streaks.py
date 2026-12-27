"""Rachas (UX-522): what the teams that play soon have been repeating.

* ``GET /streaks`` - the teams that play today, tomorrow or in the next seven days with a run, and the runs that ended.
* ``GET /streaks/highlight`` - one of today's, for Inicio: of a team the reader follows if there is one.
* ``GET /streaks/teams/{team_id}`` - the matches of one run.
* ``GET /matches/{fixture_id}/streaks`` - what the two teams of a match arrive with.

Football, not prices: open too in «Solo fútbol».
"""

from __future__ import annotations

from typing import Annotated, Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.streaks import (
    MatchStreaks,
    StreakBoard,
    StreakDetail,
    StreakHighlight,
    StreakWindow,
)
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.security import require_app
from fbi.api.services import streaks as svc
from fbi.auth.service import Principal
from fbi.statmath.streaks import Key

router = APIRouter(tags=["streaks"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
App = Annotated[Principal, Depends(require_app)]
Id = Annotated[int, Path(ge=1, le=2**62)]


def _zone(principal: Principal) -> str:
    """The reader's time zone, as their account keeps it; Bogotá's when it is not one."""
    try:
        return ZoneInfo(principal.timezone or "").key
    except (ZoneInfoNotFoundError, ValueError):
        return "America/Bogota"


@router.get("/streaks", response_model=Envelope[StreakBoard])
def get_streaks(conn: Db, principal: App, window: Annotated[StreakWindow, Query()] = "today") -> Envelope[StreakBoard]:
    """The teams that play in the window with a run, the longest first; how many there are in each window; and the runs that just ended."""
    return svc.board(conn, window=window, zone=_zone(principal))


@router.get("/streaks/highlight", response_model=Envelope[StreakHighlight])
def get_streak_highlight(conn: Db, principal: App) -> Envelope[StreakHighlight]:
    """One team that plays today with a run, and how many there are."""
    return svc.highlight(conn, user_id=principal.user_id, zone=_zone(principal))


@router.get("/streaks/teams/{team_id}", response_model=Envelope[StreakDetail])
def get_team_streak(conn: Db, team_id: Id, key: Annotated[Key, Query()]) -> Envelope[StreakDetail]:
    """The matches of one run of a team, the newest first, and the one before it."""
    return svc.detail(conn, team_id, key)


@router.get("/matches/{fixture_id}/streaks", response_model=Envelope[MatchStreaks])
def get_match_streaks(conn: Db, fixture_id: Id) -> Envelope[MatchStreaks]:
    """What the two teams of a match arrive with."""
    return svc.of_match(conn, fixture_id)
