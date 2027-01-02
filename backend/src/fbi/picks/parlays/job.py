"""The pass of the parlays of the readings (IA-726), behind the one of the picks and in its same process (``scripts.pick_ideas``): what a look finds is kept for the builder, and once a day the
parlays of the day are given. Only while ``FBI_PICK_IDEAS`` runs, and by a switch of its own:

    off     nothing is kept nor given (the default).
    shadow  it runs and nobody is shown it.
    on      the same, and the owner's preview has them: the one of the day, the one of several days and the builder. A reader sees none in any of the three: that waits for the criterion he set
            on 27 November 2026 (``forward``) and for his word.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

import psycopg
import structlog

from fbi.picks.ideas.choose import Choice
from fbi.picks.ideas.prices import Board
from fbi.picks.ideas.sheet import Sheet
from fbi.picks.parlays import give, pool, rules, settle, store

log = structlog.get_logger(__name__)
LOCK: Final = 726_2027


def mode(env: Mapping[str, str] | None = None) -> str:
    word = (os.environ if env is None else env).get(rules.SWITCH, "off").strip().lower()
    return word if word in ("shadow", "on") else "off"


def keep(conn: psycopg.Connection[Any], sheet: Sheet, board: Board, choices: Sequence[Choice], *, at: datetime) -> None:
    """What a match just looked at can put in a parlay. A friendly puts nothing."""
    if sheet.kind != "friendly":
        store.keep(conn, pool.offered(sheet, board, choices, at=at))


def run(conn: psycopg.Connection[Any], *, at: datetime, code_version: str, commit: bool = True) -> dict[str, Any]:
    """Settles the parlays whose matches moved, gives the ones of the day and forgets the matches that started; each by itself, so that one that fails takes nothing of the others."""
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not got[0]:
        return {"skipped": "another pass is running"}
    out: dict[str, Any] = {}
    try:
        if commit:
            conn.commit()
        for name, step in (("settled", lambda: settle.settle_pass(conn, at=at)), ("morning", lambda: give.give_pass(conn, at=at, code_version=code_version)),
                           ("started", lambda: conn.execute(store.STARTED_SQL, {"at": at}).rowcount)):
            try:
                with conn.transaction():
                    found = step()
            except Exception as exc:
                out[f"{name}_error"] = f"{type(exc).__name__}: {exc}"[:200]
                log.warning("parlay_ideas.failed", step=name, error=out[f"{name}_error"])
                continue
            if found:
                out[name] = {"given": found.given, "missing": found.missing, "twins": found.twins} if isinstance(found, give.Morning) else found
    finally:
        if commit:
            conn.rollback()
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return out


__all__ = ["keep", "mode", "run"]
