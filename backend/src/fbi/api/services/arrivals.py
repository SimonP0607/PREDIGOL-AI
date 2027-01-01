"""Who arrives by the open registration, for the owner's «Resumen» (UX-633): how many people opened an account themselves, how many confirmed
their address and how many paid for the first time - in the last 24 hours and the last 7 days -, and how many accounts fit in a day
(``signup.daily_cap``), which is what turns people away when it fills. Counts, never a name; nothing here is written."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

import psycopg

from fbi.api.contracts.customers import ArrivalCounts, Arrivals
from fbi.auth import signup

_SQL: Final = """
    WITH seen AS (
        SELECT 'opened' AS what, created_at AS at FROM auth.users WHERE origin = 'signup'
        UNION ALL
        SELECT 'confirmed', email_verified_at FROM auth.users WHERE origin = 'signup' AND email_verified_at IS NOT NULL
        UNION ALL
        SELECT 'paid', min(created_at) FROM customer.live_membership_periods WHERE kind = 'paid' GROUP BY user_id
    )
    SELECT what, count(*) FILTER (WHERE at > %(at)s - interval '24 hours'), count(*)
      FROM seen WHERE at > %(at)s - interval '7 days' GROUP BY what
"""
"""An account closed since - because nobody confirmed it, or because its owner asked - did arrive, and counts; a payment that the owner annulled
does not."""

_TURNED_AWAY: Final = ("SELECT count(*) FROM auth.audit_events WHERE action = 'signup.paused' "
                       "AND at > %s - interval '24 hours'")


def read(conn: psycopg.Connection[Any], *, at: datetime) -> Arrivals:
    found = {str(r[0]): (int(r[1]), int(r[2])) for r in conn.execute(_SQL, {"at": at}).fetchall()}
    away = conn.execute(_TURNED_AWAY, (at,)).fetchone()

    def counts(window: int) -> ArrivalCounts:
        return ArrivalCounts(**{what: found.get(what, (0, 0))[window] for what in ArrivalCounts.model_fields})

    return Arrivals(open=signup.is_open(), fits=signup.daily_cap(), turned_away=int(away[0]) if away else 0,
                    day=counts(0), week=counts(1))
