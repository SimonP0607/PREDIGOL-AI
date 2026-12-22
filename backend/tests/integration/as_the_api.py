"""What a request does in a test runs with the permissions the API has on the server (SEG-021).

The migrations, the tests' own set-up and their assertions run as the owner of the database, a superuser in CI. A REQUEST signs in as ``predigol_api`` with the
permissions of deploy/vps/db/grants.sql, so a permission the API lacks fails the test of the route that needs it. Until then only a reader could find out: the bell of a
followed team answered 500 from 15 Nov to 22 Dec 2026 (SEG-019) with every test green.

Only in the parallel part of the suite (pytest-xdist, how CI runs it): each worker's template database carries the permissions and the copy of every test file inherits
them. The files marked ``serial`` make and drop those very roles, and run apart.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import psycopg

GRANTS = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "db" / "grants.sql"
AS_THE_API = "-c role=predigol_api"
CONNECTS = ("fbi.api.deps", "fbi.api.services.chronicle_coverage", "fbi.api.services.referees", "fbi.auth.db", "fbi.customer.db")
"""Every module of the API that opens a connection (tests/unit/test_api_connections_seg021.py fails when there is one more)."""
LOCK = 0x5E6_021


def grant(dsn: str, admin: str) -> None:
    """The roles of the application, and what each one may do in this database. A role belongs to the whole cluster: the workers take turns."""
    with psycopg.connect(admin, autocommit=True) as turn:
        turn.execute("SELECT pg_advisory_lock(%s)", (LOCK,))
        for role in ("predigol_worker", "predigol_api", "predigol_messenger"):
            turn.execute(f"DO $$ BEGIN CREATE ROLE {role} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$")
        turn.execute("GRANT pg_read_all_stats TO predigol_api")  # as db/initdb gives it: the console reads the statistics views
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(GRANTS.read_bytes())


def _called_by_a_test() -> bool:
    """A test that calls the code directly is making its own set-up: the owner. A request runs in the client's own thread, where no frame is a test's."""
    frame = sys._getframe(2)
    while frame is not None:
        if "/tests/" in frame.f_code.co_filename:
            return True
        frame = frame.f_back  # type: ignore[assignment]
    return False


class _Psycopg:
    """The driver as those modules see it: the same, but that a request's connection takes the API's role as it opens."""

    def __getattr__(self, name: str) -> Any:
        return getattr(psycopg, name)

    def connect(self, *args: Any, **kwargs: Any) -> psycopg.Connection[Any]:
        if not _called_by_a_test():
            kwargs["options"] = f"{kwargs.get('options') or ''} {AS_THE_API}".strip()
        return psycopg.connect(*args, **kwargs)


def install() -> None:
    """Before a test imports the API. The pool opens its connections in a thread of its own and serves requests alone: always the API's role."""
    import importlib

    modules: dict[str, ModuleType] = {name: importlib.import_module(name) for name in CONNECTS}
    for module in modules.values():
        module.psycopg = _Psycopg()  # type: ignore[attr-defined]
    deps = modules["fbi.api.deps"]
    real_pool = deps.ConnectionPool

    def pool(*args: Any, **kwargs: Any) -> Any:
        given = dict(kwargs.get("kwargs") or {})
        given["options"] = f"{given.get('options') or ''} {AS_THE_API}".strip()
        return real_pool(*args, **{**kwargs, "kwargs": given})

    deps.ConnectionPool = pool  # type: ignore[attr-defined]
