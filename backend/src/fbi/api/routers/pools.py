"""«La polla» (UX-563): the groups of readers who say the score of each match. No money and no prizes.

* ``GET /pools`` - the reader's groups, the scores they have still to say and PrediGol's own group while they are not in it.
* ``GET /pools/options``, ``POST /pools`` - the competitions a group may be of, and a new one.
* ``GET /pools/{pool_id}?round=``, ``/table``, ``/people``, ``/matches/{fixture_id}`` - a round to fill in, the table, who is in it, and what each
  one said of a match that started.
* ``PATCH /pools/{pool_id}``, ``POST /pools/{pool_id}/link``, ``POST /pools/{pool_id}/close``, ``PATCH /pools/{pool_id}/people/{member}`` - for
  whoever made it.
* ``PUT /pools/scores/{fixture_id}`` - a score, good for every group of the reader's, until the match starts.
* ``GET /pools/invites/{code}`` - what a link says, without a session: the group, its competition and how many are in it, and nobody's name.
  ``POST`` - enters it.

Football, not prices: open too in «Solo fútbol».
"""

from __future__ import annotations

from typing import Annotated, Any, Final

import psycopg
from fastapi import APIRouter, Depends, Path, Query, Request, Response

from fbi.api.contracts.pools import (
    PoolGame,
    PoolGuess,
    PoolIn,
    PoolInvite,
    PoolMade,
    PoolName,
    PoolOptions,
    PoolOut,
    PoolPeople,
    Pools,
    PoolScore,
    PoolSheet,
    PoolTable,
)
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope, ok
from fbi.api.errors import ApiError
from fbi.api.security import App, client_ip
from fbi.api.services import pool_keeper
from fbi.api.services import pools as svc
from fbi.auth.throttle import FailureWindow
from fbi.core.clock import now
from fbi.customer import pools as store
from fbi.customer.db import CustomerError
from fbi.statmath.score_game import Score

public_router = APIRouter(tags=["pools"])
router = APIRouter(tags=["pools"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
PoolId = Annotated[int, Path(ge=1, le=2**62)]
FixtureId = Annotated[int, Path(ge=1, le=2**62)]
Code = Annotated[str, Path(min_length=12, max_length=12, pattern=r"^[a-z0-9]{12}$")]
ASKED: Final = FailureWindow(max_failures=60, window_s=5 * 60)
"""Per client address: sixty links in five minutes, and the next answers are 429."""


def _refused(exc: CustomerError) -> ApiError:
    return ApiError(exc.status, exc.code, str(exc))


@public_router.get("/pools/invites/{code}", response_model=Envelope[PoolInvite])
def get_invite(code: Code, request: Request, conn: Db) -> Envelope[PoolInvite]:
    """LA POLLA, its link: the group, its competition and how many are in it. Nobody's name."""
    key = client_ip(request) or "unknown"
    if ASKED.blocked(key):
        raise ApiError(429, "too_many_requests", "too many links; try again later")
    ASKED.fail(key)
    return svc.invite(conn, code, now())


@router.post("/pools/invites/{code}", response_model=Envelope[PoolMade])
def post_invite(code: Code, principal: App) -> Envelope[PoolMade]:
    """Enters the group of a link. 409 ``name_needed``, ``pool_over``, ``pool_full``, ``too_many_in``; 403 ``put_out``."""
    return svc.join(principal, code, now())


@router.get("/pools", response_model=Envelope[Pools])
def get_pools(conn: Db, principal: App) -> Envelope[Pools]:
    """LA POLLA: the reader's groups and the scores they have still to say."""
    return svc.of_reader(conn, principal, now())


@router.get("/pools/options", response_model=Envelope[PoolOptions])
def get_options(conn: Db, principal: App) -> Envelope[PoolOptions]:
    """The competitions with a match to be played, the reader's before."""
    return svc.options(conn, principal, now())


@router.post("/pools", response_model=Envelope[PoolMade], status_code=201)
def post_pool(body: PoolIn, conn: Db, principal: App) -> Envelope[PoolMade]:
    """Makes a group. 409 ``name_needed``, ``nothing_to_play``, ``too_many_made``, ``too_many_in``; 422 ``invalid_name``, ``name_goes_elsewhere``,
    ``name_of_the_house``."""
    return svc.make(conn, principal, body, now())


@router.put("/pools/scores/{fixture_id}", response_model=Envelope[PoolGuess])
def put_score(body: PoolScore, principal: App, fixture_id: FixtureId) -> Envelope[PoolGuess]:
    """Says the score of a match at ninety minutes, or changes it, until it starts. 409 ``match_started``, ``not_in_a_pool``."""
    try:
        store.say(principal.user_id, fixture_id, Score(body.home, body.away), at=now())
    except CustomerError as exc:
        raise _refused(exc) from exc
    return ok(PoolGuess(fixture_id=fixture_id, said=body))


@router.get("/pools/{pool_id}", response_model=Envelope[PoolSheet])
def get_pool(conn: Db, principal: App, pool_id: PoolId,
             round_: Annotated[str | None, Query(alias="round", max_length=120)] = None) -> Envelope[PoolSheet]:
    """A group's round: its matches with the reader's scores. Without ``round``, the one that asks for something."""
    return svc.sheet(conn, principal.user_id, pool_id, round_, now())


@router.get("/pools/{pool_id}/table", response_model=Envelope[PoolTable])
def get_table(conn: Db, principal: App, pool_id: PoolId) -> Envelope[PoolTable]:
    """Who goes ahead, by the matches that ended."""
    return svc.table(conn, principal.user_id, pool_id)


@router.get("/pools/{pool_id}/people", response_model=Envelope[PoolPeople])
def get_people(conn: Db, principal: App, pool_id: PoolId) -> Envelope[PoolPeople]:
    """Who is in a group, and its link."""
    return svc.people(conn, principal.user_id, pool_id)


@router.get("/pools/{pool_id}/matches/{fixture_id}", response_model=Envelope[PoolGame])
def get_game(conn: Db, principal: App, pool_id: PoolId, fixture_id: FixtureId) -> Envelope[PoolGame]:
    """What each one said of a match, once it started. 409 ``match_not_started`` until then."""
    return svc.game(conn, principal.user_id, pool_id, fixture_id, now(), predigols=pool_keeper.call_of)


@router.patch("/pools/{pool_id}", status_code=204)
def patch_pool(body: PoolName, principal: App, pool_id: PoolId) -> Response:
    """Another name, by whoever made the group."""
    try:
        store.rename(principal.user_id, pool_id, body.name)
    except CustomerError as exc:
        raise _refused(exc) from exc
    return Response(status_code=204)


@router.post("/pools/{pool_id}/link", status_code=204)
def new_link(principal: App, pool_id: PoolId) -> Response:
    """Another link for the group, by whoever made it: the one before leads nowhere, and whoever is in it stays."""
    try:
        store.new_link(principal.user_id, pool_id)
    except CustomerError as exc:
        raise _refused(exc) from exc
    return Response(status_code=204)


@router.post("/pools/{pool_id}/close", status_code=204)
def close_pool(principal: App, pool_id: PoolId) -> Response:
    """Ends the group before its time: its table stays, and nobody else enters."""
    try:
        store.close(principal.user_id, pool_id, at=now())
    except CustomerError as exc:
        raise _refused(exc) from exc
    return Response(status_code=204)


@router.patch("/pools/{pool_id}/people/{member}", status_code=204)
def patch_person(body: PoolOut, principal: App, pool_id: PoolId, member: PoolId) -> Response:
    """Puts somebody out of the group, or lets them back."""
    try:
        store.put_out(principal.user_id, pool_id, member, out=body.out, at=now())
    except CustomerError as exc:
        raise _refused(exc) from exc
    return Response(status_code=204)


@router.delete("/pools/{pool_id}/people/me", status_code=204)
def leave_pool(principal: App, pool_id: PoolId) -> Response:
    """Goes out of a group. 409 ``owner_closes`` for whoever made it, while it is going."""
    try:
        store.leave(principal.user_id, pool_id)
    except CustomerError as exc:
        raise _refused(exc) from exc
    return Response(status_code=204)


__all__ = ["ASKED", "public_router", "router"]
