"""How sure a reader is told a piece of news is, as a packet keeps it (IA-554: the owner's fifth axis, step 3; his yes of 24 Dec 2026).

A packet's ``evidence`` block carries every item with the status the rules before IA-554 give it (``before``): it is
what the brief, the reviews and the agents have always read, and what a pick should read of the measured record of a source is the
owner's seventh axis. What a READER is told - the news of the chronicle, the story of a match - is the status by that record
(``fbi.ai.evidence``), and the packet says it in a block of its own, ``news_certainty``: by the id of the item, only where the two are
not the same. Only code reads the block (``fbi.ai.views.CODE_BLOCKS``): no model is given it and it moves no review.

This module is the one way to read it - for the worker, which reads the packet whole, and for a reader of ``ai.match_packets`` that
projects the items in SQL. A packet built before IA-554 has no block and tells what it always told.

And it is where the status BEFORE is kept and read. ``ai.evidence.status`` is what a reader is told; an item the record gives another
status than the rules before it keeps that one at the end of its ``status_reason`` (``marked``), and ``before`` / ``before_sql`` read it
back for what is on the way to a pick: the packet's ``evidence`` block, the news the pick of the day by argument counts
(``fbi.picks.argued``), the context of a decision (``fbi.intel.decision``).

No import of the code that writes a packet or decides a status: the readers' API reads this, and it does not load those
(``fbi.api.services.reading``). Pure.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final

_BEFORE_OPEN: Final = " [before IA-554: "
_BEFORE: Final = re.compile(r" \[before IA-554: (CONFIRMED|PROBABLE|RUMOR|CONTRADICTORY|OUTDATED)\]$")


def marked(reason: str, was: str) -> str:
    """``reason`` with the status the rules before IA-554 give, for an item they would give another one (``before`` reads it back)."""
    return f"{reason}{_BEFORE_OPEN}{was}]"


def before(status: str, reason: str | None) -> str:
    """The status the rules before IA-554 give an item of ``ai.evidence``: the one kept at the end of its reason
    (``status_reason``), else its status. What the reviews, the decisions and the pick of the day by argument read until the owner's
    seventh axis measures what a pick should read."""
    found = _BEFORE.search(reason or "")
    return found.group(1) if found else status


def why(reason: str | None) -> str:
    """The reason of a status alone, without the status before at its end (``marked``). IA-631: the news compared the whole reason with ``NOT_LISTED``, and
    an absence of the web the official list confirms always keeps the status it had before it: 191 of 303 of a week read as told by «two outlets»."""
    return _BEFORE.sub("", reason or "")


def before_sql(alias: str = "e") -> str:
    """``before`` in SQL, for the readers that count the items of ``ai.evidence`` by status on the way to a pick."""
    return f"COALESCE(substring({alias}.status_reason from ' \\[before IA-554: ([A-Z]+)\\]$'), {alias}.status)"


ON_THE_BENCH: Final = "the player is on the bench of the official matchday list"
NOT_LISTED: Final = "absent from the official matchday list"
"""The reasons (``ai.evidence.status_reason``) of the two things the official matchday list decides (``fbi.ai.evidence.classify``): the
absence of a player who is on its bench is OUTDATED, the absence of one a whole list does not name is CONFIRMED. Here, and not with the
rules, because a reader of the news tells an absence the list confirms as an official fact (``fbi.api.services.match_intelligence``)."""
OF_THE_RIVAL: Final = "written under the team its own sentence is against"
"""IA-646: the reason of a fact on who plays that is OUTDATED for being under the wrong team (``fbi.ai.web_players.of_the_rival``). No reader is shown it, not even as
an old one: it never was of that team."""

OFFICIAL_SOURCE: Final = "an official source"
"""How the reason of what a federation, a competition or the player's own club says with a date begins (``fbi.ai.evidence``). A club's site speaking of
another team is not one («solo lo propio», IA-397), and only the ladder knows which it is: a reader of the news asks the reason, not the level."""

BLOCK: Final = "news_certainty"
TOLD_SQL: Final = "COALESCE({packet}.content->'" + BLOCK + "'->({item}->>'id'), {item}->'status')"
"""``told`` in SQL: ``{packet}`` is the alias of the packet's row and ``{item}`` the item of ``jsonb_array_elements``. A jsonb string,
as ``{item}->'status'`` is."""
TOLD_TEXT_SQL: Final = "COALESCE({packet}.content->'" + BLOCK + "'->>({item}->>'id'), {item}->>'status')"
"""The same as text, as ``{item}->>'status'`` is."""


def told(item: Mapping[str, Any], certainty: Any) -> Any:
    """The status a reader is told of an item of a packet's ``evidence``: the one of the packet's ``news_certainty`` block when the
    block has the item, else the item's own."""
    if isinstance(certainty, Mapping):
        found = certainty.get(str(item.get("id")))
        if isinstance(found, str):
            return found
    return item.get("status")


__all__ = ["BLOCK", "NOT_LISTED", "OFFICIAL_SOURCE", "OF_THE_RIVAL", "ON_THE_BENCH", "TOLD_SQL", "TOLD_TEXT_SQL", "before", "before_sql", "marked", "told", "why"]
