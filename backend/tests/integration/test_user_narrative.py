"""The readers' chronicle (plan UX, A11 and UX-025) in a real database, with a model that answers what each test needs (no network).

A validated chronicle is stored with its translations and its cost in the readers' own ledger, and shown only while the story it
was written from is the story the data tell - to readers with the switch on, to the Admin Console's preview in shadow -; the
market, the line-ups or a newer packet with the same story do not hide it, a new absence or a new result does; a match without the
last results of both sides has no story and is not written; a refused one leaves the structured reading, its reasons recorded and
never paid for again; nothing is spent without the readers' budget; PrediGol Intelligence's budget reads the same with and without
the readers' spend; a run writes the readers' tables and nothing else. The transaction is rolled back (each match runs in a
savepoint of it)."""

from __future__ import annotations

import copy
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import count as counter
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from fbi.ai import market_form, user_budget
from fbi.ai.config import AiSettings, TierModel
from fbi.ai.providers.base import JsonRequest, LlmResult, LlmUsage, ProviderError
from fbi.ai.usage import budget, shared
from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.api.services import forecast as forecast_service
from fbi.api.services import market_patterns
from fbi.api.services import news as news_service
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from fbi.competitions import side_division
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.said_here import said_here
from fbi.narrative import basic
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_news_api import evidence as add_evidence
from tests.integration.test_reading_api import CONTENT

pytestmark = pytest.mark.integration

RUN_AT = AT + timedelta(minutes=30)
MODEL = "claude-haiku-5-5"
SETTINGS = AiSettings(tiers={"bulk": TierModel("anthropic", MODEL)}, keys={"anthropic": "test-key-not-real"},
                      monthly_budget=Decimal("180"), daily_budget=Decimal("6"))
INJURY = "Lisandro Martínez es baja por lesión para este partido."
DOUBT = "Según Marca, Mohamed Salah está en duda por unas molestias en el tobillo."
RUMOUR = "Se dice que el portero titular no viajó con el equipo."


class Model:
    """A provider that answers from a list: an answer (a dict) or an error to raise. Records what it was asked."""

    name = "anthropic"

    def __init__(self, *answers: dict[str, Any] | ProviderError) -> None:
        self.answers = list(answers)
        self.asked: list[JsonRequest] = []

    def complete_json(self, model: str, request: JsonRequest) -> LlmResult:
        self.asked.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, ProviderError):
            raise answer
        return LlmResult(copy.deepcopy(answer), LlmUsage(input_tokens=6000, output_tokens=2500), "anthropic", model, 900,
                         "req-test")


@pytest.fixture()
def frozen() -> Iterator[None]:
    set_clock(FrozenClock(RUN_AT))
    yield
    set_clock(SystemClock())


HOME_RESULTS = ((2, 1, "home", "Mainz"), (0, 0, "away", "Brighton"), (1, 3, "home", "Tottenham"))
AWAY_RESULTS = ((3, 0, "away", "Chelsea"), (2, 2, "home", "Everton"), (1, 0, "away", "Newcastle"))
MEETINGS = [{"goals_home_side": 2, "goals_away_side": 2, "days_ago": 190, "home_side_was": "home",
             "competition": "Premier League"},
            {"goals_home_side": 0, "goals_away_side": 1, "days_ago": 380, "home_side_was": "away",
             "competition": "Premier League"}]
STORY: dict[str, Any] = {
    **CONTENT,
    "fixture": {**CONTENT["fixture"], "competition_tier": 1},
    "absences": {"home": {"players": [{"name": "Lisandro Martínez", "key": True, "type": "Missing Fixture",
                                       "reason": "Hamstring Injury"},
                                      {"name": "Tom Heaton", "key": False, "type": "Questionable", "reason": "Knock"}]},
                 "away": {"players": []}},
    "h2h": {**CONTENT["h2h"], "meetings": MEETINGS},
}
"""The packet of a match with a story: the reading's blocks, two named absences with the provider's reasons and two meetings."""
BARE: dict[str, Any] = {"fixture": {**CONTENT["fixture"], "competition_tier": 1}}
"""IA-532: the packet of a match of which only the fixture list is known - no table, no meeting, nobody out."""


_teams = counter(880_001)
_matches = counter(990_001)


def history(db: psycopg.Connection[Any], seed: Seed, *, home: int = 3, away: int = 3) -> None:
    """The last results of both sides, settled before the packet's moment: a past match for each, against an opponent of its own."""
    for team, results in ((seed.home_team_id, HOME_RESULTS[:home]), (seed.away_team_id, AWAY_RESULTS[:away])):
        for i, (gf, ga, venue, opponent) in enumerate(results, start=1):
            rival = int(scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id",
                                          (next(_teams), opponent))))
            kickoff = AT - timedelta(days=7 * i)
            home_id, away_id = (team, rival) if venue == "home" else (rival, team)
            goals = (gf, ga) if venue == "home" else (ga, gf)
            fid = int(scalar(db.execute(
                "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id",
                (next(_matches), seed.season_id, home_id, away_id, kickoff))))
            db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)",
                       (fid, *goals, kickoff + timedelta(hours=2)))


def match(db: psycopg.Connection[Any], world: World, seed: Seed, *, content: dict[str, Any] | None = None,  # noqa: F811
          past: bool = True, kind: str | None = "final", ko: datetime | None = None) -> tuple[int, int, dict[str, int]]:
    """A match with PrediGol's forecast, the last results of both sides, a packet with a market, two absences, two meetings and
    three news items from the web (and a provider's report that must never reach the call), and a pass of Intelligence on it (none
    with ``kind=None``). Returns the match, the packet and the items' ids."""
    fid = world.fixture(ko) if ko is not None else world.fixture()
    for model in ("poisson", "dixon_coles"):
        world.predict_all(fid, model)
    world.write(fid)
    if past:
        history(db, seed)
    home, away = seed.home_team_id, seed.away_team_id
    seen = AT - timedelta(hours=1)
    ids = {"injury": add_evidence(db, fid, home, status="CONFIRMED", player="Lisandro Martínez", claim=INJURY,
                                  retrieved=seen),
           "doubt": add_evidence(db, fid, away, status="PROBABLE", kind="doubtful", assertion="doubtful",
                                 player="Mohamed Salah", claim=DOUBT, source="www.marca.com", url="https://www.marca.com/1",
                                 retrieved=seen),
           "rumour": add_evidence(db, fid, home, status="RUMOR", kind="doubtful", assertion="info", claim=RUMOUR,
                                  tier="unknown", source="rumours.example", url="https://rumours.example/1", retrieved=seen),
           "provider": add_evidence(db, fid, home, status="CONFIRMED", origin="provider", claim="Parte del proveedor: baja.",
                                    source="api-football", url=None, retrieved=seen)}
    packet_evidence = [
        {"id": ids["injury"], "kind": "injury", "claim": INJURY, "side": "home", "status": "CONFIRMED", "origin": "web",
         "tier": "media", "source": "sport.es", "url": "https://www.sport.es/es/noticias/1"},
        {"id": ids["doubt"], "kind": "doubtful", "claim": DOUBT, "side": "away", "status": "PROBABLE", "origin": "web",
         "tier": "media", "source": "marca.com", "url": "https://www.marca.com/1"},
        {"id": ids["rumour"], "kind": "doubtful", "claim": RUMOUR, "side": "home", "status": "RUMOR", "origin": "web",
         "tier": "unknown", "source": "rumours.example", "url": "https://rumours.example/1"},
        {"id": ids["provider"], "kind": "injury", "claim": "Parte del proveedor: baja.", "side": "home",
         "status": "CONFIRMED", "origin": "provider", "tier": "provider", "source": "api-football", "url": None}]
    body = {**(content or STORY), "evidence": packet_evidence}
    packet = int(scalar(db.execute(
        "INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) "
        "VALUES (%s, 'packet-v8', %s, %s, %s, %s, %s) RETURNING id",
        (fid, AT, AT + timedelta(minutes=1), "c" * 64, Jsonb(body), ["stats"]))))
    kickoff = scalar(db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))
    if kind is None:  # IA-307: a match Intelligence has not analysed
        return fid, packet, ids
    db.execute("INSERT INTO ai.fixture_passes (fixture_id, day, pass, started_at, finished_at, kickoff_at, status, packet_id) "
               "VALUES (%s, %s, %s, %s, %s, %s, 'ok', %s)",
               (fid, kickoff.date(), kind, RUN_AT - timedelta(minutes=12), RUN_AT - timedelta(minutes=10), kickoff, packet))
    return fid, packet, ids


def S(text: str, *refs: str) -> dict[str, Any]:  # noqa: N802 - a constructor
    return {"text": text, "refs": list(refs)}


def answer(ids: dict[str, int]) -> dict[str, Any]:
    """A chronicle that passes every check against the story of ``STORY`` and its news. Its second risk says of Tom Heaton only what the home
    paragraph has said of him: it is kept as it was written, and a reader is not told it twice (``told_once``, IA-589)."""
    inj, doubt, rum = f"E:{ids['injury']}", f"E:{ids['doubt']}", f"E:{ids['rumour']}"
    return {
        "es": {
            "summary": [S("Partido de la Premier League, jornada 9: el Manchester United recibe al Liverpool.", "P:fixture")],
            "home": [S("El Manchester United viene de ganar 2-1 al Mainz en casa, tras empatar 0-0 con el Brighton y caer 1-3 "
                       "ante el Tottenham.", "P:results.home.1", "P:results.home.2", "P:results.home.3"),
                     S("Lisandro Martínez, titular habitual, es baja por una lesión en el isquiotibial y Tom Heaton es duda por "
                       "un golpe.", "P:absences.home.1", "P:absences.home.2"),
                     S("Según sport.es, la baja de Lisandro Martínez está confirmada.", inj),
                     S("Bruno Fernandes lleva 4 goles en 9 partidos recientes.", "P:dossier.players.home"),
                     S("En casa suma 3 victorias y 1 empate en 4 partidos.", "P:dossier.teams.home")],
            "away": [S("El Liverpool llega tras ganar 3-0 en el campo del Chelsea, empatar 2-2 con el Everton y vencer 1-0 al "
                       "Newcastle.", "P:results.away.1", "P:results.away.2", "P:results.away.3"),
                     S("Mohamed Salah suma 7 goles en 10 partidos recientes.", "P:dossier.players.away"),
                     S("Según marca.com, Mohamed Salah es duda por unas molestias en el tobillo.", doubt),
                     S("Fuera de casa suma 2 victorias, 1 empate y 1 derrota en 4 partidos.", "P:dossier.teams.away")],
            "h2h": [S("Los últimos cruces fueron un 2-2 hace 6 meses y una victoria del Liverpool por 0-1 hace 12 meses.",
                      "P:h2h.meeting.1", "P:h2h.meeting.2"),
                    S("En el balance de 8 cruces hay 2 victorias del Manchester United, 3 empates y 3 del Liverpool.",
                      "P:h2h")],
            "risks": [S("Hay un rumor sin confirmar sobre el portero titular del Manchester United.", rum),
                      S("Tom Heaton es duda para el Manchester United.", "P:absences.home.2")],
        },
        "en": {
            "summary": [S("A Premier League match in round 9: Manchester United host Liverpool.", "P:fixture")],
            "home": [S("Manchester United come off a 2-1 home win over Mainz, after a 0-0 draw at Brighton and a 1-3 defeat to "
                       "Tottenham.", "P:results.home.1", "P:results.home.2", "P:results.home.3"),
                     S("Lisandro Martínez, a regular starter, is out with a hamstring injury and Tom Heaton is a doubt after a "
                       "knock.", "P:absences.home.1", "P:absences.home.2"),
                     S("According to sport.es, Lisandro Martínez's absence is confirmed.", inj),
                     S("Bruno Fernandes has 4 goals in 9 recent matches.", "P:dossier.players.home"),
                     S("At home it has 3 wins and 1 draw in 4 matches.", "P:dossier.teams.home")],
            "away": [S("Liverpool arrive after a 3-0 win at Chelsea, a 2-2 draw with Everton and a 1-0 win at Newcastle.",
                       "P:results.away.1", "P:results.away.2", "P:results.away.3"),
                     S("Mohamed Salah has 7 goals in 10 recent matches.", "P:dossier.players.away"),
                     S("According to marca.com, Mohamed Salah is a doubt with discomfort in his ankle.", doubt),
                     S("Away from home it has 2 wins, 1 draw and 1 defeat in 4 matches.", "P:dossier.teams.away")],
            "h2h": [S("The last meetings were a 2-2 draw 6 months ago and a Liverpool win by 0-1 12 months ago.",
                      "P:h2h.meeting.1", "P:h2h.meeting.2"),
                    S("Over 8 meetings there are 2 Manchester United wins, 3 draws and 3 Liverpool wins.", "P:h2h")],
            "risks": [S("There is an unconfirmed rumour about Manchester United's first-choice goalkeeper.", rum),
                      S("Tom Heaton is a doubt for Manchester United.", "P:absences.home.2")],
        },
        "news": [
            {"id": ids["injury"], "headline_es": "Lisandro Martínez, baja por lesión",
             "headline_en": "Lisandro Martínez out injured", "claim_en": "Lisandro Martínez is out injured for this match."},
            {"id": ids["doubt"], "headline_es": "Mohamed Salah, en duda", "headline_en": "Mohamed Salah a doubt",
             "claim_en": "According to Marca, Mohamed Salah is doubtful with discomfort in his ankle."},
            {"id": ids["rumour"], "headline_es": "Rumor sobre el portero titular",
             "headline_en": "A rumour about the goalkeeper",
             "claim_en": "It is said that the first-choice goalkeeper did not travel with the team."},
        ],
    }


def run(db: psycopg.Connection[Any], model: Model, *, monthly: str = "30", mode: str = "on",
        later: timedelta = timedelta(0)) -> un.RunReport:
    return un.run(db, SETTINGS, at=RUN_AT + later, monthly=Decimal(monthly), mode=mode, ledger=user_budget.UserUsageLedger(shared(db)),
                  provider=(model, MODEL))


def client(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, *, mode: str, role: str = "USER") -> TestClient:
    monkeypatch.setenv(reading_service.USERS_SWITCH, "1")
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "1")
    monkeypatch.setenv(news_service.USERS_SWITCH, "1")
    monkeypatch.setenv(reading_service.NARRATIVE_SWITCH, mode)
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def narrative(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, fid: int, *, mode: str, role: str = "USER",
              preview: bool = False) -> dict[str, Any] | None:
    r = client(db, monkeypatch, mode=mode, role=role).get(
        f"/api/v1/matches/{fid}/reading" + ("?preview=shadow" if preview else ""))
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["sections"], "the facts are always there"
    shown: dict[str, Any] | None = data["narrative"]
    return shown


def count(db: psycopg.Connection[Any], table: str) -> int:
    return int(scalar(db.execute(f"SELECT count(*) FROM {table}")))


def newer_packet(db: psycopg.Connection[Any], fid: int, minutes: int, **changes: Any) -> None:
    """A packet rebuilt ``minutes`` after the first, with the same blocks but the ones ``changes`` replaces."""
    content = db.execute("SELECT content FROM ai.match_packets WHERE fixture_id = %s ORDER BY as_of DESC, id DESC LIMIT 1",
                         (fid,)).fetchone()
    assert content is not None
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) "
               "VALUES (%s, 'packet-v8', %s, %s, %s, %s, %s)",
               (fid, AT + timedelta(minutes=minutes), AT + timedelta(minutes=minutes + 1), f"{minutes:x}" * 64,
                Jsonb({**content[0], **changes}), ["stats"]))


def test_a_validated_chronicle_is_stored_and_shown_only_while_its_story_is_the_same(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, packet, ids = match(db, world, seed)
    model = Model(answer(ids))
    usage_before = count(db, "ai.usage")
    report = run(db, model)
    assert report.counts["ok"] == 1 and report.counts["errors"] == 0, report.counts
    assert len(model.asked) == 1
    sent = model.asked[0].user
    assert "Mainz" in sent and "Hamstring Injury" in sent and "Lisandro Martínez" in sent, "the story is what it is told"
    assert "stakes_" not in sent and "P:stakes" not in sent, "IA-351: the model is not sent the table: the code writes it"
    assert "Parte del proveedor" not in sent, "a provider's report never reaches the call"
    for never in ("best_odds", "Bet365", "dixon_coles", "poisson", "1810", "edge_vs_market", "p_fair", "P:forecast", "P:market"):
        assert never not in sent, never
    row = db.execute("SELECT status, packet_id, data_at, content, cost_usd, usage_ids, reading_hash, version "
                     "FROM ai.user_narratives WHERE fixture_id = %s", (fid,)).fetchone()
    assert row is not None and row[0] == "ok" and row[1] == packet and row[2] == AT and row[7] == "user-narrative-v3"
    assert [s["key"] for s in row[3]["es"]] == list(un.SECTIONS) and row[4] > 0 and len(row[5]) == 1
    assert row[3]["sources"] == [{"name": "sport.es"}, {"name": "marca.com"}, {"name": "rumours.example"}]
    basis = reading_service.reading_basis(db, fid, at=RUN_AT)
    assert row[6] == reading_service.story_hash(db, basis), "the chronicle is tied to the story, not to a packet"
    assert count(db, "ai.usage") == usage_before, "nothing in Intelligence's ledger"
    spent = db.execute("SELECT purpose, tier, cost_usd FROM ai.user_usage WHERE fixture_id = %s", (fid,)).fetchall()
    assert len(spent) == 1 and spent[0][0] == "user_narrative" and spent[0][1] == "bulk" and spent[0][2] == row[4]
    langs = db.execute("SELECT lang, count(*) FROM ai.evidence_translations WHERE evidence_id = ANY(%s) GROUP BY lang "
                       "ORDER BY lang", ([ids["injury"], ids["doubt"], ids["rumour"]],)).fetchall()
    assert langs == [("en", 3), ("es", 3)]

    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["version"] == "user-narrative-v3"
    assert [s["key"] for s in shown["es"]] == list(un.SECTIONS) and [s["key"] for s in shown["en"]] == list(un.SECTIONS)
    assert len(shown["es"][1]["sentences"]) == 5 and shown["es"][1]["sentences"][0]["refs"][0] == "P:results.home.1"
    lead = row[3]["es"][0]["sentences"]  # IA-351: the model's lead, then each side's place in the table, written by the code
    assert [x.get("by") for x in lead] == [None, "code", "code"] and [x["refs"] for x in lead[1:]] == [["P:stakes.home"], ["P:stakes.away"]]
    assert [x["text"] for x in shown["es"][0]["sentences"]] == [said_here(x["text"]) for x in lead], "… and the reader reads them as any sentence"
    assert "jornada 9" in lead[0]["text"] and "fecha 9" in shown["es"][0]["sentences"][0]["text"], "IA-588: with the words of here, and what is stored as it was"
    assert [x["text"] for x in lead[1:]] == ["Manchester United es 4.º, en plazas internacionales.", "Liverpool es líder de la tabla."]
    assert [x["text"] for x in row[3]["en"][0]["sentences"][1:]] == ["Manchester United is 4th, in the international places.",
                                                                    "Liverpool leads the table."]
    assert shown["sources"] == [{"name": "SPORT"}, {"name": "Marca"}, {"name": "rumours.example"}], "a reader is told the names (IA-595)"
    assert shown["data_at"].startswith(AT.isoformat()[:16])
    assert narrative(db, monkeypatch, fid, mode="shadow") is None, "in shadow readers keep the facts"
    assert narrative(db, monkeypatch, fid, mode="shadow", role="SUPER_ADMIN", preview=True) is not None
    assert narrative(db, monkeypatch, fid, mode="off") is None

    news = client(db, monkeypatch, mode="on").get(f"/api/v1/matches/{fid}/news").json()["data"]["items"]
    confirmed = next(i for i in news if i["status"] == "CONFIRMED")
    assert confirmed["headline_es"] == "Lisandro Martínez, baja por lesión"
    assert confirmed["claims"][0]["text_en"] == "Lisandro Martínez is out injured for this match."
    hidden = client(db, monkeypatch, mode="shadow").get(f"/api/v1/matches/{fid}/news").json()["data"]["items"]
    assert all(i["headline_es"] is None and i["claims"][0]["text_en"] is None for i in hidden)

    # the data are rebuilt all day: a newer packet with the same story (the line-ups, the market moved) keeps the chronicle
    moved = {**STORY["market"], "selections": [{**s, "p_fair": 0.3} for s in STORY["market"]["selections"]]}
    newer_packet(db, fid, 5, lineups={"confirmed": True}, market=moved)
    still = narrative(db, monkeypatch, fid, mode="on")
    assert still is not None and still["es"] == shown["es"], "a newer packet with the same story: the same chronicle"
    # ... and a new absence is a new story: never the chronicle of another one
    three = {"home": {"players": [*STORY["absences"]["home"]["players"], {"name": "Harry Maguire", "key": True,
                                                                         "type": "Missing Fixture", "reason": "Calf Injury"}]},
             "away": {"players": []}}
    newer_packet(db, fid, 8, absences=three)
    assert narrative(db, monkeypatch, fid, mode="on") is None, "never a chronicle of another story"


def test_a_new_story_shows_the_one_before_for_the_minutes_its_own_takes_ia589(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-589 (UX, 24-dic-2026: «casi una hora sin crónica»): a change of the data leaves nobody without a chronicle until the next pass - the one before
    is shown, with its own hour, and says that another is on its way. Not one the checks took back, and not once the code has refused the new story."""
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    fid, _, ids = match(db, world, seed)
    assert narrative(db, monkeypatch, fid, mode="on") is None and state(db, monkeypatch, fid, mode="on") == "pending", "the first is not written yet"
    report = run(db, Model(answer(ids)))
    assert report.counts["ok"] == 1 and report.counts["basic"] == 1, report.counts
    first = narrative(db, monkeypatch, fid, mode="on")
    assert first is not None and first["level"] == "full" and first["refreshing"] is False

    def absences(*names: str) -> dict[str, Any]:
        return {"home": {"players": [*STORY["absences"]["home"]["players"], *({"name": n, "key": True, "type": "Missing Fixture", "reason": "Calf Injury"}
                                                                              for n in names)]}, "away": {"players": []}}

    newer_packet(db, fid, 8, absences=absences("Harry Maguire"))
    waiting = narrative(db, monkeypatch, fid, mode="on")
    assert waiting is not None and waiting["refreshing"] is True and state(db, monkeypatch, fid, mode="on") == "written"
    assert {k: v for k, v in waiting.items() if k != "refreshing"} == {k: v for k, v in first.items() if k != "refreshing"}, "as it was, with its own hour"
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "off")
    assert narrative(db, monkeypatch, fid, mode="on") is None, "without the code's chronicle nothing is known to be on its way"
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    assert run(db, Model(), later=timedelta(minutes=10)).counts["basic"] == 1
    then = narrative(db, monkeypatch, fid, mode="on")
    assert then is not None and then["refreshing"] is False and then["level"] == "basic" and "Harry Maguire" in str(then["es"])

    # the code refuses the next story: nothing else is coming, and nothing is shown for it
    newer_packet(db, fid, 12, absences=absences("Harry Maguire", "Luke Shaw"))
    assert (narrative(db, monkeypatch, fid, mode="on") or {}).get("refreshing") is True
    monkeypatch.setattr(basic, "told", lambda inp: un.Verdict(None, [un.Problem("home", "", "refused")], [], []))
    assert run(db, Model(), later=timedelta(minutes=20)).counts["basic_refused"] == 1
    assert narrative(db, monkeypatch, fid, mode="on") is None and state(db, monkeypatch, fid, mode="on") == "pending"

    # and a chronicle the checks took back is not the one before: the story before that one is
    newer_packet(db, fid, 15, absences=absences("Luke Shaw"))
    assert "Harry Maguire" in str((narrative(db, monkeypatch, fid, mode="on") or {}).get("es"))
    names = [r[0] for r in db.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'ai' AND table_name = 'user_narratives' "
                                      "AND column_name NOT IN ('id', 'content') AND is_generated = 'NEVER'").fetchall()]
    db.execute(f"INSERT INTO ai.user_narratives ({', '.join(names)}, content) SELECT {', '.join(names)}, "
               "'{\"es\": [], \"en\": [], \"sources\": [], \"withdrawn\": true}'::jsonb FROM ai.user_narratives "
               "WHERE fixture_id = %s AND status = 'ok' AND version = %s AND content::text LIKE '%%Harry Maguire%%'",
               (fid, reading_service.BASIC_NARRATIVE_VERSION))
    back = narrative(db, monkeypatch, fid, mode="on")
    assert back is not None and back["refreshing"] is True and back["es"] == first["es"]


def test_a_result_settled_after_the_chronicle_makes_a_new_story(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    assert narrative(db, monkeypatch, fid, mode="on") is not None
    late = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
        "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id",
        (next(_matches), seed.season_id, seed.home_team_id, seed.away_team_id, AT - timedelta(hours=3)))))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 1, 1, %s)",
               (late, AT + timedelta(minutes=3)))
    newer_packet(db, fid, 2)  # the packet built before the result was settled, as_of AT + 2 min: the same story
    assert narrative(db, monkeypatch, fid, mode="on") is not None
    newer_packet(db, fid, 6)  # built after: the result is in the story
    assert narrative(db, monkeypatch, fid, mode="on") is None


def test_a_match_without_the_last_results_of_both_sides_has_no_story_and_no_call(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, _ = match(db, world, seed, past=False)
    history(db, seed, home=3, away=1)
    model = Model()
    report = run(db, model)
    assert report.counts["thin"] == 1 and not model.asked and count(db, "ai.user_narratives") == 0, report.counts
    assert narrative(db, monkeypatch, fid, mode="on") is None


def state(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, fid: int, *, mode: str) -> Any:
    r = client(db, monkeypatch, mode=mode).get(f"/api/v1/matches/{fid}/reading")
    assert r.status_code == 200, r.text
    return r.json()["data"]["narrative_state"]


def test_the_reading_says_whether_its_chronicle_can_be_shown_ia366(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-366 (accepted by UX on 13-dic-2026): ``pending`` for a match whose chronicle is not shown yet, ``written`` with the
    chronicle, and nothing at all while the readers' chronicle is off or the match has no packet yet."""
    fid, _, ids = match(db, world, seed)
    assert state(db, monkeypatch, fid, mode="on") == "pending", "a story to tell, no chronicle yet"
    assert state(db, monkeypatch, fid, mode="off") is None, "the readers' chronicle off: nothing said of it"
    report = run(db, Model(answer(ids)))
    assert report.counts["ok"] == 1, report.counts
    assert narrative(db, monkeypatch, fid, mode="on") is not None
    assert state(db, monkeypatch, fid, mode="on") == "written"
    no_packet = world.fixture()
    assert state(db, monkeypatch, no_packet, mode="on") is None, "no packet yet: nothing is known of its data"


def test_a_match_with_no_story_to_tell_is_insufficient_and_never_shown_as_a_chronicle_ia366(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-366: a side without its last results - the story is thin, the model writes nothing (``thin``) - and the reading says so. IA-532:
    «insufficient» is the match with nothing to check; one with something waits for the code's brief chronicle."""
    fid, _, _ = match(db, world, seed, past=False, content=BARE)
    report = run(db, Model())
    assert report.counts["thin"] == 1, report.counts
    assert narrative(db, monkeypatch, fid, mode="on") is None
    assert state(db, monkeypatch, fid, mode="on") == "insufficient", "no result of either side, and nothing else to check"
    history(db, seed, home=3, away=1)
    assert state(db, monkeypatch, fid, mode="on") == "pending", "IA-532: its brief chronicle is to come"


def test_a_side_without_its_results_gets_a_brief_chronicle_and_a_match_with_nothing_its_reason_ia532(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-532: the code tells what is known and what is not, three days ahead; with nothing to check, the row says why and no chronicle is shown."""
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    fid, _, _ = match(db, world, seed, past=False, content=BARE)
    first = run(db, Model())
    assert first.counts["thin"] == 1 and first.counts["insufficient"] == 1 and first.counts["basic"] == 0, first.counts
    stored = db.execute("SELECT status, content, rejected FROM ai.user_narratives WHERE fixture_id = %s AND version = %s",
                        (fid, reading_service.BASIC_NARRATIVE_VERSION)).fetchall()
    assert [(r[0], r[1]) for r in stored] == [("rejected", None)] and stored[0][2][0]["why"] == "insufficient: nothing_to_check"
    assert run(db, Model(), later=timedelta(minutes=10)).counts["insufficient"] == 0, "once for each story"
    assert state(db, monkeypatch, fid, mode="on") == "insufficient" and narrative(db, monkeypatch, fid, mode="on") is None

    history(db, seed, home=3, away=1)
    report = run(db, Model(), later=timedelta(minutes=20))
    assert report.counts["thin"] == 1 and report.counts["basic"] == 1 and report.counts["errors"] == 0, report.counts
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["level"] == "basic" and state(db, monkeypatch, fid, mode="on") == "written"
    away = next(sec for sec in shown["es"] if sec["key"] == "away")["sentences"]
    assert away[-1]["text"].startswith("Es el único resultado reciente de ") and away[-1]["text"].endswith("no alcanza para decir cómo llega.")
    assert db.execute("SELECT content->'basic'->>'brief' FROM ai.user_narratives WHERE fixture_id = %s AND status = 'ok'", (fid,)).fetchone() == ("true",)


def test_any_pass_of_intelligence_is_enough_to_be_narrated(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    _, _, ids = match(db, world, seed, kind="first")
    report = run(db, Model(answer(ids)))
    assert report.counts["ok"] == 1, report.counts


def test_what_one_outlet_tells_gets_its_name_from_the_code_and_the_chronicle_is_kept_at_the_first_call_ia596(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-596: 54 matches of 25 to 27-dic-2026 lost a sentence that did not say who told it - an absence, most of them -, and five their chronicle."""
    fid, _, ids = match(db, world, seed)
    data, doubt = answer(ids), f"E:{ids['doubt']}"
    data["es"]["risks"].append(S("Mohamed Salah se someterá a una prueba antes del partido.", doubt))
    data["en"]["risks"].append(S("Mohamed Salah will have a late fitness test.", doubt))
    model = Model(data)
    report = run(db, model)
    assert report.counts["ok"] == 1 and len(model.asked) == 1, report.counts
    content = scalar(db.execute("SELECT content FROM ai.user_narratives WHERE fixture_id = %s AND status = 'ok'", (fid,)))
    told = {lang: [x["text"] for sec in content[lang] if sec["key"] == "risks" for x in sec["sentences"] if x["refs"] == [doubt]][-1] for lang in ("es", "en")}
    assert told == {"es": "Mohamed Salah se someterá a una prueba antes del partido, según marca.com.",
                    "en": "Mohamed Salah will have a late fitness test, according to marca.com."}


def test_a_match_of_the_first_hours_of_the_bogota_day_is_narrated_from_its_packet_ia307(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-307 (C-11): Intelligence opens its Bogotá day at 00:05, so a match kicking off at 00:30 there (05:30 UTC) never has a pass
    before kick-off. Before 02:00 in Bogotá the packet is enough; a later match without a pass still waits for one."""
    early, _, ids = match(db, world, seed, kind=None, ko=datetime(2026, 10, 4, 5, 30, tzinfo=AT.tzinfo))
    match(db, world, seed, past=False, kind=None, ko=datetime(2026, 10, 4, 8, 0, tzinfo=AT.tzinfo))
    report = run(db, Model(answer(ids)))
    assert report.counts["due"] == 1 and report.counts["ok"] == 1, report.counts
    assert db.execute("SELECT fixture_id FROM ai.user_narratives").fetchall() == [(early,)]


def test_the_money_goes_to_the_nearest_match_first_and_the_rest_waits_for_the_next_run(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    monkeypatch.setattr(un, "MAX_PER_RUN", 1)
    far, _, ids_far = match(db, world, seed)
    near, _, ids_near = match(db, world, seed, past=False, ko=AT + timedelta(hours=25))
    one = run(db, Model(answer(ids_near)))
    assert one.counts["ok"] == 1 and one.counts["left_for_next_run"] == 1, one.counts
    assert db.execute("SELECT fixture_id FROM ai.user_narratives").fetchall() == [(near,)]
    two = run(db, Model(answer(ids_far)))
    assert two.counts["ok"] == 1, two.counts
    assert sorted(r[0] for r in db.execute("SELECT fixture_id FROM ai.user_narratives").fetchall()) == sorted([far, near])


def test_a_refused_chronicle_leaves_the_facts_with_its_reasons_and_is_never_paid_for_again(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    bad = answer(ids)
    bad["es"]["summary"][0]["text"] = "Partido de la Premier League, jornada 9: el resultado es seguro para el Manchester United."
    worse = copy.deepcopy(bad)
    worse["en"]["risks"][1]["text"] = "Tom Heaton is a doubt for Manchester United: value."
    model = Model(bad, worse)
    report = run(db, model)
    assert report.counts["rejected"] == 1 and len(model.asked) == 2, report.counts
    assert "YOUR PREVIOUS ANSWER WAS REFUSED" in model.asked[1].user and "forbidden phrase" in model.asked[1].user
    row = db.execute("SELECT status, content, rejected, attempts, array_length(usage_ids, 1) FROM ai.user_narratives "
                     "WHERE fixture_id = %s", (fid,)).fetchone()
    assert row is not None and row[0] == "rejected" and row[1] is None and row[3] == 2 and row[4] == 2
    assert any("forbidden phrase" in p["why"] for p in row[2])
    assert count(db, "ai.user_usage") >= 2
    assert narrative(db, monkeypatch, fid, mode="on") is None, "the reader keeps the structured reading"
    assert db.execute("SELECT count(*) FROM ai.evidence_translations WHERE evidence_id = %s", (ids["injury"],)).fetchone() \
        == (2,), "a translation that passed its own checks is kept"
    soon = run(db, Model())
    assert soon.counts["due"] == 0, "a refusal is not tried again for two hours"
    again = run(db, Model(), later=un.RECHECK_AFTER + timedelta(minutes=1))  # a model with no answer: asking it would fail the match
    assert again.counts["already_answered"] == 1 and again.counts["errors"] == 0


def test_a_chronicle_lost_to_its_shape_is_tried_once_more_at_its_next_turn_ia322(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-322: an answer with a wrong shape is the provider's fault, not a verdict: the same input is tried once more at the match's next
    turn, and a chronicle that then passes is written."""
    fid, _, ids = match(db, world, seed, ko=AT + timedelta(hours=20))
    good = answer(ids)
    wrong = copy.deepcopy(good)
    del wrong["en"]["home"]  # a paragraph the contract asks for (a key too many is dropped: IA-532)
    first = run(db, Model(wrong, wrong, wrong))
    assert first.counts["invalid_output"] == 1, first.counts
    assert run(db, Model()).counts["due"] == 0, "not before its next turn"
    later = run(db, Model(good), later=un.RECHECK_AFTER + timedelta(minutes=1))
    assert later.counts["ok"] == 1, later.counts
    rows = db.execute("SELECT status FROM ai.user_narratives WHERE fixture_id = %s AND version = %s ORDER BY id",
                      (fid, un.VERSION)).fetchall()
    assert [r[0] for r in rows] == ["invalid_output", "ok"]


def test_an_input_lost_to_its_shape_twice_is_not_paid_for_again_ia322(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-322: once more, never a loop: an input whose two tries came back with a wrong shape is answered, like a refused one."""
    _, _, ids = match(db, world, seed, ko=AT + timedelta(hours=20))
    wrong = answer(ids)
    del wrong["en"]["home"]  # a paragraph the contract asks for (a key too many is dropped: IA-532)
    assert run(db, Model(wrong, wrong, wrong)).counts["invalid_output"] == 1
    turn = un.RECHECK_AFTER + timedelta(minutes=1)
    assert run(db, Model(wrong, wrong, wrong), later=turn).counts["invalid_output"] == 1
    third = run(db, Model(), later=2 * turn)  # a model with no answer: asking it would fail the match
    assert third.counts["already_answered"] == 1 and third.counts["errors"] == 0, third.counts

def test_a_chronicle_that_says_more_than_the_facts_allow_keeps_the_first_sentences_or_is_refused_ia310(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-310: a paragraph over its limit keeps its first sentences up to the limit (6 of the readers' 40 refusals of 48 h had no other
    fault); when that would take out more than one sentence in three, the chronicle is refused as before."""
    _, _, ids = match(db, world, seed)
    long = answer(ids)
    for lang in ("es", "en"):
        long[lang]["h2h"] = long[lang]["h2h"] * 2  # four sentences where the facts allow two
    report = run(db, Model(long, copy.deepcopy(long)))
    assert report.counts["ok"] == 1, report.counts
    row = db.execute("SELECT content, rejected FROM ai.user_narratives").fetchone()
    assert row is not None
    h2h = next(s for s in row[0]["es"] if s["key"] == "h2h")["sentences"]
    assert [s["text"] for s in h2h] == [s["text"] for s in long["es"]["h2h"][:2]], "the first two, as written"
    assert any("taken out (IA-264)" in p["why"] and "at most 2" in p["why"] for p in row[1]), row[1]


def test_a_chronicle_far_over_its_limits_is_refused_ia310(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    _, _, ids = match(db, world, seed)
    long = answer(ids)
    for lang in ("es", "en"):
        long[lang]["h2h"] = long[lang]["h2h"] * 5  # ten sentences where the facts allow two: more than one in three would go
    report = run(db, Model(long, copy.deepcopy(long)))
    assert report.counts["rejected"] == 1, report.counts
    why = [p["why"] for p in db.execute("SELECT rejected FROM ai.user_narratives").fetchone()[0]]  # type: ignore[index]
    assert any("at most 2" in w for w in why), why


def test_a_provider_failure_is_recorded_and_tried_again_at_the_next_run(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    first = run(db, Model(ProviderError("timeout", "the provider did not answer in 90 s")))
    assert first.counts["failed"] == 1
    assert scalar(db.execute("SELECT status FROM ai.user_narratives WHERE fixture_id = %s", (fid,))) == "failed"
    second = run(db, Model(answer(ids)))
    assert second.counts["ok"] == 1
    statuses = [r[0] for r in db.execute("SELECT status FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,))]
    assert statuses == ["failed", "ok"]


def test_nothing_is_spent_without_the_readers_budget_and_the_owner_hears_of_each_threshold_once(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    match(db, world, seed)
    zero = run(db, Model(), monthly="0")
    assert zero.counts["user_over_budget"] == 1 and count(db, "ai.user_narratives") == 0
    assert run(db, Model(), mode="off").status == "off"
    db.execute("INSERT INTO ai.user_usage (at, purpose, tier, provider, model, cost_usd, status) "
               "VALUES (%s, 'user_narrative', 'bulk', 'anthropic', %s, 30, 'ok')", (RUN_AT - timedelta(hours=1), MODEL))
    spent = run(db, Model(), monthly="30")
    assert spent.counts["user_over_budget"] == 1 and spent.alerts == [50, 70, 85, 95, 100]
    keys = [r[0] for r in db.execute("SELECT dedup_key FROM audit.notifications WHERE kind = 'ai_user_budget' ORDER BY id")]
    assert keys == [f"ai_user_budget:2026-10:{t}" for t in (50, 70, 85, 95, 100)]
    assert run(db, Model(), monthly="30").alerts == [], "each threshold once a month"
    assert count(db, "ai.user_narratives") == 0


def test_the_intelligence_budget_reads_the_same_with_and_without_the_readers_spend(db: psycopg.Connection[Any]) -> None:
    before = budget(db, at=RUN_AT, settings=SETTINGS).as_json()
    db.execute("INSERT INTO ai.user_usage (at, purpose, tier, provider, model, cost_usd, status) "
               "VALUES (%s, 'user_narrative', 'bulk', 'anthropic', %s, 25, 'ok')", (RUN_AT - timedelta(hours=2), MODEL))
    assert budget(db, at=RUN_AT, settings=SETTINGS).as_json() == before
    readers = user_budget.user_budget(db, at=RUN_AT, monthly=Decimal(30))
    assert readers.spent_today == Decimal(25) and readers.state == "EXHAUSTED", "1.5 times the day's pace is spent"


def test_a_run_writes_the_readers_tables_and_nothing_else(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    _, _, ids = match(db, world, seed)
    stats = ("SELECT relid::regclass::text, n_tup_ins + n_tup_upd + n_tup_del FROM pg_stat_xact_user_tables "
             "WHERE n_tup_ins + n_tup_upd + n_tup_del > 0")
    before = dict(db.execute(stats).fetchall())
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    after = dict(db.execute(stats).fetchall())
    changed = {t for t, n in after.items() if n != before.get(t, 0)}
    assert changed <= {"ai.user_narratives", "ai.user_usage", "ai.evidence_translations", "audit.notifications"}, changed
    assert {"ai.user_narratives", "ai.user_usage", "ai.evidence_translations"} <= changed


def test_the_job_records_its_run_in_the_ledger(migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading_service.NARRATIVE_SWITCH, "shadow")
    with psycopg.connect(migrated_database) as conn:
        report = un.run_job(conn, settings=SETTINGS)
        row = conn.execute("SELECT id, status, notes FROM raw.ingestion_runs WHERE job_type = 'user_narrative' "
                           "ORDER BY id DESC LIMIT 1").fetchone()
        assert row is not None and row[1] == "completed" and row[2].startswith(report.status)
        conn.execute("DELETE FROM raw.ingestion_runs WHERE id = %s", (row[0],))
        conn.commit()


def test_once_the_match_starts_the_pre_match_chronicle_is_kept_even_if_the_last_pre_match_story_changed(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-261: PrediGol's pre-match analysis never vanishes when the whistle goes. Before kick-off a chronicle of another story is
    never shown (the facts are); once the match is in play or over, the newest chronicle written before kick-off is shown again,
    labelled as kept, and a packet built after kick-off is never read."""
    fid, _, ids = match(db, world, seed)
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    first = narrative(db, monkeypatch, fid, mode="on")
    assert first is not None and first["kept_from_before_kickoff"] is False
    three = {"home": {"players": [*STORY["absences"]["home"]["players"], {"name": "Harry Maguire", "key": True,
                                                                         "type": "Missing Fixture", "reason": "Calf Injury"}]},
             "away": {"players": []}}
    newer_packet(db, fid, 8, absences=three)
    assert narrative(db, monkeypatch, fid, mode="on") is None, "before kick-off: never the chronicle of another story"
    for phase in ("live", "finished"):
        db.execute("UPDATE core.fixtures SET status_group = %s WHERE id = %s", (phase, fid))
        kept = narrative(db, monkeypatch, fid, mode="on")
        assert kept is not None and kept["kept_from_before_kickoff"] is True and kept["es"] == first["es"], phase
    assert narrative(db, monkeypatch, fid, mode="off") is None, "the owner's switch still decides"
    kickoff = scalar(db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))
    late = db.execute("SELECT content FROM ai.match_packets WHERE fixture_id = %s ORDER BY as_of DESC LIMIT 1", (fid,)).fetchone()
    assert late is not None
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) "
               "VALUES (%s, 'packet-v8', %s, %s, %s, %s, %s)",
               (fid, kickoff + timedelta(minutes=20), kickoff + timedelta(minutes=21), "f" * 64,
                Jsonb({**late[0], "absences": {"home": {"players": []}, "away": {"players": []}}}), ["stats"]))
    basis = reading_service.reading_basis(db, fid, at=kickoff + timedelta(hours=1))
    assert basis.data_at is not None and basis.data_at <= kickoff, "a packet built after kick-off is never the reading's"


def test_nothing_written_once_the_match_has_started_takes_the_place_of_the_chronicle_of_before_ia589(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-589 (UX, 24-dic-2026: «que la crónica no cambie después del saque»): 28 matches of ten days had one written while they were played, of their
    last story of before - paid for, and in the place of the one their readers had read. Such a match is not asked for again, and what was read stays."""
    fid, _, ids = match(db, world, seed)
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    first = narrative(db, monkeypatch, fid, mode="on")
    assert first is not None
    newer_packet(db, fid, 8, absences={"home": {"players": []}, "away": {"players": []}})
    kickoff = scalar(db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))
    story = reading_service.story_hash(db, reading_service.reading_basis(db, fid))
    names = [r[0] for r in db.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'ai' AND table_name = 'user_narratives' AND "
                                      "column_name NOT IN ('id', 'created_at', 'reading_hash') AND is_generated = 'NEVER'").fetchall()]
    db.execute(f"INSERT INTO ai.user_narratives ({', '.join(names)}, created_at, reading_hash) SELECT {', '.join(names)}, %s, %s FROM ai.user_narratives "
               "WHERE fixture_id = %s AND status = 'ok'", (kickoff + timedelta(minutes=30), story, fid))
    db.execute("UPDATE core.fixtures SET status_group = 'live' WHERE id = %s", (fid,))
    kept = narrative(db, monkeypatch, fid, mode="on")
    assert kept is not None and kept["written_at"] == first["written_at"] and kept["kept_from_before_kickoff"] is True and kept["refreshing"] is False
    # nobody is asked for the chronicle of a match under way whose reader has one; a match that had none still gets its own
    other, _, other_ids = match(db, world, seed, past=False)
    began = scalar(db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (other,)))
    model = Model(answer(other_ids))
    report = run(db, model, later=max(kickoff, began) + timedelta(minutes=5) - RUN_AT)
    assert len(model.asked) == 1 and report.counts["due"] == 1 and report.counts["ok"] == 1, report.counts


def test_a_chronicle_refused_on_one_sentence_twice_is_kept_without_it_and_paid_once_per_attempt_ia264(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    flawed = answer(ids)
    flawed["es"]["home"][4] = S("Es seguro que en casa suma 3 victorias y 1 empate en 4 partidos.", "P:dossier.teams.home")
    model = Model(copy.deepcopy(flawed), copy.deepcopy(flawed))
    report = run(db, model)
    assert len(model.asked) == 2 and report.counts["ok"] == 1, report.counts
    row = db.execute("SELECT status, content, rejected FROM ai.user_narratives WHERE fixture_id = %s", (fid,)).fetchone()
    assert row is not None and row[0] == "ok"
    home_es = next(s for s in row[1]["es"] if s["key"] == "home")["sentences"]
    home_en = next(s for s in row[1]["en"] if s["key"] == "home")["sentences"]
    assert len(home_es) == len(home_en) == 4 and all("seguro" not in s["text"] for s in home_es)
    assert any("taken out (IA-264)" in p["why"] for p in row[2]), "what was taken out stays on record"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and len(shown["es"][1]["sentences"]) == 4


def test_a_v3_answer_with_the_news_inside_es_and_en_is_asked_once_more_ia314(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-314: the most common wrong shape of 6-dic-2026 - the news list inside es and en - is refused by the chronicle's own model (the
    output guard is in shadow for the readers' chronicle). It is asked once more with the shape it must have, and that call is one more:
    two such answers in a row no longer lose the chronicle. IA-532: the second one is taken without the keys nobody reads - everything
    the contract asks for is in it - and no third call is paid for."""
    fid, _, ids = match(db, world, seed)
    good = answer(ids)
    wrong = copy.deepcopy(good)
    for lang in ("es", "en"):
        wrong[lang]["news"] = copy.deepcopy(good["news"])
    model = Model(wrong, wrong, good)
    report = run(db, model)
    assert report.counts["ok"] == 1, report.counts
    assert len(model.asked) == 2
    assert "Extra inputs" in model.asked[1].user and "three keys at the top" in model.asked[1].user
    assert model.asked[0].system == un.SYSTEM, "the prompt is the readers' own; only the retry tells the shape"
    row = db.execute("SELECT status, attempts FROM ai.user_narratives WHERE fixture_id = %s AND version = %s",
                     (fid, un.VERSION)).fetchone()
    assert row is not None and row[0] == "ok" and row[1] == 2


def test_a_v3_shape_refused_three_times_is_invalid_after_three_calls_ia314(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-314: the shape's retry is ONE call more, never a loop: three wrong shapes end as invalid_output after three calls."""
    _, _, ids = match(db, world, seed)
    wrong = answer(ids)
    del wrong["en"]["home"]  # a paragraph the contract asks for (a key too many is dropped: IA-532)
    model = Model(wrong, wrong, wrong)
    report = run(db, model)
    assert report.counts["invalid_output"] == 1 and len(model.asked) == 3, report.counts


def test_a_match_no_pass_has_analysed_is_narrated_four_hours_before_kick_off_ia335(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-335 (C-11): a match without a market is prepared but never analysed, so it never had a pass: four hours before kick-off its
    packet is enough. Further away it still waits for a pass."""
    near, _, ids = match(db, world, seed, kind=None, ko=RUN_AT + un.LATE - timedelta(minutes=30))
    match(db, world, seed, past=False, kind=None, ko=RUN_AT + un.LATE + timedelta(hours=5))
    report = run(db, Model(answer(ids)))
    assert report.counts["due"] == 1 and report.counts["ok"] == 1, report.counts
    assert db.execute("SELECT fixture_id FROM ai.user_narratives").fetchall() == [(near,)]


def wrong_meeting(ids: dict[str, int]) -> dict[str, Any]:
    """``answer`` with the 0-1 of twelve months ago told «como visitante» - it was played at Liverpool's ground (``MEETINGS``)."""
    out = answer(ids)
    out["es"]["h2h"][0] = S("Los últimos cruces fueron un 2-2 hace 6 meses y una victoria del Liverpool por 0-1 como visitante hace 12 "
                            "meses.", "P:h2h.meeting.1", "P:h2h.meeting.2")
    out["en"]["h2h"][0] = S("The last meetings were a 2-2 draw 6 months ago and a Liverpool win by 0-1 away 12 months ago.",
                            "P:h2h.meeting.1", "P:h2h.meeting.2")
    return out


def test_a_chronicle_shown_is_checked_again_and_kept_without_what_no_longer_stands_ia340(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-340: a chronicle written before a check existed is judged again at the job's next run: the same chronicle without the sentence
    that no longer stands, stored as a new row - no model is called, nothing is paid - and that is what the reader sees. The new row
    keeps the moment its chronicle was written and says which row it was made from. Judged once more, nothing changes."""
    fid, _, ids = match(db, world, seed)
    with monkeypatch.context() as before:  # as the checks were before IA-336
        before.setattr(un, "_meeting_problem", lambda *a, **k: None)
        assert run(db, Model(wrong_meeting(ids))).counts["ok"] == 1
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and "como visitante hace 12" in shown["es"][3]["sentences"][0]["text"]
    written_at = shown["written_at"]
    spent = count(db, "ai.user_usage")
    turn = timedelta(minutes=10)
    again = run(db, Model(), later=turn)  # a model with no answer: asking it would fail the match
    assert again.counts["rechecked"] == 1 and again.counts["errors"] == 0 and again.cost_usd == 0, again.counts
    rows = db.execute("SELECT status, model, cost_usd, array_length(usage_ids, 1), rejected, content, created_at, id, input_hash, "
                      "packet_id, data_at FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [(r[0], r[1]) for r in rows] == [("ok", MODEL), ("ok", "recheck")] and rows[1][2] == 0 and rows[1][3] is None
    assert any("tells a meeting away for Liverpool" in p["why"] for p in rows[1][4]), rows[1][4]
    assert rows[1][6] == rows[0][6] and rows[1][8:] == rows[0][8:], "the moment, the input, the packet and the data of the chronicle it is"
    assert rows[1][5]["rechecked"] == {"of": rows[0][7], "at": (RUN_AT + turn).isoformat()}, "and the trace of what it was made from"
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    shown = narrative(db, monkeypatch, fid, mode="on")
    # (its risks: the one of the model that no paragraph had told - IA-589 - and what is not known of the match, which the code says - IA-533; the
    # test's packet lacks the statistics)
    assert shown is not None and [len(s["sentences"]) for s in shown["es"]] == [3, 5, 4, 1, 2], "the same chronicle without it"
    assert shown["es"][3]["sentences"][0]["text"].startswith("En el balance de 8 cruces")
    assert [len(s["sentences"]) for s in shown["en"]] == [3, 5, 4, 1, 2]
    assert shown["written_at"] == written_at, "written when it was written"
    third = run(db, Model(), later=2 * turn)
    assert third.counts == {"due": 0}, "nothing more to change, and the two-hour wait of the next call is still the chronicle's own"
    late = run(db, Model(), later=un.RECHECK_AFTER + turn)
    assert late.counts == {"due": 1, "already_answered": 1}, late.counts
    assert count(db, "ai.user_narratives") == 2


def test_a_chronicle_whose_model_told_the_table_gets_the_table_of_the_code_at_the_next_run_ia351(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-351, the deploy: a chronicle written while the MODEL told the table is judged again at the job's next run - its sentence of the
    table goes, in both languages, and the code's own stand in the lead. No model is called, nothing is paid, and the story is the same
    story: the reader keeps a chronicle all along."""
    fid, _, ids = match(db, world, seed)
    old = answer(ids)
    old["es"]["summary"].append(S("El Manchester United se juega las plazas europeas y el Liverpool, el título.", "P:stakes.home", "P:stakes.away"))
    old["en"]["summary"].append(S("Manchester United play for the European places and Liverpool for the title.", "P:stakes.home", "P:stakes.away"))
    with monkeypatch.context() as before:  # as the readers' chronicle was until IA-351: its model was sent the table and told it
        before.setattr(un, "TABLE_VERSIONS", frozenset())
        model = Model(old)
        assert run(db, model).counts["ok"] == 1
        assert "stakes_zone" in model.asked[0].user
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [x["text"] for x in shown["es"][0]["sentences"]] == [
        "Partido de la Premier League, fecha 9: el Manchester United recibe al Liverpool.",
        "El Manchester United se juega las plazas europeas y el Liverpool, el título."]
    spent = count(db, "ai.user_usage")
    again = run(db, Model(), later=timedelta(minutes=10))  # a model with no answer: asking it would fail the match
    assert again.counts["rechecked"] == 1 and again.counts["errors"] == 0 and again.cost_usd == 0, again.counts
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    rows = db.execute("SELECT model, rejected, content, reading_hash, input_hash FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id",
                      (fid,)).fetchall()
    assert [r[0] for r in rows] == [MODEL, "recheck"] and rows[1][3:] == rows[0][3:], "the same story and the same input"
    assert sum("cites the table, which PrediGol writes itself" in p["why"] for p in rows[1][1]) == 2, rows[1][1]
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [x["text"] for x in shown["es"][0]["sentences"]] == [
        "Partido de la Premier League, fecha 9: el Manchester United recibe al Liverpool.",
        "Manchester United es 4.º, en plazas internacionales.", "Liverpool es líder de la tabla."]
    assert [x["text"] for x in shown["en"][0]["sentences"]][1:] == ["Manchester United is 4th, in the international places.",
                                                                  "Liverpool leads the table."]
    assert [len(x["sentences"]) for x in shown["es"][1:]] == [5, 4, 2, 2], "the rest as it was written (the risks end with the code's own: IA-533)"
    assert run(db, Model(), later=timedelta(minutes=20)).counts == {"due": 0}, "judged again, nothing more to change"


MOVED: dict[str, Any] = {
    "home": {"rank": 5, "zone": None, "gap_up": 1, "zone_above": "europe", "gap_down": 9, "zone_below": "relegation",
             "pressure": "europe"},
    "away": STORY["stakes"]["away"]}
"""The table after another match of the league: Manchester United fall out of the international places, one point off them."""


def test_a_change_of_the_table_alone_does_not_write_the_chronicle_again_ia353(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-353: a result of another match moves a side's place in the table. The story is another story, so the chronicle of the one
    before it is no longer shown - and, until now, the model was asked for it again two hours after it wrote it at the soonest. The
    model is not sent the table (IA-351): what it would be sent is what it was sent. At the job's next run its chronicle is judged
    again against the story of now and stored as that story's, with the table of now in the lead. No model is called, nothing is paid,
    it is no call of the day, and a reader has a chronicle again within one run."""
    fid, first_packet, ids = match(db, world, seed)
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    before = narrative(db, monkeypatch, fid, mode="on")
    assert before is not None and [x["text"] for x in before["es"][0]["sentences"]][1:] == [
        "Manchester United es 4.º, en plazas internacionales.", "Liverpool es líder de la tabla."]
    spent = count(db, "ai.user_usage")
    newer_packet(db, fid, 10, stakes=MOVED)
    assert narrative(db, monkeypatch, fid, mode="on") is None, "another story: never the chronicle of the one before it as it was"
    turn = timedelta(minutes=10)
    again = run(db, Model(), later=turn)  # a model with no answer: asking it would fail the match
    assert again.counts == {"carried": 1, "due": 0} and again.cost_usd == 0, again.counts
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    rows = db.execute("SELECT id, model, cost_usd, content, reading_hash, input_hash, created_at, packet_id, data_at, status "
                      "FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [(r[9], r[1]) for r in rows] == [("ok", MODEL), ("ok", "recheck")] and rows[1][2] == 0
    assert rows[1][4] != rows[0][4] and rows[1][5] != rows[0][5], "the row of the new story, answered for its own input"
    assert rows[1][6] == RUN_AT + turn and rows[1][7] != first_packet and rows[1][8] == AT + timedelta(minutes=10), \
        "made now, from the packet and the data of now"
    assert rows[1][3]["carried"] == {"of": rows[0][0], "at": (RUN_AT + turn).isoformat()}
    assert rows[1][3]["told"] == rows[0][3]["told"] and len(rows[0][3]["told"]) == 64, "what the model was sent, the same for both"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [x["text"] for x in shown["es"][0]["sentences"]] == [
        "Partido de la Premier League, fecha 9: el Manchester United recibe al Liverpool.",
        "Manchester United es 5.º en la tabla, a 1 punto de las plazas internacionales.", "Liverpool es líder de la tabla."]
    assert [x["text"] for x in shown["en"][0]["sentences"]][1:] == [
        "Manchester United is 5th in the table, 1 point off the international places.", "Liverpool leads the table."]
    assert [s["sentences"] for s in shown["es"][1:]] == [s["sentences"] for s in before["es"][1:]], "the model's own, word for word"
    assert shown["sources"] == before["sources"]
    # nothing more to do: judged again it stands, and its input is answered - when the match's turn comes, no call
    assert run(db, Model(), later=2 * turn).counts == {"due": 0}
    late = run(db, Model(), later=un.RECHECK_AFTER + turn)
    assert late.counts == {"due": 1, "already_answered": 1}, late.counts
    # the table moves back: the first chronicle is the chronicle of that story again, as it was written
    newer_packet(db, fid, 15, stakes=STORY["stakes"])
    back = narrative(db, monkeypatch, fid, mode="on")
    assert back is not None and back["es"] == before["es"]
    assert count(db, "ai.user_narratives") == 2


def test_a_chronicle_is_carried_only_when_its_model_would_be_sent_the_same_ia353(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-353: … and never across anything else. A new absence beside the new table is a story the model has not been told: its
    chronicle is not carried, the reader keeps the facts and the model writes it at the match's turn, as before. A match at its turn
    whose table alone changed is carried there too, whatever the day's calls and the budget; and a chronicle today's checks cannot
    keep is not carried."""
    fid, _, ids = match(db, world, seed)
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    three = {"home": {"players": [*STORY["absences"]["home"]["players"], {"name": "Harry Maguire", "key": True,
                                                                         "type": "Missing Fixture", "reason": "Calf Injury"}]},
             "away": {"players": []}}
    newer_packet(db, fid, 10, stakes=MOVED, absences=three)
    turn = timedelta(minutes=10)
    assert run(db, Model(), later=turn).counts == {"due": 0}, "not carried; and no call within two hours of the last one"
    assert narrative(db, monkeypatch, fid, mode="on") is None
    # the absence is gone again and the table stays moved: what the model would be sent is what it was sent
    newer_packet(db, fid, 13, stakes=MOVED, absences=STORY["absences"])
    today = datetime.combine(RUN_AT.date(), datetime.min.time(), tzinfo=RUN_AT.tzinfo)
    with monkeypatch.context() as spent_day:  # the day's calls spent and no money: a carried chronicle needs neither
        spent_day.setattr(un, "MAX_PER_DAY", 0)
        got = un._one(db, SETTINGS, fid, at=RUN_AT + turn, cap=Decimal("0"), today=today, ledger=None, transport=None,
                      provider=(Model(), MODEL))
    assert got == "carried"
    assert un._one(db, SETTINGS, fid, at=RUN_AT + turn, cap=Decimal("30"), today=today, ledger=None, transport=None,
                   provider=(Model(), MODEL)) == "already_answered"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["es"][0]["sentences"][1]["text"].startswith("Manchester United es 5.º en la tabla")
    # a chronicle the checks of today cannot keep is not carried: it is the model's to write again
    inp = un.build_input(db, fid, at=RUN_AT + turn)
    assert not isinstance(inp, str)
    with monkeypatch.context() as stricter:
        stricter.setattr(un, "rechecked", lambda content, inp, spec=None: ("withdrawn", None))
        assert un.carry(db, inp, at=RUN_AT + turn) is None
    assert un.carry(db, replace(inp, version="user-narrative-table-by-model"), at=RUN_AT + turn) is None, \
        "a model that tells the table itself (no version since IA-355)"
    # … and a carry that fails is never in the way of the call: the match is written as before
    newer_packet(db, fid, 14, stakes=STORY["stakes"], absences=three)

    def broken(*a: Any, **k: Any) -> str | None:
        raise RuntimeError("no carry today")

    with monkeypatch.context() as failing:
        failing.setattr(un, "carry", broken)
        model = Model(answer(ids))
        report = run(db, model, later=un.RECHECK_AFTER + turn)
    assert len(model.asked) >= 1 and report.counts["errors"] == 0, report.counts
    assert report.counts["ok"] + report.counts["rejected"] == 1, "asked as before (the answer tells two absences of three: kept or refused)"


def test_the_day_the_position_became_a_fact_the_chronicles_shown_are_kept_ia352(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-352, the deploy: each side's position is a new fact of the story, so the story of every match of a table changed at once and
    no chronicle already written is the chronicle of the new one. A chronicle written before - its model was sent the table and told it,
    and its row does not say what it was sent - is the chronicle of this story but for the positions, which no model is sent: at the
    job's next run it is judged again and stored as the new story's, its sentence of the table gone and the code's own in the lead. No
    model is called, nothing is paid. From then on its row says what its model was sent, and the table carries it (IA-353)."""
    fid, _, ids = match(db, world, seed)
    old = answer(ids)
    old["es"]["summary"].append(S("El Manchester United se juega las plazas europeas y el Liverpool, el título.", "P:stakes.home", "P:stakes.away"))
    old["en"]["summary"].append(S("Manchester United play for the European places and Liverpool for the title.", "P:stakes.home", "P:stakes.away"))
    with monkeypatch.context() as before:  # as it was until this batch: the model told the table, and the story had no position
        before.setattr(un, "TABLE_VERSIONS", frozenset())
        before.setattr(story_service, "rank_facts", lambda content: [])
        before.setattr(story_service, "gap_facts", lambda content, news, facts: [])  # … nor what PrediGol does not have of the match (IA-533)
        assert run(db, Model(old)).counts["ok"] == 1
        was = narrative(db, monkeypatch, fid, mode="on")
        assert was is not None and len(was["es"][0]["sentences"]) == 2
    assert narrative(db, monkeypatch, fid, mode="on") is None, "the story has the positions now: another story"
    spent = count(db, "ai.user_usage")
    turn = timedelta(minutes=10)
    again = run(db, Model(), later=turn)  # a model with no answer: asking it would fail the match
    assert again.counts == {"carried": 1, "due": 0} and again.cost_usd == 0, again.counts
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    rows = db.execute("SELECT id, model, content, reading_hash, input_hash, rejected FROM ai.user_narratives WHERE fixture_id = %s "
                      "ORDER BY id", (fid,)).fetchall()
    assert [r[1] for r in rows] == [MODEL, "recheck"] and rows[1][3] != rows[0][3] and rows[1][4] != rows[0][4]
    assert "told" not in rows[0][2] and len(rows[1][2]["told"]) == 64, "the row of before did not say what its model was sent"
    assert rows[1][2]["carried"] == {"of": rows[0][0], "at": (RUN_AT + turn).isoformat()}
    assert sum("cites the table, which PrediGol writes itself" in p["why"] for p in rows[1][5]) == 2, rows[1][5]
    inp = un.build_input(db, fid, at=RUN_AT + turn)
    assert not isinstance(inp, str) and rows[0][3] == inp.story_unranked != inp.story_hash == rows[1][3]
    assert {f.code for f in inp.facts} >= {story_service.RANK_CODE, "stakes_zone"}
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [x["text"] for x in shown["es"][0]["sentences"]] == [
        "Partido de la Premier League, fecha 9: el Manchester United recibe al Liverpool.",
        "Manchester United es 4.º, en plazas internacionales.", "Liverpool es líder de la tabla."]
    assert [s["sentences"] for s in shown["es"][1:-1]] == [s["sentences"] for s in was["es"][1:-1]], "the rest as it was written"
    assert shown["es"][-1]["sentences"][:-1] == was["es"][-1]["sentences"], "… the risks too, and after them what is not known (IA-533)"
    assert shown["es"][-1]["sentences"][-1]["text"] == "De este partido PrediGol no tiene estadísticas de juego de sus últimos partidos."
    assert run(db, Model(), later=2 * turn).counts == {"due": 0}, "judged again, nothing more to change"
    # the table moves: the chronicle is carried by what its model was sent, with the position of a side in no zone
    newer_packet(db, fid, 10, stakes=MOVED)
    assert run(db, Model(), later=3 * turn).counts == {"carried": 1, "due": 0}
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [x["text"] for x in shown["es"][0]["sentences"]][1:] == [
        "Manchester United es 5.º en la tabla, a 1 punto de las plazas internacionales.", "Liverpool es líder de la tabla."]
    assert shown["es"][0]["sentences"][1]["refs"] == ["P:stakes.home.rank", "P:stakes.home"]
    assert count(db, "ai.user_narratives") == 3 and count(db, "ai.user_usage") == spent


def test_the_day_what_is_not_known_became_a_fact_the_chronicles_shown_are_kept_ia533(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-533, the deploy: what PrediGol does not have of a match is a new fact of its story, so the story of nearly every match changed
    at once. No model is sent it: at the job's next run the chronicle a reader was shown is this story's own (IA-353) - the same sentences,
    and at the end of its risks what is not known, which the code says. No model is called, nothing is paid; judged again, it stands."""
    fid, _, ids = match(db, world, seed)
    with monkeypatch.context() as before:  # as it was until this batch: a story that said nothing of what it lacks
        before.setattr(story_service, "gap_facts", lambda content, news, facts: [])
        assert run(db, Model(answer(ids))).counts["ok"] == 1
        was = narrative(db, monkeypatch, fid, mode="on")
        assert was is not None and [len(s["sentences"]) for s in was["es"]] == [3, 5, 4, 2, 1]
    assert narrative(db, monkeypatch, fid, mode="on") is None, "the story says what it lacks now: another story"
    spent, turn = count(db, "ai.user_usage"), timedelta(minutes=10)
    again = run(db, Model(), later=turn)  # a model with no answer: asking it would fail the match
    assert again.counts == {"carried": 1, "due": 0} and again.cost_usd == 0, again.counts
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None
    for lang, said in (("es", "De este partido PrediGol no tiene estadísticas de juego de sus últimos partidos."),
                       ("en", "For this match PrediGol has no match statistics of their latest matches.")):
        assert [s["sentences"] for s in shown[lang][:-1]] == [s["sentences"] for s in was[lang][:-1]], "every paragraph as it was written"
        assert shown[lang][-1]["key"] == "risks" and shown[lang][-1]["sentences"][:-1] == was[lang][-1]["sentences"]
        assert shown[lang][-1]["sentences"][-1] == {"text": said, "refs": ["P:missing"]}
    rows = db.execute("SELECT model, content FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [r[0] for r in rows] == [MODEL, "recheck"] and rows[1][1]["es"][-1]["sentences"][-1]["by"] == un.BY_CODE
    assert run(db, Model(), later=2 * turn).counts == {"due": 0}, "judged again, nothing more to change"
    # … and when the packet lacks nothing any more, the sentence goes with the story it was of: the chronicle first written is this
    # story's own, and it is the one shown
    content = db.execute("SELECT content FROM ai.match_packets WHERE fixture_id = %s ORDER BY as_of DESC, id DESC LIMIT 1", (fid,)).fetchone()
    assert content is not None
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) "
               "VALUES (%s, 'packet-v8', %s, %s, %s, %s, %s)",
               (fid, AT + timedelta(minutes=12), AT + timedelta(minutes=13), "d" * 64, Jsonb(content[0]), []))
    assert run(db, Model(), later=3 * turn).counts == {"due": 0}
    whole = narrative(db, monkeypatch, fid, mode="on")
    assert whole is not None and [s["sentences"] for s in whole["es"]] == [s["sentences"] for s in was["es"]], "nothing missing, nothing said"
    assert count(db, "ai.user_usage") == spent and count(db, "ai.user_narratives") == 2


def test_a_competition_the_provider_gives_no_absences_of_has_no_report_ia533(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """IA-533: the provider says, season by season, whether it reports absences in a competition (``raw.league_coverage``). Where it says
    it does not, a report that lists nobody is no report - the story says PrediGol has none; while the flag is not known, or it does
    give them and lists nobody, nothing is claimed."""
    fid, _, _ = match(db, world, seed)
    newer_packet(db, fid, 5, absences={"checked": True, "home": {"players": []}, "away": {"players": []}})

    def gaps() -> list[str]:
        inp = un.build_input(db, fid, at=RUN_AT)
        assert not isinstance(inp, str)
        return next((list(f.params["gaps"]) for f in inp.facts if f.code == story_service.GAPS_CODE), [])

    assert gaps() == ["stats"], "not known whether the provider gives them here: only what the packet says it lacks"
    league, season = db.execute("SELECT c.provider_league_id, cs.season FROM core.competition_seasons cs "
                                "JOIN core.competitions c ON c.id = cs.competition_id WHERE cs.id = %s", (seed.season_id,)).fetchone() or (None, None)
    db.execute("INSERT INTO raw.league_coverage (provider_league_id, season, league_name, injuries, payload_hash, observed_at) "
               "VALUES (%s, %s, 'a league', false, %s, %s)", (league, season, seed.payload_hash, AT))
    assert gaps() == ["absences", "stats"], "the provider gives none in this competition"
    db.execute("UPDATE raw.league_coverage SET injuries = true WHERE provider_league_id = %s AND season = %s", (league, season))
    assert gaps() == ["stats"], "it gives them, it was asked and it lists nobody"


def test_the_markets_to_watch_are_a_paragraph_only_with_their_switch_ia535(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-535, IA-538: in how many of each side's last matches a market went one way, and what is usual in the match's competition,
    are facts of the story no model is sent; with ``FBI_NARRATIVE_MARKETS`` off the chronicle is the one of before. On, the chronicle a
    reader was shown is judged again at the job's next run and gains the paragraph, before the risks, with no call; the API serves it.
    IA-539: told as an argument - each count with its reading, what followed with what it is worth."""
    fid, _, ids = match(db, world, seed)
    row = db.execute("SELECT content->'dossier' FROM ai.match_packets WHERE fixture_id = %s ORDER BY as_of DESC, id DESC LIMIT 1", (fid,)).fetchone()
    assert row is not None
    teams = {side: {**row[0]["teams"][side], "all": {**row[0]["teams"][side]["all"], "n": 10, "over_2_5": 8 if side == "home" else 7,
                                                     "btts": 5}} for side in ("home", "away")}
    newer_packet(db, fid, 4, dossier={**row[0], "teams": teams})
    before = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(before, str) and not [f for f in before.facts if f.ref.startswith("P:markets")], \
        "a packet built before it said what is usual in its competition: nothing of the markets until the next one"
    newer_packet(db, fid, 5, dossier={**row[0], "teams": teams},
                 market_form={"v": market_form.VERSION, "days": 365, "league": {"n": 310, "over_2_5": 177, "btts": 155}})
    counted = market_patterns.load().model_copy(update={"measured_on": (AT - timedelta(days=30)).date()})  # counted a month before
    monkeypatch.setattr(market_patterns, "load", lambda path=market_patterns.PATTERNS_FILE: counted)
    monkeypatch.delenv(reading_service.MARKETS_SWITCH, raising=False)
    inp = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(inp, str)
    assert [(f.ref, f.params.get("way"), f.params["home"], f.params["away"], f.params["level"]) for f in inp.facts
            if f.code == story_service.MARKET_CODE] == [("P:markets.goals", "many", 8, 7, 55), ("P:markets.btts", None, 5, 5, 50)], \
        "facts of the story, whatever the switch says"
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    off = narrative(db, monkeypatch, fid, mode="on")
    assert off is not None and [s["key"] for s in off["es"]] == ["summary", "home", "away", "h2h", "risks"], "off: the chronicle of before"
    spent, turn = count(db, "ai.user_usage"), timedelta(minutes=10)
    assert run(db, Model(), later=turn).counts == {"due": 0}, "… and nothing to judge again"

    monkeypatch.setenv(reading_service.MARKETS_SWITCH, "on")
    again = run(db, Model(), later=2 * turn)  # a model with no answer: asking it would fail the match
    assert again.counts["rechecked"] == 1 and again.counts["errors"] == 0 and again.cost_usd == 0, again.counts
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [s["key"] for s in shown["es"]] == ["summary", "home", "away", "h2h", "markets", "risks"]
    assert [s["key"] for s in shown["en"]] == [s["key"] for s in shown["es"]]
    texts = [x["text"] for x in shown["es"][4]["sentences"]]
    opening, _, counts = texts[0].partition(": ")  # IA-539: how it opens and what it calls a match go by the match (``un._variant``)
    assert opening in un._MARKET_LEAD[("goals", "many")][0]
    assert counts.replace(" compromisos ", " partidos ").replace(" encuentros ", " partidos ") == (
        "hubo más de 2,5 goles en 8 de los últimos 10 partidos de Manchester United y en 7 de los últimos 10 de Liverpool, por encima de lo "
        "habitual en su competición (57 de cada 100 en el último año).")
    assert texts[1:] == [
        "En competiciones donde eso es igual de frecuente, cuando dos equipos llegaron así hubo más de 2,5 goles en 62 de cada 100 partidos "
        "(1.878 desde julio de 2024), por 57 en general: el antecedente acompaña, pero no decide el partido.",
        "En el ambos marcan no hay un patrón claro: marcaron los dos equipos en 5 de los 10 de Manchester United y en 5 de los 10 de "
        "Liverpool (en su competición, 50 de cada 100).",
        "Son partidos ya jugados, a 90 minutos: una guía para mirar el partido, no un pronóstico ni un juicio sobre la cuota."]
    assert [x["refs"] for x in shown["es"][4]["sentences"]] == [["P:markets.goals"], ["P:markets.goals"], ["P:markets.btts"],
                                                               ["P:markets.goals", "P:markets.btts"]]
    assert [s["sentences"] for s in shown["es"] if s["key"] != "markets"] == [s["sentences"] for s in off["es"]], "nothing else moves"
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    assert run(db, Model(), later=3 * turn).counts == {"due": 0}, "judged again, it stands"
    # a paragraph this version of the contract had no key for would be left out, and the rest shown (never the whole chronicle hidden)
    newest = db.execute("SELECT id, content FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id DESC LIMIT 1", (fid,)).fetchone()
    assert newest is not None
    odd = {**newest[1], "es": [*newest[1]["es"], {"key": "of_tomorrow", "sentences": []}]}
    db.execute("ALTER TABLE ai.user_narratives DISABLE TRIGGER USER")  # the table is append-only: the row is changed for this test alone
    db.execute("UPDATE ai.user_narratives SET content = %s WHERE id = %s", (Jsonb(odd), newest[0]))
    db.execute("ALTER TABLE ai.user_narratives ENABLE TRIGGER USER")
    kept = narrative(db, monkeypatch, fid, mode="on")
    assert kept is not None and [s["key"] for s in kept["es"]] == ["summary", "home", "away", "h2h", "markets", "risks"]


def test_a_chronicle_closes_with_what_may_be_expected_only_with_its_switch_ia546(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-546: the calibrated forecast a reader sees on the page is no fact of the story and no model is sent it; with
    ``FBI_NARRATIVE_OUTLOOK`` off the chronicle is the one of before. On, the chronicle a reader was shown is judged again at the job's
    next run and gains the paragraph, before the risks, with no call; a forecast that moves is told again, with no call either; a
    forecast that is not calibrated is not told at all."""
    from tests.integration.test_match_forecast import SHEET

    fid, _, ids = match(db, world, seed)
    monkeypatch.delenv(reading_service.OUTLOOK_SWITCH, raising=False)
    monkeypatch.delenv(reading_service.MARKETS_SWITCH, raising=False)
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "1")
    plain = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(plain, str) and plain.forecast == (), "the model's own numbers, not calibrated: a reader is not shown them (IA-394)"
    for (market, line), probs in SHEET.items():  # a champion calibrator that leaves the figures as they are, and the market's price
        world.champion(market, "dixon_coles", "logit2", {"a": 0.0, "b": 0.5, "c": 0.5})
        world.consensus(fid, market, line, probs, as_of=AT - timedelta(minutes=40))
    world.write(fid, AT + timedelta(minutes=5))
    inp = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(inp, str)
    assert [(x.market, x.outcome, round(x.probability, 2), x.line) for x in inp.forecast] == [
        ("1X2", "home", 0.5, None), ("OU", "over", 0.62, 2.5), ("BTTS", "yes", 0.57, None)]
    assert inp.hash == plain.hash and inp.told == plain.told, "no part of the chronicle's identity, nothing a model is sent"
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    off = narrative(db, monkeypatch, fid, mode="on")
    assert off is not None and [s["key"] for s in off["es"]] == ["summary", "home", "away", "h2h", "risks"], "off: the chronicle of before"
    spent, turn = count(db, "ai.user_usage"), timedelta(minutes=10)
    assert run(db, Model(), later=turn).counts == {"due": 0}

    monkeypatch.setenv(reading_service.OUTLOOK_SWITCH, "on")
    again = run(db, Model(), later=2 * turn)  # a model with no answer: asking it would fail the match
    assert again.counts["rechecked"] == 1 and again.counts["errors"] == 0 and again.cost_usd == 0, again.counts
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and [s["key"] for s in shown["es"]] == ["summary", "home", "away", "h2h", "outlook", "risks"]
    assert [s["key"] for s in shown["en"]] == [s["key"] for s in shown["es"]]
    closing = shown["es"][4]["sentences"]
    texts = [x["text"] for x in closing]
    assert any(texts[0] == es.format(what="la victoria de Manchester United", times="unas 5 de cada 10 veces")
               for es, _ in un._OUTLOOK_RESULT["lean"]), texts[0]
    assert any(texts[1] == es.format(kind="un partido con goles", what="se superan los 2,5 goles", times="algo más de 6 de cada 10 veces")
               for es, _ in un._OUTLOOK_GOALS["clear"]), texts[1]
    assert any(texts[2] == es.format(what="que marquen los dos equipos", times="casi 6 de cada 10 veces") for es, _ in un._OUTLOOK_BOTH["lean"])
    assert texts[3] in [es for es, _ in un.OUTLOOK_NOT_SURE] and len(texts) == 4
    assert [x["refs"] for x in closing] == [["P:forecast.1X2"], ["P:forecast.OU"], ["P:forecast.BTTS"],
                                           ["P:forecast.1X2", "P:forecast.BTTS", "P:forecast.OU"]]
    assert [s["sentences"] for s in shown["es"] if s["key"] != "outlook"] == [s["sentences"] for s in off["es"]], "nothing else moves"
    assert count(db, "ai.user_usage") == spent, "no call, nothing paid"
    assert run(db, Model(), later=3 * turn).counts == {"due": 0}, "judged again, it stands"

    # the forecast moves (the goals model now sees few goals): the same chronicle is told again, with no call
    for model in ("poisson", "dixon_coles"):
        world.predict_all(fid, model, shift=-0.25, only=("OU",), cutoff=AT + timedelta(minutes=50))
    world.consensus(fid, "OU", "2.5", {"Over": 0.37, "Under": 0.63}, as_of=AT + timedelta(minutes=55))
    world.write(fid, AT + timedelta(minutes=58))
    moved = run(db, Model(), later=4 * turn)
    assert moved.counts["rechecked"] == 1 and moved.cost_usd == 0 and count(db, "ai.user_usage") == spent, moved.counts
    after = narrative(db, monkeypatch, fid, mode="on")
    assert after is not None
    goals = after["es"][4]["sentences"][1]["text"]
    assert "un partido de pocos goles" in goals and "no se superan los 2,5 goles" in goals, goals
    memo: dict[int, tuple[int, int, str]] = {}
    assert un.recheck_shown(db, at=RUN_AT + 5 * turn, memo=memo) == {} and memo[fid][2] != "", "found standing, with its forecast's moment"
    assert un.recheck_shown(db, at=RUN_AT + 5 * turn, memo=memo) == {}
    monkeypatch.delenv(reading_service.OUTLOOK_SWITCH)
    assert un.recheck_shown(db, at=RUN_AT + 5 * turn, memo={})["rechecked"] == 1, "off again: the paragraph goes at the next look"
    gone = narrative(db, monkeypatch, fid, mode="on")
    assert gone is not None and [s["key"] for s in gone["es"]] == ["summary", "home", "away", "h2h", "risks"]


def test_the_voice_writes_the_chronicle_of_before_again_once_and_judges_its_own_as_what_it_is_ia540(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-540: with ``FBI_NARRATIVE_VOICE`` on, a match whose chronicle was written as before is written again at its turn, once, with
    the voice's instruction and the voice's input (three results a side, a side's goals as totals, no expected goals); its row says it
    was written in the voice, and from then on it is judged again as what it is - the chances the code tells of each side included."""
    import json

    fid, _, ids = match(db, world, seed)
    row = db.execute("SELECT content->'dossier', content->'stats' FROM ai.match_packets WHERE fixture_id = %s ORDER BY as_of DESC, id DESC "
                     "LIMIT 1", (fid,)).fetchone()
    assert row is not None
    teams = {side: {**row[0]["teams"][side], "all": {**row[0]["teams"][side]["all"], "xg_for": 1.73 if side == "home" else 1.4,
                                                     "xg_against": 1.23 if side == "home" else 1.5}} for side in ("home", "away")}
    newer_packet(db, fid, 4, dossier={**row[0], "teams": teams}, stats={side: {"n": 10, "n_xg": 10} for side in ("home", "away")})
    monkeypatch.delenv(reading_service.VOICE_SWITCH, raising=False)
    monkeypatch.delenv(reading_service.MARKETS_SWITCH, raising=False)
    plain = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(plain, str) and {f.params["side"] for f in plain.facts if f.code == "xg"} == {"home", "away"}
    first = Model(answer(ids))
    assert run(db, first).counts["ok"] == 1 and first.asked[0].system == un.SYSTEM
    before = narrative(db, monkeypatch, fid, mode="on")
    assert before is not None and "genera más de lo que concede" not in str(before)
    stored = db.execute("SELECT content FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id DESC LIMIT 1", (fid,)).fetchone()
    assert stored is not None and un.VOICE_MARK not in stored[0]

    monkeypatch.setenv(reading_service.VOICE_SWITCH, "on")
    assert run(db, Model(), later=timedelta(minutes=10)).counts == {"due": 0}, "not its turn yet: the chronicle of before is shown"
    turn = un.RECHECK_AFTER + timedelta(minutes=1)
    model = Model(answer(ids))
    report = run(db, model, later=turn)
    assert report.counts["ok"] == 1 and report.counts["errors"] == 0 and len(model.asked) == 1, report.counts
    asked = model.asked[0]
    assert asked.system == un.SYSTEM_VOICE and "WORDS OF FOOTBALL" in asked.system
    sent = json.loads(asked.user)
    codes = [f["code"] for f in sent["facts"]]
    assert "xg" not in codes and sent["limits"]["summary"] == 1
    assert max(int(f["ref"].rsplit(".", 1)[1]) for f in sent["facts"] if f["code"] == "result") <= un.VOICE_RESULTS
    intro = next(f for f in sent["facts"] if f["code"] == "match_intro")
    assert intro["params"]["lead_opening"] == un._VOICE_OPENINGS[fid % 3]
    form = next(f for f in sent["facts"] if f["code"] == "form")
    assert "ppg" not in form["params"]
    newest = db.execute("SELECT content, reading_hash FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id DESC LIMIT 1", (fid,)).fetchone()
    assert newest is not None and newest[0][un.VOICE_MARK] == un.VOICE and newest[1] == plain.story_hash, "the same story, told in the voice"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None
    home = next(sec for sec in shown["es"] if sec["key"] == "home")
    assert any(x["text"].startswith("Manchester United genera más de lo que concede: crea ocasiones para 1,73 goles por partido")
               for x in home["sentences"]), "what the side creates and allows, told by the code in plain words"
    away = next(sec for sec in shown["en"] if sec["key"] == "away")
    assert any(x["text"].startswith("Liverpool create and allow about the same") for x in away["sentences"])

    spent = count(db, "ai.user_usage")
    assert run(db, Model(), later=turn + timedelta(minutes=10)).counts == {"due": 0}, "judged again as the voice's: it stands"
    assert run(db, Model(), later=2 * turn).counts == {"due": 1, "already_answered": 1}, "never written twice for the same input"
    assert count(db, "ai.user_usage") == spent
    monkeypatch.delenv(reading_service.VOICE_SWITCH)
    off = run(db, Model(), later=3 * turn)
    assert off.counts == {"due": 1, "already_answered": 1}, "off again: the input of before was answered, and nothing is paid"
    still = narrative(db, monkeypatch, fid, mode="on")
    assert still is not None and still["es"] == shown["es"], "… and the voice's chronicle of this story stays, judged as what it is"


def test_a_chronicle_of_before_the_positions_is_carried_only_as_the_one_a_reader_was_shown_ia352(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-352: … only the chronicle that was SHOWN for the story without the positions: one the checks had taken back is not brought
    back, and a story that differs in anything else is written again."""
    fid, _, ids = match(db, world, seed)
    with monkeypatch.context() as before:  # a row of before this batch: no position in its story, and it does not say what was sent
        before.setattr(un, "TABLE_VERSIONS", frozenset())
        before.setattr(story_service, "rank_facts", lambda content: [])
        before.setattr(story_service, "gap_facts", lambda content, news, facts: [])  # IA-533: nor what is not known of the match
        assert run(db, Model(answer(ids))).counts["ok"] == 1
        legacy = un.build_input(db, fid, at=RUN_AT)
        assert not isinstance(legacy, str) and legacy.story_unranked == legacy.story_hash, "no position, one identity"
    turn = timedelta(minutes=10)
    inp = un.build_input(db, fid, at=RUN_AT + turn)
    assert not isinstance(inp, str) and inp.story_unranked == legacy.story_hash != inp.story_hash
    # another absence beside the positions: not the story the chronicle was written from
    three = {"home": {"players": [*STORY["absences"]["home"]["players"], {"name": "Harry Maguire", "key": True,
                                                                         "type": "Missing Fixture", "reason": "Calf Injury"}]},
             "away": {"players": []}}
    newer_packet(db, fid, 10, absences=three)
    other = un.build_input(db, fid, at=RUN_AT + turn)
    assert not isinstance(other, str) and other.story_unranked != legacy.story_hash
    assert un.carry(db, other, at=RUN_AT + turn) is None
    newer_packet(db, fid, 13, absences=STORY["absences"])
    # the chronicle of that story was taken back by the checks: nothing to carry
    with db.transaction(force_rollback=True):
        db.execute("INSERT INTO ai.user_narratives (fixture_id, created_at, version, packet_id, data_at, reading_hash, input_hash, status, "
                   "content, rejected, provider, model, attempts, usage_ids, cost_usd) "
                   "SELECT fixture_id, created_at, version, packet_id, data_at, reading_hash, input_hash, 'ok', %s, '[]', NULL, 'recheck', 1, "
                   "'{}', 0 FROM ai.user_narratives WHERE fixture_id = %s", (Jsonb({"es": [], "en": [], "sources": [], "withdrawn": True}), fid))
        assert un.carry(db, inp, at=RUN_AT + turn) is None
    assert un.carry(db, replace(inp, story_unranked=""), at=RUN_AT + turn) is None, "an input that does not say: nothing"
    assert un.carry(db, inp, at=RUN_AT + turn) == "carried"
    assert un.carry(db, inp, at=RUN_AT + turn) == "carried", "pure of the rows it reads: the job asks only while no chronicle is shown"


def test_every_chronicle_shown_is_checked_again_once_for_each_packet_ia340(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-340: the pass over the shown chronicles looks at every match of the window with one, whatever the run would write; a match found
    standing is noted and not built again until its packet or its chronicle changes; one that raises is counted and stops nothing; and
    the chronicle kept for the reader once the match starts (IA-261) is the one made right."""
    fid, _, ids = match(db, world, seed)
    other, _, other_ids = match(db, world, seed, past=False)
    with monkeypatch.context() as before:
        before.setattr(un, "_meeting_problem", lambda *a, **k: None)
        assert run(db, Model(wrong_meeting(ids), answer(other_ids))).counts["ok"] == 2
    memo: dict[int, tuple[int, int, str]] = {}
    at = RUN_AT + timedelta(minutes=10)
    assert un.recheck_shown(db, at=at, memo=memo) == {"rechecked": 1} and set(memo) == {other}, "the one made right is looked at once more"
    assert un.recheck_shown(db, at=at, memo=memo) == {} and set(memo) == {fid, other}
    built: list[int] = []

    def build(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime) -> Any:
        built.append(fixture_id)
        raise RuntimeError("boom")

    with monkeypatch.context() as broken:
        broken.setattr(un, "build_input", build)
        assert un.recheck_shown(db, at=at, memo=memo) == {} and built == [], "found standing: not built again"
        assert un.recheck_shown(db, at=at) == {"errors": 2} and sorted(built) == sorted([fid, other]), "without the note, every one"
        newer_packet(db, fid, 5)
        built.clear()
        assert un.recheck_shown(db, at=at, memo=memo) == {"errors": 1} and built == [fid], "a new packet: looked at again"
    assert count(db, "ai.user_narratives") == 3
    three = {"home": {"players": [*STORY["absences"]["home"]["players"], {"name": "Harry Maguire", "key": True,
                                                                         "type": "Missing Fixture", "reason": "Calf Injury"}]},
             "away": {"players": []}}
    newer_packet(db, fid, 8, absences=three)  # another story before kick-off, never written: once the match starts, IA-261 keeps…
    db.execute("UPDATE core.fixtures SET status_group = 'live' WHERE id = %s", (fid,))
    kept = narrative(db, monkeypatch, fid, mode="on")
    assert kept is not None and kept["kept_from_before_kickoff"] is True, "… the chronicle of before kick-off"
    assert [len(s["sentences"]) for s in kept["es"]] == [3, 5, 4, 1, 2], "the one made right, not the one first written"
    ko = scalar(db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))
    assert un.recheck_shown(db, at=ko + un.AFTER_KICKOFF + timedelta(minutes=1), memo=memo) == {} and memo == {}, "out of the window"


def test_a_chronicle_that_cannot_be_kept_is_taken_back_and_the_match_written_again_ia340(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-340: when too much of a shown chronicle no longer stands, a row with no text takes its place - the reader keeps the facts - and
    the match may be written again: a refused answer leaves the facts, a good one is shown."""
    fid, _, ids = match(db, world, seed)
    bad = wrong_meeting(ids)
    told = {"es": {"home": "El Manchester United ganó 2-1 al Mainz en casa y después empató 0-0 con el Brighton.",
                   "away": "El Liverpool ganó 3-0 en el campo del Chelsea y después empató 2-2 con el Everton."},
            "en": {"home": "Manchester United beat Mainz 2-1 at home and then drew 0-0 at Brighton.",
                   "away": "Liverpool won 3-0 at Chelsea and then drew 2-2 with Everton."}}
    for lang in ("es", "en"):  # five sentences, three of them told wrong: the order of two results twice, the ground of a meeting
        bad[lang]["home"] = [S(told[lang]["home"], "P:results.home.1", "P:results.home.2")]
        bad[lang]["away"] = [S(told[lang]["away"], "P:results.away.1", "P:results.away.2")]
        bad[lang]["h2h"], bad[lang]["risks"] = bad[lang]["h2h"][:1], bad[lang]["risks"][:1]
    with monkeypatch.context() as before:  # as the checks were before IA-336 and IA-337
        before.setattr(un, "_order_problem", lambda *a, **k: None)
        before.setattr(un, "_meeting_problem", lambda *a, **k: None)
        assert run(db, Model(bad)).counts["ok"] == 1
    assert narrative(db, monkeypatch, fid, mode="on") is not None
    turn = un.RECHECK_AFTER + timedelta(minutes=1)
    refused = copy.deepcopy(bad)
    model = Model(refused, refused)
    report = run(db, model, later=turn)
    assert report.counts["withdrawn"] == 1 and report.counts["rejected"] == 1 and len(model.asked) == 2, report.counts
    rows = db.execute("SELECT status, model, content FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id", (fid,)).fetchall()
    assert [(r[0], r[1]) for r in rows] == [("ok", MODEL), ("ok", "recheck"), ("rejected", MODEL)]
    assert rows[1][2]["withdrawn"] is True and rows[1][2]["es"] == [] and rows[1][2]["en"] == []
    assert narrative(db, monkeypatch, fid, mode="on") is None, "the reader keeps the facts"
    later = run(db, Model(), later=2 * turn)
    assert later.counts["already_answered"] == 1 and later.counts["rechecked"] == 0, "a refused answer is not paid for again"


def test_a_match_whose_chronicle_is_refused_is_told_by_the_code_ia343(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, packet, ids = match(db, world, seed)
    bad = answer(ids)
    bad["es"]["summary"][0]["text"] = "Partido de la Premier League, jornada 9: el resultado es seguro para el Manchester United."
    off = run(db, Model(bad, copy.deepcopy(bad)))
    assert off.counts["rejected"] == 1 and off.counts["basic"] == 0, "off: nothing of the basic chronicle is written"
    assert count(db, "ai.user_narratives") == 1

    monkeypatch.setenv(reading_service.BASIC_SWITCH, "shadow")
    spent = count(db, "ai.user_usage")
    report = run(db, Model(), later=timedelta(minutes=10))
    assert report.counts["basic"] == 1 and report.counts["errors"] == 0, report.counts
    row = db.execute("SELECT status, model, cost_usd, content, packet_id, reading_hash, attempts FROM ai.user_narratives "
                     "WHERE fixture_id = %s AND version = %s", (fid, reading_service.BASIC_NARRATIVE_VERSION)).fetchall()
    assert len(row) == 1 and row[0][:3] == ("ok", "template", Decimal("0")) and row[0][4] == packet and row[0][6] == 1
    content = row[0][3]
    assert content["level"] == "basic" and [s["key"] for s in content["es"]] == ["summary", "home", "away", "h2h", "risks"]
    assert [x["text"] for x in content["es"][-1]["sentences"]] == ["De este partido PrediGol no tiene estadísticas de juego de sus últimos "
                                                                  "partidos."], "what is not known, said by the code's chronicle too (IA-533)"
    assert all(s["refs"] for sec in content["es"] for s in sec["sentences"]) and content["sources"] == []
    assert row[0][5] == reading_service.story_hash(db, reading_service.reading_basis(db, fid, at=RUN_AT)), "tied to the story"
    assert count(db, "ai.user_usage") == spent, "no call, no cost"
    assert narrative(db, monkeypatch, fid, mode="on") is None, "in shadow a reader keeps the facts"
    preview = narrative(db, monkeypatch, fid, mode="on", role="SUPER_ADMIN", preview=True)
    assert preview is not None and preview["level"] == "basic" and preview["version"] == "user-narrative-v0"

    again = run(db, Model(), later=timedelta(minutes=20))
    assert again.counts["basic"] == 0 and count(db, "ai.user_narratives") == 2, "once for each story"

    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["level"] == "basic" and shown["kept_from_before_kickoff"] is False
    assert shown["es"][0]["sentences"][0]["text"].startswith("Manchester United recibe a Liverpool")
    assert [s["key"] for s in shown["en"]] == ["summary", "home", "away", "h2h", "risks"]
    assert narrative(db, monkeypatch, fid, mode="off") is None, "the chronicle's own switch still decides"


def test_the_chronicle_of_the_model_comes_before_the_basic_one_ia343(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    report = run(db, Model(answer(ids)))
    assert report.counts["ok"] == 1 and report.counts["basic"] == 1, report.counts
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["level"] == "full" and shown["version"] == "user-narrative-v3"
    newer_packet(db, fid, 5, absences={"home": {"players": []}, "away": {"players": []}})  # another story: nothing of the model yet
    waiting = narrative(db, monkeypatch, fid, mode="on")
    assert waiting is not None and waiting["refreshing"] is True and waiting["es"] == shown["es"], "IA-589: the one before, until its own is written"
    later = run(db, Model(), later=timedelta(minutes=10))
    assert later.counts["basic"] == 1, "the new story gets its basic chronicle at the next run"
    told = narrative(db, monkeypatch, fid, mode="on")
    assert told is not None and told["level"] == "basic", "… and the reader is shown it until the model's is written"


def refused_by_the_model(ids: dict[str, int]) -> dict[str, Any]:
    """An answer the checks refuse whole: the match is left to the code's chronicle."""
    bad = answer(ids)
    bad["es"]["summary"][0]["text"] = "Partido de la Premier League, jornada 9: el resultado es seguro para el Manchester United."
    return bad


def basic_rows(db: psycopg.Connection[Any], fid: int) -> list[tuple[Any, ...]]:
    return db.execute("SELECT id, status, model, created_at, packet_id, data_at, content, rejected, cost_usd FROM ai.user_narratives "
                      "WHERE fixture_id = %s AND version = %s ORDER BY id", (fid, reading_service.BASIC_NARRATIVE_VERSION)).fetchall()


def test_a_basic_chronicle_already_shown_is_written_again_with_the_words_of_today_ia537(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-537, the release: the code's chronicle of a story was written once, so a wording corrected by a release reached only the
    stories still to come (23-dic-2026: «de su proveedor de datos», corrected seven minutes later, stayed on the chronicles a run had
    written in between). Now the pass writes what the code says of the story today and, when its row says something else, stores it
    again: no call, nothing paid, the moment and the data of the chronicle it replaces - and nothing more once it says the same."""
    fid, packet, ids = match(db, world, seed)
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    bad, turn = refused_by_the_model(ids), timedelta(minutes=10)
    with monkeypatch.context() as before:  # the release before: its words for what PrediGol does not have
        before.setattr(un, "GAP_WORDS", {**un.GAP_WORDS, "stats": ("el parte de estadísticas de su proveedor de datos",
                                                                      "the statistics report of its data provider")})
        first = run(db, Model(bad, copy.deepcopy(bad)))
        assert first.counts["rejected"] == 1 and first.counts["basic"] == 1, first.counts
        was = narrative(db, monkeypatch, fid, mode="on")
        assert was is not None and was["level"] == "basic"
        assert was["es"][-1]["sentences"][-1]["text"] == "De este partido PrediGol no tiene el parte de estadísticas de su proveedor de datos."
        same = run(db, Model(), later=turn)
        assert same.counts["basic"] == 0 and same.counts["basic_again"] == 0 and len(basic_rows(db, fid)) == 1, "the same words: once"
    spent = count(db, "ai.user_usage")
    newer_packet(db, fid, 5)  # the data of the match are built again every few minutes, and its story is the same
    again = run(db, Model(), later=2 * turn)
    assert again.counts["basic_again"] == 1 and again.counts["basic"] == 0 and again.counts["errors"] == 0, again.counts
    assert again.cost_usd == 0 and count(db, "ai.user_usage") == spent, "no call, nothing paid"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["level"] == "basic"
    for lang, said in (("es", "De este partido PrediGol no tiene estadísticas de juego de sus últimos partidos."),
                       ("en", "For this match PrediGol has no match statistics of their latest matches.")):
        assert shown[lang][-1]["sentences"][-1]["text"] == said, "the words of today"
        assert [s["sentences"] for s in shown[lang][:-1]] == [s["sentences"] for s in was[lang][:-1]], "everything else as it was"
    assert (shown["written_at"], shown["data_at"]) == (was["written_at"], was["data_at"]), "the chronicle of the same story, of the same data"
    old, new = basic_rows(db, fid)
    assert (new[1], new[2], new[8]) == ("ok", "template", Decimal("0")) and new[3:6] == old[3:6] and new[4] == packet
    assert new[6]["rechecked"] == {"of": old[0], "at": (RUN_AT + 2 * turn).isoformat()} and new[6]["level"] == "basic"
    assert "proveedor" in old[6]["es"][-1]["sentences"][-1]["text"], "the table is append-only: the row a reader was shown stays"
    after = run(db, Model(), later=3 * turn)
    assert after.counts["basic_again"] == 0 and len(basic_rows(db, fid)) == 2, "it says what the code writes: nothing more to change"


def test_the_basic_chronicle_takes_the_voice_when_its_switch_is_turned_on_ia548(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-548: the code's chronicle is told in the voice while ``FBI_NARRATIVE_VOICE`` is on. The switch is read when the worker starts,
    so the first look of the worker that starts with it writes the chronicle a reader is shown again, in the voice (IA-537: no call,
    nothing paid, the moment and the data of the one it replaces); once it says so there is nothing more to change, and a worker that
    starts with the switch off writes it as before."""
    fid, packet, ids = match(db, world, seed)
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    monkeypatch.delenv(reading_service.VOICE_SWITCH, raising=False)
    bad = refused_by_the_model(ids)
    assert run(db, Model(bad, copy.deepcopy(bad))).counts["basic"] == 1

    def side(lang: str = "es", key: str = "home") -> list[str]:
        shown = narrative(db, monkeypatch, fid, mode="on")
        assert shown is not None and shown["level"] == "basic"
        return [str(x["text"]) for sec in shown[lang] if sec["key"] == key for x in sec["sentences"]]

    def worker(minutes: int) -> dict[str, int]:  # a worker that has just started: it has told nothing yet
        monkeypatch.setattr(basic, "_TOLD", {})
        monkeypatch.setattr(basic, "_FAR", {})
        return dict(basic.sweep(db, at=RUN_AT + timedelta(minutes=minutes), memo={}))

    before, was, spent = side(), narrative(db, monkeypatch, fid, mode="on"), count(db, "ai.user_usage")
    assert before[:2] == ["Manchester United suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos.",
                          "Su último partido fue una victoria 2-1 en casa ante Mainz."] and len(before) == 5, "a list: five sentences, three with its name"
    assert worker(10) == {}, "the same words: nothing to change"
    monkeypatch.setenv(reading_service.VOICE_SWITCH, "on")  # the owner's yes: the worker starts again with the switch on
    assert worker(20) == {"basic_again": 1} and count(db, "ai.user_usage") == spent, "written again: no call, nothing paid"
    voiced, shown = side(), narrative(db, monkeypatch, fid, mode="on")
    assert voiced[0] == "Manchester United viene de vencer 2-1 a Mainz en casa y lleva 5 partidos sin perder."
    # its counts are said in one of two ways, by the match and the side (the match's number is the database's)
    assert voiced[1] in ("Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra.",
                         "Su balance en los últimos 5 partidos es de 3 victorias, 1 empate y 1 derrota, con 9 goles a favor y 5 en contra.")
    assert voiced[2] in ("En sus últimos 4 partidos en casa tiene 3 victorias y 1 empate.", "En casa, sus últimos 4 partidos dejan 3 victorias y 1 empate.")
    assert voiced[3:] == [
        "No cuenta con Lisandro Martínez, baja por una lesión de isquiotibiales.",
        "Bruno Fernandes ha marcado 4 goles en 9 partidos recientes.",
        "Manchester United genera más de lo que concede: crea ocasiones para 1,71 goles por partido y permite a sus rivales ocasiones para 1,02, "
        "en 9 partidos recientes."], "the same facts in fewer sentences: his goals fit, and what the side creates ends the paragraph"
    away = side(key="away")
    assert away[0] == "Liverpool viene de golear 3-0 a Chelsea como visitante."
    assert away[1].startswith("Suma ") != voiced[1].startswith("Suma "), "the two paragraphs of a chronicle do not say their count the same way"
    assert side("en")[0] == "Manchester United comes off a 2-1 win over Mainz at home and is unbeaten in 5 matches."
    assert was is not None and shown is not None and (shown["written_at"], shown["data_at"]) == (was["written_at"], was["data_at"])
    old, new = basic_rows(db, fid)
    assert (new[1], new[2], new[8]) == ("ok", "template", Decimal("0")) and new[3:6] == old[3:6] and new[4] == packet
    assert new[6]["basic"] == {"v": "basic-narrative-v1", "voice": "IA-548"} and old[6]["basic"] == {"v": "basic-narrative-v1"}
    assert new[6]["rechecked"]["of"] == old[0]
    assert worker(30) == {} and len(basic_rows(db, fid)) == 2, "it says what the code writes: nothing more to change"
    monkeypatch.delenv(reading_service.VOICE_SWITCH)  # turned off: the next worker writes it as before
    assert worker(40) == {"basic_again": 1} and side() == before and len(basic_rows(db, fid)) == 3


@pytest.mark.parametrize("second", ["bare", "named"])
def test_the_voices_model_is_asked_for_the_name_of_its_competition_and_the_chronicle_is_never_lost_for_it_ia551(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None,  # noqa: F811
        second: str) -> None:
    """IA-551: a match of Egypt's «Premier League». The voice's model is sent the name a sentence tells it by; a lead that tells the
    bare one is asked again, with the name; and when the model tells it so twice the chronicle is kept as it was kept until today -
    never taken back for a name."""
    import json

    fid, _, ids = match(db, world, seed, content={**STORY, "fixture": {**STORY["fixture"], "competition_country": "Egypt"}})
    monkeypatch.setenv(reading_service.VOICE_SWITCH, "on")
    monkeypatch.delenv(reading_service.MARKETS_SWITCH, raising=False)
    bare, named = answer(ids), answer(ids)
    named["es"]["summary"] = [S("El Manchester United recibe al Liverpool en la jornada 9 de la Premier League de Egipto.", "P:fixture")]
    named["en"]["summary"] = [S("Manchester United host Liverpool in round 9 of the Premier League (Egypt).", "P:fixture")]
    model = Model(copy.deepcopy(bare), copy.deepcopy(bare if second == "bare" else named))
    report = run(db, model)
    assert report.counts["ok"] == 1 and len(model.asked) == 2, report.counts
    intro = next(f for f in json.loads(model.asked[0].user)["facts"] if f["code"] == "match_intro")
    assert intro["params"]["competition"] == "Premier League" and intro["params"]["competition_es"] == "la Premier League de Egipto"
    assert intro["params"]["competition_en"] == "Premier League (Egypt)"
    assert "es.summary[0]" in model.asked[1].user and "«la Premier League de Egipto»" in model.asked[1].user, "asked again, with the name"
    row = db.execute("SELECT status, content, rejected FROM ai.user_narratives WHERE fixture_id = %s ORDER BY id DESC LIMIT 1",
                     (fid,)).fetchone()
    assert row is not None and row[0] == "ok" and row[1][un.VOICE_MARK] == un.VOICE
    lead = next(sec for sec in row[1]["es"] if sec["key"] == "summary")["sentences"][0]["text"]
    assert lead == (bare if second == "bare" else named)["es"]["summary"][0]["text"]
    assert not row[2], "nothing was taken out of it"
    spent = count(db, "ai.user_usage")
    again = run(db, Model(), later=un.RECHECK_AFTER + timedelta(minutes=1))  # a model that would fail if it were asked
    assert again.counts == {"due": 1, "already_answered": 1} and count(db, "ai.user_usage") == spent, "its turn again: nothing is paid"
    assert count(db, "ai.user_narratives") == 1, "judged again with the checks of a chronicle shown: it stands, lead and all"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["es"][0]["sentences"][0]["text"] == said_here(lead)


def test_a_worker_tells_each_story_once_in_its_life_ia537(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-537: what the code writes of a story changes only when the worker starts (a release, or a switch read at its start), so a
    worker tells each story once - at its first look after it starts, or when the story is new - and then only looks for the story's
    row, as before: no more work at each run, and never more than one row stored again for a story by one worker."""
    fid, _, ids = match(db, world, seed)
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    bad = refused_by_the_model(ids)
    assert run(db, Model(bad, copy.deepcopy(bad))).counts["basic"] == 1

    def words(n: int) -> None:
        monkeypatch.setattr(un, "GAP_WORDS", {**un.GAP_WORDS, "stats": (f"estadísticas, dicho de la manera {n}", f"statistics, said the way {n}")})

    def said() -> str:
        shown = narrative(db, monkeypatch, fid, mode="on")
        assert shown is not None and shown["level"] == "basic"
        return str(shown["es"][-1]["sentences"][-1]["text"])

    monkeypatch.setattr(basic, "_TOLD", {})
    monkeypatch.setattr(basic, "_FAR", {})
    note: dict[int, tuple[int, str]] = {}

    def look(minutes: int) -> dict[str, int]:
        return dict(basic.sweep(db, at=RUN_AT + timedelta(minutes=minutes), memo=note))

    words(1)  # a worker starts with other words than the row was written with
    assert look(10) == {"basic_again": 1} and len(basic_rows(db, fid)) == 2
    assert said() == "De este partido PrediGol no tiene estadísticas, dicho de la manera 1."
    assert look(20) == {} and len(basic_rows(db, fid)) == 2, "the same packet: the match is not even built again"
    told: list[int] = []
    real = basic.told

    def counted(inp: un.NarrativeInput) -> un.Verdict:
        told.append(inp.fixture_id)
        return real(inp)

    monkeypatch.setattr(basic, "told", counted)
    words(2)  # cannot happen in a worker's life: if it did, the story it has told already would not be stored at each look
    newer_packet(db, fid, 5)
    assert look(30) == {} and len(basic_rows(db, fid)) == 2 and told == [], "a newer packet of the same story: its row is all it looks for"
    newer_packet(db, fid, 6, absences={"home": {"players": []}, "away": {"players": []}})
    assert look(40) == {"basic": 1} and told == [fid], "a new story is told, as ever"
    newer_packet(db, fid, 7, absences=STORY["absences"])  # … and the first story is the one the data tell again
    assert look(50) == {} and told == [fid] and said().endswith("dicho de la manera 1."), "told already by this worker"
    monkeypatch.setattr(basic, "_TOLD", {})  # the next release: a worker that has told nothing yet
    assert dict(basic.sweep(db, at=RUN_AT + timedelta(minutes=60), memo={})) == {"basic_again": 1}
    assert said() == "De este partido PrediGol no tiene estadísticas, dicho de la manera 2." and len(basic_rows(db, fid)) == 4


def test_a_basic_chronicle_the_checks_of_today_cannot_keep_is_taken_back_ia537(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-537: what a release's checks refuse of a story is not left on a reader's screen because it was written before - the pass
    stores a row with no text in its place (the reader keeps the facts, and the coverage does not count it), and a story that was
    refused gets its chronicle the day the code can tell it."""
    from fbi.api.services import chronicle_coverage as coverage

    db.execute("UPDATE core.competitions SET is_tracked = true")
    ko, turn = RUN_AT + timedelta(hours=3), timedelta(minutes=10)
    fid, _, ids = match(db, world, seed, ko=ko)
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    bad = refused_by_the_model(ids)
    cannot = un.Verdict(None, [un.Problem("home", "", "no sentence of this side stands")], [], [])

    def levels() -> dict[str, int]:
        return dict(next(d for d in coverage.of_days(db, at=ko + timedelta(hours=7))["days"] if d["eligible"])["levels"])

    with monkeypatch.context() as stricter:  # a release whose checks cannot keep this story
        stricter.setattr(basic, "told", lambda inp: cannot)
        first = run(db, Model(bad, copy.deepcopy(bad)))
        assert first.counts["basic_refused"] == 1 and first.counts["basic"] == 0, first.counts
        assert run(db, Model(), later=turn).counts["basic_refused"] == 0, "refused once for each story"
        assert narrative(db, monkeypatch, fid, mode="on") is None and levels()["basic"] == 0
    told = run(db, Model(), later=2 * turn)  # … and the next one can tell it
    assert told.counts["basic"] == 1 and told.counts["basic_again"] == 0, told.counts
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["level"] == "basic" and levels()["basic"] == 1
    with monkeypatch.context() as stricter:
        stricter.setattr(basic, "told", lambda inp: cannot)
        taken = run(db, Model(), later=3 * turn)
        assert taken.counts["basic_withdrawn"] == 1 and taken.counts["errors"] == 0, taken.counts
        assert narrative(db, monkeypatch, fid, mode="on") is None, "the reader keeps the facts"
        assert levels() == {"advanced": 0, "contextual": 0, "basic": 0, "insufficient": 0, "none": 1}, "… and nobody counts it as told"
        assert run(db, Model(), later=4 * turn).counts["basic_withdrawn"] == 0, "taken back once"
    back = run(db, Model(), later=5 * turn)
    assert back.counts["basic"] == 1, back.counts
    again = narrative(db, monkeypatch, fid, mode="on")
    assert again is not None and again["es"] == shown["es"] and levels()["basic"] == 1
    rows = basic_rows(db, fid)
    assert [(r[1], bool((r[6] or {}).get("withdrawn"))) for r in rows] == [("rejected", False), ("ok", False), ("ok", True), ("ok", False)]
    assert rows[2][3] == rows[1][3] and rows[2][6]["rechecked"]["of"] == rows[1][0] and rows[2][6]["es"] == []
    assert rows[2][7][0]["why"] == "no sentence of this side stands", "why it was taken back, in the row"
    assert rows[3][3] == RUN_AT + 5 * turn, "a chronicle of today, with its own moment"
    assert all(r[8] == 0 for r in rows)


def test_how_the_round_is_settled_reaches_the_model_and_the_checks_ia344(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-344: the packet's phase knows the match is the first leg of a semi-final; the model is told so in words, and an answer that
    calls it a single match is refused and asked again."""
    content = {**STORY, "fixture": {**STORY["fixture"], "round": "Semi-finals"},
               "phase": {"tie": {"format": "two_legged", "leg": 1, "legs": 2, "outlook": {"kind": "first_leg"}}}}
    fid, _, ids = match(db, world, seed, content=content)
    of_competition(db, seed, league=48, season=2026, kind="cup")  # a cup with semi-finals of two legs: its label is their name (IA-504)
    db.execute("UPDATE core.fixtures SET round = 'Semi-finals' WHERE id = %s", (fid,))
    inp = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(inp, str) and (inp.tie["kind"], inp.tie["round_size"]) == ("first_leg", 1)
    assert inp.tie["rule"].legs == 2 and inp.tie["next"] == ("la final", "the final"), "… and what the rules say of it (IA-505)"
    intro = next(f for f in inp.body()["facts"] if f["code"] == "match_intro")["params"]
    assert (intro["tie_es"], intro["tie_en"]) == un.TIE_SAID["first_leg"]
    assert (intro["round_es"], intro["round_en"]) == ("las semifinales", "the semi-finals")
    with db.transaction(force_rollback=True):  # five matches filed under «Semi-finals»: more than the round can hold
        db.execute("UPDATE core.fixtures SET round = 'Semi-finals' WHERE competition_season_id = %s AND id IN "
                   "(SELECT id FROM core.fixtures WHERE competition_season_id = %s AND id <> %s ORDER BY id LIMIT 4)",
                   (seed.season_id, seed.season_id, fid))
        crowded = un.build_input(db, fid, at=RUN_AT)
        assert not isinstance(crowded, str) and (crowded.tie["kind"], crowded.tie["round_size"]) == ("first_leg", 5)
        named = next(f for f in crowded.body()["facts"] if f["code"] == "match_intro")["params"]
        assert named["round_es"] == un.ROUND_NOT_KNOWN.format(n=5), "a label that cannot be the round's name names no round"
    wrong, right = answer(ids), answer(ids)
    wrong["es"]["summary"][0] = S("Semifinal de la Premier League, una eliminatoria a partido único entre el Manchester United y el "
                                  "Liverpool.", "P:fixture")
    wrong["en"]["summary"][0] = S("Premier League semi-final, a single-match tie between Manchester United and Liverpool.", "P:fixture")
    right["es"]["summary"][0] = S("El Manchester United recibe al Liverpool en la ida de las semifinales de la Premier League.", "P:fixture")
    right["en"]["summary"][0] = S("Manchester United host Liverpool in the first leg of the Premier League semi-finals.", "P:fixture")
    model = Model(wrong, right)
    report = run(db, model)
    assert report.counts["ok"] == 1 and len(model.asked) == 2, report.counts
    assert "settled in one match" in model.asked[1].user and "it is the first leg of two" in model.asked[1].user
    assert f'"tie_es": "{un.TIE_SAID["first_leg"][0]}"' in model.asked[0].user, "the model was told before it wrote"
    assert "partido único" not in model.asked[0].user and "partido único" not in model.asked[0].system, \
        "the words of a single match are handed only to a single match"
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None and shown["es"][0]["sentences"][0]["text"].startswith("El Manchester United recibe al Liverpool en la ida")
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "shadow")
    assert run(db, Model(), later=timedelta(minutes=10)).counts["basic"] == 1
    basic_row = db.execute("SELECT content FROM ai.user_narratives WHERE fixture_id = %s AND version = %s",
                           (fid, reading_service.BASIC_NARRATIVE_VERSION)).fetchone()
    assert basic_row is not None and basic_row[0]["es"][0]["sentences"][0]["text"] == \
        "Manchester United recibe a Liverpool en la ida de las semifinales de la Premier League."


def of_competition(db: psycopg.Connection[Any], seed: Seed, *, league: int, season: int, kind: str) -> None:
    """The seed's competition and season, filed by the provider as another one's."""
    db.execute("UPDATE core.competitions SET provider_league_id = %s, type = %s WHERE id = (SELECT competition_id FROM core.competition_seasons "
               "WHERE id = %s)", (league, kind, seed.season_id))
    db.execute("UPDATE core.competition_seasons SET season = %s WHERE id = %s", (season, seed.season_id))


def test_a_tie_is_called_and_decides_what_its_competitions_rules_say_ia504(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-504: the provider files the final of England's second-division promotion play-offs as «Final» of the league. The model is given the
    tie's own name, an answer that tells the league's final is refused and asked again, and the code says what the tie decides."""
    content = {**STORY, "fixture": {**STORY["fixture"], "round": "Final"},
               "phase": {"tie": {"format": "single", "leg": 1, "legs": 1, "outlook": {"kind": "single_match"}}}}
    fid, _, ids = match(db, world, seed, content=content)
    db.execute("UPDATE core.fixtures SET round = 'Final' WHERE id = %s", (fid,))
    with db.transaction(force_rollback=True):  # Italy's: two legs by its rules, and the provider has filed only one match
        of_competition(db, seed, league=136, season=2026, kind="league")
        half = un.build_input(db, fid, at=RUN_AT)
        assert not isinstance(half, str) and "kind" not in half.tie and half.tie["told"].legs == 2
    with db.transaction(force_rollback=True):  # a league with no rulebook for the season
        of_competition(db, seed, league=72, season=2026, kind="league")
        unsaid = un.build_input(db, fid, at=RUN_AT)
        assert not isinstance(unsaid, str) and unsaid.tie["told"].words is None
    of_competition(db, seed, league=40, season=2026, kind="league")
    inp = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(inp, str) and inp.tie["told"].phase == "season.playoff_final" and inp.tie["kind"] == "single_match"
    wrong, right = answer(ids), answer(ids)
    wrong["es"]["summary"][0] = S("El Manchester United y el Liverpool se enfrentan en la final de la Premier League.", "P:fixture")
    wrong["en"]["summary"][0] = S("Manchester United and Liverpool meet in the Premier League final.", "P:fixture")
    right["es"]["summary"][0] = S("El Manchester United y el Liverpool se enfrentan en la final del playoff de ascenso.", "P:fixture")
    right["en"]["summary"][0] = S("Manchester United and Liverpool meet in the final of the promotion play-offs.", "P:fixture")
    model = Model(wrong, right)
    report = run(db, model)
    assert report.counts["ok"] == 1 and len(model.asked) == 2, report.counts
    assert '"round_es": "la final del playoff de ascenso"' in model.asked[0].user and '"round": "Final"' not in model.asked[0].user
    assert "without saying of what" in model.asked[1].user
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None
    lead = [s["text"] for s in shown["es"][0]["sentences"]]
    assert lead[0] == "El Manchester United y el Liverpool se enfrentan en la final del playoff de ascenso."
    assert lead[-1] == "El partido decide una plaza en la Premier League la próxima temporada."


def test_a_cup_tie_says_the_divisions_what_it_decides_and_what_a_draw_does_ia505(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-505: a round of 16 of the Copa del Rey between a side of the third division and one of the first."""
    content = {**STORY, "fixture": {**STORY["fixture"], "round": "Round of 16"},
               "phase": {"tie": {"format": "single", "leg": 1, "legs": 1, "outlook": {"kind": "single_match"}}}}
    fid, _, ids = match(db, world, seed, content=content)
    db.execute("UPDATE core.fixtures SET round = 'Round of 16' WHERE id = %s", (fid,))
    of_competition(db, seed, league=143, season=2026, kind="cup")
    db.execute("UPDATE core.competitions SET competition_type = 'domestic_cup' WHERE provider_league_id = 143")
    monkeypatch.setattr(side_division, "of_sides", lambda *a, **k: (3, 1))
    inp = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(inp, str) and "told" not in inp.tie, "a round of a cup: its label is its name"
    assert inp.tie["divisions"] == (3, 1) and inp.tie["next"] == ("los cuartos de final", "the quarter-finals")
    assert inp.tie["rule"].level == ("extra_time", "penalties")
    told = answer(ids)
    told["es"]["summary"][0] = S("El Manchester United recibe al Liverpool en los octavos de final de la Premier League.", "P:fixture")
    told["en"]["summary"][0] = S("Manchester United host Liverpool in the round of 16 of the Premier League.", "P:fixture")
    report = run(db, Model(told))
    assert report.counts["ok"] == 1, report.counts
    shown = narrative(db, monkeypatch, fid, mode="on")
    assert shown is not None
    assert [s["text"] for s in shown["es"][0]["sentences"]][-2:] == [
        "Manchester United juega en la tercera categoría y Liverpool, en la primera.",
        "El partido decide quién juega los cuartos de final; si termina empatado, habrá tiempo extra y, si hace falta, penaltis."]
    monkeypatch.setattr(side_division, "of_sides", lambda *a, **k: (1, 1))
    same = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(same, str) and "divisions" not in same.tie, "two sides of the same division: nothing to tell"


def test_the_coverage_of_the_day_counts_who_was_told_and_why_the_rest_was_not_ia341(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    """IA-341 (C-11): the matches of a Bogotá day that had a chronicle accepted before kick-off, and for the rest one cause each -
    counted by code from stored rows, read by the Admin Console's view of the readers' AI."""
    from fbi.api.services import chronicle_coverage as coverage

    db.execute("UPDATE core.competitions SET is_tracked = true")
    ko = RUN_AT + timedelta(hours=3)
    told, _, ids = match(db, world, seed, ko=ko)
    refused, _, ids_refused = match(db, world, seed, past=False, ko=ko)
    never, _, _ = match(db, world, seed, past=False, kind=None, ko=ko + timedelta(hours=6))
    bare = world.fixture(ko)  # no packet at all
    bad = answer(ids_refused)
    bad["es"]["summary"][0]["text"] = "Partido de la Premier League, jornada 9: el resultado es seguro para el Manchester United."
    report = run(db, Model(answer(ids), bad, bad))
    assert report.counts["ok"] == 1 and report.counts["rejected"] == 1, report.counts
    out = coverage.of_days(db, at=ko + timedelta(hours=7))
    day = next(d for d in out["days"] if d["eligible"])
    assert out["version"] == "chronicle-coverage-v2" and len(out["days"]) == coverage.DAYS
    assert day["levels"] == {"advanced": 1, "contextual": 0, "basic": 0, "insufficient": 0, "none": 3}, "IA-532: one level for each match"
    assert day["ready"]["model_under_3h"] == 0 and day["ready"]["model_median_hours"] is not None and day["ready"]["any_24h"] in (0, 1), day["ready"]
    assert (day["eligible"], day["with_facts"], day["told"], day["share"]) == (4, 3, 1, 0.25), day
    assert day["not_told"] == {"no_packet": 1, "taken_back": 0, "refused": 1, "invalid": 0, "no_story": 0, "never_tried": 1}, day
    assert day["cost_usd"] > 0 and day["cost_per_told"] == day["cost_usd"] and out["total"]["told"] == 1
    assert day["worst"][0]["not_told"] == 3
    assert "1 de 4 partidos con crónica aceptada antes del pitido (25%)" in coverage.line(day)
    assert coverage.of_days(db, at=RUN_AT)["total"]["eligible"] == 0, "a match not yet kicked off is not counted"
    assert {told, refused, never, bare} == {r[0] for r in db.execute("SELECT id FROM core.fixtures WHERE kickoff_at >= %s", (ko,))}
    shown = client(db, monkeypatch, mode="on", role="SUPER_ADMIN").get("/api/v1/admin/ai/overview")
    assert shown.status_code == 200, shown.text
    assert shown.json()["data"]["user_ai"]["coverage"]["version"] == "chronicle-coverage-v2"
