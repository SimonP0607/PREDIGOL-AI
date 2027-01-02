"""What the messenger does in a test runs with the permissions its own user has on the server (SEG-020).

``fbi.messaging.runner`` signs in as ``predigol_messenger``, which may do only what its block of deploy/vps/db/grants.sql says. The tests give its jobs the owner's
connection; here each job takes the messenger's role for as long as it runs, so one that needs a permission its block does not give fails the test of that job, and not the
cycle on the server. As with the API (``as_the_api``), only in the parallel part of the suite.
"""

from __future__ import annotations

import functools
import importlib
from collections.abc import Callable
from typing import Any

import psycopg
from psycopg.pq import TransactionStatus

JOBS: dict[str, tuple[str, ...]] = {
    "fbi.messaging.legal_change": ("enqueue_legal_changes",),
    "fbi.messaging.notices": ("collect", "write", "keep_side"),
    "fbi.customer.events": ("rollup", "purge"),
    "fbi.customer.feedback": ("purge",),
    "fbi.customer.lifecycle": ("compute_day", "purge"),
    "fbi.customer.membership": ("remind",),
    "fbi.messaging.reminders": ("queue",),
    "fbi.messaging.digest": ("queue",),
    "fbi.auth.tokens": ("purge", "expire_addresses"),
    "fbi.auth.signup": ("purge_unconfirmed",),
    "fbi.customer.push": ("purge",),
    "fbi.messaging.push_jobs": ("collect", "live_now", "dispatch"),
    "fbi.messaging.telegram": ("keep_registered",),
    "fbi.messaging.community": ("cycle", "tick"),
    "fbi.messaging.outbox": ("dispatch",),
}
"""Every step of the messenger's loop, by module (tests/unit/test_messenger_jobs_seg020.py fails when the loop has one more)."""
_inside: set[int] = set()


def _connection(args: tuple[Any, ...], kwargs: dict[str, Any]) -> psycopg.Connection[Any]:
    return next(a for a in (*args, *kwargs.values()) if isinstance(a, psycopg.Connection))


def _set(conn: psycopg.Connection[Any], sql: str) -> None:
    """A role taken inside a transaction would be lost with it: when none is open, it is taken in one of its own."""
    idle = conn.info.transaction_status == TransactionStatus.IDLE
    conn.execute(sql)
    if idle and not conn.autocommit:
        conn.commit()


def as_the_messenger(job: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(job)
    def run(*args: Any, **kwargs: Any) -> Any:
        conn = _connection(args, kwargs)
        if id(conn) in _inside:
            return job(*args, **kwargs)
        _inside.add(id(conn))
        try:
            _set(conn, "SET ROLE predigol_messenger")
            return job(*args, **kwargs)
        finally:
            _inside.discard(id(conn))
            if not conn.closed:
                if conn.info.transaction_status == TransactionStatus.INERROR:
                    conn.rollback()
                _set(conn, "RESET ROLE")

    return run


def install() -> None:
    """Before a test imports the messenger's modules or its loop."""
    for name, jobs in JOBS.items():
        module = importlib.import_module(name)
        for job in jobs:
            setattr(module, job, as_the_messenger(getattr(module, job)))
