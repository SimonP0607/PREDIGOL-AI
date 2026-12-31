"""UX-605: what the readers' bot says is worked out when it is asked. A page may get an expired answer at once and ask again two seconds later (UX-609); a message is
read once, and «¿cómo va Nacional?» must not be told with the score of five minutes ago."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from fbi.api import bot, cache
from fbi.api.routers import telegram_bot
from fbi.customer.bot_say import Say
from fbi.messaging import telegram as wire


class Chat:
    """A Telegram that keeps what it is sent."""

    def __init__(self) -> None:
        self.sent: list[Say] = []

    def send(self, say: Say) -> str:
        self.sent.append(say)
        return "sent"

    def close(self) -> None:
        return None


def test_an_answer_is_never_an_expired_one(monkeypatch: pytest.MonkeyPatch) -> None:
    chat, computed = Chat(), []

    def answer(_update: Any, *, at: datetime) -> list[Say]:
        computed.append(cache._MAKING.get())
        return [Say(7, "2-1")]

    monkeypatch.setattr(wire, "from_env", lambda _transport: chat)
    monkeypatch.setattr(bot, "answer", answer)
    telegram_bot._answer({"message": {"chat": {"id": 7, "type": "private"}, "from": {"id": 7}, "text": "¿cómo va Nacional?"}})
    assert computed == [True] and [s.html for s in chat.sent] == ["2-1"]
    assert cache._MAKING.get() is False, "only while it is made: the page's own reads are as before"
