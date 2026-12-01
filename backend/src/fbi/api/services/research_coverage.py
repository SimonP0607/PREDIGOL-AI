"""One day of the register of research for the owner (plan RP-5.3). Reading only: ``fbi.ai.coverage_registry.day_of`` as a contract."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, cast

from fbi.ai import coverage_registry as registry
from fbi.ai.calendar import local_day
from fbi.api.contracts.research_coverage import CoverageByLevel, CoverageMatch, ResearchCoverageDay
from fbi.api.envelope import Envelope, ok
from fbi.api.repositories import Conn
from fbi.core.clock import now


def day(conn: Conn, day: date | None = None, *, at: datetime | None = None) -> Envelope[ResearchCoverageDay]:
    """The day asked for, or yesterday (the newest day every match of which has kicked off)."""
    moment = at or now()
    d = registry.day_of(conn, day=day or local_day(moment) - timedelta(days=1), at=moment)
    return ok(ResearchCoverageDay(
        version=registry.VERSION, day=d.day, register_on=registry.mode() == "on", with_market=d.with_market, with_row=d.with_row,
        complete=d.complete, missing=list(d.missing), searched=d.searched,
        by_level=[CoverageByLevel(level=cast(Any, level), matches=n, searched=s) for level, (n, s) in d.by_level().items()],
        not_searched_by_reason=d.by_reason(),
        matches=[CoverageMatch(fixture_id=m.fixture_id, level=cast(Any, m.level), kickoff_at=m.kickoff_at, searched=m.searched,
                               searched_at=m.searched_at, searches=m.searches, sources_read=m.sources_read, facts=dict(m.facts),
                               reasons=list(m.reasons), passes=list(m.passes)) for m in d.matches]))
