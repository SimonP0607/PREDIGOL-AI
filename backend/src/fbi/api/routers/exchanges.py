"""The prices of a match at the exchanges (IA-603). Read only; 404 unless ``FBI_EXCHANGES`` is ``on`` (off is the default)."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.exchanges import MatchExchanges
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import exchanges as svc

router = APIRouter(tags=["exchanges"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Id = Annotated[int, Path(ge=1, le=2**62)]


@router.get("/matches/{fixture_id}/exchanges", response_model=Envelope[MatchExchanges])
def get_match_exchanges(conn: Db, fixture_id: Id) -> Envelope[MatchExchanges]:
    """What each selection of the match pays at Kalshi, Polymarket and Smarkets, after their fee, by market, period and line as in the book of prices. Before the
    kick-off, the last reading; after it, the last one before it. Without any, ``empty``. 404 unless ``FBI_EXCHANGES`` is ``on``."""
    return svc.match(conn, fixture_id)
