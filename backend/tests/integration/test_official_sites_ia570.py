"""IA-570 on a real database: the lots of official sites go into ``ai.sources`` apart from the directory's and are taken back apart from
them (``fbi.ai.club_sources``, ``python -m scripts.ia_sources_load clubs --supplement``), and a player the stored squad leaves out is told
by the provider's own report or official lists (``fbi.ai.web_players``)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from scripts import ia_sources_load

from fbi.ai import club_sources, web_players
from fbi.ai.club_sources import NOTE, SUPPLEMENT_NOTE, ClubSite

from .conftest import Seed
from .test_ai_research_entities import AT, WINGER, World, build
from .test_club_sources_ia397 import NoCommit, _sources, item, put, refresh, site, status_of

pytestmark = pytest.mark.integration
NOW = datetime(2026, 12, 26, 18, 0, tzinfo=UTC)
OUT_FOR_MONTHS, ONCE_THERE, OLD = 91050, 91051, 91052


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    yield build(db, kickoff_a=AT + timedelta(hours=20))


def _args(*flags: str) -> Any:
    return ia_sources_load.build_parser().parse_args(["clubs", "--supplement", *flags])


def test_the_lots_go_in_and_come_out_apart_from_the_directorys(db: psycopg.Connection[Any]) -> None:
    conn: Any = NoCommit(db)
    sites = club_sources.supplement_sites()
    db.execute("DELETE FROM ai.sources WHERE domain = ANY(%s)", ([s.domain for s in sites],))
    first, second, third = sites[:3]
    site(db, first.domain, "Un medio", tier="media")  # another tier: reported, never changed
    db.execute("INSERT INTO ai.sources (domain, tier, name, notes, added_by, added_at) VALUES ('del-directorio.co', 'club', 'Club Uno', %s, 'owner', %s)", (NOTE, AT))
    before = _sources(db)

    planned, code = ia_sources_load.cmd_clubs(conn, _args(), NOW)
    assert (code, planned["dry_run"], planned["planned"]["insert"]) == (0, True, len(sites) - 1) and planned["other_tier"] == [[first.domain, "media"]]
    refused, code = ia_sources_load.cmd_clubs(conn, _args("--apply"), NOW)
    assert code == 1 and "--confirm-owner" in refused["error"] and _sources(db) == before, "a plan and a refusal write nothing"

    done, code = ia_sources_load.cmd_clubs(conn, _args("--apply", "--confirm-owner"), NOW)
    assert (code, done["done"]) == (0, {"inserted": len(sites) - 1, "named": 0})
    now = _sources(db)
    assert now[second.domain] == ("club", second.name, SUPPLEMENT_NOTE, "owner") and now[third.domain][0] == "club"
    assert now[first.domain][:2] == ("media", "Un medio") and now["del-directorio.co"][2] == NOTE
    again, _ = ia_sources_load.cmd_clubs(conn, _args(), NOW)
    assert again["planned"] == {"insert": 0, "name": 0, "other_tier": 1, "shared": 0, "unnamed": 0, "already_named": len(sites) - 1}

    undone, code = ia_sources_load.cmd_clubs(conn, _args("--revert", "--confirm-owner"), NOW)
    assert (code, undone["reverted"]) == (0, {"deleted": len(sites) - 1, "unnamed": 0}) and _sources(db) == before


def test_a_dated_page_of_one_of_them_about_its_own_team_is_official(db: psycopg.Connection[Any], seed: Seed) -> None:
    p = club_sources.plan_supplement(db, [ClubSite("elunited.co.uk", ("Manchester United",), "GB")])
    assert club_sources.apply(db, p, at=AT, note=SUPPLEMENT_NOTE) == {"inserted": 1, "named": 0}
    own, other = (put(db, item(seed, domain="elunited.co.uk", team=t, player=n)) for n, t in ((7, seed.home_team_id), (8, seed.away_team_id)))
    refresh(db, seed)
    assert status_of(db, own) == ("CONFIRMED", "an official source (club) with a date", "club")
    assert status_of(db, other)[:2] == ("PROBABLE", "one media source"), "of another team it informs, as any club's site"


def _listed(db: psycopg.Connection[Any], world: World, *, home: int, away: int, days_ago: int, side: str, player: int, name: str) -> None:
    """The official list of a match already played names him."""
    row = db.execute("SELECT id FROM core.competition_seasons WHERE competition_id = %s", (world.competition,)).fetchone()
    assert row is not None
    played = NOW - timedelta(days=days_ago)
    fixture = db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                         "VALUES (%s, %s, %s, %s, %s) RETURNING id", (9829000 + days_ago, row[0], home, away, played)).fetchone()
    assert fixture is not None
    db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)",
               (fixture[0], side, _payload(db), played))
    db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) "
               "VALUES (%s, %s, 'api-football', %s, %s, true)", (fixture[0], side, player, name))


def _payload(db: psycopg.Connection[Any]) -> str:
    row = db.execute("SELECT hash FROM raw.ingestion_payloads LIMIT 1").fetchone()
    assert row is not None, "the seed keeps one"
    return str(row[0])


def _reported(db: psycopg.Connection[Any], *, provider_team: int, player: int, name: str, days_ago: int) -> None:
    db.execute("INSERT INTO core.player_absences (source, provider_fixture_id, provider_player_id, provider_team_id, player_name, absence_type, "
               "reason, payload_hash, fetched_at) VALUES ('api-football', %s, %s, %s, %s, 'Missing Fixture', 'Knee Injury', %s, %s)",
               (9828000 + days_ago, player, provider_team, name, _payload(db), NOW - timedelta(days=days_ago)))


def test_who_has_been_out_for_months_is_told_by_the_providers_report_or_its_official_lists(world: World) -> None:
    db = world.db
    _reported(db, provider_team=9820011, player=OUT_FOR_MONTHS, name="Lesionado Largo", days_ago=20)  # Alfa FC's, in no stored squad
    _listed(db, world, home=world.gama, away=world.alfa, days_ago=300, side="away", player=ONCE_THERE, name="Zaguero Antiguo")
    _listed(db, world, home=world.alfa, away=world.gama, days_ago=900, side="home", player=OLD, name="Veterano Lejano")
    _reported(db, provider_team=9820011, player=WINGER, name="Extremo Dos", days_ago=30)  # Beta FC's now: its squad says so
    known = web_players.load(db, home=(world.alfa, "Alfa FC"), away=(world.beta, "Beta FC"), at=NOW)
    assert known.seen == {world.alfa: frozenset({OUT_FOR_MONTHS, ONCE_THERE}), world.beta: frozenset()}, "not the one of two years and a half ago"

    told = web_players.place("Lesionado Largo", "Lesionado Largo sigue de baja.", side="home", known=known)
    assert (told.team_id, told.player_id, told.how) == (world.alfa, OUT_FOR_MONTHS, "seen")
    assert web_players.place("Zaguero Antiguo", "Zaguero Antiguo es duda.", side="home", known=known).player_id == ONCE_THERE
    assert web_players.place("Veterano Lejano", "Veterano Lejano es duda.", side="home", known=known).how == "nobody"
    written_under_the_other = web_players.place("Zaguero Antiguo", "Zaguero Antiguo es baja.", side="away", known=known)
    assert (written_under_the_other.how, written_under_the_other.team_id) == ("nobody", world.beta), "where he played last season moves nothing"
    winger = web_players.place("Extremo Dos", "Extremo Dos es duda.", side="away", known=known)
    assert (winger.how, winger.player_id) == ("own", WINGER), "a player of a squad is told by it, as ever"


def test_who_our_own_history_of_clubs_has_there_today_is_told_too(world: World) -> None:
    """IA-622: the provider gives no squad of the clubs of the seventh division of England, but it does give the transfer that took a player to one."""
    db = world.db
    for player, name, since, until, proof in ((9829901, "Josh Tobin", "2026-08-01", None, "2026-12-01"), (9829902, "Ya Se Fue", "2025-01-01", "2026-07-01", "2026-06-30"),
                                              (9829903, "Hace Mucho", "2020-01-01", None, "2020-05-01")):  # fmt: skip
        db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, %s)", (player, name))
        db.execute("INSERT INTO core.player_spells (provider_player_id, ordinal, provider_team_id, valid_from, valid_to, source, last_evidence, version) "
                   "VALUES (%s, 0, 9820011, %s, %s, 'transfer', %s, 'test')", (player, since, until, proof))
    known = web_players.load(db, home=(world.alfa, "Alfa FC"), away=(world.beta, "Beta FC"), at=NOW)
    assert known.seen[world.alfa] == frozenset({9829901}), "not who left, nor who was there last seen six years ago"
    assert web_players.place("Josh Tobin", "Josh Tobin es baja.", side="home", known=known).how == "seen"
    assert web_players.place("Josh Tobyn", "Josh Tobyn es baja.", side="home", known=known) == web_players.Placed("home", world.alfa, 9829901, "spelt")


def test_who_scored_or_was_booked_for_it_and_the_names_its_lists_write(world: World) -> None:
    """IA-625: of a club with no lists, the events of its matches are all there is of its players; and in the lists a player of the squad has other names."""
    db = world.db
    scorer, booked, assisted, unlucky = 9829911, 9829912, 9829913, 9829914
    _listed(db, world, home=world.alfa, away=world.gama, days_ago=40, side="home", player=ONCE_THERE, name="Zaguero Antiguo")
    row = db.execute("SELECT id FROM core.fixtures WHERE provider_fixture_id = %s", (9829000 + 40,)).fetchone()
    assert row is not None
    for seq, (side, who, name, helper, helper_name, kind, detail) in enumerate((
            ("home", scorer, "Tye Barton", assisted, "Musa Ceesay", "Goal", "Normal Goal"), ("home", booked, "Jack Wood", None, None, "Card", "Yellow Card"),
            ("home", unlucky, "Del Otro Equipo", None, None, "Goal", "Own Goal"))):  # fmt: skip
        db.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, team_side, provider_player_id, player_name, provider_assist_id, assist_name, "
                   "event_type, detail, minute, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, %s, %s, 10, %s, %s)",
                   (row[0], seq, side, who, name, helper, helper_name, kind, detail, _payload(db), NOW))
    for days in (41, 42):
        _listed(db, world, home=world.gama, away=world.beta, days_ago=days, side="away", player=WINGER, name="Yellu Extremo")
    known = web_players.load(db, home=(world.alfa, "Alfa FC"), away=(world.beta, "Beta FC"), at=NOW)
    assert known.seen[world.alfa] == frozenset({ONCE_THERE, scorer, booked, assisted}), "an own goal is of a player of the other team"
    for name, player in (("Tye Barton", scorer), ("Jack Wood", booked), ("Musa Ceesay", assisted)):
        assert web_players.place(name, f"{name} es baja.", side="home", known=known) == web_players.Placed("home", world.alfa, player, "seen")
    assert web_players.place("Yellu Extremo", "Yellu Extremo es baja.", side="away", known=known) == web_players.Placed("away", world.beta, WINGER, "own")
