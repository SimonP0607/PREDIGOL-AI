"""IA-569 in a real database (the owner's fifth axis, step 7): with ``FBI_NARRATIVE_NEWS`` on, the readers' chronicle tells the news of
the match that PrediGol's reader of the news wrote and the absences a side's bank carries from an earlier match - placed by the code,
with the model sent what it always was; their English comes from one small call of the readers' budget and is kept with the chronicle's
row; a piece of news that comes after the chronicle is told at the next look, with no chronicle written again. No network: the model
answers what each test needs. The transaction is rolled back."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ai import team_bank
from fbi.api.services import reading as reading_service
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_ai_research_entities import AT as BANK_AT
from tests.integration.test_ai_research_entities import STRIKER, build
from tests.integration.test_ai_research_entities import World as BankWorld
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_team_bank_ia561 import lineup, told
from tests.integration.test_user_narrative import (  # noqa: F401  (``frozen`` is a fixture)
    MODEL,
    RUN_AT,
    Model,
    answer,
    count,
    frozen,
    match,
    narrative,
    newer_packet,
    run,
)

pytestmark = pytest.mark.integration

BENCH_ES = "El Manchester United nombró a Michael Carrick entrenador interino tras la salida de Ruben Amorim."
BENCH_EN = "Manchester United appointed Michael Carrick as interim coach after the departure of Ruben Amorim."
SAID_ES = "Arne Slot dijo que su equipo saldrá a presionar desde el primer minuto."
SAID_EN = "Arne Slot said his side will press from the first minute."
TURN = timedelta(minutes=10)


def piece(db: psycopg.Connection[Any], fid: int, team: int, claim: str, *, kind: str, level: str, status: str = "PROBABLE",
          source: str = "bbc.com", person: str | None = None, speaker: str | None = None, at: datetime | None = None) -> int:
    """A piece of news of a match as the reader of the news stores it (IA-555): its type, its level, who speaks or whom it is about."""
    retrieved = at or AT - timedelta(hours=1)
    who = (person or speaker or "nobody").lower()
    attributes = {"assertion": "info", "news_type": kind, "news_level": level, "stated_as": "official", "applies_to": "this_match"} \
        | ({"person": person} if person else {}) | ({"speaker": speaker} if speaker else {})
    digest = hashlib.sha256(json.dumps([fid, claim, source]).encode()).hexdigest()
    return int(scalar(db.execute(
        "INSERT INTO ai.evidence (fixture_id, team_id, kind, claim, origin, source_name, source_url, source_domain, source_tier, "
        "published_at, retrieved_at, story_key, content_hash, confidence, relevance, attributes, status, status_reason, "
        "status_changed_at) VALUES (%s, %s, 'news', %s, 'web', %s, %s, %s, 'unknown', %s, %s, %s, %s, 0.5, 0.6, %s, %s, 'test', %s) "
        "RETURNING id",
        (fid, team, claim, source, f"https://{source}/{who.replace(' ', '-')}", source.removeprefix("www."), retrieved, retrieved,
         f"web-news:{fid}:{team}:{kind}:{who}", digest, Jsonb(attributes), status, retrieved))))


def placed(shown: dict[str, Any] | None, lang: str, key: str) -> list[str]:
    assert shown is not None
    return [x["text"] for sec in shown[lang] if sec["key"] == key for x in sec["sentences"]]


def test_a_chronicle_tells_the_news_of_the_match_with_their_english_only_with_its_switch(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    home, away = seed.home_team_id, seed.away_team_id
    said = piece(db, fid, away, SAID_ES, kind="statement", level="baja", source="www.theathletic.com", speaker="Arne Slot")
    bench = piece(db, fid, home, BENCH_ES, kind="coach", level="alta", person="Michael Carrick")
    piece(db, fid, home, "Se rumorea que el club busca otro entrenador.", kind="coach", level="alta", status="RUMOR", person="Otro")
    piece(db, fid, away, "Arne Slot dijo que el vestuario está unido.", kind="statement", level="sin_efecto", speaker="Arne Slot Dos")
    piece(db, fid, away, "El Liverpool anunció un fichaje.", kind="transfer", level="baja", person="Tarde", at=RUN_AT + timedelta(hours=1))

    monkeypatch.delenv(reading_service.NEWS_SWITCH, raising=False)
    plain = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(plain, str) and plain.context == (), "off: nothing of it is read"
    monkeypatch.setenv(reading_service.NEWS_SWITCH, "on")
    inp = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(inp, str)
    assert [(n.id, n.news_type, n.level, n.side, n.claim_en) for n in inp.context] == [
        (bench, "coach", "alta", "home", None), (said, "statement", "baja", "away", None)], (
        "the level alta first; never a rumour, what has no bearing on the match, or what was read after the moment")
    assert inp.hash == plain.hash and inp.told == plain.told and inp.body() == plain.body(), "the model is sent what it always was"

    model = Model({"news": [{"id": bench, "claim_en": BENCH_EN}, {"id": said, "claim_en": SAID_EN}]}, answer(ids))
    report = run(db, model)
    assert report.counts["ok"] == 1 and report.counts["errors"] == 0, report.counts
    assert model.asked[0].schema_name == un.TRANSLATE_TOOL and len(model.asked) == 2, "the small call first, then the chronicle's"
    assert BENCH_ES not in model.asked[1].user and SAID_ES not in model.asked[1].user and f"E:{bench}" not in model.asked[1].user
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert "Según bbc.com, el Manchester United nombró a Michael Carrick entrenador interino tras la salida de Ruben Amorim." in placed(
        shown, "es", "home")
    assert "According to bbc.com, Manchester United appointed Michael Carrick as interim coach after the departure of Ruben Amorim." in placed(
        shown, "en", "home")
    assert "Arne Slot dijo que su equipo saldrá a presionar desde el primer minuto, según theathletic.com." in placed(shown, "es", "away")
    assert "Arne Slot said his side will press from the first minute, according to theathletic.com." in placed(shown, "en", "away")
    assert shown is not None and {"bbc.com", "www.theathletic.com"} <= {s["name"] for s in shown["sources"]}
    row = db.execute("SELECT id, cost_usd FROM ai.user_narratives WHERE fixture_id = %s AND status = 'ok'", (fid,)).fetchone()
    assert row is not None
    kept = db.execute("SELECT evidence_id, lang, claim, version, narrative_id FROM ai.evidence_translations WHERE evidence_id = ANY(%s) "
                      "ORDER BY evidence_id", ([bench, said],)).fetchall()
    assert sorted(kept) == sorted([(bench, "en", BENCH_EN, un.VERSION, row[0]), (said, "en", SAID_EN, un.VERSION, row[0])]), (
        "their English, kept with the chronicle's row")
    calls = db.execute("SELECT prompt_version, cost_usd FROM ai.user_usage WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [c[0] for c in calls] == [un.TRANSLATE_VERSION, un.VERSION] and report.cost_usd == sum(c[1] for c in calls), (
        "both are calls of the readers' chronicle, in its ledger")
    again = un.build_input(db, fid, at=RUN_AT + TURN)
    assert not isinstance(again, str) and [n.claim_en for n in again.context] == [BENCH_EN, SAID_EN] and un.untranslated(again) == []
    assert run(db, Model(), later=TURN).counts == {"due": 0}, "judged again it stands, and nothing is asked"

    monkeypatch.delenv(reading_service.NEWS_SWITCH)
    assert un.recheck_shown(db, at=RUN_AT + 2 * TURN, memo={})["rechecked"] == 1, "off again: they go at the next look"
    gone = narrative(db, monkeypatch, fid, mode="on")
    assert not [t for lang in ("es", "en") for key in ("home", "away") for t in placed(gone, lang, key) if "Carrick" in t or "Slot" in t]


def test_news_that_come_after_the_chronicle_are_told_at_the_next_look_with_one_small_call(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    monkeypatch.setenv(reading_service.NEWS_SWITCH, "on")
    fid, _, ids = match(db, world, seed)
    model = Model(answer(ids))
    assert run(db, model).counts["ok"] == 1 and len(model.asked) == 1, "nothing to translate: the chronicle's call alone"
    first = int(scalar(db.execute("SELECT id FROM ai.user_narratives WHERE fixture_id = %s", (fid,))))
    spent = count(db, "ai.user_usage")

    bench = piece(db, fid, seed.home_team_id, BENCH_ES, kind="coach", level="alta", person="Michael Carrick", at=AT + timedelta(minutes=40))
    newer_packet(db, fid, 15)
    # the readers' budget is spent: nothing is asked, and the chronicle stays as it was
    broke = run(db, Model(), monthly="0", later=2 * TURN)
    assert broke.counts["news_translation_calls"] == 0 and broke.counts["rechecked"] == 0 and broke.counts["errors"] == 0, broke.counts
    # an answer that does not pass the checks: paid, not kept, not told
    bad = run(db, Model({"news": [{"id": bench, "claim_en": "Manchester United appointed Michael Carrick for 3 years."}]}), later=3 * TURN)
    assert bad.counts["news_translation_calls"] == 1 and bad.counts["translations"] == 0 and bad.counts["rechecked"] == 0, bad.counts
    assert count(db, "ai.user_usage") == spent + 1 and count(db, "ai.user_narratives") == 1

    asked = Model({"news": [{"id": bench, "claim_en": BENCH_EN}]})
    again = run(db, asked, later=4 * TURN)
    assert again.counts["rechecked"] == 1 and again.counts["news_translation_calls"] == 1 and again.counts["translations"] == 1, again.counts
    assert again.counts["errors"] == 0 and again.cost_usd > 0 and [r.schema_name for r in asked.asked] == [un.TRANSLATE_TOOL]
    rows = db.execute("SELECT id, model, content FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [(r[0], r[1]) for r in rows[:1]] == [(first, MODEL)] and rows[1][1] == "recheck" and rows[1][2]["rechecked"]["of"] == first
    assert db.execute("SELECT lang, claim, narrative_id FROM ai.evidence_translations WHERE evidence_id = %s", (bench,)).fetchall() == [
        ("en", BENCH_EN, first)], "kept with the row that was shown"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert any(t.startswith("Según bbc.com, el Manchester United nombró a Michael Carrick") for t in placed(shown, "es", "home"))
    assert any(t.startswith("According to bbc.com, Manchester United appointed Michael Carrick") for t in placed(shown, "en", "home"))
    calm = run(db, Model(), later=5 * TURN)
    assert calm.counts["rechecked"] == 0 and calm.counts["news_translation_calls"] == 0 and calm.counts["errors"] == 0, calm.counts
    assert count(db, "ai.user_usage") == spent + 2


def test_the_absences_a_sides_bank_carries_are_read_with_the_news_of_the_match(db: psycopg.Connection[Any], seed: Seed) -> None:
    """Alfa FC played Beta FC two days ago and visits Gama FC tomorrow. Delantero Uno, whom Alfa FC named in its two lists before,
    was told out for the match already played and nobody has told of him again."""
    h = timedelta(hours=1)
    w: BankWorld = build(db, kickoff_a=BANK_AT - 48 * h)
    for days in (16, 9):  # two earlier matches of Alfa FC, with their official lists: the striker in both, the keeper in none
        kickoff = w.kickoff_a - timedelta(days=days)
        fid = int(scalar(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
            "SELECT %s, competition_season_id, home_team_id, away_team_id, %s FROM core.fixtures WHERE id = %s RETURNING id",
            (9_820_200 + days, kickoff, w.a))))
        lineup(w, seed, fid, "home", [STRIKER, *range(700, 717)], at=kickoff - h)
    ids = told(w, seed)
    bench = piece(db, w.b, w.gama, "El Gama FC nombró a Pedro Míster como entrenador.", kind="coach", level="media", person="Pedro Míster",
                  at=BANK_AT - 3 * h)
    line = next(e for e in team_bank.sheet(team_bank.read(db, [w.alfa], at=BANK_AT), w.alfa, fixture_id=w.b).lines if e.player == STRIKER)
    assert (line.validity, line.state, line.regular) == ("carried", "out", "usual")

    got = un.context_news(db, w.b, home_id=w.gama, away_id=w.alfa, at=BANK_AT)
    assert [(n.id, n.news_type, n.side, n.carried_from) for n in got] == [
        (bench, "coach", "home", None), (ids["striker"], None, "away", w.kickoff_a.date().isoformat())], (
        "the news of the match, then what each side's bank carries: only a player the team was naming (never the keeper it never listed)")
    carried = got[1]
    assert (carried.person, carried.kind, carried.status, carried.level, carried.missed) == ("Delantero Uno", "injury", "PROBABLE", "media", 0)
    assert carried.ref == f"E:{ids['striker']}" and carried.source == "elespectador.com", "the first word of it, and its outlet"
    # nothing of a match still to be played is «he was out»: before the earlier match kicked off, nothing is carried
    assert [n.id for n in un.context_news(db, w.b, home_id=w.gama, away_id=w.alfa, at=w.kickoff_a - h)] == []
    given = un.NarrativeInput(fixture_id=w.b, packet_id=1, data_at=BANK_AT, story_hash="s" * 64, home="Gama FC", away="Alfa FC",
                              competition="Liga Prueba", facts=(), news=(), caps={"summary": 2, "home": 3, "away": 3, "risks": 2}, context=got)
    assert [x["text"] for x in un.carried_told(given)["es"]] == [
        "Delantero Uno (Alfa FC) fue baja por lesión el 24 de octubre; desde entonces no hay noticia nueva sobre su estado."]
    # the day is the one of the match for the reader (Colombia): kicked off at 01:00 UTC of the 25th, it was the 24th
    db.execute("UPDATE core.fixtures SET kickoff_at = '2026-10-25 01:00+00' WHERE id = %s", (w.a,))
    assert [n.carried_from for n in un.context_news(db, w.b, home_id=w.gama, away_id=w.alfa, at=BANK_AT)][1:] == ["2026-10-24"]
    assert un.untranslated(given) == [got[0]], "the piece of news is what the small call is asked for; the carried absence needs none"
