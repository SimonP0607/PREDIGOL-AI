"""What Telegram tells PrediGol's bot for the readers (UX-537), in their private chats and in PrediGol's group (UX-538). Public: Telegram's own call, with no session; the secret it repeats in its header is its
authentication, as in ``/telegram/webhook`` (SEG-028).

Every update gets a 204, also one that fails here: Telegram repeats what is not answered, and a question must not be asked twice. What could not be answered
says so to who wrote it. Apart from the user's routers because it is the one that calls out (tests/unit/test_user_layer_isolation.py).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

import httpx
import structlog
from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool

from fbi.api import bot
from fbi.api.cache import up_to_date
from fbi.api.errors import ApiError
from fbi.api.limits import SlidingWindow
from fbi.core.clock import now
from fbi.customer import community, support, telegram
from fbi.customer.bot_say import Do, Say
from fbi.customer.db import write_connection
from fbi.messaging import telegram as wire

log = structlog.get_logger("api.telegram")
router = APIRouter(tags=["telegram"])
SECRET_HEADER: Final = "x-telegram-bot-api-secret-token"
TRANSPORT: httpx.BaseTransport | None = None
"""Tests put a fake Telegram here; in production it stays None."""
CHATS: Final = SlidingWindow(per_window=30, window_s=60.0)
"""What one chat may ask of this process in a minute: nobody types that much, and a loop is not answered."""
REPORTS: Final = SlidingWindow(per_window=3, window_s=600.0)
"""How many messages of the group one person may tell of in ten minutes: each one sounds in the owner's phone (SEG-043). Past them, theirs goes and nobody is told."""
FAILED: Final = {"es": "No pude responderte ahora. Inténtalo otra vez en un momento.", "en": "I couldn't answer just now. Try again in a moment."}


def _chat_of(update: Mapping[str, Any]) -> int | None:
    pressed = update.get("callback_query")
    message = pressed.get("message") if isinstance(pressed, Mapping) else update.get("message")
    chat = message.get("chat") if isinstance(message, Mapping) else None
    found = chat.get("id") if isinstance(chat, Mapping) else None
    return found if isinstance(found, int) else None


def do(out: wire.Telegram, what: Say | Do) -> None:
    """A message, or something in the group and what is said once it is done."""
    said = what if isinstance(what, Say) else what.then if out.act(what) else what.otherwise
    if said is not None:
        deliver(out, said)


def deliver(out: wire.Telegram, say: Say) -> wire.Sent:
    """One message and what follows from it: a reader who stopped the bot is noted; an answer that did not reach them goes by e-mail, and the owner knows; a question that is
    in the owner's chat is noted too, so that his other bot tells him of the ones that are not (UX-564)."""
    sent = out.send(say)
    if say.question is not None and sent == "sent":
        with write_connection() as conn:
            support.owner_has(conn, *say.question)
    if sent == "stopped" or (say.ticket is not None and sent != "sent"):
        with write_connection() as conn:
            if sent == "stopped":
                telegram.stopped(conn, say.chat_id, at=now())
            if say.ticket is not None:
                support.tell_by_mail(conn, support.owner_ticket(conn, say.ticket))
    after = say.then if sent == "sent" else say.otherwise
    if after is not None:
        out.send(after)
    return sent


def _answer(update: Mapping[str, Any]) -> None:
    out = wire.from_env(TRANSPORT)
    if out is None:
        return
    chat = None if community.is_of_a_group(update) else _chat_of(update)
    try:
        pressed = update.get("callback_query")
        if isinstance(pressed, Mapping) and isinstance(pressed.get("id"), str):
            out.heard(pressed["id"])
        if chat is not None and not CHATS.allow(str(chat)):
            return
        teller = community.who_reports(update)
        heard = teller is None or REPORTS.allow(str(teller))
        with up_to_date():  # a message is read once: never the answer a page would show while a newer one is made
            answers = bot.answer(update, at=now())
        for what in answers:
            if heard or not isinstance(what, Say):
                do(out, what)
    except Exception as exc:  # never a 500: Telegram would bring the same message again and again
        log.error("telegram.answer_failed", error=type(exc).__name__)
        if chat is not None:
            out.send(Say(chat, FAILED[bot.language_of(update)]))
    finally:
        out.close()


@router.post("/telegram/readers", status_code=204)
async def telegram_readers(request: Request) -> Response:
    if not telegram.is_telegram(request.headers.get(SECRET_HEADER, "")):
        raise ApiError(404, "not_found", "no such route")
    try:
        update = await request.json()
    except ValueError:
        return Response(status_code=204)
    if isinstance(update, dict):
        await run_in_threadpool(_answer, update)  # it waits for Telegram: out of the event loop (SEG-028)
    return Response(status_code=204)
