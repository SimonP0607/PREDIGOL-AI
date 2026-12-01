"""RP-4.1 (IA-241): the web writer of v1 under the one schema of a context fact - its switch, the rule that decides how a fact is written, what a
page's date is, and the preview that walks the web facts already stored. No database: the story's state is given by hand."""

from __future__ import annotations

import inspect
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from fbi.ai import collectors, cycle, evidence, fact_writer, factor_counts, factor_schema
from fbi.ai.contracts.mcp import source_class
from fbi.ai.evidence import EvidenceIn
from fbi.ai.prompts import EXTRACT_VERSION
from fbi.analyst.provenance import REPUTABLE_DOMAINS
from fbi.evidence import rules

AT = datetime(2026, 11, 30, 12, tzinfo=UTC)
KICKOFF = AT + timedelta(hours=20)
BACKEND = Path(__file__).resolve().parents[2]


def web_item(**over: Any) -> EvidenceIn:
    base: dict[str, Any] = {
        "fixture_id": 7, "team_id": 70, "kind": "injury", "claim": "Delantero Uno no jugará por lesión.", "origin": "web", "source_name": "www.marca.com",
        "retrieved_at": AT, "source_url": "https://www.marca.com/futbol/alfa.html", "published_at": AT - timedelta(hours=5),
        "story_key": "web:7:home:delantero uno:injury:out", "assertion": "out", "event_at": KICKOFF,
        "attributes": {"player_name": "Delantero Uno", "result_title": "Alfa: baja", "extract_version": EXTRACT_VERSION, "query_bucket": "late"}}
    base.update(over)
    return EvidenceIn(**base)


class Story:
    """What the two readings of the story would answer, and what was asked of them."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, state: str, *, stored: bool = False) -> None:
        self.asked: list[tuple[str, ...]] = []
        self.state, self.is_stored = state, stored
        monkeypatch.setattr(evidence, "story_state", self.story_state)
        monkeypatch.setattr(evidence, "stored", self.stored)

    def story_state(self, _conn: Any, key: str) -> str:
        self.asked.append(("state", key))
        return self.state

    def stored(self, _conn: Any, key: str, content_hash: str) -> bool:
        self.asked.append(("stored", key, content_hash))
        return self.is_stored


def write(item: EvidenceIn, *, enabled: bool = True, page: bool = True) -> tuple[EvidenceIn, str]:
    conn: Any = None
    return fact_writer.apply(conn, item, side="home", fresh_until=KICKOFF, enabled=enabled, dated_by_answer=not page)


# ── the switch ───────────────────────────────────────────────────────────────────────────

def test_the_web_writer_has_a_switch_of_its_own_and_it_reads_only_on() -> None:
    assert fact_writer.WEB_SWITCH == "FBI_CONTEXT_FACT_SCHEMA_WEB" and len({fact_writer.WEB_SWITCH, fact_writer.SWITCH}) == 2
    assert fact_writer.web_mode({}) == "off" and fact_writer.web_mode({fact_writer.WEB_SWITCH: "yes"}) == "off"
    assert fact_writer.web_mode({fact_writer.WEB_SWITCH: " ON "}) == "on"
    assert fact_writer.web_mode({fact_writer.SWITCH: "on"}) == "off", "the provider's switch does not turn the web's on"
    assert fact_writer.mode({fact_writer.WEB_SWITCH: "on"}) == "off", "nor the web's the provider's"


def test_each_collector_reads_its_own_switch_and_the_web_is_dated_by_the_page() -> None:
    web, provider = inspect.getsource(collectors.collect_web), inspect.getsource(collectors.collect_provider)
    assert "fact_writer.web_mode()" in web and "fact_writer.mode()" not in web
    assert "fact_writer.mode()" in provider and "web_mode" not in provider
    assert "dated_by_answer=False" in web and "dated_by_answer" not in provider, "the provider's answer is its date; a page's is the page's"
    assert 'fresh_until=f["kickoff_at"]' in web and "side=item.side" in web
    assert web.index("fact_writer.apply(") < web.index("store(conn, ev, at=at)"), "decided before it is stored"
    quarantine = inspect.getsource(collectors._quarantine)
    assert "fact_writer" not in quarantine, "the quarantined extractor is another writer: not touched"


def test_off_the_pass_counts_nothing_of_it() -> None:
    source = inspect.getsource(cycle)
    assert 'if how != "off":' in source and 'counts[f"web_fact_{how}"] += n' in source


# ── the rule ────────────────────────────────────────────────────────────────────────────

def test_the_rule_in_full() -> None:
    table = {(state, complete, stored): fact_writer.decide(state, complete=complete, stored_under_schema=stored)
             for state in ("new", "schema", "old") for complete in (True, False) for stored in (True, False)}
    assert table == {
        ("new", True, True): "new_story", ("new", True, False): "new_story", ("new", False, True): "incomplete", ("new", False, False): "incomplete",
        ("schema", True, True): "same_story", ("schema", True, False): "same_story", ("schema", False, True): "incomplete",
        ("schema", False, False): "incomplete",
        ("old", True, True): "already_stored", ("old", True, False): "old_story", ("old", False, True): "old_story", ("old", False, False): "old_story"}
    assert set(table.values()) | {"off"} == set(fact_writer.OUTCOMES)
    assert sorted(fact_writer.UNDER_SCHEMA) == ["already_stored", "new_story", "same_story"]


def test_the_state_of_a_story_is_one_rule_for_the_writer_and_its_preview() -> None:
    assert [evidence.state_of(0, 0), evidence.state_of(2, 2), evidence.state_of(2, 1), evidence.state_of(1, 0)] == ["new", "schema", "old", "old"]
    assert "return state_of(n, under)" in inspect.getsource(evidence.story_state)


def test_off_the_item_is_the_very_same_and_nothing_is_read(monkeypatch: pytest.MonkeyPatch) -> None:
    story = Story(monkeypatch, "new")
    item = web_item()
    kept, how = write(item, enabled=False)
    assert kept is item and how == "off" and story.asked == [], "no question to the database with the switch off"


def test_a_complete_web_fact_is_written_under_the_schema_with_the_pages_own_date(monkeypatch: pytest.MonkeyPatch) -> None:
    Story(monkeypatch, "new")
    item = web_item()
    kept, how = write(item)
    assert how == "new_story" and kept is not item
    assert (kept.fact_schema, kept.side, kept.fresh_until, kept.published_at) == (factor_schema.VERSION, "home", KICKOFF, AT - timedelta(hours=5))
    assert kept.subject_type is None and kept.claim_type is None and kept.subject_id is None, "it stays on the path of v1"
    assert factor_schema.missing(kept.fact_view()) == [] and kept.content_hash() != item.content_hash()
    assert (item.fact_schema, item.side, item.fresh_until) == (None, None, None), "the item given is not changed"
    Story(monkeypatch, "schema")
    assert write(web_item())[1] == "same_story"


def test_a_page_without_a_date_is_never_dated_by_the_moment_it_was_read(monkeypatch: pytest.MonkeyPatch) -> None:
    Story(monkeypatch, "new")
    undated = web_item(published_at=None)
    kept, how = write(undated)
    assert kept is undated and how == "incomplete", "written as it always was: never lost, never given a date nobody stated"
    answered, how = write(undated, page=False)
    assert how == "new_story" and answered.published_at == AT, "the provider's answer IS its source's date: that rule is not the web's"


def test_a_date_after_the_moment_it_was_read_is_no_date(monkeypatch: pytest.MonkeyPatch) -> None:
    """The store keeps no date later than the retrieval, and the database refuses a fact under the schema without one."""
    Story(monkeypatch, "new")
    ahead = web_item(published_at=AT + timedelta(seconds=1))
    assert write(ahead) == (ahead, "incomplete")
    assert write(web_item(published_at=AT))[1] == "new_story", "the very moment it was read is a date"


@pytest.mark.parametrize("lacking", [{"source_name": "  "}, {"source_url": None}, {"fixture_id": None, "team_id": None}])
def test_what_the_schema_cannot_complete_goes_through_unchanged(monkeypatch: pytest.MonkeyPatch, lacking: dict[str, Any]) -> None:
    Story(monkeypatch, "schema")
    item = web_item(**lacking)
    assert write(item) == (item, "incomplete")


def test_a_story_from_before_stays_as_it_was(monkeypatch: pytest.MonkeyPatch) -> None:
    story = Story(monkeypatch, "old")
    item = web_item()
    kept, how = write(item)
    assert kept is item and how == "old_story"
    under = replace(item, fact_schema=factor_schema.VERSION, side="home", fresh_until=KICKOFF).content_hash()
    assert story.asked == [("state", item.story_key), ("stored", item.story_key, under)] and under != item.content_hash(), \
        "asked with the hash it would have under the schema"


def test_what_is_already_stored_under_the_schema_is_seen_again_there(monkeypatch: pytest.MonkeyPatch) -> None:
    """A story under the schema that later took a fact the schema could not complete has rows of both kinds. The very report that is stored under the
    schema, read again, must not become a second row of the same words."""
    story = Story(monkeypatch, "old", stored=True)
    item = web_item()
    kept, how = write(item)
    assert how == "already_stored" and kept.fact_schema == factor_schema.VERSION
    assert story.asked[1] == ("stored", item.story_key, kept.content_hash())
    undated = web_item(published_at=None)
    assert write(undated) == (undated, "old_story"), "what the schema cannot complete was never stored under it"
    assert len(story.asked) == 3, "and nobody is asked whether it was"


def test_a_story_that_is_not_old_is_not_asked_about_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    story = Story(monkeypatch, "schema", stored=True)
    assert write(web_item())[1] == "same_story" and [a[0] for a in story.asked] == ["state"]


# ── nothing else moves ─────────────────────────────────────────────────────────────────────────

def test_the_class_of_source_a_row_under_the_schema_carries_does_not_move_the_tier_of_the_evidence_engine() -> None:
    """A row with a validity is stored with its class of source (``EvidenceIn.typed``), and the Evidence Engine reads that column. Whatever the
    registry's tier and the domain, the tier it gives is the one it gave the same row without the class."""
    listed = sorted(rules.DOMAIN_TIERS)
    domains = [None, "fan-blog.example.org", "unlisted-outlet.example", *listed, *(f"www.{d}" for d in listed), *(f"sub.{d}" for d in listed)]
    assert set(REPUTABLE_DOMAINS) <= set(listed) and len(listed) > 100, "every outlet the class calls reliable is a listed domain"
    moved = []
    for tier in ("official", "competition", "club", "journalist", "media", "aggregator", "social", "unknown", "provider", None):
        for domain in domains:
            for dated in (True, False):
                common: dict[str, Any] = {"origin": "web", "kind": "injury", "domain": domain, "registry_tier": tier, "flagged": False, "dated": dated}
                if rules.tier_of(source_class=None, **common) != rules.tier_of(source_class=source_class(tier, domain), **common):
                    moved.append((tier, domain, dated))
    assert moved == []
    assert source_class("media", "www.marca.com") == "RELIABLE_MEDIA", "the case the engine's rule names: it is a listed domain before it is a class"
    assert rules.tier_of(origin="web", kind="injury", domain="unlisted-outlet.example", registry_tier="media", source_class="RELIABLE_MEDIA",
                         flagged=False, dated=True).tier == "B", "the rule the class could move exists: it is never reached with a class the store computed"


# ── the preview over what is already stored ────────────────────────────────────────────────────────────────────

def stored_row(story: str, *, date: bool = True, source: bool = True, address: bool = True, window: bool = True, schema: bool = False,
               extractor: str = EXTRACT_VERSION, kind: str = "injury") -> dict[str, Any]:
    return {"story_key": story, "kind": kind, "fact_schema": factor_schema.VERSION if schema else None, "extract_version": extractor,
            "has_date": date, "has_source": source, "has_address": address, "in_window": window}


def test_what_a_stored_row_lacks_is_said_by_the_schemas_own_rule() -> None:
    assert factor_counts.web_missing(stored_row("s")) == []
    assert factor_counts.web_missing(stored_row("s", date=False)) == ["source_date"]
    assert factor_counts.web_missing(stored_row("s", source=False)) == ["source"]
    assert factor_counts.web_missing(stored_row("s", address=False)) == ["source", "evidence"]
    assert "factor_schema.missing(" in inspect.getsource(factor_counts.web_missing)


def test_the_preview_walks_each_story_in_the_order_it_was_written() -> None:
    rows = [
        # a: all inside the window - under the schema until a page without a date arrives, then as before
        stored_row("a"), stored_row("a"), stored_row("a", date=False), stored_row("a"),
        # b: a complete row before the window, another inside
        stored_row("b", window=False), stored_row("b"),
        # c: a row without a date before the window, a complete one inside
        stored_row("c", window=False, date=False), stored_row("c", kind="news"),
        # d: another writer's row first (the quarantined extractor), then v1's
        stored_row("d", extractor="extract-v4"), stored_row("d"),
        # e: a row already under the schema, then v1's
        stored_row("e", schema=True), stored_row("e", kind="news"),
    ]
    doc = factor_counts.web_preview(rows, extractor=EXTRACT_VERSION)
    assert (doc["version"], doc["schema"], doc["extractor"]) == ("web-fact-preview-v1", factor_schema.VERSION, EXTRACT_VERSION)
    assert (doc["stories"], doc["rows"], doc["already_under_schema"], doc["other_writer"], doc["judged"]) == (5, 10, 1, 1, 8)
    assert (doc["complete"], doc["complete_share"], doc["missing"]) == (7, 7 / 8, {"source_date": 1})
    assert doc["by_kind"] == {"injury": {"rows": 6, "complete": 5}, "news": {"rows": 2, "complete": 2}}
    start, ever = doc["on_at_window_start"], doc["on_since_ever"]
    assert start["outcomes"] == {"new_story": 1, "same_story": 2, "incomplete": 1, "old_story": 4} and start["old_story_from_before"] == 2
    assert (start["under_schema"], start["share"]) == (3, 3 / 8)
    assert ever["outcomes"] == {"new_story": 1, "same_story": 3, "incomplete": 1, "old_story": 3}, "b: its row of before would have been under the schema"
    assert (ever["under_schema"], ever["share"]) == (4, 4 / 8)
    assert "already_stored" not in start["outcomes"] and "off" not in start["outcomes"]


def test_a_row_of_before_the_window_is_judged_only_for_what_it_makes_of_its_story() -> None:
    doc = factor_counts.web_preview([stored_row("s", window=False), stored_row("s", window=False, date=False)], extractor=EXTRACT_VERSION)
    assert (doc["rows"], doc["judged"], doc["complete_share"]) == (0, 0, None)
    assert doc["on_at_window_start"] == {"outcomes": {}, "under_schema": 0, "share": None, "old_story_from_before": 0}
    assert "Nada que simular" in "\n".join(factor_counts.web_lines(doc))


def test_the_preview_in_spanish_says_both_readings_and_what_is_missing() -> None:
    rows = [stored_row("a"), stored_row("a", date=False), stored_row("b", window=False), stored_row("b")]
    text = "\n".join(factor_counts.web_lines(factor_counts.web_preview(rows, extractor=EXTRACT_VERSION)))
    assert "simulación sobre lo ya guardado; no se escribe nada" in text
    assert "Completas (fuente, dirección y fecha de la página): 2 de 3 (67 %)" in text
    assert "Lo que falta en las demás: la fecha de la página 1" in text
    assert "Encendido al empezar la ventana: bajo el esquema 1 de 3 (33 %)" in text and "Encendido desde siempre: bajo el esquema 2 de 3 (67 %)" in text
    assert "1 son de historias que empezaron antes de la ventana" in text
    assert "Por tipo (completas de filas): injury 2/3" in text


def test_the_preview_reads_and_decides_nothing() -> None:
    source = (BACKEND / "src" / "fbi" / "ai" / "factor_counts.py").read_text()
    assert "psycopg" not in source and "conn" not in source, "pure over the rows it is given"
    script = (BACKEND / "scripts" / "ia_fact_schema_preview.py").read_text()
    assert "default_transaction_read_only=on" in script and "web_story_rows" in script and "EXTRACT_VERSION" in script
    reader = (BACKEND / "src" / "fbi" / "ai" / "value_sheet_readers.py").read_text()
    sql = reader[reader.index('WEB_STORY_ROWS_SQL = """'):reader.index('CHRONICLES_SQL = """')]
    assert sql.count("subject_type IS NULL OR %(typed)s") == 2 and "claim" not in sql, "v1's stories, each read with the filter; never the words"
    assert '{"since": since, "until": until, "typed": False}' in reader, "what research v2 wrote is never part of v1's stories"
