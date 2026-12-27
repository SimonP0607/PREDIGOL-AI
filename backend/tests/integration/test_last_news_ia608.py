"""IA-608 on a real database: about two hours before the kick-off a match of level A is searched once more, for the last day, under a key of its own; what it
brings is stored and classified in the same pass. No network and no key: the search is a function and the extractor a ``FakeProvider``."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.ai import collectors, last_news, prompts, research_order
from fbi.ai.budget_v3 import EXA_RESERVE
from fbi.ai.config import AiSettings
from fbi.ai.providers.base import JsonRequest
from fbi.ai.providers.fake import FakeProvider
from fbi.ai.usage import UsageLedger, shared

from .conftest import Seed
from .test_ai_research_entities import AT, MODEL, Web, World, build
from .test_web_fact_schema_writer import DATED

pytestmark = pytest.mark.integration

SETTINGS = AiSettings(mode="shadow", search="exa")


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    monkeypatch.setattr(research_order, "level_of", lambda f, **_: "A")
    yield build(db, kickoff_a=AT + timedelta(minutes=125))


def searched(db: psycopg.Connection[Any], fixture: int, at: datetime) -> None:
    db.execute("INSERT INTO ai.usage (at, purpose, tier, provider, model, input_tokens, output_tokens, cost_usd, status, fixture_id) "
               "VALUES (%s, 'web_search', 'search', 'exa', 'exa', 0, 0, %s, 'ok', %s)", (at, Decimal("0.007"), fixture))


def read(world: World, monkeypatch: pytest.MonkeyPatch, *, at: datetime = AT) -> tuple[last_news.RunReport, list[dict[str, Any]]]:
    """One pass of the job with the real collector, a search that gives one page and an extractor that finds one absence in it."""
    calls: list[dict[str, Any]] = []
    real = collectors.collect_web

    def answer(r: JsonRequest) -> dict[str, Any]:
        message = json.loads(r.user.removesuffix(prompts.EXTRACT_V6_LAST))
        return {"items": [{"result_id": message["results"][0]["id"], "side": "home", "player": "Delantero Uno", "kind": "injury", "assertion": "out",
                           "claim": "Delantero Uno no jugará por lesión.", "published_at": None}]}

    def collect(conn: Any, settings: AiSettings, fixture_id: int, **k: Any) -> collectors.Collected:
        calls.append({"fixture": fixture_id, **{x: k.get(x) for x in ("levels", "last", "priority")}})
        k.pop("search", None)
        return real(conn, settings, fixture_id, **{**k, "ledger": UsageLedger(shared(world.db)), "search": Web([DATED]),
                                                   "provider": (FakeProvider(answer, name="anthropic"), MODEL)})

    monkeypatch.setattr(last_news, "collect_web", collect)
    monkeypatch.setattr(collectors, "exa_budget", lambda *a, **k: type("B", (), {"allowed": True})())
    return last_news.run(world.db, at=at, settings=SETTINGS, mode_word="on"), calls


def test_a_match_is_read_once_more_and_what_it_brings_is_classified(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    searched(world.db, world.a, AT - timedelta(hours=4))
    report, calls = read(world, monkeypatch)
    assert calls == [{"fixture": world.a, "levels": 1, "last": True, "priority": None}], "one search of the team news, and no press search"
    assert (report.near, report.candidates, report.searched, report.found, report.skipped) == (1, 1, 1, 1, {})
    row = world.db.execute("SELECT attributes->>'query_bucket', status, retrieved_at FROM ai.evidence WHERE fixture_id = %s AND origin = 'web'", (world.a,)).fetchone()
    assert row is not None and row[0] == "last" and row[1] and row[2] == AT, "its own mark, its first status and the moment it was read"
    again, more = read(world, monkeypatch, at=AT + timedelta(minutes=10))
    assert again.near == 1 and again.candidates == 0 and more == [], "a match read a moment ago is not read again"


def test_off_it_reads_nothing_and_a_match_searched_a_moment_ago_waits(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(last_news, "collect_web", lambda *a, **k: pytest.fail("nothing is searched"))
    assert last_news.run(world.db, at=AT, settings=SETTINGS, mode_word="off").as_json()["near"] == 0
    searched(world.db, world.a, AT - timedelta(minutes=30))
    assert last_news.run(world.db, at=AT, settings=SETTINGS, mode_word="on").candidates == 0
    assert last_news.run(world.db, at=AT - timedelta(minutes=40), settings=SETTINGS, mode_word="on").near == 0, "nor before its hour"


def test_a_spent_day_stops_the_pass(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(last_news, "collect_web", lambda *a, **k: collectors.Collected(skipped="budget_exa"))
    r = last_news.run(world.db, at=AT, settings=SETTINGS, mode_word="on")
    assert (r.candidates, r.searched, r.skipped) == (1, 0, {"budget_exa": 1})


def test_the_envelope_is_asked_whatever_the_switch_of_the_budget_says(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """With the part of the day's cap that the matches still to be read need left untouched: the last read is the first thing lost."""
    kept: list[Decimal] = []

    def spent(*a: Any, keep: Decimal, **k: Any) -> Any:
        kept.append(keep)
        return type("B", (), {"allowed": False})()

    monkeypatch.setattr(collectors, "exa_budget", spent)
    got = collectors.collect_web(world.db, SETTINGS, world.a, at=AT, ledger=UsageLedger(shared(world.db)), search=Web([DATED]),
                                 provider=(FakeProvider(lambda r: {"items": []}, name="anthropic"), MODEL), levels=1, last=True)
    assert got.skipped == "budget_exa" and kept == [EXA_RESERVE] and got.searches == 0
