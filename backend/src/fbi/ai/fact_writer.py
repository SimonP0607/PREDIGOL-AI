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
  story with rows from before stays as it was until it ends (``old_story``). Nothing already stored is touched.
* **Off, the item is returned unchanged**: the row and its hash are exactly what they were.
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
OUTCOMES: Final = ("off", "new_story", "same_story", "old_story", "incomplete")

def mode(env: Mapping[str, str] | None = None) -> str:
    e = os.environ if env is None else env
    return "on" if e.get(SWITCH, "off").strip().lower() == "on" else "off"


def apply(conn: psycopg.Connection[Any], item: EvidenceIn, *, side: str, fresh_until: datetime | None, enabled: bool) -> tuple[EvidenceIn, str]:
    """The item to store and how it was decided (one of ``OUTCOMES``). Never raises for a fact that cannot be completed."""
    if not enabled:
        return item, "off"
    state = evidence.story_state(conn, item.story_key)
    if state == "old":
        return item, "old_story"
    candidate = replace(item, fact_schema=factor_schema.VERSION, side=side, fresh_until=fresh_until,
                        published_at=item.published_at if item.published_at is not None else item.retrieved_at)
    if factor_schema.missing(candidate.fact_view()):
        return item, "incomplete"
    return candidate, "new_story" if state == "new" else "same_story"


__all__ = ["OUTCOMES", "SWITCH", "apply", "mode"]
