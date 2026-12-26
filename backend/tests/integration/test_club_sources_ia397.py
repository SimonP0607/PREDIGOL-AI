"""IA-397 on a real database: the owner's list of club sites into ``ai.sources`` (plan, apply, revert, the command), and the ladder reading
whose team a club's site speaks of (``fbi.ai.club_sources``, ``fbi.ai.evidence``)."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import club_sources, evidence, source_registry
from fbi.ai.evidence import EvidenceIn

from .conftest import Seed

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
KICKOFF = AT + timedelta(hours=8)


def site(db: psycopg.Connection, domain: str, name: str | None, *, tier: str = "club", added_by: str = "owner") -> None:
    db.execute("INSERT INTO ai.sources (domain, tier, name, added_by, added_at) VALUES (%s, %s, %s, %s, %s) "
               "ON CONFLICT (domain) DO UPDATE SET tier = EXCLUDED.tier, name = EXCLUDED.name, notes = NULL, added_by = EXCLUDED.added_by",
               (domain, tier, name, added_by, AT))


def item(seed: Seed, *, domain: str, team: int, player: int = 7, published: datetime | None = AT - timedelta(hours=6)) -> EvidenceIn:
    return EvidenceIn(fixture_id=seed.fixture_id, team_id=team, kind="injury", claim=f"Jugador {player} no jugará, según {domain}", origin="web",
                      source_name=domain, retrieved_at=AT - timedelta(hours=1), story_key=f"ia397:{domain}:{team}:{player}", assertion="out",
                      provider_player_id=player, source_url=f"https://www.{domain}/noticia/{player}", published_at=published)


def typed(seed: Seed, *, domain: str, team: int, player: int = 9) -> EvidenceIn:
    return EvidenceIn(fixture_id=None, team_id=team, kind="injury", claim=f"Jugador {player}: OUT según {domain}", origin="web",
                      source_name=domain, retrieved_at=AT - timedelta(hours=1), story_key=f"w2:e:PLAYER:{player}:OUT:{domain}", assertion="out",
                      provider_player_id=player, source_url=f"https://{domain}/n/{player}", published_at=AT - timedelta(hours=6),
                      attributes={"extract_version": "extract-v2", "player_name": f"Jugador {player}", "claim_type": "OUT"},
                      claim_type="OUT", subject_type="PLAYER", subject_id=player)


def put(db: psycopg.Connection, it: EvidenceIn) -> int:
    evidence_id, created = evidence.store(db, it, at=AT)
    assert created
    return evidence_id


def status_of(db: psycopg.Connection, evidence_id: int) -> tuple[str, str, str]:
    row = db.execute("SELECT status, status_reason, source_tier FROM ai.evidence WHERE id = %s", (evidence_id,)).fetchone()
    assert row is not None
    return str(row[0]), str(row[1]), str(row[2])


def refresh(db: psycopg.Connection, seed: Seed) -> None:
    evidence.refresh_statuses(db, seed.fixture_id, at=AT, kickoff=KICKOFF, lineup_starters={}, absences_checked_at=None)


def test_a_dated_statement_on_a_clubs_site_about_its_own_team_is_official(db: psycopg.Connection, seed: Seed) -> None:
    site(db, "manutd.com", "Manchester United")
    own = put(db, item(seed, domain="manutd.com", team=seed.home_team_id))
    refresh(db, seed)
    assert status_of(db, own) == ("CONFIRMED", "an official source (club) with a date", "club")


def test_what_a_clubs_site_says_of_the_other_team_informs_and_does_not_confirm(db: psycopg.Connection, seed: Seed) -> None:
    site(db, "manutd.com", "Manchester United")
    about_liverpool = put(db, item(seed, domain="manutd.com", team=seed.away_team_id))
    refresh(db, seed)
    assert status_of(db, about_liverpool) == ("PROBABLE", "one media source", "club")


def test_an_undated_page_of_the_club_about_itself_is_probable_never_a_rumour(db: psycopg.Connection, seed: Seed) -> None:
    site(db, "manutd.com", "Manchester United")
    undated = put(db, item(seed, domain="manutd.com", team=seed.home_team_id, published=None))
    refresh(db, seed)
    assert status_of(db, undated)[:2] == ("PROBABLE", "one club source")


def test_a_club_site_nobody_named_keeps_the_standing_it_had(db: psycopg.Connection, seed: Seed) -> None:
    site(db, "liverpoolfc.com", None, added_by="seed")
    about_united = put(db, item(seed, domain="liverpoolfc.com", team=seed.home_team_id))
    refresh(db, seed)
    assert status_of(db, about_united)[:2] == ("CONFIRMED", "an official source (club) with a date")


def test_research_v2_reads_whose_team_a_club_speaks_of_with_the_match_being_prepared(db: psycopg.Connection, seed: Seed) -> None:
    site(db, "manutd.com", "Manchester United")
    own = put(db, typed(seed, domain="manutd.com", team=seed.home_team_id, player=9))
    other = put(db, typed(seed, domain="manutd.com", team=seed.away_team_id, player=11))
    evidence.refresh_typed_statuses(db, seed.fixture_id, [seed.home_team_id, seed.away_team_id], at=AT, kickoff=KICKOFF, lineup_starters={})
    assert status_of(db, own)[:2] == ("CONFIRMED", "an official source (club) with a date")
    assert status_of(db, other)[:2] == ("PROBABLE", "one media source")


def test_whose_team_reads_the_teams_aliases(db: psycopg.Connection, seed: Seed) -> None:
    site(db, "manutd.com", "Man Utd FC")
    db.execute("INSERT INTO core.team_aliases (team_id, alias, source, method) VALUES (%s, 'Man Utd FC', 'test', 'manual') ON CONFLICT DO NOTHING",
               (seed.home_team_id,))
    names = club_sources.team_names(db, [seed.home_team_id])
    if "Man Utd FC" not in names[seed.home_team_id]:
        pytest.skip("this database reads the live aliases of AD-H02, which do not take the old table's")
    own = put(db, item(seed, domain="manutd.com", team=seed.home_team_id))
    refresh(db, seed)
    assert status_of(db, own)[:2] == ("CONFIRMED", "an official source (club) with a date")


def _sources(db: psycopg.Connection) -> dict[str, tuple[str, str | None, str | None, str]]:
    return {str(d): (str(t), n, notes, str(by)) for d, t, n, notes, by in
            db.execute("SELECT domain, tier, name, notes, added_by FROM ai.sources").fetchall()}


def _directory(db: psycopg.Connection) -> tuple[list[club_sources.ClubSite], list[str], list[club_sources.ClubSite]]:
    source_registry.load_bundled(db, at=AT)
    every = source_registry.bundled_directory().sources
    sites, shared = club_sources.directory_sites(every)
    known, _ = club_sources.directory_sites(every, verified_only=False)
    return sites, shared, known


def test_the_owners_list_goes_in_as_club_names_the_seeded_ones_and_never_re_tiers_a_domain(db: psycopg.Connection) -> None:
    db.execute("DELETE FROM ai.sources WHERE domain IN ('fck.dk', 'atromitosfc.gr', 'hsv.de', 'mancity.com')")
    site(db, "atromitosfc.gr", None, tier="media", added_by="seed")  # somebody gave it another tier: it is reported, not changed
    site(db, "hsv.de", None, added_by="seed")  # seeded, not in the directory: SEEDED_NAMES names it
    site(db, "mancity.com", None, added_by="seed")  # seeded, in the directory without a checked address: the directory names it
    sites, shared, known = _directory(db)
    p = club_sources.plan(db, sites, shared=shared, known=known)
    assert "fck.dk" in {s.domain for s in p.insert} and ("atromitosfc.gr", "media") in p.other_tier and p.shared == ["dimayor.com.co"]
    assert {s.domain: s.names for s in p.name if s.domain in ("hsv.de", "mancity.com")} == {"hsv.de": ("Hamburger SV",),
                                                                                           "mancity.com": ("Manchester City",)}
    done = club_sources.apply(db, p, at=AT)
    assert done["inserted"] == len(p.insert) and done["named"] == len(p.name)
    now = _sources(db)
    assert now["fck.dk"] == ("club", "F.C. København", club_sources.NOTE, "owner")
    assert now["hsv.de"] == ("club", "Hamburger SV", club_sources.NOTE, "seed")
    assert now["atromitosfc.gr"][:2] == ("media", None)
    again = club_sources.plan(db, sites, shared=shared, known=known)
    assert not again.insert and not again.name and again.counts()["already_named"] >= len(p.insert) + len(p.name)
    assert club_sources.revert(db) == {"deleted": len(p.insert), "unnamed": len(p.name)}
    after = _sources(db)
    assert "fck.dk" not in after and after["hsv.de"] == ("club", None, None, "seed") and after["atromitosfc.gr"][0] == "media"


def _args(**kw: Any) -> argparse.Namespace:
    base: dict[str, Any] = {"apply": False, "revert": False, "confirm_owner": False, "supplement": False}
    return argparse.Namespace(**(base | kw))


class NoCommit:
    """The test's connection, whose transaction the command must not commit (the fixture rolls it back after the test)."""

    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def commit(self) -> None:
        pass

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)


def test_the_command_plans_by_default_and_writes_only_with_the_owners_confirmation(db: psycopg.Connection) -> None:
    from scripts import ia_sources_load

    db.execute("DELETE FROM ai.sources WHERE domain = 'fck.dk'")
    source_registry.load_bundled(db, at=AT)
    conn: Any = NoCommit(db)
    out, code = ia_sources_load.cmd_clubs(conn, _args(), AT)
    assert code == ia_sources_load.OK and out["dry_run"] and out["club_sites"] == 407 and ["fck.dk", "F.C. København"] in out["insert"]
    assert "fck.dk" not in _sources(db)
    refused, code = ia_sources_load.cmd_clubs(conn, _args(apply=True), AT)
    assert code == ia_sources_load.NO and "only the owner" in refused["error"] and "fck.dk" not in _sources(db)
    done, code = ia_sources_load.cmd_clubs(conn, _args(apply=True, confirm_owner=True), AT)
    assert code == ia_sources_load.OK and done["done"]["inserted"] == len(out["insert"]) and _sources(db)["fck.dk"][0] == "club"
    refused, code = ia_sources_load.cmd_clubs(conn, _args(revert=True), AT)
    assert code == ia_sources_load.NO and "fck.dk" in _sources(db)
    undone, code = ia_sources_load.cmd_clubs(conn, _args(revert=True, confirm_owner=True), AT)
    assert code == ia_sources_load.OK and undone["reverted"]["deleted"] == len(out["insert"]) and "fck.dk" not in _sources(db)
