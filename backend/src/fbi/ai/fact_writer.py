"""The provider's facts under the one schema of a context fact (plan RP-4.1, ``context-fact-v1``): COMPLETE, OR AS BEFORE, and never a second row for a story that exists.

``FBI_CONTEXT_FACT_SCHEMA`` = ``off`` (the default; anything not understood is ``off``) or ``on``. With it ``on`` the collector of the provider
(``fbi.ai.collectors.collect_provider``) writes the reports it already writes - who is absent, who the confirmed eleven is - under ``context-fact-v1``:
the day the provider answered is the source date, the kick-off is the validity, and the side comes from the team. The row stays on the path of v1
(it has no ``subject_type``: ``LOAD_SQL``, never ``TYPED_SQL``), so the status rules, the packet and the research that reads it do not change.

Three rules keep it from changing anything else:

* **A fact the schema cannot complete is written as it always was** (``incomplete``), never refused: losing a report of the provider because an attribute
  is missing would be a worse defect than the one the schema exists to fix. The pass counts how many were written each way.
* **A story is written in ONE way.** The content hash of a fact under the schema differs from the one it had, so writing it beside an older row of the
  same story would show the packet the same report twice. A story that has no rows yet, or whose rows are all under the schema, is written under it; a
  story with rows from before stays as it was until it ends (``old_story``). Nothing already stored is touched. One case is not left to that rule: a
  story written under the schema that later took a fact the schema could not complete has rows of both kinds, and the very report that is already
  stored under the schema, read again, is seen again THERE (``already_stored``) - written as before it would be the same words twice.
* **Off, the item is returned unchanged**: the row and its hash are exactly what they were.

THE WEB WRITER OF v1 (IA-241). ``FBI_CONTEXT_FACT_SCHEMA_WEB`` = ``off`` (the default; anything not understood is ``off``) or ``on`` is a switch of
its own: what the owner was shown before turning the first one on describes the provider's reports only. With it ``on`` the collector of the web
(``fbi.ai.collectors.collect_web``) writes what v1's extractor finds under the same schema and by the same three rules, with one difference that is
the whole point of a source date: **a page is dated by the page** (``dated_by_answer=False``). The provider's answer IS its source's date; the moment
we read a page is not the day the page said it. A web fact whose page gives no date, or a date after the moment it was read (the store would drop
it), is ``incomplete`` and is written as it always was - never lost, and never given a date nobody stated. A fact about a match holds until its
kick-off, as the provider's do; its side is the team the extractor gave it to. The page's date is the one v1 has always stored: the search's, or
else the one the extractor read in the page; the schema does not check it again. The quarantined extractor is another writer and is not touched.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from typing import Any, Final

import psycopg

from fbi.ai import evidence, factor_schema
from fbi.ai.evidence import EvidenceIn

SWITCH: Final = "FBI_CONTEXT_FACT_SCHEMA"
WEB_SWITCH: Final = "FBI_CONTEXT_FACT_SCHEMA_WEB"
OUTCOMES: Final = ("off", "new_story", "same_story", "old_story", "incomplete", "already_stored")

def mode(env: Mapping[str, str] | None = None) -> str:
    e = os.environ if env is None else env
    return "on" if e.get(SWITCH, "off").strip().lower() == "on" else "off"


def web_mode(env: Mapping[str, str] | None = None) -> str:
    """The switch of the web writer of v1: its own word, read as the first one is."""
    e = os.environ if env is None else env
    return "on" if e.get(WEB_SWITCH, "off").strip().lower() == "on" else "off"


def _candidate(item: EvidenceIn, *, side: str, fresh_until: datetime | None, dated_by_answer: bool) -> EvidenceIn | None:
    """The item as it would be written under the schema, or None when the schema cannot complete it."""
    published = item.published_at if item.published_at is not None or not dated_by_answer else item.retrieved_at
    if published is not None and published > item.retrieved_at:
        return None  # a date after the moment it was read: the store keeps no such date, and a fact under the schema has one
    candidate = replace(item, fact_schema=factor_schema.VERSION, side=side, fresh_until=fresh_until, published_at=published)
    return None if factor_schema.missing(candidate.fact_view()) else candidate


def decide(state: str, *, complete: bool, stored_under_schema: bool = False) -> str:
    """How a fact is written (one of ``OUTCOMES`` but ``off``), from the state of its story (``fbi.ai.evidence.story_state``), whether the schema
    can complete it and whether this very fact is already stored under the schema. Pure: the one rule, for the writer and for the preview."""
    if state == "old":
        # seen again in the form it has: written as before it would be a second row of the same words
        return "already_stored" if complete and stored_under_schema else "old_story"
    if not complete:
        return "incomplete"
    return "new_story" if state == "new" else "same_story"


UNDER_SCHEMA: Final = frozenset({"new_story", "same_story", "already_stored"})
"""The outcomes that write (or see again) the fact under the schema; the others leave it as it always was."""


def apply(conn: psycopg.Connection[Any], item: EvidenceIn, *, side: str, fresh_until: datetime | None, enabled: bool,
          dated_by_answer: bool = True) -> tuple[EvidenceIn, str]:
    """The item to store and how it was decided (one of ``OUTCOMES``). Never raises for a fact that cannot be completed.

    ``dated_by_answer``: the moment of the answer is the source's date when the source did not give one - true of the provider's reports, never of
    a web page (``False``): a page without a date of its own has no source date."""
    if not enabled:
        return item, "off"
    state = evidence.story_state(conn, item.story_key)
    candidate = _candidate(item, side=side, fresh_until=fresh_until, dated_by_answer=dated_by_answer)
    if candidate is None:
        return item, decide(state, complete=False)
    how = decide(state, complete=True, stored_under_schema=state == "old" and evidence.stored(conn, item.story_key, candidate.content_hash()))
    return (candidate if how in UNDER_SCHEMA else item), how


__all__ = ["OUTCOMES", "SWITCH", "UNDER_SCHEMA", "WEB_SWITCH", "apply", "decide", "mode", "web_mode"]
