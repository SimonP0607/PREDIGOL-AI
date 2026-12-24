"""A shared match over HTTP (PM-14-09, OP-49). Behind ``FBI_SHARE_CARD`` (off by default): off, both routes answer 404.

* ``GET /share/matches/{id}.jpg`` - the picture that a chat shows under the link of a match.
* ``GET /share/matches/{id}`` - the same in words, and the address of the picture: the web server writes them in the head of the match's page for
  whoever asks for it without a session (``web/src/lib/share/matchShare.ts``).

PUBLIC, both: whoever draws the preview of a link (WhatsApp, on the phone of the one who sends it) carries no session. DM-12 keeps the pages closed;
the owner opened this on 24-dic-2026. The two teams, the competition, and the hour or how it ended (``fbi.api.services.share_card``): what anybody
reads in a paper. No crest, no price, no pick, nothing of the reader.

What it costs. Drawing one takes about 15 ms of processor: a picture is kept in memory by what it says (``KEPT`` of them, 85 KB each), two are drawn
at once at the most (a third waits two seconds, and then is told to come back), and a client that asks for more than ``ASKED`` in five minutes waits.
The answer may be kept five minutes by whoever asked, so that a score that arrives is seen by the next one who shares it; ``noindex``."""

from __future__ import annotations

import threading
from functools import lru_cache
from typing import Annotated, Any, Final

import psycopg
from fastapi import APIRouter, Depends, Path, Request, Response

from fbi.api.contracts.share import SharedMatch
from fbi.api.deps import get_db
from fbi.api.errors import ApiError
from fbi.api.security import client_ip
from fbi.api.services import share_card
from fbi.api.switches import share_card_on
from fbi.auth.throttle import FailureWindow
from fbi.core.clock import now
from fbi.share import Card

public_router = APIRouter(tags=["share"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
FixtureId = Annotated[int, Path(ge=1, le=2_000_000_000)]

PATH: Final = "/api/v1/share/matches/"
CACHE: Final = "public, max-age=300"
KEPT: Final = 128
ASKED: Final = FailureWindow(max_failures=60, window_s=5 * 60)
"""Per client address: 60 pictures in 5 minutes, and the next answers are 429."""
_PENS: Final = threading.BoundedSemaphore(2)
WAIT_S: Final = 2.0


@lru_cache(maxsize=KEPT)
def _drawn(card: Card) -> bytes:
    # here and not above: the drawing library is loaded by the first picture, not by every process that starts
    from fbi.share.card import draw

    if not _PENS.acquire(timeout=WAIT_S):
        raise ApiError(503, "busy", "too many pictures at once; try again")
    try:
        return draw(card)
    finally:
        _PENS.release()


def _card(fixture_id: int, request: Request, conn: psycopg.Connection[Any]) -> Card:
    """The card of the match, for a client that has not asked for too many. 404 while the switch is off and for a match that does not exist."""
    if not share_card_on():
        raise ApiError(404, "not_found", "not found")
    key = client_ip(request) or "unknown"
    if ASKED.blocked(key):
        raise ApiError(429, "too_many_requests", "too many pictures; try again later")
    ASKED.fail(key)
    card = share_card.read(conn, fixture_id, now=now())
    if card is None:
        raise ApiError(404, "not_found", "not found")
    return card


@public_router.get("/share/matches/{fixture_id}.jpg", include_in_schema=False)
def picture(fixture_id: FixtureId, request: Request, conn: Db) -> Response:
    """The picture of a match."""
    return Response(content=_drawn(_card(fixture_id, request, conn)), media_type="image/jpeg", headers={"X-Robots-Tag": "noindex"})


@public_router.get("/share/matches/{fixture_id}", response_model=SharedMatch, include_in_schema=False)
def shared(fixture_id: FixtureId, request: Request, response: Response, conn: Db) -> SharedMatch:
    """UN PARTIDO COMPARTIDO: what the preview of its link says, and its picture's address."""
    card = _card(fixture_id, request, conn)
    title, description = share_card.words_of(card)
    response.headers["X-Robots-Tag"] = "noindex"
    return SharedMatch(title=title, description=description, image=f"{PATH}{fixture_id}.jpg?v={share_card.key_of(card)}")


def cache_control(path: str, status: int) -> str:
    """What the API says of keeping an answer: nothing is kept, but what anybody may see of a match."""
    return CACHE if status == 200 and path.startswith(PATH) else "no-store"


__all__ = ["ASKED", "CACHE", "KEPT", "PATH", "cache_control", "public_router"]
