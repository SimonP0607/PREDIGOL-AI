"""IA-360 in the packet: a claim joined to a women's side that names a player of the club's MEN's squad - and none of hers - is left out.

The readers' chronicle of Stuttgart W - RB Leipzig W (13-dic-2026) told «Maxime Estève y Castello Lukeba aparecen como bajas de RB Leipzig
W»: a bundesliga.com article on the men's RB Leipzig, joined by research to the women's side. A surname both squads have keeps the claim
when a player of the women's squad is named (Lauren James, Reece James)."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai.packet import PacketBuilder
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 13, 6, tzinfo=UTC)


def _team(db: psycopg.Connection[Any], provider: int, name: str, squad: list[str]) -> int:
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.teams (provider_team_id, name, country) VALUES (%s, %s, 'Germany') RETURNING id", (provider, name))
        team = int(scalar(cur))
        for i, player in enumerate(squad):
            cur.execute("INSERT INTO core.squad_members (team_id, provider_player_id, player_name, first_seen_at, last_seen_at, payload_hash) "
                        "VALUES (%s, %s, %s, %s, %s, 'h')", (team, provider * 100 + i, player, AT - timedelta(days=30), AT - timedelta(days=1)))
    return team


def _claim(db: psycopg.Connection[Any], fixture: int, team: int, claim: str) -> int:
    digest = hashlib.sha256(claim.encode()).hexdigest()
    with db.cursor() as cur:
        cur.execute("INSERT INTO ai.evidence (fixture_id, team_id, kind, claim, origin, source_name, source_url, source_tier, published_at, "
                    "retrieved_at, story_key, content_hash, confidence, relevance, status, status_reason, status_changed_at) "
                    "VALUES (%s, %s, 'injury', %s, 'web', 'bundesliga.com', 'https://www.bundesliga.com/x', 'media', %s, %s, %s, %s, "
                    "0.9, 0.9, 'CONFIRMED', 'test', %s) "
                    "RETURNING id", (fixture, team, claim, AT - timedelta(hours=8), AT - timedelta(hours=6), f"story-{digest[:12]}",
                                     digest, AT - timedelta(hours=6)))
        return int(scalar(cur))


def test_a_claim_of_the_mens_side_is_not_the_womens(db: psycopg.Connection[Any], seed: Seed) -> None:
    men = _team(db, 9360101, "RB Leipzig", ["C. Lukeba", "M. Estève", "A. Koné", "R. James"])
    women = _team(db, 9360102, "RB Leipzig W", ["A. Tuin", "Lauren James"])
    home = _team(db, 9360103, "Stuttgart W", ["Linette Hofmann"])
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                    "SELECT 9360104, competition_season_id, %s, %s, %s FROM core.fixtures WHERE id = %s RETURNING id",
                    (home, women, AT + timedelta(hours=11), seed.fixture_id))
        fixture = int(scalar(cur))
    lukeba = _claim(db, fixture, women, "Castello Lukeba fällt bei RB Leipzig aus, laut Bundesliga-Artikel vom 11.12.2026 (Innenverteidiger).")
    kone = _claim(db, fixture, women, "Trainer Martín Demichelis bestätigte, dass Abdoul Koné im Auswärtsspiel in Köln eine Chance bekommt.")
    james = _claim(db, fixture, women, "Lauren James fällt mit einer Oberschenkelverletzung aus.")
    fifteen = _claim(db, fixture, women, "Laut LVZ stehen Trainer Jonas Stephan nur 15 Feldspielerinnen zur Verfügung.")
    hofmann = _claim(db, fixture, home, "Linette Hofmann ist laut VfB-Stuttgart-Mitteilung langzeitverletzt.")
    sources: list[dict[str, Any]] = []
    items = PacketBuilder(db)._evidence(fixture, home, women, AT, sources)
    kept = {e["id"] for e in items}
    assert kept == {james, fifteen, hofmann}, "the men's players go; a surname of both squads with hers named, and her claims, stay"
    assert {"block": "evidence", "of_the_other_side": sorted([lukeba, kone])} in [
        {**s, "of_the_other_side": sorted(s["of_the_other_side"])} for s in sources if "of_the_other_side" in s]
    # the men's side's own match: its claims are its own
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                    "SELECT 9360105, competition_season_id, %s, %s, %s FROM core.fixtures WHERE id = %s RETURNING id",
                    (men, home, AT + timedelta(hours=11), seed.fixture_id))
        fixture_men = int(scalar(cur))
    own = _claim(db, fixture_men, men, "Castello Lukeba fällt bei RB Leipzig aus.")
    assert {e["id"] for e in PacketBuilder(db)._evidence(fixture_men, men, home, AT, [])} == {own}


def test_a_womens_side_with_another_name_is_tied_to_its_mens_ia510(db: psycopg.Connection[Any], seed: Seed) -> None:
    """OL Lyonnes, of Lyon since May 2025: without the tie, an absence of the men's Lyon would be told as hers."""
    _team(db, 80, "Lyon", ["C. Tolisso", "E. Endrick"])
    women = _team(db, 1674, "OL Lyonnes W", ["W. Renard"])
    home = _team(db, 9360106, "Paris FC W", ["C. Mateo"])
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                    "SELECT 9360107, competition_season_id, %s, %s, %s FROM core.fixtures WHERE id = %s RETURNING id",
                    (home, women, AT + timedelta(hours=11), seed.fixture_id))
        fixture = int(scalar(cur))
    tolisso = _claim(db, fixture, women, "Corentin Tolisso est forfait pour le prochain match de Lyon.")
    renard = _claim(db, fixture, women, "Wendie Renard est incertaine pour le match contre le Paris FC.")
    sources: list[dict[str, Any]] = []
    assert {e["id"] for e in PacketBuilder(db)._evidence(fixture, home, women, AT, sources)} == {renard}
    assert [s["of_the_other_side"] for s in sources if "of_the_other_side" in s] == [[tolisso]]
