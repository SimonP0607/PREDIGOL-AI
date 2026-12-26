"""What the web of a pass wrote is classified in that pass (IA-566), on the built world of ``test_ai_research_requests``.

A row of the web is stored with a first status that its tier alone decides («not yet classified»), and the step that decides the real one
ran only at the start of a cycle: the packet, the brief and the chronicle of the pass that found a report - and a reader of the match's
news - read the first status until the NEXT cycle began. On 26-dec-2026, the first morning of the reader of the news, the opening cycle of
137 matches lasted hours and 77 of 96 fresh reports of the local press stood as rumours all that time."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import cycle as cycle_module
from fbi.ai import news_certainty
from fbi.ai.collectors import collect_provider
from fbi.analyst.search import SearchResult

from .test_ai_decision_layer import Savepoints
from .test_ai_research_requests import (  # noqa: F401
    PRE,
    Web,
    asker,
    config,
    cycle,
    match_without_a_candidate,
    pass_counts,
    world,
)
from .test_daily_records import AT, World

pytestmark = pytest.mark.integration

LOCAL = "diariodelpuerto.example"


class LocalPress(Web):
    """The search: an answer only for the official statements of F6, from a local outlet no list of sources names."""

    def __call__(self, query: str, at: datetime) -> list[SearchResult]:
        self.queries.append(query)
        if "F6-H" in query and "comunicado oficial" in query:
            return [SearchResult(f"https://www.{LOCAL}/f6.html", "F6-H: bajas", f"www.{LOCAL}", (at - timedelta(hours=3)).isoformat(),
                                 at.isoformat(), "El delantero no jugará.")]
        return []


def found(db: psycopg.Connection[Any], fixture: int) -> list[tuple[Any, ...]]:
    return db.execute("SELECT status, status_reason, source_tier, source_domain FROM ai.evidence WHERE origin = 'web' AND fixture_id = %s "
                      "ORDER BY id", (fixture,)).fetchall()


def test_a_report_the_web_found_is_classified_in_the_pass_that_found_it(db: psycopg.Connection[Any], world: World) -> None:  # noqa: F811
    conn: Any = Savepoints(db)
    f6 = match_without_a_candidate(world)
    model, web = asker(f6), LocalPress()
    settings = config(max_web_first=0, max_web_pre=2)
    cycle(conn, at=AT, model=model, search=web, settings=settings)
    assert found(db, f6) == [] and "web_classified" not in pass_counts(db, f6, "first"), "a pass that read nothing classifies nothing"

    pre = cycle(conn, at=PRE, model=model, search=web, settings=settings)
    ((status, reason, tier, domain),) = found(db, f6)
    assert (tier, domain) == ("unknown", LOCAL), "a local outlet: no list of sources names it"
    assert reason != "not yet classified", "decided in the pass, not when the next cycle begins"
    assert status == "PROBABLE", "a source with no failing record is probable (IA-554), not the rumour its tier alone would make it"
    assert pass_counts(db, f6, "pre")["web_classified"] == 1 and pre.counts["web_classified"] == 1
    # the packet of that very pass already tells a reader what the record says: its news block names the item as probable
    item, content = db.execute("SELECT e.id, p.content FROM ai.evidence e JOIN ai.match_packets p ON p.fixture_id = e.fixture_id "
                               "WHERE e.fixture_id = %s AND e.origin = 'web' ORDER BY p.id DESC LIMIT 1", (f6,)).fetchone() or (None, None)
    assert content is not None and content[news_certainty.BLOCK] == {str(item): "PROBABLE"}
    (shown,) = [x for x in content["evidence"] if x["id"] == item]
    assert shown["status"] == "RUMOR" and news_certainty.told(shown, content[news_certainty.BLOCK]) == "PROBABLE"
    # what is on the way to a pick reads the status of before, as it always did (the seventh axis): the brief was given that one
    bodies = [json.loads(r.user) for r in model.requests if r.schema_name == "submit_brief"]
    last = [b for b in bodies if b["packet"]["fixture"]["id"] == f6][-1]
    assert news_certainty.BLOCK not in last["packet"] and [x["status"] for x in last["packet"]["evidence"]] == ["RUMOR"]


def test_before_ia566_the_same_report_waited_for_the_next_cycle(db: psycopg.Connection[Any], world: World,  # noqa: F811
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """The step 1 of the cycle alone - what there was - leaves the fresh row with its first status; the next cycle decides it."""
    conn: Any = Savepoints(db)
    f6 = match_without_a_candidate(world)
    model, web = asker(f6), LocalPress()
    settings = config(max_web_first=0, max_web_pre=2)
    real = collect_provider
    calls: list[int] = []

    def only_at_the_start(c: Any, fixture_id: int, *, at: datetime, failing: Any = None) -> Any:
        calls.append(fixture_id)
        if calls.count(fixture_id) > 1:  # the call IA-566 added: as if it were not there
            raise RuntimeError("not yet")
        return real(c, fixture_id, at=at, failing=failing)

    cycle(conn, at=AT, model=model, search=web, settings=settings)
    monkeypatch.setattr(cycle_module, "collect_provider", only_at_the_start)
    pre = cycle(conn, at=PRE, model=model, search=web, settings=settings)
    ((status, reason, _, _),) = found(db, f6)
    assert (status, reason) == ("RUMOR", "not yet classified") and calls.count(f6) == 2
    assert pre.status == "partial" and f"statuses {f6}: RuntimeError" in pre.errors, "a classification that fails is said, and stops nothing"
    assert "web_classified" not in pass_counts(db, f6, "pre") and pass_counts(db, f6, "pre")["web_searches"] == 2, "the pass went on"
    monkeypatch.setattr(cycle_module, "collect_provider", real)
    cycle(conn, at=PRE + timedelta(minutes=15), model=model, search=web, settings=settings)
    assert found(db, f6)[0][0] == "PROBABLE", "the next cycle classifies it, as it always did"
