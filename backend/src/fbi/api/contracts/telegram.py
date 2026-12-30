"""The reader's Telegram over HTTP (UX-537)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from fbi.api.contracts.common import Contract


class TelegramGroup(Contract):
    state: Literal["in", "open", "members_only", "put_out"] = Field(
        description="Whether the reader is in PrediGol's group, may join it, it is for later (only who has an active membership joins; a trial is not one yet) or the owner "
                    "put them out of it (UX-564).")
    url: str | None = Field(description="Where the button goes: the group for who is in it, the link that asks to join for who may; null for the others.")


class TelegramState(Contract):
    bot: str | None = Field(description="The bot's user name in Telegram; null while there is no bot (its key is not on the server): nothing about "
                                        "Telegram is offered then.")
    linked_at: datetime | None = Field(description="Since when the reader's chat is linked; null when it is not.")
    notices: bool = Field(description="Whether the notices of their devices go to the chat too.")
    stopped: bool = Field(description="They stopped the bot in Telegram: nothing arrives until they open it again.")
    group: TelegramGroup | None = Field(None, description="PrediGol's group in Telegram (UX-538); null while there is none.")
    identity: bool = Field(False, description="Linking asks for the account's password and code first (SEG-043): the owner's, whose chat is where the readers' "
                                              "questions arrive and are answered.")


class TelegramLinkIn(BaseModel):
    """Who asks, once more: only the owner's account needs it (``identity``)."""

    model_config = ConfigDict(extra="forbid")

    password: str | None = Field(default=None, max_length=256)
    code: str | None = Field(default=None, max_length=20)


class TelegramLink(Contract):
    url: str = Field(description="https://t.me/<bot>?start=<code>: opens the bot, and pressing «Empezar» links that chat. The code works once and is "
                                 "shown only here.")
    qr_svg: str = Field(description="The same link as a QR code (an SVG data URI, drawn here): for who reads on a computer and has Telegram on the phone.")
    expires_at: datetime


class TelegramNoticesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    on: bool
