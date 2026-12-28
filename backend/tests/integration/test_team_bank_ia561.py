"""IA-561 on a real database (the owner's fifth axis, step 5): the bank of a team read from what is stored - the absence told for the
last match carried to the next one, checked against the official list, as of a moment; who the player is, by his id or by his name;
what is not the bank's to read; the rights the collector keeps beside each fact of the web; and the owner's command line. No network,
no model. The world: Alfa FC played Beta FC two days ago and visits Gama FC tomorrow; Delantero Uno and Portero Uno play for Alfa FC.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from scripts import ia_team_bank

from fbi.ai import source_policy, team_bank
from fbi.ai.evidence import EvidenceIn, store

from .conftest import Seed
from .test_ai_research_entities import AT, STRIKER, WINGER, World, build
from .test_web_fact_schema_writer import DATED, OUT, collect, extractor, rights, rows

pytestmark = pytest.mark.integration
H = timedelta(hours=1)
KEEPER = 91002
OUTLET, SECOND, BLOG = "elespectador.com", "marca.com", "fan-blog.example.org"


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    """Alfa - Beta kicked off two days ago; Gama - Alfa kicks off in a day."""
    yield build(db, kickoff_a=AT - 48 * H)


def fact(w: World, fixture: int, source: str, player: str, squad: int | None, *, team: int | None = None, kind: str = "injury",
         assertion: str = "out", at: datetime | None = None, more: dict[str, Any] | None = None) -> int:
    """A fact of the web as v1's collector stores it: the player by the name it wrote and, when the squads told him, his id."""
    at = at or (w.kickoff_a if fixture == w.a else w.kickoff_b) - 5 * H
    item = EvidenceIn(
        fixture_id=fixture, team_id=team or w.alfa, kind=kind, claim=f"{player} no jugará el partido.", origin="web", source_name=source,
        retrieved_at=at, source_url=f"https://{source}/{fixture}/{player.lower().replace(' ', '-')}/{kind}",
        story_key=f"web:{fixture}:{team or w.alfa}:{player.lower()}:{kind}:{assertion}", assertion=assertion,  # type: ignore[arg-type]
        attributes={"player_name": player} | ({} if squad is None else {"squad_player_id": squad}) | (more or {}))
    return store(w.db, item, at=at)[0]


def piece_of_news(w: World, fixture: int, source: str, *, at: datetime) -> int:
    """What the reader of the news stores (IA-555): a statement, under its type and its level, naming no player."""
    item = EvidenceIn(fixture_id=fixture, team_id=w.alfa, kind="news", claim="El técnico dijo que el equipo llega bien.", origin="web",
                      source_name=source, retrieved_at=at, source_url=f"https://{source}/{fixture}/rueda-de-prensa",
                      story_key=f"web-news:{fixture}:home:statement:pedro mister", assertion="info",
                      attributes={"news_type": "statement", "news_level": "baja", "speaker": "Pedro Míster"})
    return store(w.db, item, at=at)[0]


def lineup(w: World, seed: Seed, fixture: int, side: str, players: list[int], *, at: datetime) -> None:
    w.db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, formation, payload_hash, fetched_at) "
                 "VALUES (%s, %s, 'api-football', '4-3-3', %s, %s)", (fixture, side, seed.payload_hash, at))
    for n, player in enumerate(players):
        w.db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, is_starter) "
                     "VALUES (%s, %s, 'api-football', %s, %s)", (fixture, side, player, n < 11))


def told(w: World, seed: Seed) -> dict[str, int]:
    """What was said for the match already played, and its official list: Alfa FC named eighteen players, neither of the two."""
    ids = {"striker": fact(w, w.a, OUTLET, "Delantero Uno", STRIKER), "again": fact(w, w.a, SECOND, "Delantero Uno", STRIKER),
           "keeper": fact(w, w.a, BLOG, "Portero Uno", None)}  # stored before IA-553: his name, not his id
    lineup(w, seed, w.a, "home", list(range(800, 818)), at=w.kickoff_a - H)
    return ids


def test_the_absence_told_for_the_last_match_is_carried_to_the_next_one(world: World, seed: Seed) -> None:
    ids = told(world, seed)
    got = team_bank.read(world.db, [world.alfa], at=AT)
    assert [(m.fixture_id, m.rival, m.listed is not None, m.ahead) for m in got.matches[world.alfa]] == [
        (world.a, "Beta FC", True, False), (world.b, "Gama FC", False, True)]
    sheet = team_bank.sheet(got, world.alfa)
    assert sheet.match is not None and sheet.match.fixture_id == world.b and sheet.last_list_at == world.kickoff_a
    striker, keeper = sorted(sheet.lines, key=lambda e: e.player)
    assert (striker.player, striker.validity, striker.reason, striker.state) == (STRIKER, "carried", "nothing_new_since", "out")
    assert (striker.sources, striker.evidence, striker.fixture_id) == ((OUTLET, SECOND), (ids["striker"], ids["again"]), world.a), "one line"
    assert (striker.told_at, striker.checked_at, striker.missed) == (world.kickoff_a, world.kickoff_a, 0)
    assert (keeper.player, keeper.name, keeper.validity) == (KEEPER, "Portero Uno", "carried"), "told by the squad from his name"
    assert [c.what for c in sheet.history[STRIKER]] == ["told_out", "not_listed"]
    # said again for the new match, it is that match's own word - and one line
    fact(world, world.b, OUTLET, "Delantero Uno", STRIKER, at=AT - H)
    again = team_bank.sheet(team_bank.read(world.db, [world.alfa], at=AT), world.alfa)
    assert [(e.player, e.validity, e.fixture_id, e.since) for e in again.lines] == [(STRIKER, "current", world.b, world.kickoff_a),
                                                                                   (KEEPER, "carried", world.a, world.kickoff_a)]
    # every team at once (the measure): the same answer, and the rival's bank beside it
    everyone = team_bank.read(world.db, None, at=AT)
    assert team_bank.sheet(everyone, world.alfa) == again and {world.alfa, world.beta, world.gama} <= set(everyone.matches)


def test_nothing_read_after_the_moment_counts(world: World, seed: Seed) -> None:
    told(world, seed)
    late = fact(world, world.a, OUTLET, "Portero Uno", KEEPER, kind="suspension", at=world.kickoff_a + H)  # read after its own kick-off
    eve = world.kickoff_a - 2 * H  # before the official list was read
    before = team_bank.read(world.db, [world.alfa], at=eve)
    first = before.matches[world.alfa][0]
    assert (first.fixture_id, first.listed, first.ahead) == (world.a, None, True), "no list yet, and still to play"
    sheet = team_bank.sheet(before, world.alfa)
    assert sheet.match is not None and sheet.match.fixture_id == world.a and sheet.last_list_at is None
    assert [(e.player, e.validity, e.checked_at) for e in sheet.lines] == [(STRIKER, "current", None), (KEEPER, "current", None)]
    assert all(late not in e.evidence for e in team_bank.sheet(team_bank.read(world.db, [world.alfa], at=AT), world.alfa).lines)
    # the day before anything was read: nothing
    nothing = team_bank.sheet(team_bank.read(world.db, [world.alfa], at=world.kickoff_a - 24 * H), world.alfa)
    assert nothing.lines == () and nothing.history == {}


def test_what_is_not_the_banks_to_read(world: World, seed: Seed) -> None:
    told(world, seed)
    fact(world, world.a, OUTLET, "Extremo Dos", None)                                          # written under Alfa FC: a player of Beta FC
    fact(world, world.a, OUTLET, "Nadie Conocido", None)                                       # nobody of the two squads
    fact(world, world.a, OUTLET, "Delantero Uno", STRIKER, kind="news", assertion="info")      # another kind
    fact(world, world.a, SECOND, "Pedro Míster", None, kind="doubtful", assertion="info")      # says nothing of who plays
    news = piece_of_news(world, world.a, SECOND, at=AT - 60 * H)                               # the reader of the news wrote it
    typed = store(world.db, EvidenceIn(  # research v2 wrote it: a claim with its subject
        fixture_id=world.a, team_id=world.alfa, kind="suspension", claim="Portero Uno está sancionado.", origin="web", source_name=BLOG,
        retrieved_at=world.kickoff_a - 6 * H, source_url=f"https://{BLOG}/v2", story_key=f"v2:{world.a}:portero uno", assertion="out",
        attributes={"player_name": "Portero Uno", "squad_player_id": KEEPER}, claim_type="OUT", subject_type="PLAYER", subject_id=KEEPER),
        at=world.kickoff_a - 6 * H)[0]
    got = team_bank.read(world.db, [world.alfa, world.beta], at=AT)
    assert got.left == {"player not told": 1, "says nothing of who plays": 1}
    alfa, beta = team_bank.sheet(got, world.alfa), team_bank.sheet(got, world.beta)
    assert sorted(e.player for e in alfa.lines) == [STRIKER, KEEPER] and all(typed not in e.evidence for e in alfa.lines)
    assert [(e.player, e.kinds) for e in alfa.lines if e.player == KEEPER] == [(KEEPER, ("injury",))], "what research v2 wrote is another bank"
    assert [(e.player, e.validity) for e in beta.lines] == [(WINGER, "carried")], "the fact goes to the bank of HIS team"
    only_alfa = team_bank.read(world.db, [world.alfa], at=AT)
    assert world.beta not in only_alfa.words and team_bank.sheet(only_alfa, world.alfa) == alfa, "asked for one team, the other's is not kept"
    # the news of the team, newest first; what was outdated is not shown
    told_news = team_bank.news(world.db, world.alfa, [world.a, world.b], at=AT)
    assert [(n["id"], n["news_type"], n["news_level"]) for n in told_news] == [(news, "statement", "baja")]
    world.db.execute("UPDATE ai.evidence SET status = 'OUTDATED' WHERE id = %s", (news,))
    assert team_bank.news(world.db, world.alfa, [world.a, world.b], at=AT) == []


def test_a_list_that_is_not_whole_checks_nothing(world: World, seed: Seed) -> None:
    told(world, seed)
    world.db.execute("DELETE FROM core.fixture_lineup_players WHERE fixture_id = %s AND provider_player_id = 817", (world.a,))
    sheet = team_bank.sheet(team_bank.read(world.db, [world.alfa], at=AT), world.alfa)
    assert sheet.last_list_at is None and [(e.missed, e.checked_at) for e in sheet.lines] == [(0, None), (0, None)], "seventeen names"


def test_a_player_the_official_list_named_is_not_carried(world: World, seed: Seed) -> None:
    fact(world, world.a, OUTLET, "Delantero Uno", STRIKER)
    fact(world, world.a, OUTLET, "Portero Uno", KEEPER, kind="suspension")
    lineup(world, seed, world.a, "home", [STRIKER, *range(800, 817)], at=world.kickoff_a - H)
    sheet = team_bank.sheet(team_bank.read(world.db, [world.alfa], at=AT), world.alfa)
    assert [(e.player, e.validity, e.reason) for e in sheet.lines] == [(KEEPER, "expired", "suspension_of_another_match")]
    assert [c.what for c in sheet.history[STRIKER]] == ["told_out", "listed"], "what was said and what the list did stay in his history"


def test_the_matches_ahead_and_the_names_of_the_teams(world: World) -> None:
    ahead = team_bank.ahead(world.db, at=AT, within=timedelta(hours=48))
    assert [(int(f["id"]), int(f["home_team_id"]), int(f["away_team_id"])) for f in ahead] == [(world.b, world.gama, world.alfa)]
    assert team_bank.ahead(world.db, at=AT, within=timedelta(hours=12)) == []
    world.db.execute("UPDATE core.fixtures SET status_short = 'PST' WHERE id = %s", (world.b,))
    assert team_bank.ahead(world.db, at=AT, within=timedelta(hours=48)) == [], "a postponed match is not ahead"
    assert team_bank.sheet(team_bank.read(world.db, [world.alfa], at=AT), world.alfa).match is None
    assert team_bank.names(world.db, [world.alfa, world.gama]) == {world.alfa: "Alfa FC", world.gama: "Gama FC"}


# ── the rights of a source, kept beside each fact of the web ──────────────────────────────────────────────────────────────

def test_the_collector_keeps_beside_each_fact_what_may_be_done_with_its_source(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = build(db, kickoff_a=AT + 20 * H)
    out = collect(w, [DATED], extractor((DATED, OUT)))
    assert out.created == 1
    (row,) = rows(w.db, w.a)
    kept = row["attributes"]["rights"]
    assert kept == rights(w.db, DATED.url, "injury")["rights"] and set(kept) == {"state", "signed", "store", "publish", "authority", "registry"}
    policy = source_policy.load(w.db)
    assert policy is not None and kept["state"] == policy.standing(DATED.url).state and kept["registry"] == policy.version
    counted = team_bank.provenance(w.db, at=AT + H, days=1)
    web = next(r for r in counted if r["origin"] == "web" and not r["news"])
    assert (web["facts"], web["source"], web["link"], web["published"], web["match"], web["team"], web["about"], web["status"], web["rights"]) == (1,) * 9
    assert (web["names_player"], web["player_told"], web["checked_again"]) == (1, 1, 0)
    assert web["may_be_shown"] == int(kept["publish"] in ("summary", "link"))


# ── the owner's command line ──────────────────────────────────────────────────────────────────────────────────────────────

def test_what_the_owner_reads(world: World, seed: Seed) -> None:
    told(world, seed)
    fact(world, world.a, OUTLET, "Lateral Tres", 91003, kind="suspension")
    piece_of_news(world, world.a, SECOND, at=AT - 60 * H)
    got = team_bank.read(world.db, [world.alfa], at=AT)
    sheet = team_bank.sheet(got, world.alfa)
    text = "\n".join(ia_team_bank.sheet_lines(sheet, "Alfa FC", team_bank.news(world.db, world.alfa, [world.a, world.b], at=AT), top=10))
    assert "team-bank-v1 · Alfa FC" in text and "para el partido contra Gama FC del 27-oct 7:00 a. m." in text, "Colombia's hour"
    assert "última convocatoria oficial leída: 24-oct" in text
    assert "ARRASTRADO DE PARTIDOS ANTERIORES (nadie ha vuelto a hablar de él) (2)" in text
    assert f"Delantero Uno [{STRIKER}] · baja (lesión) · 2 fuentes (elespectador.com, marca.com) · dicho para el partido del 24-oct" in text
    assert "convocatorias perdidas desde la noticia: 0 (última comprobada: 24-oct) · sin historial de convocatorias" in text
    assert "YA NO VALE: CADUCÓ (1)" in text and "sanción de otro partido" in text
    assert "HISTORIAL" in text and "24-oct baja (2) → 24-oct no convocado" in text
    assert "NOTICIAS DEL EQUIPO (14 días; 1)" in text and "statement · nivel baja" in text
    tally: team_bank.Tally = {}
    everyone = team_bank.read(world.db, None, at=AT, ahead=timedelta(0))
    for team, matches in everyone.matches.items():
        team_bank.judge(matches, everyone.words.get(team, {}), since=AT - timedelta(days=35), into=tally)
    assert tally == {("new_at_this_match", "out"): [3, 3]}, "one match with a list: three absences told for it, all true"
    measured = "\n".join(ia_team_bank.measure_lines(tally, days=35, teams=3, left=everyone.left))
    assert "baja que aparece por primera vez en este partido" in measured and "3 de 3" in measured and "100.0 %" in measured
    shown = "\n".join(ia_team_bank.provenance_lines(team_bank.provenance(world.db, at=AT, days=7), days=7))
    assert "web · quién juega" in shown and "web · noticias" in shown and "7 · estado de vigencia: no se guarda, se calcula al leer" in shown
