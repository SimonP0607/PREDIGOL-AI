"""The sweep of general news against PostgreSQL (IA-585): one search round, one reading and what stands in the store.

* a page the code holds, one the reader discards and one that breaks a rule leave nothing but the mark that they were read;
* two outlets that tell the same absence are ONE story, with its two links, its teams and its player, PrediGol's own words and how sure it is;
* an absence of a man who is in no squad of the team it names (another sport of the same club) is dropped; news that would stop nobody but the fans of the
  club is kept with no headline, in no list, until it earns one;
* the second look, by another model, drops old news and wrong sentences, puts a headline right or keeps it unseen, and what it did not see is never shown;
* the next pass is not due; the next sweep reads only what is new and joins it to the story that is open;
* nothing it writes is touched by the title grouper of the pipeline, a story the owner withdrew stays withdrawn, and the front page serves it;
* what it tells of a club is told in the club's next match too, as the match's own reader would have written it, and leaves it with its story.

Every address is under ``.invalid``. Each test runs in one transaction rolled back at the end (``commit=False``)."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from scripts import ia_general_news

from fbi.ai import exa_cuts, source_policy
from fbi.ai.config import AiSettings
from fbi.ai.providers.base import LlmResult, LlmUsage
from fbi.ai.usage import CallOutcome
from fbi.analyst.search import SearchAnswer, SearchResult
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.services import news as match_news
from fbi.api.services import news_v2
from fbi.narrative import job
from fbi.news import general, pipeline, store, sweep
from fbi.newsroom import moderation
from tests.unit import news_world

pytestmark = pytest.mark.integration
AT = datetime(2027, 3, 16, 15, 0, tzinfo=UTC)
"""Far from the dates other suites commit rows at."""
ON = {sweep.SWITCH: "on"}
POLICY = news_world.policy()
SETTINGS = replace(AiSettings.from_env(), exa_monthly_budget=Decimal("100"))


@pytest.fixture
def conn(migrated_database: str) -> Iterator[psycopg.Connection[Any]]:
    with psycopg.connect(migrated_database) as c:
        c.execute("SELECT 1")
        yield c
        c.rollback()


def one(c: psycopg.Connection[Any], sql: str, *args: Any) -> Any:
    row = c.execute(sql, args).fetchone()
    assert row is not None
    return row[0]


class Book:
    """The ledger on the test's own connection: what is recorded is read back by ``due`` and ``spent`` and undone with the test."""

    def __init__(self, c: psycopg.Connection[Any]) -> None:
        self.c = c

    def record(self, *, at: datetime, purpose: str, tier: str, provider: str, model: str, usage: Any, cost: Decimal, status: str,
               prompt_version: str | None = None, input_hash: str | None = None, error: str | None = None, **_: Any) -> int:
        return int(one(self.c, "INSERT INTO ai.usage (at, purpose, tier, provider, model, prompt_version, input_tokens, output_tokens, cached_tokens, searches, "
                               "cost_usd, status, input_hash, error) VALUES (%s,%s,%s,%s,%s,%s,0,0,0,1,%s,%s,%s,%s) RETURNING id",
                       at, purpose, tier, provider, model, prompt_version, cost, status, input_hash, error))


@pytest.fixture
def club(conn: psycopg.Connection[Any]) -> dict[str, int]:
    """A club of a tracked competition with a match near, its squad, the lists that make its defender a regular, and one outlet the directory knows."""
    run = one(conn, "INSERT INTO raw.ingestion_runs (job_name, job_type) VALUES ('test-585', 'test-585') RETURNING id")
    conn.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, fetched_at, http_status, file_path, bytes) VALUES ('h585', %s, '/x', %s, 200, 'x', 1)",
                 (run, AT))
    comp = one(conn, "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                     "VALUES (985001, 'Liga Ejemplo 585', 'Argentina', 'league', 'club', 'domestic_league', true) RETURNING id")
    season = one(conn, "INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2027) RETURNING id", comp)
    home = one(conn, "INSERT INTO core.teams (provider_team_id, name, country) VALUES (985010, 'Estudiantes Ejemplo', 'Argentina') RETURNING id")
    away = one(conn, "INSERT INTO core.teams (provider_team_id, name, country) VALUES (985011, 'Quilmes Ejemplo', 'Argentina') RETURNING id")
    player = one(conn, "INSERT INTO core.players (provider_player_id, name, firstname, lastname) VALUES (985090, 'T. Palacios', 'Tomás', 'Palacios') RETURNING id")
    conn.execute("INSERT INTO core.squad_members (team_id, provider_player_id, player_name, player_id, first_seen_at, last_seen_at, payload_hash) "
                 "VALUES (%s, 985090, 'T. Palacios', %s, %s, %s, 'h')", (home, player, AT, AT))
    for n in range(1, 5):
        f = one(conn, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, "
                      "status_short) VALUES (%s, %s, %s, %s, %s, 'finished', 'FT') RETURNING id", 98500100 + n, season, home, away, AT - timedelta(days=7 * n))
        conn.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, 'home', 'api-football', 'h585', %s)",
                     (f, AT))
        conn.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) "
                     "VALUES (%s, 'home', 'api-football', 985090, 'T. Palacios', true)", (f,))
    conn.execute("INSERT INTO ai.sources (domain, tier, added_by, added_at) VALUES ('radio.ejemplo.invalid', 'media', 'owner', %s)", (AT,))
    return {"home": int(home), "away": int(away), "player": int(player)}


def hit(host: str, path: str, title: str, *, hours: float = 5, text: str = "Texto de la página.", day_only: bool = False, at: datetime = AT) -> SearchResult:
    published = at - timedelta(hours=hours)
    stamp = published.strftime("%Y-%m-%dT00:00:00.000Z") if day_only else published.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return SearchResult(f"https://{host}/{path}", title, host, stamp, at.isoformat(), text)


def told(rid: str, **changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"result_id": rid, "sport": "football", "verdict": "news", "claim": None, "headline": None, "claim_en": None, "headline_en": None, "type": None,
                            "stated_as": None, "credited_to": None, "teams": [], "person": None, "speaker": None, "competition": None, "country": None,
                            "day": None, "hook_why": None, "hook": None}
    return {**base, **changes}


OPERATED = {"claim": "El defensor Tomás Palacios pasó por el quirófano y se perderá la pretemporada con Estudiantes Ejemplo.",
            "headline": "Tomás Palacios, operado: baja para la pretemporada", "type": "absence", "stated_as": "official",
            "claim_en": "Defender Tomás Palacios underwent surgery and will miss pre-season.", "headline_en": "Tomás Palacios undergoes surgery and misses pre-season",
            "teams": ["Estudiantes Ejemplo"], "person": "Tomás Palacios", "country": "Argentina", "hook": "front_page",
            "hook_why": "La figura del campeón, fuera media temporada."}


def seen(cid: str, **changes: Any) -> dict[str, Any]:
    return {"case_id": cid, "news": "Lo que cuenta la página.", "sport": "football", "dated": "now", "headline_fault": None, "headline": "right",
            "headline_fixed": None, "headline_fixed_en": None, "sentence_fault": None, "sentence": "right", "sentence_fixed": None, "sentence_fixed_en": None,
            "others_fault": None, "others": "none", "hook_why": None, "hook": "front_page", **changes}


class Web:
    """The searches, the reader and the second look, scripted: each query gives its results once, each page has its entry by its title, and the second look
    finds nothing wrong unless ``looks`` says so - by the title of the page, or by the sentence it is asked about."""

    def __init__(self, results: Mapping[str, Sequence[SearchResult]], entries: Mapping[str, Mapping[str, Any]],
                 looks: Mapping[str, Mapping[str, Any] | None] | None = None) -> None:
        self.results, self.entries, self.looks, self.asked = results, entries, looks or {}, 0
        self.read: list[str] = []
        self.looked: list[str] = []
        self.others: dict[str, list[str]] = {}
        self.close: dict[str, list[str]] = {}

    def search(self, query: str) -> SearchAnswer:
        self.asked += 1
        name = next(n for n, q in (*general.searches(0), *general.searches(1)) if q == query)
        return SearchAnswer(list(self.results.get(name, ())), Decimal("0.007"), "auto")

    def call(self, user: str, input_hash: str) -> CallOutcome:
        pages = json.loads(user)["results"]
        self.read.extend(p["title"] for p in pages)
        return CallOutcome(LlmResult({"entries": [told(p["id"], **self.entries.get(p["title"], {"verdict": "no_news"})) for p in pages]},
                                     LlmUsage(900, 300), "fake", "small", 10), 1, "bulk", "fake", "small", Decimal("0.0008"))

    def check(self, user: str, input_hash: str) -> CallOutcome:
        cases = json.loads(user)["cases"]
        self.looked.extend(c["page"]["title"] for c in cases)
        self.others.update({c["page"]["title"]: [o["outlet"] for o in c["told_by_others"]] for c in cases})
        self.close.update({c["page"]["title"]: sorted(c["too_close"]) for c in cases if "too_close" in c})
        found = [(c["id"], self.looks.get(c["sentence"], self.looks.get(c["page"]["title"], {}))) for c in cases]
        return CallOutcome(LlmResult({"checks": [seen(cid, **x) for cid, x in found if x is not None]}, LlmUsage(900, 300), "fake", "big", 10), 1, "analysis",
                           "fake", "big", Decimal("0.01"))


def go(c: psycopg.Connection[Any], w: Web, *, at: datetime = AT, force: bool = False, policy: source_policy.SourcePolicy = POLICY) -> sweep.Report:
    return sweep.run(c, at=at, env=ON, policy=policy, settings=SETTINGS, ledger=Book(c), search=w.search, call=w.call,  # type: ignore[arg-type]
                     check=w.check, commit=False, force=force)


FIRST = Web({
    "es_bajas": [hit("radio.ejemplo.invalid", "palacios", "Palacios, al quirófano", text="Estudiantes Ejemplo informó: Tomás Palacios, operado del menisco."),
                 hit("diario.desconocido.invalid", "palacios-2", "Parte médico", hours=4, text="Tomás Palacios fue operado y no estará en la pretemporada de "
                                                                                               "Estudiantes Ejemplo."),
                 hit("copia.desconocida.invalid", "vieja", "Maguire, fuera toda la temporada", day_only=True),
                 hit("radio.ejemplo.invalid", "basquet", "Facundo Campazzo, baja", text="Facundo Campazzo, baja en Estudiantes Ejemplo por una lesión.")],
    "es_ultima_hora": [hit("radio.ejemplo.invalid", "palacios?utm_source=x", "Palacios, al quirófano"),
                       hit("radio.ejemplo.invalid", "directo", "El mercado de fichajes, en directo"),
                       hit("radio.ejemplo.invalid", "tecnico", "Nuevo entrenador", text="Quilmes Ejemplo anunció a Ricardo Zielinski como entrenador."),
                       hit("apuestas.ejemplo.invalid", "cuotas", "Las cuotas del día")]},
    {"Palacios, al quirófano": OPERATED,
     "Parte médico": {**OPERATED, "headline": "Palacios se perderá la pretemporada de Estudiantes Ejemplo", "stated_as": "reported",
                      "claim": "Tomás Palacios no hará la pretemporada con Estudiantes Ejemplo tras pasar por el quirófano, donde lo intervinieron."},
     "Facundo Campazzo, baja": {**OPERATED, "headline": "Facundo Campazzo será baja en Estudiantes Ejemplo", "person": "Facundo Campazzo",
                                "claim": "Facundo Campazzo no jugará los próximos partidos de Estudiantes Ejemplo por una lesión."},
     "Nuevo entrenador": {"claim": "Quilmes Ejemplo confirmó a Ricardo Zielinski como nuevo entrenador del equipo.", "type": "coach", "stated_as": "official",
                          "headline": "Ricardo Zielinski, nuevo entrenador de Quilmes Ejemplo", "teams": ["Quilmes Ejemplo"], "person": "Ricardo Zielinski",
                          "hook": "notable", "hook_why": "Cambio de banquillo en un club de una liga."}})


@pytest.fixture(autouse=True)
def _money(monkeypatch: pytest.MonkeyPatch) -> None:
    """The envelope of Exa is not what these tests are about: open, unless a test closes it."""
    monkeypatch.setattr(sweep, "may_search", lambda *a, **k: None)
    monkeypatch.delenv(source_policy.POLICY_ENV, raising=False)


def key_of(c: psycopg.Connection[Any], *, titled: bool = True) -> str:
    """The key of the story of the operation (with PrediGol's headline), or of the new coach (without one)."""
    return str(one(c, "SELECT DISTINCT story_key FROM news.stories WHERE story_key LIKE 'st-gen-%%' AND at >= %s AND (headline_es IS NOT NULL) = %s",
                   AT - timedelta(minutes=1), titled))


def test_a_sweep_leaves_one_story_with_its_outlets_and_drops_what_is_not_football(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    r = go(conn, FIRST)
    c = r.counts
    assert (c["searches"], c["pages"]) == (8, 7), "eight searches, and the same page of two searches is one"
    assert (c["held_unknown_site_and_date_without_time"], c["held_title_live"], c["held_excluded"]) == (1, 1, 1)
    assert (c["calls"], c["read_news"], c["player_in_no_squad"]) == (1, 4, 1), r.as_json()
    assert (c["story_created"], c["story_unchanged"] + c["story_new_version"], c["told_new"]) == (2, 1, 3), r.as_json()
    assert (c["page_of_a_shown_story"], c["page_of_a_story_not_shown"]) == (2, 1), "the new coach is told by one outlet and is notable: it waits"
    key = key_of(conn)
    row = conn.execute("SELECT headline_es, headline_en, summary_es, level, category, claim_type, country, text_version, status FROM news.stories "
                       "WHERE story_key = %s ORDER BY version DESC LIMIT 1", (key,)).fetchone()
    assert row == (OPERATED["headline"], OPERATED["headline_en"], OPERATED["claim"], "dos_origenes", "bajas_y_sanciones", "lesiones", "Argentina",
                   general.VERSION, "activa"), "the words of the page that says it is official, and two origins that tell it"
    links = conn.execute("SELECT i.source_domain, i.source_state, i.store_level, i.publish_level, i.published_structured FROM news.item_story s "
                         "JOIN news.items i ON i.id = s.item_id WHERE s.story_key = %s AND s.active ORDER BY 1", (key,)).fetchall()
    assert links == [("diario.desconocido.invalid", "desconocida", "link", "link", True),
                     ("radio.ejemplo.invalid", "verificada_pendiente_derechos", "link", "link", True)]
    named = conn.execute("SELECT DISTINCT e.entity_type, e.entity_id, e.role FROM news.item_story s JOIN news.item_entities e ON e.item_id = s.item_id "
                         "WHERE s.story_key = %s ORDER BY 1", (key,)).fetchall()
    assert named == [("player", club["player"], "protagonista"), ("team", club["home"], "protagonista")]
    kept = conn.execute("SELECT story_key = %s, kind, fixture_id, team_id, attributes->>'news_type', attributes->>'news_level' FROM ai.evidence "
                        "WHERE attributes->>'scope' = 'general' AND retrieved_at = %s ORDER BY kind DESC, id", (key, AT)).fetchall()
    assert kept == [(True, "news", None, None, "absence", "alta"), (True, "news", None, None, "absence", "alta"),
                    (False, "coach", None, None, "coach", "alta")], "a regular of his team; and a change of coach"
    assert one(conn, "SELECT count(*) FROM ai.usage WHERE prompt_version = %s AND at = %s", sweep.VERSION, AT) == 8


def test_the_second_look_decides_what_is_kept_and_which_headline_is_shown(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    def page(path: str, title: str) -> SearchResult:
        return hit("radio.ejemplo.invalid", path, title, text="Estudiantes Ejemplo informó: Tomás Palacios, operado del menisco; vuelve en febrero. En Quilmes "
                                                              "Ejemplo las conversaciones con el técnico Ricardo Zielinski siguen abiertas.")
    coach = {**FIRST.entries["Nuevo entrenador"], "stated_as": "reported", "hook": "front_page", "headline": "Quilmes Ejemplo cierra a Ricardo Zielinski",
             "claim": "Quilmes Ejemplo negocia con Ricardo Zielinski para que sea su nuevo entrenador."}
    w = Web({"es_bajas": [page("a", "Vieja"), page("b", "Otro deporte"), page("c", "Frase mal"), page("d", "Sin mirar")], "es_ultima_hora": [page("e", "El técnico")]},
            {"Vieja": OPERATED, "Otro deporte": OPERATED, "Frase mal": OPERATED, "Sin mirar": OPERATED, "El técnico": coach},
            {"Vieja": {"dated": "earlier"}, "Otro deporte": {"sport": "basketball"}, "Frase mal": {"sentence": "wrong", "sentence_fault": "Vuelve en febrero."},
             "Sin mirar": None,
             "El técnico": {"headline": "wrong", "headline_fault": "Sigue negociando: no está cerrado.", "headline_fixed": "Quilmes Ejemplo negocia con «Ricardo Zielinski»",
                            "headline_fixed_en": "Quilmes Ejemplo in talks with Ricardo Zielinski"}})
    c = go(conn, w).counts
    assert (c["looks"], c["look_old"], c["look_not_football"], c["look_sentence_wrong"], c["look_missing"], c["look_put_right"]) == (2, 1, 1, 1, 1, 1), dict(c)
    assert c["look_less_striking"] == 0
    rows = conn.execute("SELECT headline_es FROM news.stories WHERE story_key LIKE 'st-gen-%%' AND at >= %s", (AT,)).fetchall()
    assert rows == [("Quilmes Ejemplo negocia con Ricardo Zielinski",)], "the one that was put right, without the marks of a quote; the rest leave no story"
    kept = one(conn, "SELECT attributes FROM ai.evidence WHERE attributes->>'scope' = 'general' AND retrieved_at = %s", AT)
    assert (kept["headline_right"], kept["headline_first"], kept["headline_fault"]) == (True, coach["headline"], "Sigue negociando: no está cerrado.")
    assert "claim_first" not in kept, "its sentence was right"
    assert set(kept["rights"]) == {"state", "signed", "store", "publish", "authority", "registry"} and kept["rights"]["registry"] == POLICY.version
    later = AT + timedelta(hours=3)
    again = Web({"es_bajas": [page("a", "Vieja"), page("d", "Sin mirar")]}, {"Vieja": OPERATED, "Sin mirar": OPERATED},
                {"Sin mirar": {"headline": "wrong", "headline_fault": "No dice pretemporada.", "headline_fixed": "Palacios, operado en 2019"}})
    c = go(conn, again, at=later).counts
    assert again.read == ["Sin mirar"] and c["look_headline_wrong"] == 1, "what was not looked at is read again; what was dropped is not"
    assert one(conn, "SELECT count(*) FROM news.stories WHERE story_key LIKE 'st-gen-%%' AND at = %s AND headline_es IS NULL", later) == 1, \
        "a correction that breaks a rule is no correction: the story waits for another page"


def test_what_the_second_look_finds_routine_is_kept_and_shown_to_nobody(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    title = "La operación"
    w = Web({"es_bajas": [hit("radio.ejemplo.invalid", "a", title, text="Estudiantes Ejemplo informó: Tomás Palacios, operado del menisco.")]}, {title: OPERATED},
            {title: {"hook": "routine", "hook_why": "Solo interesa a la afición de su club."}})
    assert go(conn, w).counts["look_less_striking"] == 1
    assert conn.execute("SELECT headline_es FROM news.stories WHERE story_key LIKE 'st-gen-%%' AND at >= %s", (AT,)).fetchall() == [(None,)]
    kept = one(conn, "SELECT attributes FROM ai.evidence WHERE attributes->>'scope' = 'general' AND retrieved_at = %s", AT)
    assert (kept["hook"], kept["hook_first"], kept["hook_doubt"], kept["headline_right"]) == ("routine", "front_page", "Solo interesa a la afición de su club.", True)


AGAIN = "Una operación deja a Tomás Palacios sin pretemporada, y a Estudiantes Ejemplo sin uno de sus defensores."


@pytest.mark.parametrize(("second", "stands"), [({}, True), ({"sentence": "wrong", "sentence_fault": "No dice que sea defensor."}, False), (None, False)])
def test_what_followed_the_page_too_closely_is_told_again_and_looked_at_again(conn: psycopg.Connection[Any], club: dict[str, int], second: dict[str, Any] | None,
                                                                              stands: bool) -> None:
    """IA-611: the new words are a new text, so nobody reads them before the second look has compared them with the page as well."""
    title = "Palacios pasó por el quirófano"
    w = Web({"es_bajas": [hit("radio.ejemplo.invalid", "a", title, text=str(OPERATED["claim"]))]}, {title: OPERATED},
            {title: {"reworded_headline": "No se usa: el titular ya era nuestro", "reworded_sentence": AGAIN}, AGAIN: second})
    c = go(conn, w).counts
    assert w.close == {title: ["sentence"]} and w.looked == [title, title] and c["looks"] == 2, "its headline was ours: only the sentence is told again"
    assert (c["told_again_stands"], c["told_again_does_not"], c["look_missing"]) == (int(stands), int(second not in ({}, None)), int(second is None)), dict(c)
    story = conn.execute("SELECT headline_es, summary_es FROM news.stories WHERE story_key LIKE 'st-gen-%%' AND at >= %s", (AT,)).fetchall()
    assert story == [(OPERATED["headline"], AGAIN) if stands else (None, None)], "with no words of our own it is shown to nobody"
    row = conn.execute("SELECT claim, coalesce((attributes->>'copied')::boolean, false), attributes->>'claim_first' FROM ai.evidence "
                       "WHERE attributes->>'scope' = 'general' AND retrieved_at = %s", (AT,)).fetchone()
    assert row == ((AGAIN, False, OPERATED["claim"]) if stands else (OPERATED["claim"], True, None))


def test_the_next_sweep_waits_its_hour_and_reads_only_what_is_new(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    go(conn, FIRST)
    key = key_of(conn)
    assert go(conn, FIRST, at=AT + timedelta(minutes=30)).skipped == "not_due"
    later = AT + timedelta(hours=3)
    again = Web({"es_bajas": [*FIRST.results["es_bajas"], hit("sinfirma.ejemplo.invalid", "palacios-3", "La operación de Palacios", hours=1, at=later,
                                                              text="La operación de Tomás Palacios fue un éxito, informó Estudiantes Ejemplo.")]},
                {"La operación de Palacios": {**OPERATED, "headline": "Estudiantes Ejemplo: Tomás Palacios salió bien del quirófano",
                                              "claim": "Estudiantes Ejemplo comunicó que Tomás Palacios salió bien de la intervención."}})
    r = go(conn, again, at=later)
    assert again.read == ["La operación de Palacios"] and r.counts["read_before"] == 4, r.as_json()
    assert r.counts["story_created"] == 0 and key_of(conn) == key
    assert one(conn, "SELECT count(*) FROM news.item_story WHERE story_key = %s AND active", key) == 3
    assert one(conn, "SELECT headline_es FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1", key) == OPERATED["headline"], \
        "as official as the first: the headline does not change"


def test_a_notable_story_gets_its_headline_the_day_a_second_outlet_tells_it_and_keeps_it(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    go(conn, FIRST)
    key = key_of(conn, titled=False)
    bare = conn.execute("SELECT headline_es, summary_es, text_version, category, status FROM news.stories WHERE story_key = %s", (key,)).fetchall()
    assert bare == [(None, None, None, "actualidad", "activa")]
    later = AT + timedelta(hours=3)
    again = Web({"es_ultima_hora": [hit("diario.desconocido.invalid", "zielinski", "Llega Zielinski", hours=1, at=later,
                                        text="El técnico Zielinski firmó este viernes y llega en enero al banquillo de Quilmes Ejemplo.")]},
                {"Llega Zielinski": {**FIRST.entries["Nuevo entrenador"], "claim": "Ricardo Zielinski dirigirá a Quilmes Ejemplo a partir de enero.",
                                     "headline": "Zielinski toma las riendas de Quilmes Ejemplo", "stated_as": "reported"}})
    go(conn, again, at=later)
    now = conn.execute("SELECT headline_es, level FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1", (key,)).fetchone()
    assert now == ("Zielinski toma las riendas de Quilmes Ejemplo", "dos_origenes"), "the page the second look saw speaks for it, and the first one counts (IA-611)"
    assert again.looked == ["Llega Zielinski"] and "Nuevo entrenador" not in FIRST.looked, "the one that waited for a second outlet was not looked at"
    third = AT + timedelta(hours=6)
    routine = Web({"es_ultima_hora": [hit("sinfirma.ejemplo.invalid", "zielinski-2", "Primer día", hours=1, at=third, text="Zielinski, en su estreno con el plantel de Quilmes Ejemplo.")]},
                  {"Primer día": {**FIRST.entries["Nuevo entrenador"], "claim": "Ricardo Zielinski dirigió su primera práctica en Quilmes Ejemplo.",
                                  "headline": "Zielinski ya entrena con Quilmes Ejemplo", "stated_as": "reported", "hook": "routine"}})
    go(conn, routine, at=third)
    assert one(conn, "SELECT headline_es FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1", key) == now[0], "a headline does not go"


def test_a_rule_that_changes_reaches_the_stories_of_these_days(conn: psycopg.Connection[Any], club: dict[str, int], monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-611: what a story shows follows the rules of today, also when no page of this sweep tells it; what is the same writes nothing."""
    go(conn, FIRST)
    key = key_of(conn)
    asked = "SELECT version, headline_es, summary_es FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1"
    first = conn.execute(asked, (key,)).fetchone()
    assert first is not None
    empty = Web({}, {})
    quiet = go(conn, empty, at=AT + timedelta(hours=3))
    assert not [k for k in quiet.counts if k.startswith("said_again")] and conn.execute(asked, (key,)).fetchone() == first, "the same words: no version"
    real = general.shown_words

    def attributed(e: general.Entry) -> general.Shown | None:
        w = real(e)
        return None if w is None else general.Shown(f"{w.headline}, según el club", w.claim, w.headline_en, w.claim_en)
    monkeypatch.setattr(general, "shown_words", attributed)
    changed = go(conn, empty, at=AT + timedelta(hours=6))
    assert changed.counts["said_again_new_version"] == 1
    now = conn.execute(asked, (key,)).fetchone()
    assert now == (first[0] + 1, f"{first[1]}, según el club", first[2])
    assert not [k for k in go(conn, empty, at=AT + timedelta(hours=9)).counts if k.startswith("said_again")], "once"


def test_a_page_tied_to_another_man_of_the_surname_is_untied_by_the_next_sweep(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    """IA-625: «Johan Rojas», of Monterrey, went out with the face of S. Rojas, the only one of Nacional."""
    go(conn, FIRST)
    key = key_of(conn)
    tied = "SELECT entity_id, name_seen, active FROM news.item_entities WHERE entity_type = 'player' AND item_id = %s ORDER BY id"
    item = one(conn, "SELECT min(s.item_id) FROM news.item_story s WHERE s.story_key = %s", key)
    right = conn.execute(tied, (item,)).fetchall()
    assert right == [(club["player"], "Tomás Palacios", True)]
    brother = one(conn, "INSERT INTO core.players (provider_player_id, name) VALUES (985091, 'S. Palacios') RETURNING id")
    store.link_entity(conn, item, store.EntityLink("player", brother, "protagonista", "plantilla", 0.8, sweep.VERSION, AT, "Tomás Palacios"))
    empty = Web({}, {})
    assert go(conn, empty, at=AT + timedelta(hours=3)).counts["player_tied_to_another"] == 1
    assert conn.execute(tied, (item,)).fetchall() == [*right, (brother, "Tomás Palacios", True), (brother, "Tomás Palacios", False)], "his own tie stays"
    assert "player_tied_to_another" not in go(conn, empty, at=AT + timedelta(hours=6)).counts, "once"


def test_the_front_page_of_one_outlet_nobody_knows_waits_for_a_second(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    lone = Web({"es_bajas": [hit("sinfirma.ejemplo.invalid", "p", "Lo de Palacios", text="Tomás Palacios, operado del menisco, informó el club.")]}, {"Lo de Palacios": OPERATED})
    assert go(conn, lone).counts["page_of_a_story_not_shown"] == 1
    key = key_of(conn, titled=False)
    later = AT + timedelta(hours=3)
    second = Web({"es_bajas": [hit("diario.desconocido.invalid", "p", "Palacios, sin pretemporada", hours=1, at=later, text="El central Palacios pasó por el quirófano.")]},
                 {"Palacios, sin pretemporada": {**OPERATED, "headline": "Estudiantes Ejemplo pierde a Tomás Palacios para la pretemporada", "stated_as": "reported",
                                                 "claim": "Tomás Palacios no podrá trabajar con Estudiantes Ejemplo en enero: lo operaron."}})
    go(conn, second, at=later)
    assert lone.looked == [] and second.looked == ["Palacios, sin pretemporada"], "it is looked at the day the second outlet comes (IA-611)"
    assert one(conn, "SELECT headline_es FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1", key) == \
        "Estudiantes Ejemplo pierde a Tomás Palacios para la pretemporada"


def test_two_pages_that_cannot_both_be_true_leave_the_list_until_the_club_speaks(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    def latest(key: str) -> tuple[Any, ...]:
        return tuple(conn.execute("SELECT headline_es, level, status FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1", (key,)).fetchone() or ())

    go(conn, Web({"es_bajas": [hit("radio.ejemplo.invalid", "p", "Palacios, al quirófano", text="Tomás Palacios, operado del menisco: baja.")]},
                 {"Palacios, al quirófano": {**OPERATED, "stated_as": "reported"}}))
    key = key_of(conn)
    assert latest(key) == (OPERATED["headline"], "un_medio", "activa")
    later = AT + timedelta(hours=3)
    denied = Web({"es_bajas": [hit("diario.desconocido.invalid", "p", "Palacios no se opera", hours=1, at=later, text="Tomás Palacios no pasará por el quirófano.")]},
                 {"Palacios no se opera": {**OPERATED, "stated_as": "reported", "headline": "Tomás Palacios evita el quirófano y llega a la pretemporada",
                                           "claim": "Tomás Palacios no se operará y hará la pretemporada completa con Estudiantes Ejemplo."}},
                 {"Palacios no se opera": {"others": "contradict", "others_fault": "Uno dice que lo operaron; el otro, que no se opera."}})
    c = go(conn, denied, at=later).counts
    assert denied.others == {"Palacios no se opera": ["ejemplo"]} and (c["look_against_another"], c["page_of_a_disputed_story"], c["match_told"]) == (1, 1, 0)
    assert latest(key) == (None, "un_medio", "activa"), "nobody backs the other, and nobody is shown either"
    third = AT + timedelta(hours=6)
    conn.execute("INSERT INTO ai.sources (domain, tier, added_by, added_at) VALUES ('club.oficial.invalid', 'club', 'owner', %s)", (AT,))
    official = Web({"es_bajas": [hit("club.oficial.invalid", "p", "Parte médico oficial", hours=1, at=third, text="Tomás Palacios fue intervenido con éxito.")]},
                   {"Parte médico oficial": {**OPERATED, "headline": "Estudiantes Ejemplo confirma la operación de Tomás Palacios",
                                             "claim": "Estudiantes Ejemplo comunicó que Tomás Palacios fue operado y no hará la pretemporada."}})
    go(conn, official, at=third)
    assert latest(key) == ("Estudiantes Ejemplo confirma la operación de Tomás Palacios", "oficial", "activa")


def test_the_title_grouper_leaves_its_stories_alone_and_a_withdrawn_one_stays_withdrawn(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    go(conn, FIRST)
    key = key_of(conn)
    w = store.write_item(conn, store.Article(url="https://oficial.ejemplo.invalid/palacios", source_name="oficial", fingerprint_text="x", found_via="rss",
                                             seen_at=AT + timedelta(minutes=5), written_by="signals-v1", source_title="Palacios, al quirófano"), POLICY)
    assert w.id is not None
    pipeline.run_pass(conn, at=AT + timedelta(minutes=10), env={"FBI_NEWS_STORIES": "shadow"}, policy=POLICY, linker_world=({}, {}), typed=False, commit=False)
    assert one(conn, "SELECT story_key FROM news.item_story WHERE item_id = %s", w.id) != key
    assert one(conn, "SELECT max(version) FROM news.stories WHERE story_key = %s AND written_by <> %s", key, sweep.VERSION) is None
    store.revise_story(conn, key, at=AT + timedelta(hours=1), written_by="moderation-v1", decided_by="owner", status="retirada", status_reason="a petición")
    later = AT + timedelta(hours=4)
    go(conn, Web({"es_bajas": [hit("sinfirma.ejemplo.invalid", "palacios-3", "La operación de Palacios", hours=1, at=later, text="Tomás Palacios, operado.")]},
                 {"La operación de Palacios": {**OPERATED, "headline": "La operación de Tomás Palacios salió bien", "claim": OPERATED["claim"]}}), at=later)
    assert one(conn, "SELECT status FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1", key) == "retirada"


def next_of(c: psycopg.Connection[Any], club: dict[str, int], *, days: float = 3) -> int:
    """A match ahead between the two clubs of the world."""
    season = one(c, "SELECT competition_season_id FROM core.fixtures WHERE home_team_id = %s LIMIT 1", club["home"])
    return int(one(c, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short) "
                      "VALUES (%s, %s, %s, %s, %s, 'scheduled', 'NS') RETURNING id", 98500900 + round(days), season, club["home"], club["away"], AT + timedelta(days=days)))


COACH = {"claim": "Ricardo Zielinski es el nuevo entrenador de Quilmes Ejemplo y dirigirá desde esta semana.", "headline": "Zielinski toma el mando de Quilmes Ejemplo",
         "type": "coach", "stated_as": "official", "teams": ["Quilmes Ejemplo"], "person": "Ricardo Zielinski", "country": "Argentina", "hook": "routine",
         "hook_why": "Interesa a la afición de ese club."}
RUMOUR = {"claim": "Quilmes Ejemplo sigue de cerca a Tomás Palacios y podría hacer una oferta en enero.", "headline": "Quilmes Ejemplo pone el ojo en Tomás Palacios",
          "type": "transfer", "stated_as": "rumour", "teams": ["Quilmes Ejemplo", "Estudiantes Ejemplo"], "person": "Tomás Palacios", "country": "Argentina",
          "hook": "routine", "hook_why": "Un rumor entre dos clubes."}


def world_with_a_bench(*, coach: Mapping[str, Any] = COACH) -> Web:
    return Web({"es_ultima_hora": [
        hit("diario.ejemplo.invalid", "dt", "Quilmes ya tiene técnico", text="El club anunció a Ricardo Zielinski, que firmó hasta junio con Quilmes Ejemplo."),
        hit("radio.ejemplo.invalid", "palacios", "Palacios, al quirófano", text="Estudiantes Ejemplo informó: Tomás Palacios, operado del menisco."),
        hit("otra.ejemplo.invalid", "rumor", "Interés por un central", text="En Quilmes Ejemplo gusta Tomás Palacios, de Estudiantes Ejemplo.")]},
        {"Quilmes ya tiene técnico": coach, "Palacios, al quirófano": OPERATED, "Interés por un central": RUMOUR})


def test_a_story_read_by_hand_leaves_the_page_and_no_later_sweep_brings_it_back(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    """IA-616: «Néstor Lorenzo sigue cuatro años más», and its page said the federation had offered them."""
    go(conn, FIRST)
    key = key_of(conn)
    assert ia_general_news.hold(conn, key, "los cuatro años son una oferta", at=AT, apply=False) == {
        "story": key, "held": False, "status": "activa", "dry_run": True}
    assert ia_general_news.hold(conn, key, "los cuatro años son una oferta", at=AT + timedelta(minutes=1), apply=True)["held"]
    page = news_v2.build_front(conn, at=AT + timedelta(minutes=5), followed=None, publish=news_v2.publisher(conn)).front
    assert page is not None and isinstance(page.lead_story, Missing) and [c.id for c in page.queue.items] == [key]
    (act,) = moderation.log_of(conn, [key])
    assert (act.rule, act.requested_by, act.decided_by) == ("lectura_a_mano", "sistema", "system") and "una oferta" in act.reason
    go(conn, Web({}, {}), at=AT + timedelta(hours=3))
    assert one(conn, "SELECT status FROM news.stories WHERE story_key = %s ORDER BY version DESC LIMIT 1", key) == "en_moderacion"
    assert ia_general_news.hold(conn, "st-gen-no-existe", "x", at=AT, apply=True)["status"] is None
    rows = ia_general_news.pages(conn, since=AT - timedelta(days=2), kind=None)
    assert "retirada de la vista" in ia_general_news.text_of(rows)


def test_what_it_tells_of_a_club_is_told_in_its_next_match_too(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    f = next_of(conn, club)
    counts = go(conn, world_with_a_bench()).counts
    rows = {r[0]: r[1:] for r in conn.execute(
        "SELECT attributes->>'news_type', team_id, story_key, kind, attributes->>'news_level', attributes->>'applies_to', attributes->>'query_bucket', "
        "attributes->>'from_story', event_at FROM ai.evidence WHERE fixture_id = %s", (f,)).fetchall()}
    assert set(rows) == {"coach", "transfer"} and counts["match_told"] == 2, "routine for the world, news for that match; who plays is the match's own search to say"
    assert rows["coach"][:6] == (club["away"], f"web-news:{f}:away:coach:ricardo zielinski", "coach", "alta", "this_match", "general")
    assert rows["transfer"][0] == club["away"] and rows["transfer"][3:5] == ("sin_efecto", "later"), "once in a match that is of both, under the main one"
    assert counts["match_of_another_type"] == 1 and str(rows["coach"][6]).startswith(sweep.STORY_PREFIX) and rows["coach"][7] == AT + timedelta(days=3)
    items = match_news.stored_items(conn, f, at=AT + timedelta(minutes=1), news=True)
    assert {i.news_type for i in items} == {"coach", "transfer"} and not match_news.stored_items(conn, f, at=AT + timedelta(minutes=1))
    told = job.context_news(conn, f, home_id=club["home"], away_id=club["away"], at=AT + timedelta(minutes=1))
    assert [n.news_type for n in told] == [], "an outlet nobody knows is a rumour until a second one tells it: the chronicle waits"
    # the owner withdraws the story: it leaves the match as well
    store.revise_story(conn, str(rows["coach"][6]), at=AT + timedelta(hours=1), written_by="moderation-v1", decided_by="owner", status="retirada",
                       status_reason="a petición")
    assert {i.news_type for i in match_news.stored_items(conn, f, at=AT + timedelta(hours=1), news=True)} == {"transfer"}


def test_the_chronicle_of_the_match_is_given_what_a_known_outlet_tells(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    f = next_of(conn, club)
    conn.execute("INSERT INTO ai.sources (domain, tier, added_by, added_at) VALUES ('diario.ejemplo.invalid', 'media', 'owner', %s)", (AT,))
    go(conn, world_with_a_bench())
    told = job.context_news(conn, f, home_id=club["home"], away_id=club["away"], at=AT + timedelta(minutes=1))
    assert [(n.news_type, n.level, n.side, n.person) for n in told] == [("coach", "alta", "away", "Ricardo Zielinski")], "a rumour is for the tab alone"


def test_a_match_too_far_or_words_too_near_the_page_are_not_told_in_it(conn: psycopg.Connection[Any], club: dict[str, int]) -> None:
    f = next_of(conn, club, days=9)
    counts = go(conn, world_with_a_bench()).counts
    assert not counts["match_told"] and one(conn, "SELECT count(*) FROM ai.evidence WHERE fixture_id = %s", f) == 0
    near = next_of(conn, club, days=2)
    copied = {**COACH, "claim": "El club anunció a Ricardo Zielinski, que firmó hasta junio con Quilmes Ejemplo.", "headline": "Quilmes Ejemplo ya tiene entrenador nuevo"}
    w = Web({"es_ultima_hora": [hit("diario.ejemplo.invalid", "dt-2", "Quilmes ya tiene técnico", at=AT + timedelta(hours=4),
                                    text="El club anunció a Ricardo Zielinski, que firmó hasta junio con Quilmes Ejemplo.")]}, {"Quilmes ya tiene técnico": copied})
    counts = go(conn, w, at=AT + timedelta(hours=4)).counts
    assert counts["words_too_near_the_page"] == 1 and not counts["match_told"]
    assert one(conn, "SELECT count(*) FROM ai.evidence WHERE fixture_id = %s", near) == 0


def test_the_front_page_serves_it_with_its_labels_and_only_while_the_rule_lets_it(conn: psycopg.Connection[Any], club: dict[str, int],
                                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    go(conn, FIRST)
    key = key_of(conn)
    monkeypatch.setattr(source_policy, "load", lambda _c: POLICY)
    page = news_v2.build_front(conn, at=AT + timedelta(minutes=5), followed=news_v2.Followed(frozenset({club["home"]}), frozenset()),
                               publish=news_v2.publisher(conn)).front
    assert page is not None and not isinstance(page.lead_story, Missing) and page.lead_story.id == key
    lead = page.lead_story
    assert (lead.headline_es, lead.news_type, lead.weight, lead.sources_count, lead.highlight) == (OPERATED["headline"], "absence", "alta", 2, True)
    assert not page.featured.items, "the story with no headline of ours is no card"
    assert [c.id for c in page.mine.items] == [key] and [c.id for c in page.breaking.items] == [key]
    monkeypatch.setenv(source_policy.POLICY_ENV, "enforce")
    strict = news_v2.build_front(conn, at=AT + timedelta(minutes=5), followed=None, publish=news_v2.publisher(conn)).front
    assert strict is not None and not isinstance(strict.lead_story, Missing) and [s.name for s in strict.lead_story.sources] == ["radio.ejemplo.invalid"], \
        "once the strict rule is signed, a site nobody has reviewed is not shown"


def test_a_search_given_up_for_money_is_written_down_once_and_waits_for_the_next_turn(conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sweep, "may_search", lambda *a, **k: "day_reserve")
    w = Web({}, {})
    r = go(conn, w)
    assert (w.asked, r.counts["cut_day_reserve"]) == (0, 1)
    row = conn.execute("SELECT status, cost_usd, error FROM ai.usage WHERE prompt_version = %s AND at = %s", (sweep.VERSION, AT)).fetchall()
    assert row == [("over_budget", Decimal("0"), "general news not searched: day_reserve")]
    assert go(conn, w, at=AT + timedelta(minutes=30)).skipped == "not_due"


def test_the_owner_s_morning_message_counts_the_sweeps_made_and_the_ones_given_up(conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    go(conn, Web({}, {}))
    monkeypatch.setattr(sweep, "may_search", lambda *a, **k: "day_reserve")
    go(conn, Web({}, {}), at=AT + timedelta(hours=3))
    assert exa_cuts.general_news(conn, AT, AT + timedelta(days=1)) == exa_cuts.GeneralNews(1, 1, Decimal("0.056"))
    assert exa_cuts.general_news(conn, AT + timedelta(days=1), AT + timedelta(days=2)) is None


def test_its_own_month_stops_it_before_the_figure_the_owner_was_asked(conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    assert sweep.may_search(conn, SETTINGS, at=AT) is None
    Book(conn).record(at=AT - timedelta(days=2), purpose="web_search", tier="search", provider="exa", model="exa", usage=None, cost=Decimal("14.30"), status="ok",
                      prompt_version=sweep.VERSION, input_hash="x")
    assert sweep.may_search(conn, SETTINGS, at=AT) == "tope_95"


def test_off_it_asks_nothing(conn: psycopg.Connection[Any]) -> None:
    w = Web({}, {})
    r = sweep.run(conn, at=AT, env={}, policy=POLICY, settings=SETTINGS, search=w.search, call=w.call, commit=False)
    assert r.skipped == "off" and w.asked == 0
