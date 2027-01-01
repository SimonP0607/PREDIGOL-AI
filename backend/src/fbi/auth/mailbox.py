"""Which mailbox an address reaches (SEG-050).

«maria+2@gmail.com» and «m.aria@gmail.com» are «maria@gmail.com»: one person writes one mailbox in as many ways as they like, and each was a new account with its free
trial (UX-631). What is read is the spelling and nothing else: what follows a «+» is a label wherever there is one, and the dots of a Gmail address are nobody's. Another
mailbox of the same person is another account: an address is what is proven, and the mobile, which nobody proves, decides nothing."""

from __future__ import annotations

from typing import Final

GMAIL: Final = ("gmail.com", "googlemail.com")
"""One house with two names."""


def of(address: str) -> str:
    """The mailbox of an address already normalised (``service.normalize_email``)."""
    name, _, house = address.rpartition("@")
    name = name.partition("+")[0] or name
    if house in GMAIL:
        return f"{name.replace('.', '') or name}@{GMAIL[0]}"
    return f"{name}@{house}"


def houses(mailbox: str) -> tuple[str, ...]:
    """The names an address of this mailbox may have after the «@»."""
    house = mailbox.rpartition("@")[2]
    return GMAIL if house in GMAIL else (house,)
