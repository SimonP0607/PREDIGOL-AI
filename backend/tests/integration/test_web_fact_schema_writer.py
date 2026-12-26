"""RP-4.1 (IA-241) on a real database: what v1's extractor reads from the web under ``context-fact-v1`` (``fbi.ai.fact_writer``, switch
``FBI_CONTEXT_FACT_SCHEMA_WEB``). Off, the collector writes exactly what it always wrote. On: complete or as before; a page is dated by the page; the
row stays on the path of v1, so the statuses and the packet are the same; the same words are never stored twice; and the preview walks what is
already stored and writes nothing. No network and no key: the search is a function and the extractor a ``FakeProvider``."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row
from scripts import ia_fact_schema_preview as preview

from fbi.ai import (
    collectors,
    evidence,
    fact_writer,
    factor_schema,
    source_policy,
    value_sheet_readers,
)
from fbi.ai.config import AiSettings
from fbi.ai.evidence import EvidenceIn
from fbi.ai.packet import PacketBuilder
from fbi.ai.prompts import EXTRACT_VERSION
from fbi.ai.providers.base import JsonRequest
from fbi.ai.providers.fake import FakeProvider
from fbi.ai.usage import UsageLedger, shared
from fbi.analyst.search import SearchResult

from . import test_ai_research_requests as requests_world
from .conftest import Seed, _dsn
from .test_ai_decision_layer import Savepoints, brief_reply, review_reply
from .test_ai_research_entities import AT, MODEL, STRIKER, Web, World, build, page
from .test_daily_records import AT as DAY
from .test_daily_records import World as DayWorld

pytestmark = pytest.mark.integration

H = timedelta(hours=1)
DATED = page("https://www.elespectador.com/futbol/alfa-baja", "Alfa FC: baja en el ataque", "Delantero Uno no jugará ante Beta FC por lesión muscular.")
SECOND = page("https://www.futbolred.com/alfa-sin-delantero", "Alfa FC pierde a su delantero", "Delantero Uno no jugará ante Beta FC.",
              published=AT - 3 * H)
UNDATED = SearchResult("https://www.marca.com/beta-duda", "Beta FC: duda en la banda", "www.marca.com", None, AT.isoformat(),
                       "Extremo Dos es duda para el partido.")
AHEAD = page("https://www.futbolred.com/beta-vuelve", "Beta FC recupera a su portero", "Portero Dos vuelve ante Alfa FC.", published=AT + 2 * H)
OUT = {"side": "home", "player": "Delantero Uno", "kind": "injury", "assertion": "out", "claim": "Delantero Uno no jugará por lesión."}
DOUBT = {"side": "away", "player": "Extremo Dos", "kind": "doubtful", "assertion": "doubtful", "claim": "Extremo Dos es duda para el partido."}
BACK = {"side": "away", "player": "Portero Dos", "kind": "news", "assertion": "available", "claim": "Portero Dos vuelve ante Alfa FC."}
SCHEMA_COLUMNS = ("fact_schema", "side", "fresh_until", "source_class", "content_hash")
"""What a row under the schema has that the same row as before does not. Nothing else of the row may differ."""


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + timedelta(hours=20))


def extractor(*found: tuple[SearchResult, dict[str, Any]], dated: dict[str, str] | None = None) -> FakeProvider:
    """v1's extractor, scripted: for each page it was given (found by its title), the item said of it. ``dated``: the date it read in a page."""
    def items(r: JsonRequest) -> dict[str, Any]:
        ids = {x["title"]: x["id"] for x in json.loads(r.user)["results"]}
        return {"items": [said | {"result_id": ids[p.title], "published_at": (dated or {}).get(p.title)} for p, said in found if p.title in ids]}
    return FakeProvider(items, name="anthropic")


def collect(w: World, pages: list[SearchResult], model: FakeProvider, *, at: datetime = AT) -> collectors.Collected:
    return collectors.collect_web(w.db, AiSettings(mode="shadow"), w.a, at=at, ledger=UsageLedger(shared(w.db)), search=Web(pages),
                                  provider=(model, MODEL), levels=1)


def rights(db: psycopg.Connection[Any], url: str, kind: str) -> dict[str, Any]:
    """IA-561: what the policy says may be done with the page's source, as the collector keeps it beside every fact of the web."""
    policy = source_policy.load(db)
    assert policy is not None
    return {"rights": source_policy.rights(policy.standing(url), kind)}


def rows(db: psycopg.Connection[Any], fixture: int) -> list[dict[str, Any]]:
    with db.cursor(row_factory=dict_row) as cur:
        return list(cur.execute("SELECT * FROM ai.evidence WHERE fixture_id = %s ORDER BY story_key, source_url", (fixture,)).fetchall())


def decided(w: World, *, at: datetime) -> list[tuple[str, str, str, str]]:
    """The statuses the server gives the match's items, and why."""
    evidence.refresh_statuses(w.db, w.a, at=at, kickoff=w.kickoff_a, lineup_starters={}, absences_checked_at=None)
    return [(str(r["story_key"]), str(r["source_url"]), str(r["status"]), str(r["status_reason"])) for r in rows(w.db, w.a)]


def shown(w: World, *, at: datetime) -> list[dict[str, Any]]:
    """What the packet shows of the evidence, without the ids (a sequence does not go back with a savepoint)."""
    packet = PacketBuilder(w.db).build(w.a, at=at)
    assert packet is not None
    return [{k: v for k, v in e.items() if k != "id"} for e in packet.content["evidence"]]


# ── off ─────────────────────────────────────────────────────────────────────────────

def test_off_the_web_is_written_exactly_as_it_always_was(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.WEB_SWITCH, raising=False)
    monkeypatch.setenv(fact_writer.SWITCH, "on")  # the provider's switch is not the web's
    out = collect(world, [DATED, UNDATED], extractor((DATED, OUT), (UNDATED, DOUBT)))
    assert out.created == 2 and out.fact_schema == {"off": 2}
    got = rows(world.db, world.a)
    assert [(r["fact_schema"], r["side"], r["fresh_until"], r["source_class"]) for r in got] == [(None, None, None, None)] * 2
    plain = EvidenceIn(
        fixture_id=world.a, team_id=world.alfa, kind="injury", claim=OUT["claim"], origin="web", source_name="www.elespectador.com", retrieved_at=AT,
        source_url=DATED.url, published_at=AT - 5 * H, story_key=f"web:{world.a}:home:delantero uno:injury:out", assertion="out",
        attributes={"player_name": "Delantero Uno", "result_title": DATED.title, "extract_version": EXTRACT_VERSION, "query_bucket": "early",
                    "squad_player_id": STRIKER}  # IA-553: who the player is, by the squad of his team - with the switch off or on
        | rights(world.db, DATED.url, "injury"))  # IA-561: and what may be done with its source
    mine = next(r for r in got if r["source_url"] == DATED.url)
    assert (mine["story_key"], mine["content_hash"]) == (plain.story_key, plain.content_hash()), "the hash of before: no part of the schema in it"


# ── on ──────────────────────────────────────────────────────────────────────────────

def test_on_the_schema_adds_its_attributes_to_a_complete_fact_and_changes_nothing_else(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """The same pages read twice, off and on, each in a savepoint that is undone: every column the two rows have in common says the same, the
    statuses the server decides are the same, and the packet shows the same."""
    db = world.db
    pages = [DATED, SECOND, UNDATED]
    said = ((DATED, OUT), (SECOND, OUT), (UNDATED, DOUBT))
    seen: dict[str, tuple[list[dict[str, Any]], list[tuple[str, str, str, str]], list[dict[str, Any]], dict[str, int]]] = {}
    for word in ("off", "on"):
        monkeypatch.setenv(fact_writer.WEB_SWITCH, word)
        db.execute("SAVEPOINT web_fact")
        out = collect(world, pages, extractor(*said))
        status = decided(world, at=AT + H)
        seen[word] = (rows(db, world.a), status, shown(world, at=AT + H), dict(out.fact_schema))
        db.execute("ROLLBACK TO SAVEPOINT web_fact")
    (off, off_status, off_packet, off_how), (on, on_status, on_packet, on_how) = seen["off"], seen["on"]
    assert off_how == {"off": 3} and on_how == {"new_story": 1, "same_story": 1, "incomplete": 1}
    assert len(off) == len(on) == 3
    volatile = {"id", "created_at", *SCHEMA_COLUMNS}
    for before, after in zip(off, on, strict=True):
        assert {k: v for k, v in before.items() if k not in volatile} == {k: v for k, v in after.items() if k not in volatile}, after["story_key"]
    under = [r for r in on if r["fact_schema"] is not None]
    assert [(r["source_url"], r["fact_schema"], r["side"], r["fresh_until"], r["published_at"]) for r in under] == [
        (DATED.url, factor_schema.VERSION, "home", world.kickoff_a, AT - 5 * H), (SECOND.url, factor_schema.VERSION, "home", world.kickoff_a, AT - 3 * H)]
    assert all(r["subject_type"] is None and r["claim_type"] is None and r["subject_id"] is None for r in on), "every row stays on the path of v1"
    plain = next(r for r in on if r["source_url"] == UNDATED.url)
    assert [plain[c] for c in SCHEMA_COLUMNS[:4]] == [None, None, None, None] and plain["published_at"] is None, "no date: written as before, not lost"
    assert plain["content_hash"] == next(r for r in off if r["source_url"] == UNDATED.url)["content_hash"]
    assert on_status == off_status and {s for _, _, s, _ in on_status} >= {"PROBABLE"}, "the server decides the same"
    assert on_packet == off_packet and len(on_packet) == 3, "and the packet shows the same, each report once"


def test_on_the_row_is_read_by_v1_and_never_as_a_claim_of_research_v2(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(fact_writer.WEB_SWITCH, "on")
    monkeypatch.delenv(fact_writer.SWITCH, raising=False)  # the web's switch alone
    out = collect(world, [DATED], extractor((DATED, OUT)))
    assert out.created == 1 and out.fact_schema == {"new_story": 1}
    db = world.db
    loaded = db.execute(evidence.LOAD_SQL, {"fixture": world.a, "at": AT + H}).fetchall()
    typed = db.execute("SELECT count(*) FROM ai.evidence WHERE fixture_id = %s AND subject_type IS NOT NULL", (world.a,)).fetchone()
    assert len(loaded) == 1 and typed == (0,), "LOAD_SQL (v1) reads it, TYPED_SQL (research v2) nothing"
    assert evidence.story_state(db, f"web:{world.a}:home:delantero uno:injury:out") == "schema"


def test_on_the_date_the_extractor_read_in_the_page_is_the_pages_date(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """v1 has always stored it as the date of the page when the search gives none; the schema takes the date v1 stores."""
    monkeypatch.setenv(fact_writer.WEB_SWITCH, "on")
    read = (AT - 26 * H).isoformat()
    out = collect(world, [UNDATED], extractor((UNDATED, DOUBT), dated={UNDATED.title: read}))
    assert out.fact_schema == {"new_story": 1}
    row = rows(world.db, world.a)[0]
    assert (row["fact_schema"], row["side"], row["published_at"]) == (factor_schema.VERSION, "away", AT - 26 * H)


def test_on_a_date_after_the_reading_is_written_as_before_and_the_pass_goes_on(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """The store keeps no date later than the retrieval; under the schema the database would refuse the row (``evidence_fact_complete``)."""
    monkeypatch.setenv(fact_writer.WEB_SWITCH, "on")
    out = collect(world, [AHEAD, DATED], extractor((AHEAD, BACK), (DATED, OUT)))
    assert out.created == 2 and out.fact_schema == {"incomplete": 1, "new_story": 1}
    ahead = next(r for r in rows(world.db, world.a) if r["source_url"] == AHEAD.url)
    assert (ahead["fact_schema"], ahead["published_at"]) == (None, None)
    forced = EvidenceIn(fixture_id=world.a, team_id=world.beta, kind="news", claim="Portero Dos vuelve.", origin="web", source_name="www.futbolred.com",
                        retrieved_at=AT, source_url="https://www.futbolred.com/otra", published_at=AT + 2 * H, story_key="web:forced",
                        fact_schema=factor_schema.VERSION, side="away", fresh_until=world.kickoff_a)
    with pytest.raises(psycopg.errors.CheckViolation, match="evidence_fact_complete"), world.db.transaction():
        evidence.store(world.db, forced, at=AT)  # what the writer's own check keeps from happening in the middle of a pass


def test_on_a_story_from_before_stays_as_it_was_and_a_new_one_goes_under_the_schema(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.WEB_SWITCH, raising=False)
    collect(world, [DATED], extractor((DATED, OUT)))  # written before the switch
    monkeypatch.setenv(fact_writer.WEB_SWITCH, "on")
    later = AT + 9 * H  # inside the last twelve hours: the search is asked again
    back = page("https://www.futbolred.com/beta-portero", "Beta FC recupera a su portero", "Portero Dos vuelve ante Alfa FC.", published=AT + 6 * H)
    out = collect(world, [DATED, SECOND, back], extractor((DATED, OUT), (SECOND, OUT), (back, BACK)), at=later)
    assert out.read == 2 and out.fact_schema == {"old_story": 1, "new_story": 1}, "the page already read is not read again"
    got = {r["source_url"]: r["fact_schema"] for r in rows(world.db, world.a)}
    assert got == {DATED.url: None, SECOND.url: None, back.url: factor_schema.VERSION}
    assert len(shown(world, at=later + H)) == 3, "each report once"


def test_the_same_words_are_never_stored_twice(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """A story under the schema takes a page without a date (written as before): from then on the story has rows of both kinds. The page that is
    stored under the schema, read again, is seen again there - not written a second time as before."""
    db = world.db
    story = f"web:{world.a}:home:delantero uno:injury:out"

    def item(result: SearchResult, *, at: datetime, published: datetime | None) -> EvidenceIn:
        return EvidenceIn(fixture_id=world.a, team_id=world.alfa, kind="injury", claim=OUT["claim"], origin="web", source_name=result.publisher,
                          retrieved_at=at, source_url=result.url, published_at=published, story_key=story, assertion="out",
                          attributes={"player_name": "Delantero Uno", "result_title": result.title, "extract_version": EXTRACT_VERSION})

    def write(result: SearchResult, *, at: datetime, published: datetime | None) -> tuple[str, bool]:
        kept, how = fact_writer.apply(db, item(result, at=at, published=published), side="home", fresh_until=world.kickoff_a, enabled=True,
                                      dated_by_answer=False)
        return how, evidence.store(db, kept, at=at)[1]

    def count() -> tuple[int, int]:
        row = db.execute("SELECT count(*), count(*) FILTER (WHERE fact_schema IS NOT NULL) FROM ai.evidence WHERE story_key = %s", (story,)).fetchone()
        assert row is not None
        return int(row[0]), int(row[1])

    assert write(DATED, at=AT, published=AT - 5 * H) == ("new_story", True)
    assert write(DATED, at=AT + 2 * H, published=AT - 5 * H) == ("same_story", False) and count() == (1, 1), "read again: seen again, one row"
    assert write(UNDATED, at=AT + 2 * H, published=None) == ("incomplete", True) and count() == (2, 1)
    assert evidence.story_state(db, story) == "old"
    assert write(DATED, at=AT + 4 * H, published=AT - 5 * H) == ("already_stored", False), "the row under the schema is the one seen again"
    assert count() == (2, 1), "not a third row with the same words"
    assert write(UNDATED, at=AT + 4 * H, published=None) == ("old_story", False) and count() == (2, 1)
    assert write(SECOND, at=AT + 4 * H, published=AT - 3 * H) == ("old_story", True) and count() == (3, 1), "new words in an old story: as before"
    seen = db.execute("SELECT seen_count FROM ai.evidence WHERE story_key = %s AND source_url = %s", (story, DATED.url)).fetchone()
    assert seen is not None and seen[0] >= 2, "and the store counted that it was seen again"


# ── the pass ─────────────────────────────────────────────────────────────────────────────

def two_facts(fixture: int) -> FakeProvider:
    """``test_ai_research_requests.asker``, with two facts read in the page instead of one."""
    keeper = requests_world.INJURY | {"player": "Portero Uno", "claim": "El portero titular tampoco jugará."}

    def answer(r: Any) -> dict[str, Any]:
        if r.schema_name == "submit_brief":
            body = json.loads(r.user)
            mine = body["packet"]["fixture"]["id"] == fixture and not body["previous_research"]
            return brief_reply(research=[requests_world.ASK] if mine else [])
        if r.schema_name == "submit_items":
            return {"items": [requests_world.INJURY, keeper]}
        return review_reply("APPROVE")
    return FakeProvider(answer, name="anthropic")


@pytest.mark.parametrize(("word", "expected"), [("off", {}), ("on", {"web_fact_new_story": 2})])
def test_the_pass_counts_how_the_web_facts_were_written_only_with_the_switch_on(
        db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch, word: str, expected: dict[str, int]) -> None:
    """The real cycle, on the world of ``test_ai_research_requests``: the pre pass of F6 reads one dated page of the web, with two facts."""
    monkeypatch.setenv(fact_writer.WEB_SWITCH, word)
    w = DayWorld(db, seed)
    conn: Any = Savepoints(db)
    f6 = requests_world.match_without_a_candidate(w)
    model, web = two_facts(f6), requests_world.Web()
    settings = requests_world.config(max_web_first=0, max_web_pre=2)
    requests_world.cycle(conn, at=DAY, model=model, search=web, settings=settings)
    requests_world.cycle(conn, at=requests_world.PRE, model=model, search=web, settings=settings)
    counts = requests_world.pass_counts(db, f6, "pre")
    assert counts["web_new"] == 2 and {k: v for k, v in counts.items() if k.startswith("web_fact_")} == expected
    written = db.execute("SELECT fact_schema, side, subject_type FROM ai.evidence WHERE origin = 'web' AND fixture_id = %s", (f6,)).fetchall()
    assert written == [(factor_schema.VERSION, "home", None) if word == "on" else (None, None, None)] * 2


# ── the preview ───────────────────────────────────────────────────────────────────────────

def test_the_preview_walks_what_v1_already_stored_and_writes_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.WEB_SWITCH, raising=False)
    db = world.db
    collect(world, [DATED, SECOND, UNDATED], extractor((DATED, OUT), (SECOND, OUT), (UNDATED, DOUBT)))
    typed = replace(EvidenceIn(fixture_id=world.a, team_id=world.alfa, kind="injury", claim="Delantero Uno, baja", origin="web", source_name="www.as.com",
                               retrieved_at=AT, source_url="https://www.as.com/x", story_key=f"web:{world.a}:home:delantero uno:injury:out"),
                    claim_type="OUT", subject_type="PLAYER", subject_id=91001)
    evidence.store(db, typed, at=AT)  # what research v2 would write, on the very story: never part of v1's
    evidence.store(db, EvidenceIn(fixture_id=world.a, team_id=world.alfa, kind="injury", claim="Player 91001: out", origin="provider",
                                  source_name="API-Football /injuries", retrieved_at=AT, story_key=f"absence:{world.a}:91001", provider_player_id=91001,
                                  source_tier="provider"), at=AT)  # the provider's report of the same window: not a story of the web
    evidence.store(db, EvidenceIn(fixture_id=world.a, team_id=world.beta, kind="news", claim="Beta FC viaja sin descanso.", origin="web", source_name="  ",
                                  retrieved_at=AT, source_url="https://sin-nombre.example/beta", published_at=AT - 2 * H,
                                  story_key=f"web:{world.a}:away:team:news:info", attributes={"extract_version": EXTRACT_VERSION}), at=AT)  # no name
    with pytest.raises(psycopg.errors.CheckViolation, match="evidence_check1"), db.transaction():
        evidence.store(db, EvidenceIn(fixture_id=world.a, team_id=world.beta, kind="coach", claim="El técnico de Beta FC no habló.", origin="web",
                                      source_name="Radio Beta", retrieved_at=AT, story_key=f"web:{world.a}:away:team:coach:info"), at=AT)
    # ... and a web row without an address cannot exist: the table refuses it, so the preview never finds one
    before = db.execute("SELECT count(*), max(id), sum(seen_count) FROM ai.evidence").fetchone()
    db.execute("SET LOCAL transaction_read_only = on")
    doc = preview.web(db, at=AT + H, days=7)
    assert (doc["rows"], doc["stories"], doc["judged"], doc["already_under_schema"], doc["other_writer"]) == (4, 3, 4, 0, 0)
    assert (doc["complete"], doc["missing"]) == (2, {"source": 1, "source_date": 1}), "a source with a blank name is no source"
    assert doc["on_at_window_start"]["outcomes"] == {"new_story": 1, "same_story": 1, "incomplete": 2} == doc["on_since_ever"]["outcomes"]
    assert (doc["days"], doc["since"], doc["until"]) == (7, (AT + H - timedelta(days=7)).isoformat(), (AT + H).isoformat())
    assert db.execute("SELECT count(*), max(id), sum(seen_count) FROM ai.evidence").fetchone() == before, "nothing was written"
    text = preview.render_web(doc)
    assert "Completas (fuente, dirección y fecha de la página): 2 de 4 (50 %)" in text and "Ventana: 7 días" in text
    assert OUT["claim"] not in json.dumps(doc, ensure_ascii=False), "which attributes each row has, never its words"


def test_the_preview_reads_each_story_whole_and_only_the_stories_of_the_window(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(fact_writer.WEB_SWITCH, raising=False)
    db = world.db
    collect(world, [DATED], extractor((DATED, OUT)))                                     # at AT: before the window below
    collect(world, [DATED, SECOND], extractor((SECOND, OUT)), at=AT + 9 * H)             # inside it, on the same story
    since, until = AT + 8 * H, AT + 10 * H
    got = value_sheet_readers.web_story_rows(db, since=since, until=until)
    assert [(r["in_window"], r["has_date"], r["has_source"], r["has_address"], r["extract_version"]) for r in got] == [
        (False, True, True, True, EXTRACT_VERSION), (True, True, True, True, EXTRACT_VERSION)], "the story whole, in the order it was written"
    doc = preview.web(db, at=until, days=1)
    assert doc["judged"] == 2, "a day back takes both rows"
    narrow = value_sheet_readers.web_story_rows(db, since=AT + 9 * H, until=AT + 9 * H)
    assert narrow == [], "the window ends before its end: a row written at it is not inside"
    edge = value_sheet_readers.web_story_rows(db, since=AT + 9 * H, until=AT + 9 * H + timedelta(microseconds=1))
    assert [r["in_window"] for r in edge] == [False, True], "and starts at its start"
    assert value_sheet_readers.web_story_rows(db, since=AT - H, until=AT) == [], "a story with nothing in the window is not read"
    closed = value_sheet_readers.web_story_rows(db, since=AT, until=AT + 9 * H)
    assert [r["in_window"] for r in closed] == [True], "and of a story that is read, the row written at the window's end is not"


def test_the_command_refuses_a_window_of_no_days_before_it_connects(capsys: pytest.CaptureFixture[str]) -> None:
    nowhere = "postgresql://nobody@127.0.0.1:1/none?connect_timeout=2"
    assert preview.main(["--web", "--days", "0", "--dsn", nowhere]) == preview.CANNOT
    assert "--days" in capsys.readouterr().err
    assert preview.main(["--web", "--dsn", nowhere]) == preview.CANNOT and "cannot run" in capsys.readouterr().err
    with pytest.raises(ValueError, match="greater than zero"):
        conn: Any = None
        preview.web(conn, at=AT, days=0)


def test_the_command_end_to_end_says_each_preview_by_its_own_name(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    """On a connection of its own, read-only, to the same database: it sees what is committed, which is all a preview may see."""
    dsn = _dsn(world.db.info.dbname)
    assert preview.main(["--web", "--days", "3", "--dsn", dsn]) == preview.OK
    said = capsys.readouterr().out
    assert said.startswith("Hechos web de v1 bajo context-fact-v1") and "Ventana: 3 días" in said and "Hechos del proveedor" not in said
    assert preview.main(["--web", "--json", "--dsn", dsn]) == preview.OK
    doc = json.loads(capsys.readouterr().out)
    assert (doc["version"], doc["days"], doc["extractor"]) == ("web-fact-preview-v1", 7, EXTRACT_VERSION)
    assert preview.main(["--dsn", dsn]) == preview.OK
    said = capsys.readouterr().out
    assert said.startswith("Hechos del proveedor bajo context-fact-v1") and "Hechos web" not in said, "without --web it is the provider's, as it was"
    with psycopg.connect(dsn, options=preview.READ_ONLY) as as_the_command, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        as_the_command.execute("UPDATE ai.evidence SET seen_count = seen_count WHERE false")  # its connection cannot write, whatever it is asked
