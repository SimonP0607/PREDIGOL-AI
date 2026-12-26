"""IA-555 on a real database: with ``FBI_AI_NEWS_READER=on`` the collector of the web reads the pages ``extract-v1`` has just read a
second time, for the news, and stores what stands beside v1's facts - with its type and its level, under the team of the coach who
speaks, and with the certainty its source's record gives it, never above how the page itself words it. Off, nothing is asked and
nothing changes. What it writes is in the match's Noticias tab and nowhere else: not in the packet, not at Inicio, not in the feed.
No network and no key: the search is a function and the two readers one ``FakeProvider`` told apart by their instruction."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import collectors, evidence, news_reader
from fbi.ai.config import AiSettings
from fbi.ai.packet import PacketBuilder
from fbi.ai.prompts import EXTRACT_SYSTEM
from fbi.ai.providers.base import JsonRequest
from fbi.ai.providers.fake import FakeProvider
from fbi.ai.usage import UsageLedger, shared
from fbi.analyst.search import SearchResult
from fbi.api.services import news as news_api

from .conftest import Seed
from .test_ai_research_entities import AT, MODEL, Web, World, build, page
from .test_web_fact_schema_writer import DATED, OUT, rights, rows

pytestmark = pytest.mark.integration
H = timedelta(hours=1)
PRESS = page("https://www.elespectador.com/futbol/alfa-rueda", "Alfa FC: Pedro Míster habla antes de recibir al Beta FC",
             "Pedro Míster dijo que el Beta FC es un rival difícil y que su equipo llega bien. El club renovó a Portero Uno hasta 2028.")
LOCAL = SearchResult("https://diario-de-alfa.example/rueda-de-prensa", "Míster: «el Beta FC es un rival difícil»", "diario-de-alfa.example",
                     (AT - 4 * H).isoformat(), AT.isoformat(), "El entrenador Pedro Míster avisó de que el Beta FC es un rival difícil.")
SAID = {"about": "away", "person": None, "speaker": "Pedro Míster", "speaker_role": "coach", "type": "statement", "stated_as": "official",
        "applies_to": "this_match", "event_date": "2026-10-25", "claim": "Pedro Míster dijo que el Beta FC es un rival difícil."}
SIGNED = {"about": "home", "person": "Portero Uno", "speaker": None, "speaker_role": None, "type": "transfer", "stated_as": "official",
          "applies_to": "general", "event_date": None, "claim": "El Alfa FC renovó a Portero Uno hasta 2028."}
RUMOUR = {**SAID, "stated_as": "rumour", "claim": "Pedro Míster habría dicho que el Beta FC es un rival difícil, según un rumor."}
WHO_PLAYS = {"about": "home", "person": "Delantero Uno", "speaker": None, "speaker_role": None, "type": "other", "stated_as": "reported",
             "applies_to": "this_match", "event_date": None, "claim": "Delantero Uno no jugará por lesión."}
NOT_READY = {**SIGNED, "type": "stakes", "claim": "El Alfa FC puede asegurar el título si gana."}


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    w = build(db, kickoff_a=AT + timedelta(hours=20))
    # the coach of Alfa FC, as the server knows him: the one of the newest line-up it had read by then
    db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, formation, coach_name, payload_hash, fetched_at) "
               "VALUES (%s, 'away', 'api-football', '4-4-2', 'P. Míster', %s, %s)", (w.b, seed.payload_hash, AT - 2 * H))
    yield w


def readers(news: list[tuple[SearchResult, dict[str, Any]]], who_plays: list[tuple[SearchResult, dict[str, Any]]] | None = None) -> FakeProvider:
    """The two readers, scripted: ``extract-v1`` (told by its instruction) says who plays, the reader of the news the news."""
    def answer(r: JsonRequest) -> dict[str, Any]:
        ids = {x["title"]: x["id"] for x in json.loads(r.user)["results"]}
        if r.system == EXTRACT_SYSTEM:
            return {"items": [said | {"result_id": ids[p.title], "published_at": None} for p, said in who_plays or [] if p.title in ids]}
        assert r.system == news_reader.SYSTEM and json.loads(r.user)["write_in"].startswith("Spanish")
        return {"items": [said | {"result_id": ids[p.title]} for p, said in news if p.title in ids]}
    return FakeProvider(answer, name="anthropic")


def collect(w: World, pages: list[SearchResult], model: FakeProvider, *, on: bool = True, at: datetime = AT) -> collectors.Collected:
    return collectors.collect_web(w.db, AiSettings(mode="shadow", news_reader="on" if on else "off"), w.a, at=at,
                                  ledger=UsageLedger(shared(w.db)), search=Web(pages), provider=(model, MODEL), levels=1)


def news_rows(w: World) -> list[dict[str, Any]]:
    return [r for r in rows(w.db, w.a) if "news_type" in r["attributes"]]


def test_off_nothing_is_asked_and_nothing_is_stored(world: World) -> None:
    model = readers([(PRESS, SAID)], [(DATED, OUT)])
    out = collect(world, [DATED, PRESS], model, on=False)
    assert out.news == {} and (out.created, out.extracted) == (1, 1) and len(model.requests) == 1
    assert news_rows(world) == [] and AiSettings().news_reader == "off"


def test_on_the_news_is_stored_beside_the_facts_with_its_type_its_level_and_its_team(world: World) -> None:
    model = readers([(PRESS, SAID), (PRESS, SIGNED), (PRESS, WHO_PLAYS), (PRESS, NOT_READY)], [(DATED, OUT)])
    out = collect(world, [DATED, PRESS], model)
    assert [r.system == news_reader.SYSTEM for r in model.requests] == [False, True], "the same pages, a second call"
    assert json.loads(model.requests[0].user)["results"] == [x | {} for x in json.loads(model.requests[1].user)["results"]]
    assert out.news == {"news_calls": 1, "news_dropped": 2, "news_items": 2, "news_new": 2, "news_placed": 1, "news_statement": 1,
                        "news_transfer": 1}
    assert (out.created, out.extracted, out.dropped_items) == (1, 1, 0), "what extract-v1 found is counted as it always was"
    said, signed = sorted(news_rows(world), key=lambda r: r["kind"])
    assert (said["kind"], said["team_id"], said["origin"], said["claim"]) == ("news", world.alfa, "web", SAID["claim"]), "under HIS team"
    assert said["story_key"] == f"web-news:{world.a}:home:statement:pedro mister"
    assert said["attributes"] == {
        "news_type": "statement", "news_level": "baja", "level_version": news_reader.LEVEL_VERSION, "stated_as": "official",
        "applies_to": "this_match", "extract_version": "extract-v5", "speaker": "Pedro Míster", "speaker_role": "coach", "event_day": "2026-10-25",
        "result_title": PRESS.title, "query_bucket": "early", "about_as_written": "away", "assertion": "info"} | rights(world.db, PRESS.url, "news")
    assert (signed["kind"], signed["team_id"], signed["story_key"]) == ("transfer", world.alfa, f"web-news:{world.a}:home:transfer:portero uno")
    assert signed["attributes"]["news_level"] == "baja" and "player_name" not in signed["attributes"] and signed["provider_player_id"] is None
    assert float(said["relevance"]) < 0.6, "never read before an absence wherever something is ordered by it"
    used = world.db.execute("SELECT prompt_version, purpose, status FROM ai.usage WHERE fixture_id = %s ORDER BY id", (world.a,)).fetchall()
    assert [tuple(u) for u in used if u[1] == "evidence_extraction"] == [("extract-v1", "evidence_extraction", "ok"),
                                                                       ("extract-v5", "evidence_extraction", "ok")]


def test_two_things_a_coach_says_are_two_stories_and_what_two_pages_carry_of_one_is_one_ia558(world: World) -> None:
    other = page("https://diario-de-alfa.example/portero", "Míster elogia a Portero Uno",
                 "Pedro Míster elogió a Portero Uno tras su renovación. Pedro Míster dijo que el Beta FC es un rival difícil.")
    praised = {**SAID, "person": "Pedro Míster", "claim": "Pedro Míster elogió a Portero Uno por su renovación."}  # the speaker as the person
    praised_too = {**SAID, "person": "Portero Uno", "claim": "Míster elogió a Portero Uno tras renovar."}
    out = collect(world, [DATED, PRESS, other], readers([(PRESS, SAID), (PRESS, praised), (other, praised_too)], [(DATED, OUT)]))
    assert out.news["news_items"] == 3 and out.news["news_statement"] == 3
    by_story: dict[str, list[str]] = {}
    for r in news_rows(world):
        by_story.setdefault(r["story_key"], []).append(r["source_domain"])
    assert {k: sorted(v) for k, v in by_story.items()} == {
        f"web-news:{world.a}:home:statement:pedro mister": ["elespectador.com"],
        f"web-news:{world.a}:home:statement:pedro mister:uno": ["diario-de-alfa.example", "elespectador.com"]}, (
        "of the rival, which is a team of the match, the story is the speaker's own; of his goalkeeper, one story told by two pages")


def test_a_page_already_read_is_not_read_again_by_either_reader(world: World) -> None:
    model = readers([(PRESS, SAID)])
    collect(world, [PRESS], model)
    again = collect(world, [PRESS], model, at=AT + H)
    assert again.news == {} and len(model.requests) == 2 and len(news_rows(world)) == 1


def test_a_failure_of_the_reader_of_the_news_never_loses_the_pass(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("the store is not well")
    model = readers([(PRESS, SAID)], [(DATED, OUT)])
    real = evidence.store
    monkeypatch.setattr("fbi.ai.collectors.store",
                        lambda conn, item, *, at: real(conn, item, at=at) if "news_type" not in item.attributes else broken())
    out = collect(world, [DATED, PRESS], model)
    assert out.news == {"news_calls": 1, "news_dropped": 0, "news_error": 1, "news_error_RuntimeError": 1}
    assert (out.created, out.extracted) == (1, 1) and news_rows(world) == [] and len(rows(world.db, world.a)) == 1
    paid = world.db.execute("SELECT count(*) FROM ai.usage WHERE fixture_id = %s AND prompt_version = 'extract-v5'", (world.a,)).fetchone()
    assert paid is not None and paid[0] == 1, "the call was made and the ledger says so"


def _fault(*args: Any, **kwargs: Any) -> Any:
    raise ValueError("a page nobody expected: «texto de la página»")


def test_a_fault_of_its_own_code_before_the_call_never_loses_the_pass(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """What is asked is code of the reader of the news: a fault there is counted, with its class only, nothing is asked, and what
    ``extract-v1`` read of the same pages is stored as ever."""
    model = readers([(PRESS, SAID)], [(DATED, OUT)])
    monkeypatch.setattr("fbi.ai.news_reader.user_message", _fault)
    out = collect(world, [DATED, PRESS], model)
    assert out.news == {"news_error": 1, "news_error_ValueError": 1}, "nothing was asked, and the pass says the class of the fault only"
    assert (out.created, out.extracted) == (1, 1) and news_rows(world) == [] and len(model.requests) == 1


def test_a_fault_of_its_own_code_reading_the_answer_never_loses_the_pass(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    model = readers([(PRESS, SAID)], [(DATED, OUT)])
    monkeypatch.setattr("fbi.ai.news_reader.parse", _fault)
    out = collect(world, [DATED, PRESS], model)
    assert out.news == {"news_calls": 1, "news_error": 1, "news_error_ValueError": 1}
    assert (out.created, out.extracted) == (1, 1) and news_rows(world) == [] and len(model.requests) == 2
    paid = world.db.execute("SELECT count(*) FROM ai.usage WHERE fixture_id = %s AND prompt_version = 'extract-v5'", (world.a,)).fetchone()
    assert paid is not None and paid[0] == 1, "the call that was made is in the ledger"


def test_an_answer_that_cannot_be_read_stores_nothing_and_says_why(world: World) -> None:
    def answer(r: JsonRequest) -> dict[str, Any]:
        return {"items": []} if r.system == EXTRACT_SYSTEM else {"items": "none"}
    out = collect(world, [PRESS], FakeProvider(answer, name="anthropic"))
    assert out.news in ({"news_calls": 1, "news_skipped_invalid_output": 1}, {"news_calls": 1, "news_skipped_invalid_output": 1, "news_dropped": 0})
    assert news_rows(world) == []


def decided(w: World, failing: frozenset[str]) -> dict[str, tuple[str, str]]:
    evidence.refresh_statuses(w.db, w.a, at=AT, kickoff=w.kickoff_a, lineup_starters={}, absences_checked_at=None, failing=failing)
    return {str(r["source_url"]): (str(r["status"]), str(r["status_reason"])) for r in news_rows(w)}


def test_the_certainty_is_the_one_of_the_record_of_its_source_and_never_above_how_the_page_words_it(world: World) -> None:
    collect(world, [LOCAL], readers([(LOCAL, SAID)]))
    status, reason = decided(world, frozenset())[LOCAL.url]
    assert status == "PROBABLE" and reason.startswith(evidence.CLEAN_RECORD) and "[before IA-554: RUMOR]" in reason, \
        "a local paper of no list of ours: by the list a rumour, by its record probable - and the status before stays beside it"
    assert decided(world, frozenset({"diario-de-alfa.example"}))[LOCAL.url][0] == "RUMOR", "a source whose record fails"


def test_a_page_that_words_it_as_a_rumour_tells_a_rumour_whoever_publishes_it(world: World) -> None:
    collect(world, [PRESS], readers([(PRESS, RUMOUR)]))
    assert decided(world, frozenset())[PRESS.url] == ("RUMOR", evidence.WORDED_AS_RUMOUR)


def test_the_packet_does_not_carry_it_and_only_the_tab_of_the_match_shows_it(world: World) -> None:
    collect(world, [DATED, PRESS], readers([(PRESS, SAID), (PRESS, SIGNED)], [(DATED, OUT)]))
    evidence.refresh_statuses(world.db, world.a, at=AT, kickoff=world.kickoff_a, lineup_starters={}, absences_checked_at=None)
    packet = PacketBuilder(world.db).build(world.a, at=AT + H)
    assert packet is not None
    carried = {e["id"] for e in packet.content["evidence"]}
    stored = {r["id"]: r for r in rows(world.db, world.a)}
    assert carried == {i for i, r in stored.items() if "news_type" not in r["attributes"]} and len(carried) == 1
    tab = news_api._read(world.db, [world.a], AT + H, news=True)[world.a]
    assert {r.news_type for r in tab} == {None, "statement", "transfer"} and {r.level for r in tab if r.news_type} == {"baja"}
    elsewhere = news_api._read(world.db, [world.a], AT + H)[world.a]
    assert [r.news_type for r in elsewhere] == [None] and news_api.stored_items(world.db, world.a, at=AT + H) == elsewhere
    assert len(news_api.stored_items(world.db, world.a, at=AT + H, news=True)) == 3


def test_nothing_on_the_way_to_a_pick_reads_it(world: World) -> None:
    """The context of a decision (whose depth is part of a pick's score), the count frozen with the set of the day, the news on a
    pick's card and the facts the gate of research v2 asks for: each is what it was before the reader of the news wrote a row."""
    from psycopg.rows import dict_row

    from fbi.ai import gate_research
    from fbi.ai.team_claims import words
    from fbi.api.services import pick_why
    from fbi.decision import shadow
    from fbi.intel import decision
    from fbi.picks import daily

    collect(world, [DATED, PRESS], readers([(PRESS, SAID), (PRESS, SIGNED)], [(DATED, OUT)]))
    evidence.refresh_statuses(world.db, world.a, at=AT, kickoff=world.kickoff_a, lineup_starters={}, absences_checked_at=None)
    news = {int(r["id"]) for r in news_rows(world)}
    (who_plays,) = {int(r["id"]) for r in rows(world.db, world.a)} - news
    assert len(news) == 2 and {r["status"] for r in news_rows(world)} <= {"CONFIRMED", "PROBABLE"}, "by their status they would have counted"
    with world.db.cursor(row_factory=dict_row) as cur:
        cur.execute(decision.EVIDENCE_SQL, {"fixtures": [world.a], "at": AT + H} | words(False))
        context = [(int(r["n"]), list(r["ids"])) for r in cur.fetchall()]
        cur.execute(shadow.EVIDENCE_SQL, {"fixtures": [world.a], "at": AT + H, "typed": False})
        mirror = [int(r["id"]) for r in cur.fetchall()]
        cur.execute(gate_research.FACTS_V1_SQL, {"fixtures": [world.a], "since": AT - 24 * H, "until": AT + 24 * H})
        asked = [str(r["kind"]) for r in cur.fetchall()]
    assert context == [(1, [who_plays])], "the context of a decision: its depth is part of the score of a pick"
    assert mirror == [who_plays] and asked == [OUT["kind"]]
    assert sum(daily.evidence_counts(world.db, [world.a], at=AT + H)[world.a].values()) == 1, "the count frozen with the set of the day"
    assert [int(n["id"]) for n in pick_why.news_of(world.db, [world.a], at=AT + H, limit=None)[world.a]] == [who_plays], "a pick's card"


def test_the_coach_of_each_side_is_the_one_of_its_newest_line_up_read_by_then(world: World) -> None:
    fixture = {"home_team_id": world.alfa, "away_team_id": world.beta}
    assert collectors._coaches(world.db, fixture, at=AT) == {"home": "P. Míster", "away": None}
    assert collectors._coaches(world.db, fixture, at=AT - 3 * H) == {"home": None, "away": None}, "a line-up read later is not known yet"
