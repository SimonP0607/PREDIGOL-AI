"""How many questions the bot answered each day and what they were about (UX-605): what «Tu semana» tells the owner, and where the answers that are missing show.

A row is a day, a door and a figure (``customer.bot_days``). Never whose question it was, nor its words: with a figure nobody can tell who asked. The owner's own tries are
not counted."""

from __future__ import annotations

import structlog

from fbi.api.bot.turn import Turn
from fbi.core import calendar

log = structlog.get_logger(__name__)

ADD_SQL = "INSERT INTO customer.bot_days (day, topic, n) VALUES (%s, %s, 1) ON CONFLICT (day, topic) DO UPDATE SET n = customer.bot_days.n + 1"


def note(turn: Turn) -> None:
    """One more of today's, of what this one was about. An answer never waits for it, nor fails because of it."""
    if turn.door is None or (turn.reader is not None and turn.reader.super_admin):
        return
    try:
        with turn.conn.transaction():
            turn.conn.execute(ADD_SQL, (calendar.local_day(turn.at), turn.door))
    except Exception as exc:  # a figure lost, not an answer
        log.warning("bot.count_failed", error=type(exc).__name__)
