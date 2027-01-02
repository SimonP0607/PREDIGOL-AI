"""PrediGol's bot for the readers in Telegram (UX-537, UX-605): their help centre. Nothing here calls Telegram: ``answer`` takes one update of its webhook and returns the
messages to send (``Say``), which the API sends (fbi.api.routers.telegram_bot).

WHO. A private chat; what happens in PrediGol's group is ``fbi.customer.community``'s. ``fbi.customer.telegram`` says which reader a chat belongs to; without one the bot tells
what PrediGol is, answers from the help and offers to link the account. It never asks for a password, a code or a payment, and never signs anyone in.

WHAT IT ANSWERS. Eleven doors, a module each: ``account``, ``plan`` (the membership and its payments), ``football`` (matches, teams and leagues), ``mine`` (picks and parlays),
``sums`` (odds), ``learn``, ``games``, ``notices``, ``trouble``, ``care`` and ``person``; with ``group``, ``helpbook`` (the page's own help) and ``menu`` around them. Whoever
writes in their own words is understood by ``asked``. It is here and not in ``fbi.customer`` because it answers with what the page shows, read by the page's own services.

WHAT IT NEVER DOES. It sends no notices: those are the phone's (UX-594); it writes first only when a person answers, or on entering and leaving the group. It never says what
is recommended, its odds or its probability. The one thing it changes in an account is which teams are followed. And it has no memory: what it needs to know travels in the
button or in its own message, which Telegram quotes, and is checked again each time."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from fbi.api.bot import (
    account,
    asked,
    care,
    counts,
    football,
    games,
    group,
    helpbook,
    learn,
    menu,
    mine,
    notices,
    person,
    plan,
    sums,
    trouble,
)
from fbi.api.bot.person import answer_card, asked_here
from fbi.api.bot.turn import DOES, Turn, press
from fbi.customer import community, telegram
from fbi.customer.bot_say import Do, Say, e
from fbi.customer.db import write_connection
from fbi.messaging import push_texts
from fbi.messaging.clock import Locale

COMMANDS: Final[dict[str, str]] = {
    "menu": "m", "cuenta": "ac", "account": "ac", "membresia": "s", "membership": "s", "partidos": "g", "matches": "g", "picks": "p", "cuotas": "q", "odds": "q", "aprender": "l", "learn": "l",
    "avisos": "n", "notices": "n", "juegos": "j", "games": "j", "falla": "t", "trouble": "t", "cuidarme": "cu", "care": "cu", "ayuda": "h", "help": "h", "persona": "w", "person": "w",
    "grupo": "u", "group": "u"}
DOORS: Final = (account, plan, football, mine, sums, learn, notices, games, trouble, care, person, group, helpbook, menu)
"""Every module with buttons: importing them is what makes them known (``turn.does``)."""


def _private(message: object) -> int | None:
    chat = message.get("chat") if isinstance(message, Mapping) else None
    if not isinstance(chat, Mapping) or chat.get("type") != "private" or not isinstance(chat.get("id"), int):
        return None
    return int(chat["id"])


def language_of(update: Mapping[str, Any]) -> Locale:
    """The language of whoever wrote, as Telegram says it: for who has not linked an account, which has its own."""
    pressed, message = update.get("callback_query"), update.get("message")
    who = pressed.get("from") if isinstance(pressed, Mapping) else message.get("from") if isinstance(message, Mapping) else None
    code = who.get("language_code") if isinstance(who, Mapping) else None
    return "en" if isinstance(code, str) and not code.lower().startswith("es") else "es"


def answer(update: Mapping[str, Any], *, at: datetime) -> list[Say | Do]:
    """What to say to one update, and what to do in the group. An update of another place, or that the bot does not know, has no answer."""
    if community.is_of_a_group(update):
        return _in_the_group(update, at)
    member = update.get("my_chat_member")
    if isinstance(member, Mapping):
        chat, now_ = _private(member), member.get("new_chat_member")
        if chat is not None and isinstance(now_, Mapping):
            with write_connection() as conn:
                telegram.stopped(conn, chat, at=at if now_.get("status") in ("kicked", "left") else None)
        return []
    pressed = update.get("callback_query")
    message = pressed.get("message") if isinstance(pressed, Mapping) else update.get("message")
    chat = _private(message)
    if chat is None or not isinstance(message, Mapping):
        return []
    with write_connection() as conn:
        reader = telegram.reader_of(conn, chat)
        turn = Turn(conn, chat, at, reader, language_of(update) if reader is None else push_texts.locale_of(reader.language))
        if isinstance(pressed, Mapping):
            under = message.get("text")
            turn.quoted = under if isinstance(under, str) else ""
            press(turn, str(pressed.get("data") or ""))
        else:
            _written(turn, message)
        counts.note(turn)
        return turn.out


def _in_the_group(update: Mapping[str, Any], at: datetime) -> list[Say | Do]:
    """What happens in PrediGol's group. A question about an account is answered as if they had asked it in their private chat."""
    out: list[Say | Do] = []
    with write_connection() as conn:
        for found in community.answer(conn, update, at=at):
            if not isinstance(found, community.Ask):
                out.append(found)
                continue
            reader = telegram.reader_of(conn, found.chat_id)
            if reader is not None:
                turn = Turn(conn, found.chat_id, at, reader, push_texts.locale_of(reader.language))
                asked.asked(turn, found.text)
                counts.note(turn)
                out += turn.out
    return out


def _quoted(message: Mapping[str, Any]) -> str | None:
    """The bot's own message a reader answers, as Telegram quotes it: never one of theirs."""
    quoted = message.get("reply_to_message")
    who = quoted.get("from") if isinstance(quoted, Mapping) else None
    if not isinstance(quoted, Mapping) or not isinstance(who, Mapping) or not who.get("is_bot"):
        return None
    text = quoted.get("text")
    return text if isinstance(text, str) else None


def _written(turn: Turn, message: Mapping[str, Any]) -> None:
    if "chat_shared" in message:  # the owner made the group with the button: Telegram tells about it apart (community)
        turn.out.append(Say(turn.chat, turn.said("g_making"), clear=True))
        return
    text = message.get("text")
    if not isinstance(text, str) or not text.strip():
        if message.get("photo") or message.get("document"):
            turn.say(turn.said("photo"), [turn.key("k_pay", page=plan.PAGE)], [turn.key("k_person", "w")])
        else:
            turn.say(e(turn.t["only_text"]), [turn.back])
        return
    text = text.strip()
    if text.startswith("/"):
        word, _, rest = text[1:].partition(" ")
        name = word.split("@", 1)[0].lower()
        if name == "start":
            menu.start(turn, rest.strip())
        else:
            press(turn, COMMANDS.get(name, "m"))
        return
    quoted = _quoted(message)
    if quoted is None or not asked.replied(turn, quoted, text):
        asked.asked(turn, text)


__all__ = ["COMMANDS", "DOES", "DOORS", "answer", "answer_card", "asked_here", "language_of"]
