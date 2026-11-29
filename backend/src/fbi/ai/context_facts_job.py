"""The scheduled pass of the three calculated context facts (plan RP-4.2, RP-4.3 and RP-4.4; IA-228, ``context-facts-job-v1``).

``fbi.ai.stakes_facts`` (what each team plays for), ``fbi.ai.calendar_facts`` (rest, load, next match, the starters' minutes and a probable rotation) and
``fbi.ai.people_facts`` (coach, usual formation, referee) each write PRIVATE facts into ``ai.evidence`` under ``context-fact-v1``, each behind its own switch,
born off (``FBI_STAKES_FACTS``, ``FBI_CALENDAR_FACTS``, ``FBI_PEOPLE_FACTS``). Until this module nothing called them on a schedule, so with a switch on
nothing was written either: the plan's coverage of those facts (RP-4.2, 4.3 and 4.4) could only be computed on demand.

This is the one pass the worker runs. It turns nothing on:

* a module whose switch is off is not even read (its key goes to ``skipped``);
* each module runs in its own transaction and commits its own facts, so one that fails does not undo or stop the others (its error is reported,
  never raised);
* the facts keep their own rules: a fact the store refuses is counted by its module, and a fact already stored is not stored twice
  (``ON CONFLICT (story_key, content_hash) DO NOTHING``), so repeating a pass is safe.

The hours avoid the passes the planner already has at fixed times (05:44, 07:20, 08:00, 08:30 and the ``fixtures_sync`` at 04:58, 10:58, 16:58 and
22:58 UTC; plan PM's note of 27-nov-2026): every three hours at minute 37.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg

from fbi.ai import calendar_facts, people_facts, stakes_facts

VERSION: Final = "context-facts-job-v1"
HOURS: Final = "0,3,6,9,12,15,18,21"
MINUTE: Final = 37
"""Every three hours at minute 37, UTC: none of the planner's fixed passes starts then (module docstring)."""
MODULES: Final[tuple[tuple[str, Any], ...]] = (("stakes", stakes_facts), ("calendar", calendar_facts), ("people", people_facts))
"""The three writers in the order they run, by the key the report uses. Each has ``SWITCH``, ``mode(env)`` and ``run(conn, at=...)``."""
SWITCHES: Final[tuple[str, ...]] = tuple(str(module.SWITCH) for _, module in MODULES)


def modes(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """``on`` or ``off`` per module, each by its own switch."""
    return {key: str(module.mode(env)) for key, module in MODULES}


def any_on(env: Mapping[str, str] | None = None) -> bool:
    """Whether the pass has anything to do: the worker does not schedule it otherwise."""
    return any(value == "on" for value in modes(env).values())


@dataclass(slots=True)
class Report:
    """What a pass did, module by module."""

    ran: dict[str, dict[str, int]] = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_json(self) -> dict[str, Any]:
        return {"version": VERSION, "ran": self.ran, "skipped": self.skipped, "errors": self.errors}


def run_pass(conn: psycopg.Connection[Any], *, now: datetime, env: Mapping[str, str] | None = None, commit: bool = True) -> Report:
    """One pass: the facts of the coming matches of every module whose switch is on, each in its own transaction (a savepoint when the caller already has
    one open) and committed on its own unless ``commit`` is false (a test that rolls everything back). Never raises for a module's failure."""
    report = Report()
    for key, module in MODULES:
        if module.mode(env) != "on":
            report.skipped.append(key)
            continue
        try:
            with conn.transaction():
                counts = module.run(conn, at=now, write=True)
        except Exception as exc:  # one module failing must not stop the others: it is reported, never hidden
            report.errors.append(f"{key}:{type(exc).__name__}")
            continue
        if commit:
            conn.commit()
        report.ran[key] = {"matches": int(counts.matches), "facts": int(counts.facts), "created": int(counts.created), "refused": len(counts.errors)}
        report.errors.extend(f"{key}:{e}" for e in counts.errors[:5])
    return report


__all__ = ["HOURS", "MINUTE", "MODULES", "SWITCHES", "VERSION", "Report", "any_on", "modes", "run_pass"]
