"""What PrediGol's bot can be asked to do in Telegram (UX-537, UX-538): write a message (``Say``) or act in the group (``Do``). Data only: the rules make
them (fbi.customer.bot in a private chat, fbi.customer.community in the group) and whoever holds the key carries them out (fbi.messaging.telegram)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from html import escape
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class Key:
    """A button: what the bot is told when it is pressed (``data``), a page of PrediGol (``page``) or another address (``link``)."""

    text: str
    data: str | None = None
    page: str | None = None
    link: str | None = None
    main: bool = False


@dataclass(frozen=True, slots=True)
class Say:
    chat_id: int
    html: str
    keys: Sequence[Sequence[Key]] = ()
    ask: str | None = None
    """Set, Telegram opens the answer to this message by itself, with these words in the empty box."""
    ticket: int | None = None
    """The question this message answers: if it does not reach the reader's chat, they are told by e-mail."""
    question: tuple[int, int] | None = None
    """The question it brings to the owner - its ticket, and the last message of it he reads here: noted once it is in his chat (UX-564)."""
    then: Say | None = None
    """What is said once this one has arrived (the owner's «Enviado»); ``otherwise``, when it has not."""
    otherwise: Say | None = None
    thread: int | None = None
    """The topic of the group it is written in; None in a private chat and in the general topic."""
    reply_to: int | None = None
    """The message of the group it answers."""
    quiet: bool = False
    """It arrives without a sound."""
    choose_group: str | None = None
    """Set, the keyboard becomes one button with these words, with which the owner makes the group and the bot enters it as an administrator."""
    clear: bool = False
    """That keyboard goes."""


@dataclass(frozen=True, slots=True)
class Do:
    """Something the bot does in the group: let somebody in or not, take out a message, leave a group that is not PrediGol's."""

    method: Literal["approveChatJoinRequest", "declineChatJoinRequest", "deleteMessage", "unbanChatMember", "leaveChat"]
    params: Mapping[str, Any] = field(default_factory=dict)
    then: Say | None = None
    """What is said once it is done; ``otherwise``, when Telegram did not do it."""
    otherwise: Say | None = None


def b(text: str) -> str:
    return f"<b>{escape(text, quote=False)}</b>"


def e(text: str) -> str:
    return escape(text, quote=False)
