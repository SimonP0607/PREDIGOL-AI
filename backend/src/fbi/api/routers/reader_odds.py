"""The comparator of the reader's own odds over HTTP (plan RP-10.2; IA-236). Reading only.

* ``POST /matches/{fixture_id}/reader-odds`` (product) - the odds a reader found at a house for one selection of the match's board of prices,
  compared with the consensus without margin of that selection: the implied probability of the odds, the equivalent fair odds, the distance to
  them and the margin the reader pays. Never a recommendation, never PrediGol's own probability.

``FBI_READER_ODDS`` off (the default) or ``FBI_MARKET_PROBS`` off: 404, and ``/auth/me`` says ``reader_odds: false``. At most 30 comparisons a
minute per account. A reader in «solo fútbol» gets 403 ``wellbeing_active``: this call is a price (``fbi.api.wellbeing_routes.BLOCKED``).

POST, so that the odds travel in the body and never in an address a log or a history keeps. The route stores nothing and logs nothing of what
the reader sent: the request log holds the method, the path and the status (``fbi.api.app``), and the limit keeps times by account id only.
"""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.reader_odds import ReaderOddsComparison, ReaderOddsIn
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.errors import ApiError
from fbi.api.limits import SlidingWindow
from fbi.api.security import App
from fbi.api.services import reader_odds as svc
from fbi.api.switches import reader_odds_on

router = APIRouter(tags=["reader odds"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]
LIMIT = SlidingWindow(per_window=30, window_s=60.0)
"""Comparisons per account per minute (per API process): a reader compares a few prices; a loop over every selection is stopped here."""


def door(principal: App) -> None:
    """The switch and the limit, before anything of what the reader sent is looked at: while the comparator is off the call is 404 whatever
    its body says, and a call that would be refused for what it carries still counts towards the account's limit."""
    if not reader_odds_on():
        raise ApiError(404, "not_found", "not found")
    if not LIMIT.allow(str(principal.user_id)):
        raise ApiError(429, "rate_limited", "too many comparisons for this account", headers={"retry-after": "30"})


Door = Annotated[None, Depends(door)]


@router.post("/matches/{fixture_id}/reader-odds", response_model=Envelope[ReaderOddsComparison])
def compare_reader_odds(body: ReaderOddsIn, conn: Db, fixture_id: Id, _: Door) -> Envelope[ReaderOddsComparison]:
    """The reader's odds for one selection against the market's fair reference: what they imply, the fair odds, the distance and the margin.
    ``reference`` says when no comparison is given (fewer than three houses, no consensus, or the match has started). Nothing is stored."""
    return svc.compare(conn, fixture_id, body)
