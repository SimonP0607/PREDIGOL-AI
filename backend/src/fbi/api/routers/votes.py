"""«¿Quién gana?» (UX-527): a reader's vote in a match.

* ``GET /matches/{fixture_id}/vote`` - what they said, what the others think once they did, and how they do against PrediGol.
* ``PUT /matches/{fixture_id}/vote`` - votes, or changes the vote. 409 ``match_started`` once the match started.

Open too in «Solo fútbol»: there the houses' view is not sent.
"""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.votes import MatchVote, VoteIn
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.errors import ApiError
from fbi.api.security import App
from fbi.api.services import votes as svc
from fbi.core.clock import now
from fbi.customer import votes
from fbi.customer.db import CustomerError

router = APIRouter(tags=["votes"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
FixtureId = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/matches/{fixture_id}/vote", response_model=Envelope[MatchVote])
def get_vote(conn: Db, principal: App, fixture_id: FixtureId) -> Envelope[MatchVote]:
    """¿QUIÉN GANA?: the reader's vote; the others' only once the reader voted or the match started."""
    return svc.of_match(conn, principal.user_id, fixture_id, now())


@router.put("/matches/{fixture_id}/vote", response_model=Envelope[MatchVote])
def put_vote(body: VoteIn, conn: Db, principal: App, fixture_id: FixtureId) -> Envelope[MatchVote]:
    """Votes for the home side, the draw or the away side at ninety minutes, or changes the vote, until the match starts."""
    at = now()
    try:
        votes.vote(principal.user_id, fixture_id, body.choice, at=at)
    except CustomerError as exc:
        raise ApiError(exc.status, exc.code, str(exc)) from exc
    return svc.of_match(conn, principal.user_id, fixture_id, at)
