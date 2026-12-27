"""How a reader reaches PrediGol: the WhatsApp number and the e-mail address (UX-528).

The owner gave the number on 26 Dec 2026 to be published, so it lives here and is offered from the day it is written: nothing has to be set
on the server. ``FBI_SUPPORT_WHATSAPP`` and ``FBI_EMAIL_REPLY_TO`` (plan UX, P7 and A5) still win when the server sets them - another number,
another address -, and ``off`` takes that way of writing away. Public data by design.
"""

from __future__ import annotations

import os
import re

WHATSAPP = "573016355952"
"""Digits only, with the country code."""
EMAIL: str | None = None
"""None until its mailbox exists: an address that bounces is worse than none."""


def _server(name: str) -> str | None:
    """What the server says; None when it says nothing."""
    return os.environ.get(name, "").strip() or None


def whatsapp() -> str | None:
    """The number readers write to, digits only with the country code."""
    digits = re.sub(r"[^0-9]", "", _server("FBI_SUPPORT_WHATSAPP") or WHATSAPP)
    return digits if 8 <= len(digits) <= 15 else None


def email() -> str | None:
    """The address a reader's e-mail reaches."""
    match = re.search(r"[^<>\s]+@[^<>\s]+", _server("FBI_EMAIL_REPLY_TO") or EMAIL or "")
    return match.group(0) if match else None


def reply_to() -> str | None:
    """Where the answer to an e-mail of PrediGol goes, as its header says it («PrediGol <…>»)."""
    return (_server("FBI_EMAIL_REPLY_TO") or EMAIL) if email() else None
