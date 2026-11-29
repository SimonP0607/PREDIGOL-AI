"""The register of research, one day of it, for the owner (plan RP-5.3, ``research-coverage-v1``). Private: ``/api/v1/admin`` only.

``GET /api/v1/admin/intelligence/research-coverage?day=YYYY-MM-DD``: of the matches with a market that have kicked off, how many have a row in
``ai.research_coverage`` (the plan's criterion is all of them), which lack one, and each match of the register with what its passes read: whether
the web was searched, when, searches and pages, the new web facts by category and, when it was not searched, why. Reading only.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from fbi.api.contracts.common import Contract

CoverageLevel = Literal["A", "B", "C", "D"]


class CoverageMatch(Contract):
    fixture_id: int
    level: CoverageLevel = Field(description="The match's level in the order of research (A: priority competition ... C: it has a market).")
    kickoff_at: datetime
    searched: bool = Field(description="Some pass of the match read the web: a search answered, fresh or from the cache.")
    searched_at: datetime | None = Field(description="When the newest pass that read the web ended; null when none did.")
    searches: int = Field(ge=0, description="Searches answered across its passes.")
    sources_read: int | None = Field(ge=0, description="Pages read across its passes; null when a pass that searched did not count them.")
    facts: dict[str, int] = Field(description="New web facts of its passes by category (``ai.evidence.kind``).")
    reasons: list[str] = Field(description="Why each of its rows that did not read the web did not, in order (the register's closed words).")
    passes: list[str] = Field(description="Its rows: first, pre, final - or none, a match with a market that had no pass.")


class CoverageByLevel(Contract):
    level: CoverageLevel
    matches: int = Field(ge=0)
    searched: int = Field(ge=0)


class ResearchCoverageDay(Contract):
    version: str = Field(description="research-coverage-v1.")
    day: date = Field(description="The day of the product (America/Bogota).")
    register_on: bool = Field(description="FBI_RESEARCH_COVERAGE is on for this process: off, no row is being written.")
    with_market: int = Field(ge=0, description="Matches of the day that had a market (or a pass) and have kicked off.")
    with_row: int = Field(ge=0, description="Of them, the ones with a row in the register. The plan's criterion: all.")
    complete: bool = Field(description="No match with a market that has kicked off lacks its row.")
    missing: list[int] = Field(description="The matches that lack it, by id.")
    searched: int = Field(ge=0, description="Matches of the register some pass of which read the web.")
    by_level: list[CoverageByLevel]
    not_searched_by_reason: dict[str, int] = Field(description="The matches not searched, each once, by the reason of its last row.")
    matches: list[CoverageMatch]


__all__ = ["CoverageByLevel", "CoverageLevel", "CoverageMatch", "ResearchCoverageDay"]
