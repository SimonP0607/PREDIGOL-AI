"""IA-595 on a real database: what each site is, into ``ai.sources`` (plan, apply, revert, the command), and what a story told by two papers says before
and after (``fbi.ai.outlet_sources``, ``fbi.ai.evidence``)."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import evidence, outlet_sources, source_registry
from fbi.ai.evidence import EvidenceIn

from .conftest import Seed

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
KICKOFF = AT + timedelta(hours=8)
PAPERS = ("yorkshirepost.co.uk", "swindonadvertiser.co.uk")


def _sources(db: psycopg.Connection) -> dict[str, tuple[Any, ...]]:
    return {str(r[0]): tuple(r[1:]) for r in db.execute("SELECT domain, tier, name, notes, added_by FROM ai.sources").fetchall()}


def told(db: psycopg.Connection, seed: Seed, player: int, *domains: str) -> list[int]:
    out = []
    for d in domains:
        evidence_id, created = evidence.store(db, EvidenceIn(
            fixture_id=seed.fixture_id, team_id=seed.home_team_id, kind="injury", claim=f"El jugador {player} está lesionado y no juega ({d})", origin="web",
            source_name=d, retrieved_at=AT - timedelta(hours=1), story_key=f"ia595:{player}", assertion="out", source_url=f"https://www.{d}/n/{player}",
            published_at=AT - timedelta(hours=6), attributes={"player_name": f"Jugador {player}"}), at=AT)
        assert created
        out.append(evidence_id)
    return out


def standing(db: psycopg.Connection, seed: Seed, ids: list[int]) -> list[tuple[str, str]]:
    evidence.refresh_statuses(db, seed.fixture_id, at=AT, kickoff=KICKOFF, lineup_starters={}, absences_checked_at=None, failing=frozenset())
    rows = db.execute("SELECT source_tier, status FROM ai.evidence WHERE id = ANY(%s) ORDER BY id", (ids,)).fetchall()
    return [(str(t), str(s)) for t, s in rows]


def _known() -> list[outlet_sources.Outlet]:
    return outlet_sources.outlets(source_registry.bundled_directory().sources)[0]


def test_two_papers_nobody_had_listed_confirm_a_story_once_they_are(db: psycopg.Connection, seed: Seed) -> None:
    before = told(db, seed, 11, *PAPERS)
    assert standing(db, seed, before) == [("unknown", "PROBABLE")] * 2, "what nobody has looked at counts by its record, and never confirms"
    p = outlet_sources.plan(db, _known())
    assert {o.domain for o in p.insert} >= set(PAPERS)
    done = outlet_sources.apply(db, p, at=AT)
    assert done == {"inserted": len(p.insert), "named": len(p.name)}
    assert standing(db, seed, told(db, seed, 12, *PAPERS)) == [("media", "CONFIRMED")] * 2
    assert standing(db, seed, before) == [("unknown", "PROBABLE")] * 2, "a fact keeps the level it was stored with"
    assert standing(db, seed, told(db, seed, 13, PAPERS[0], "vitalfootball.co.uk")) == [("media", "PROBABLE"), ("aggregator", "PROBABLE")], "fans confirm nothing"


def test_a_level_that_was_there_stays_and_revert_takes_back_only_what_was_written(db: psycopg.Connection) -> None:
    evidence.seed_sources(db, at=AT)
    db.execute("INSERT INTO ai.sources (domain, tier, name, notes, added_by, added_at) VALUES ('yorkshirepost.co.uk', 'journalist', 'Otro', NULL, 'owner', %s) "
               "ON CONFLICT (domain) DO UPDATE SET tier = 'journalist', name = 'Otro', notes = NULL", (AT,))
    first = _sources(db)
    p = outlet_sources.plan(db, _known())
    assert ("yorkshirepost.co.uk", "journalist", "media") in p.other_tier and "yorkshirepost.co.uk" not in {o.domain for o in p.insert}
    assert any(o.domain == "marca.com" for o in p.name), "an outlet of the seed gets the name the directory has for it"
    outlet_sources.apply(db, p, at=AT)
    now = _sources(db)
    assert now["yorkshirepost.co.uk"] == first["yorkshirepost.co.uk"]
    assert now["swindonadvertiser.co.uk"] == ("media", "Swindon Advertiser", outlet_sources.NOTE, "owner")
    assert now["marca.com"][:2] == ("media", "Marca") and now["marca.com"][3] == "seed"
    again = outlet_sources.plan(db, _known())
    assert not again.insert and not again.name and again.already >= len(p.insert) + len(p.name)
    assert outlet_sources.revert(db) == {"deleted": len(p.insert), "unnamed": len(p.name)}
    assert _sources(db) == first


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

    def run(**kw: Any) -> tuple[dict[str, Any], int]:
        return ia_sources_load.cmd_outlets(conn, argparse.Namespace(**({"apply": False, "revert": False, "confirm_owner": False} | kw)), AT)

    source_registry.load_bundled(db, at=AT)
    conn: Any = NoCommit(db)
    out, code = run()
    assert code == ia_sources_load.OK and out["dry_run"] and ["swindonadvertiser.co.uk", "media", "Swindon Advertiser"] in out["insert"]
    for kw in ({"apply": True}, {"revert": True}):
        refused, code = run(**kw)
        assert code == ia_sources_load.NO and "only the owner" in refused["error"]
    assert "swindonadvertiser.co.uk" not in _sources(db)
    done, code = run(apply=True, confirm_owner=True)
    assert code == ia_sources_load.OK and done["done"]["inserted"] == len(out["insert"]) and _sources(db)["swindonadvertiser.co.uk"][0] == "media"
    undone, code = run(revert=True, confirm_owner=True)
    assert code == ia_sources_load.OK and undone["reverted"]["deleted"] == len(out["insert"]) and "swindonadvertiser.co.uk" not in _sources(db)
