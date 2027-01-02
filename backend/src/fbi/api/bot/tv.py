"""Who shows each competition in Colombia, for PrediGol's bot: the list of «Dónde verlo» (web/src/product/tv/rights.ts), copied in ``tv.json``. It is written there, by hand,
with where each line was read and the day it stops being true; a test of the web holds the two equal and, with WRITE_TV=1, writes this one again."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any, Final, Literal

FILE: Final = Path(__file__).resolve().parent / "tv.json"


@dataclass(frozen=True, slots=True)
class Where:
    on: tuple[str, ...]
    how: Literal["all", "split", "part"]
    """``all``: every match is on them. ``split``: each match is on one or another. ``part``: not every match is shown."""


@cache
def _rights() -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = json.loads(FILE.read_text(encoding="utf-8"))["rights"]
    return found


def where(league: int, kickoff: datetime) -> Where | None:
    """Where a match of this competition (the source's number) is shown that day; None when nobody has written it."""
    day = kickoff.date().isoformat()
    found = next((r for r in _rights().get(str(league), ()) if (r.get("from") or "") <= day < r["until"]), None)
    return Where(tuple(found["on"]), found["how"]) if found else None
