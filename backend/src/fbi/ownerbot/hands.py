"""What the worker hands to the notifier (``fbi.notify.service.Hands``): the owner's messages, whole."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import Any, Final

import psycopg

from fbi.ai import user_budget
from fbi.notify import morning, week
from fbi.notify.service import Draft, Hands
from fbi.ownerbot import finish, picks_day


def _today(conn: psycopg.Connection[Any], at: datetime) -> list[Draft]:
    return picks_day.drafts(conn, at=at)


def _again(conn: psycopg.Connection[Any], payload: Mapping[str, Any], at: datetime) -> Draft | None:
    return picks_day.told(conn, date.fromisoformat(str(payload["day"])), at=at)


HANDS: Final = Hands(drafts=_today, finish={morning.KIND: finish.morning, week.KIND: finish.week}, living=_again, heading=user_budget.heading)
