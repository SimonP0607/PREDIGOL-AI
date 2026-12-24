"""SEG-039 against a real database: which images the site may show, in what order they are brought, and that no column with the address of one is left out."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.images import mirror
from fbi.images.address import Address
from tests.integration.helpers import scalar

pytestmark = pytest.mark.integration
AT = "https://media.api-sports.io/"


@pytest.fixture()
def conn(migrated_database: str) -> Iterator[Any]:
    """Everything here is undone at the end."""
    c = psycopg.connect(migrated_database)
    try:
        yield c
    finally:
        c.rollback()
        c.close()


def test_every_column_with_the_address_of_an_image_is_brought(conn: Any) -> None:
    rows = conn.execute("SELECT table_name, column_name FROM information_schema.columns JOIN information_schema.tables USING (table_schema, table_name) "
                        "WHERE table_schema = 'core' AND table_type = 'BASE TABLE' AND data_type = 'text' AND column_name ~ '(logo|photo|flag|image|crest|badge|picture)'").fetchall()
    read = " ".join(query for _, query in mirror.TURNS)
    left_out = {(table, column) for table, column in rows if f"core.{table}" not in read or column not in read}
    assert left_out == {("venues", "image_url")}, "no page shows a stadium; whoever adds a column of images puts it in fbi.images.mirror.TURNS"


def test_what_most_pages_show_is_brought_first(conn: Any) -> None:
    with conn.cursor() as cur:
        cur.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, logo_url, flag_url) VALUES (990391, 'Liga 39', 'Spain', "
                    "'league', 'club', 'domestic_league', %s, %s) RETURNING id", (AT + "football/leagues/990391.png", AT + "flags/zz-one.svg"))
        competition = scalar(cur)
        cur.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2026) RETURNING id", (competition,))
        season = scalar(cur)
        teams = []
        for number in range(990391, 990395):
            cur.execute("INSERT INTO core.teams (provider_team_id, name, logo_url) VALUES (%s, %s, %s) RETURNING id", (number, f"Club {number}", AT + f"football/teams/{number}.png"))
            teams.append(scalar(cur))
        for number, (home, away), days in ((990391, teams[:2], 3), (990392, teams[2:], 90)):
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) VALUES (%s, %s, %s, %s, %s)",
                        (number, season, home, away, datetime.now(UTC) + timedelta(days=days)))
        cur.execute("INSERT INTO core.players (provider_player_id, name, photo_url) VALUES (990391, 'Uno', %s), (990392, 'Dos', %s), (990393, 'Tres', 'https://elsewhere.example/3.png')",
                    (AT + "football/players/990391.png", AT + "football/players/990392.png"))
        cur.execute("INSERT INTO core.squad_members (team_id, provider_player_id, photo_url, first_seen_at, last_seen_at, payload_hash) VALUES (%s, 990391, %s, now(), now(), 'x')",
                    (teams[0], AT + "football/players/990391.png"))
    first: dict[Address, int] = {}
    for turn, addresses in mirror.wanted(lambda: nullcontext(conn)):  # type: ignore[arg-type, return-value]
        for a in addresses:
            first.setdefault(a, turn)
    mine = {a.path: turn for a, turn in first.items() if a.key.startswith("99039") or a.key == "zz-one"}
    assert mine == {
        "football/leagues/990391.png": 0, "flags/zz-one.svg": 0, "football/teams/990391.png": 1, "football/teams/990392.png": 1, "football/teams/990393.png": 2, "football/teams/990394.png": 2,
        "football/players/990391.png": 3, "football/players/990392.png": 5,
    }  # fmt: skip
