"""Who arrives by the open registration, for the owner's «Resumen» (UX-633): how many people opened an account themselves, how many confirmed
their address and how many paid for the first time - in the last 24 hours and the last 7 days -, how many accounts fit in a day
(``signup.daily_cap``) and how many still do (``signup.places``), which is what turns people away when it fills. While it is closed, what it still
needs to open. Counts and codes, never a name; nothing here is written."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

import psycopg

from fbi.api.contracts.customers import ArrivalCounts, Arrivals
from fbi.auth import signup

_SQL: Final = """
    WITH seen AS (
        SELECT CASE action WHEN 'user.registered' THEN 'opened' WHEN 'user.email_verified' THEN 'confirmed' ELSE 'turned_away' END AS what, at
          FROM auth.audit_events
         WHERE at > %(at)s - interval '7 days' AND action IN ('user.registered', 'user.email_verified', 'signup.paused')
        UNION ALL
        SELECT 'paid', min(created_at) FROM customer.live_membership_periods WHERE kind = 'paid' GROUP BY user_id
    )
    SELECT what, count(*) FILTER (WHERE at > %(at)s - interval '24 hours'), count(*)
      FROM seen WHERE at > %(at)s - interval '7 days' AND at <= %(at)s GROUP BY what
"""
"""From the access trail, which keeps what happened: an account closed since - because its owner asked, or nobody confirmed it - did arrive, and
counts. A payment that the owner annulled does not."""


def read(conn: psycopg.Connection[Any], *, at: datetime) -> Arrivals:
    found = {str(r[0]): (int(r[1]), int(r[2])) for r in conn.execute(_SQL, {"at": at}).fetchall()}

    def counts(window: int) -> ArrivalCounts:
        return ArrivalCounts(**{what: found.get(what, (0, 0))[window] for what in ArrivalCounts.model_fields})

    missing = signup.locks() + ([] if signup.enabled() else ["switch_off"])
    return Arrivals(open=not missing, missing=missing, fits=signup.daily_cap(), left=signup.places(conn, at),
                    turned_away=found.get("turned_away", (0, 0))[0],
                    day=counts(0), week=counts(1))
