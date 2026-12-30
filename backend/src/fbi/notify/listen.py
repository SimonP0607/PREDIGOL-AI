"""The owner's bot listens (UX-603): the worker asks Telegram whether he has written something or touched a button, and answers him.

NO DOOR IS OPENED. It asks (``getUpdates``, waiting up to ``WAIT_S`` for something to come), so there is no address of PrediGol's that Telegram writes to and nothing new
that answers the Internet; the server's own watch goes on expecting this bot to be registered nowhere (``bot.owner``, SEG-045).

WHO IT ANSWERS. The one private chat of ``FBI_TELEGRAM_CHAT_ID``. What comes from anywhere else is passed over without a word, and only counted in the log: not who, nor what.

WHAT IT DOES. What he asks goes to ``fbi.notify.menu``, which reads; the only thing it can change is until when the bot makes no sound. Between two questions it sends what
is waiting for him, so that a payment does not wait for the notifier's ten minutes.

It lives in the worker, the only process with this bot's key (SEG-043), in a thread of its own: Telegram silent or the database away is waited for, never raised."""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Callable
from typing import Any, Final

import httpx
import psycopg
import structlog

from fbi.core.clock import now
from fbi.notify import menu, service

log = structlog.get_logger(__name__)

WAIT_S: Final = 45
"""How long Telegram holds a question of ours when there is nothing: what waits for the owner leaves at least that often."""
REST_S: Final = 20.0
"""After a failure, before asking again."""
OLD_S: Final = 600
"""What he wrote longer ago than this - the bot was away - is not answered now: he would read the answer to another moment's question."""
Connect = Callable[[], contextlib.AbstractContextManager[psycopg.Connection[Any]]]


class Ears(service.TelegramChannel):
    """The channel, that can also hear."""

    def __init__(self, token: str, chat_id: str, *, transport: httpx.BaseTransport | None = None) -> None:
        super().__init__(token, chat_id, transport=transport)
        self._hear = httpx.Client(base_url="https://api.telegram.org", timeout=httpx.Timeout(15.0, read=WAIT_S + 20.0), transport=transport)

    def _ask(self, client: httpx.Client, method: str, body: dict[str, Any]) -> Any:
        try:
            answer = client.post(f"/bot{self._token}/{method}", json=body)
        except httpx.HTTPError as exc:
            raise service.ChannelError(f"telegram unreachable ({type(exc).__name__})", again=True) from None
        if answer.status_code != 200:
            raise service.ChannelError(f"telegram answered HTTP {answer.status_code}", again=True)
        return answer.json().get("result")

    def heard(self, after: int | None, *, wait: int = WAIT_S) -> list[dict[str, Any]]:
        """What has come since the last thing answered; asking for what comes after it is what tells Telegram that it was."""
        found = self._ask(self._hear, "getUpdates", {"timeout": wait, "allowed_updates": ["message", "callback_query"], **({} if after is None else {"offset": after + 1})})
        return [u for u in found or [] if isinstance(u, dict)]

    def taken(self, touch: str) -> None:
        """The button he touched stops waiting."""
        with contextlib.suppress(service.ChannelError):
            self._ask(self._http, "answerCallbackQuery", {"callback_query_id": touch})

    def introduce(self) -> None:
        """The commands Telegram shows him."""
        with contextlib.suppress(service.ChannelError):
            self._ask(self._http, "setMyCommands", {"commands": [{"command": word, "description": says} for word, _, says in menu.COMMANDS],
                                                    "scope": {"type": "chat", "chat_id": int(self._chat_id)}})

    def close(self) -> None:
        super().close()
        self._hear.close()


def asked(update: dict[str, Any], chat_id: str, *, at: float) -> tuple[str, str | None] | None:
    """Pure: what an update asks and the button it touched, if it was one; None when it is not from the owner's chat or is of another moment."""
    touched = update.get("callback_query")
    message = (touched.get("message") if isinstance(touched, dict) else update.get("message")) or {}
    chat = message.get("chat") or {}
    who = (touched if isinstance(touched, dict) else message).get("from") or {}
    if chat.get("type") != "private" or str(chat.get("id")) != chat_id or str(who.get("id")) != chat_id:
        return None
    if isinstance(touched, dict):
        return str(touched.get("data") or "menu")[:64], str(touched.get("id"))
    if at - float(message.get("date") or 0) > OLD_S:
        return None
    return menu.heard(str(message.get("text") or "")), None


def reply(conn: psycopg.Connection[Any], bot: Ears, what: str, *, spend: service.Spend | None = None) -> None:
    said = menu.answer(conn, what, at=now(), spend=spend)
    conn.commit()
    bot.send(said.title, said.body, buttons=said.buttons, bold=said.bold, quiet=True)


def turn(connect: Connect, bot: Ears, chat_id: str, after: int | None, *, spend: service.Spend | None = None, wait: int = WAIT_S) -> int | None:
    """Waits for something, answers it and sends what was waiting. The last update seen."""
    strangers = 0
    for u in bot.heard(after, wait=wait):
        after = int(u["update_id"])
        found = asked(u, chat_id, at=time.time())
        if found is None:
            strangers += 1
            continue
        what, touch = found
        if touch is not None:
            bot.taken(touch)
        with connect() as conn:
            reply(conn, bot, what, spend=spend)
        log.info("owner_bot.answered", what=what.partition(":")[0])
    if strangers:
        log.warning("owner_bot.passed_over", updates=strangers)
    with connect() as conn:
        service.send_queued(conn, bot, at=now(), report=service.NotifyReport(), spend=spend)
    return after


def listen(connect: Connect, *, token: str, chat_id: str, stop: threading.Event, spend: service.Spend | None = None) -> None:
    """Until ``stop``. Never raises."""
    if not chat_id.isdigit():
        log.warning("owner_bot.not_a_private_chat")  # a group: whoever is in it would be answered
        return
    bot, after = Ears(token, chat_id), None
    bot.introduce()
    log.info("owner_bot.listening")
    try:
        while not stop.is_set():
            try:
                after = turn(connect, bot, chat_id, after, spend=spend)
            except Exception as exc:
                log.warning("owner_bot.turn_failed", error=type(exc).__name__)
                stop.wait(REST_S)
    finally:
        bot.close()


def start(connect: Connect, *, stop: threading.Event, spend: service.Spend | None = None) -> threading.Thread | None:
    """The bot in its own thread, if there is a key and a chat; None if not."""
    import os

    token, chat_id = os.environ.get("FBI_TELEGRAM_BOT_TOKEN", ""), os.environ.get("FBI_TELEGRAM_CHAT_ID", "")
    if not token or not chat_id or token == "not-here":
        return None
    thread = threading.Thread(target=listen, args=(connect,), kwargs={"token": token, "chat_id": chat_id, "stop": stop, "spend": spend}, name="owner-bot", daemon=True)
    thread.start()
    return thread
