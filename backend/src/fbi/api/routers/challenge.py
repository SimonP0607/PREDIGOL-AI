"""El reto del día (UX-526): a hidden player, the same for everybody and a new one each day of Colombia.

* ``GET /me/challenge`` - today's, with the clues this reader has open; who he is, only once their game ended.
* ``POST /me/challenge/guess`` - a try.
* ``GET /challenge/players?q=`` - the players to say for what is typed.

Football, not prices: open too in «Solo fútbol».
"""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Query

from fbi.api.contracts.challenge import Challenge, ChallengeGuess, ChallengeName
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.security import App
from fbi.api.services import challenge as svc
from fbi.core.clock import now

router = APIRouter(tags=["challenge"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


@router.get("/me/challenge", response_model=Envelope[Challenge | None])
def get_challenge(conn: Db, principal: App) -> Envelope[Challenge | None]:
    """EL RETO DEL DÍA: the position, the age and the clubs that are open, what was tried and how the reader is doing."""
    return svc.of_reader(conn, principal.user_id, now())


@router.post("/me/challenge/guess", response_model=Envelope[Challenge | None])
def post_guess(body: ChallengeGuess, conn: Db, principal: App) -> Envelope[Challenge | None]:
    """Says a player. A miss opens a clue; the fifth ends the game. The same player twice costs nothing."""
    return svc.guess(conn, principal.user_id, body, now())


@router.get("/challenge/players", response_model=Envelope[list[ChallengeName]])
def get_challenge_players(conn: Db, principal: App, q: Annotated[str, Query(min_length=2, max_length=60)]) -> Envelope[list[ChallengeName]]:
    """The players whose name goes with what is typed, up to eight: name, country and year of birth."""
    return svc.names(conn, q)
