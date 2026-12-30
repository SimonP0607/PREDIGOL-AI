"""The matches whose hour their league has not said yet (UX-582, ``fbi.core.unsaid_hours``), for what writes one: a match and its lists, a team's page, the phone's
calendar and the picture of a match. The same for every reader: read again every ten minutes, and only when a match more than a week ahead is asked about."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from fbi.api.cache import shared
from fbi.api.repositories import Conn
from fbi.core import unsaid_hours
from fbi.core.clock import now

CACHE_SECONDS = 600


@shared(CACHE_SECONDS)
def ids(conn: Conn) -> frozenset[int]:
    return frozenset(unsaid_hours.read(conn, now()))


def among(conn: Conn, kickoffs: Iterable[datetime], at: datetime) -> frozenset[int]:
    """Theirs and any other's, if one of these matches is far enough to be asked about."""
    return ids(conn) if any(k - at > unsaid_hours.NEAR for k in kickoffs) else frozenset()
