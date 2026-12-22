"""IA-498 against a real database: a club the provider names wrongly is written with its name by both ways a team comes in, without being
written again at each payload; and the watch reads the names of a season's teams for a reserve side where none plays.

The transaction is rolled back."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import competition_watch
from fbi.ingestion.fixtures import FixtureRepository
from fbi.ingestion.identity import apply_teams
from fbi.providers.api_football.details import TeamRef
from fbi.providers.base import FixtureRef
from tests.integration.conftest import Seed
from tests.integration.test_packet_settled_ia347 import START, League, double

pytestmark = pytest.mark.integration

FETCHED = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)
EAST_BENGAL, POPAYAN = 21137, 1460


def names(db: psycopg.Connection[Any]) -> dict[int, tuple[str, str]]:
    rows = db.execute("SELECT provider_team_id, name, xmin::text || updated_at::text FROM core.teams WHERE provider_team_id = ANY(%s)",
                      ([EAST_BENGAL, POPAYAN],)).fetchall()
    return {int(p): (n, written) for p, n, written in rows}


def test_the_calendar_and_the_list_of_teams_write_the_right_name_once(db: psycopg.Connection[Any], seed: Seed) -> None:
    db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'East Bengal II')", (EAST_BENGAL,))  # as production had it
    repo = FixtureRepository(db)
    ref = FixtureRef(990498, 323, 2026, datetime(2027, 1, 3, 11, 30, tzinfo=UTC), EAST_BENGAL, POPAYAN, "NS")
    says = {EAST_BENGAL: "East Bengal II", POPAYAN: "Popayan"}
    repo.ensure_teams([ref], says)
    first = names(db)
    assert {p: n for p, (n, _w) in first.items()} == {EAST_BENGAL: "East Bengal", POPAYAN: "Boca Juniors de Cali"}
    assert says == {EAST_BENGAL: "East Bengal II", POPAYAN: "Popayan"}, "the payload's own names are left as they came"
    repo.ensure_teams([ref], says)
    assert names(db) == first, "the same payload again writes nothing"

    team = TeamRef(provider_team_id=EAST_BENGAL, name="East Bengal II", code=None, country="India", founded=1920, is_national=False,
                   logo_url=None, venue=None)
    apply_teams(db, [team], payload_hash=seed.payload_hash, fetched_at=FETCHED)
    assert names(db)[EAST_BENGAL][0] == "East Bengal"
    repo.ensure_teams([ref], {**says, EAST_BENGAL: "Emami East Bengal"})
    assert names(db)[EAST_BENGAL][0] == "Emami East Bengal", "the name the provider changes later is its own"


def test_the_watch_reads_the_names_of_the_teams_of_a_season(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg = League(db, 323, 4)
    lg.rounds(lg.cs, "Regular Season", double(list(lg.team)), START, 0)
    db.execute("UPDATE core.teams SET name = 'Club de Prueba II' WHERE id = %s", (lg.team[1],))
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (lg.comp,))
    card = next(c for c in competition_watch.cards(db, (START + timedelta(days=1)).date(), 323))
    assert card.reserve_sides == ("Club de Prueba II",)
    db.execute("UPDATE core.teams SET name = 'FC Liefering' WHERE id = %s", (lg.team[2],))  # IA-510: one that does not say it in its name
    card = next(c for c in competition_watch.cards(db, (START + timedelta(days=1)).date(), 323))
    assert card.reserve_sides == ("Club de Prueba II", "FC Liefering")
    db.execute("UPDATE core.teams SET name = 'Another club' WHERE id = %s", (lg.team[2],))
    found = competition_watch.watch_items(db, at=START + timedelta(hours=1)) or []
    items = [w for w in found if w.league_id == 323]
    assert [w.detail for w in items if w.finding == "reserve_listed"] == ["Club de Prueba II"]
