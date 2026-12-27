"""IA-587 against PostgreSQL: the cause of a match's absences is read of the facts of THAT match, of the very player, held as confirmed or probable by the
moment asked - and the page is given it with its outlet only while the news are open to the readers."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ai import absence_cause as ac
from fbi.api.services import center, news

pytestmark = pytest.mark.integration
AT = datetime(2027, 4, 6, 15, 0, tzinfo=UTC)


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


@pytest.fixture
def match(conn: psycopg.Connection[Any]) -> int:
    comp = one(conn, "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                     "VALUES (987001, 'Liga 587', 'Argentina', 'league', 'club', 'domestic_league', true) RETURNING id")
    season = one(conn, "INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2027) RETURNING id", comp)
    home, away = (one(conn, "INSERT INTO core.teams (provider_team_id, name, country) VALUES (%s, %s, 'Argentina') RETURNING id", 987010 + n, f"Club 587 {n}")
                  for n in (0, 1))
    return int(one(conn, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short) "
                         "VALUES (98700100, %s, %s, %s, %s, 'scheduled', 'NS') RETURNING id", season, home, away, AT + timedelta(hours=5)))


def told(c: psycopg.Connection[Any], fixture: int, player: int, claim: str, *, outlet: str, status: str = "PROBABLE", kind: str = "injury", a: str = "out",
         at: datetime = AT) -> None:
    n = one(c, "SELECT count(*) FROM ai.evidence WHERE fixture_id = %s", fixture)
    c.execute("INSERT INTO ai.evidence (fixture_id, kind, claim, origin, source_name, source_url, source_domain, source_tier, retrieved_at, story_key, content_hash, "
              "confidence, relevance, attributes, status, status_reason, status_changed_at) VALUES (%s, %s, %s, 'web', %s, %s, %s, 'media', %s, %s, %s, 0.5, 0.6, %s, %s, "
              "'test', %s)", (fixture, kind, claim, outlet, f"https://{outlet}/{n}", outlet, at, f"web:{fixture}:{player}:{n}", f"h587-{fixture}-{n}",
                              Jsonb({"assertion": a, "squad_player_id": player}), status, at))


def test_the_cause_of_each_absent_player_and_the_ones_the_packet_carries(conn: psycopg.Connection[Any], match: int) -> None:
    told(conn, match, 90, "Pérez está de baja por lesión de rodilla.", outlet="uno.invalid")
    told(conn, match, 90, "El medio lista a Pérez como lesionado.", outlet="dos.invalid")
    told(conn, match, 91, "Gómez sigue fuera por un problema de gemelo.", outlet="uno.invalid", status="CONFIRMED")
    told(conn, match, 92, "Díaz está de baja por lesión de tobillo.", outlet="uno.invalid", status="RUMOR")
    told(conn, match, 93, "Ruiz ya se recuperó de su lesión de rodilla.", outlet="uno.invalid", a="available")
    told(conn, match, 94, "Sosa es baja por sanción.", outlet="uno.invalid", kind="suspension", at=AT + timedelta(hours=1))
    found = ac.of_match(conn, match, at=AT)
    assert {p: (c.reason, c.sure) for p, c in found.items()} == {90: ("Knee Injury", False), 91: ("Calf Injury", True)}
    listed = {"home": {"players": [{"player_id": p, "reason": "Inactive"} for p in (90, 91, 92)]}, "away": {"players": [{"player_id": 94, "reason": "Red Card"}]}}
    block = ac.block(conn, match, listed, at=AT)
    assert block is not None and block["v"] == ac.VERSION and {p: x["reason"] for p, x in block["players"].items()} == {"91": "Calf Injury"}, "only what is sure"
    assert ac.block(conn, match, {"home": {"players": [{"player_id": 91, "reason": "Knock"}]}, "away": {}}, at=AT) is None, "the provider's own word stands"
    assert ac.of_match(conn, match, at=AT + timedelta(hours=2))[94].reason == "Suspended"


def test_the_page_names_the_outlet_and_only_while_the_news_are_open(conn: psycopg.Connection[Any], match: int, monkeypatch: pytest.MonkeyPatch) -> None:
    told(conn, match, 90, "Pérez está de baja por lesión de rodilla.", outlet="uno.invalid")
    rows: list[dict[str, Any]] = [{"provider_player_id": 90, "reason": "Inactive"}, {"provider_player_id": 91, "reason": "Knee Injury"},
                                  {"provider_player_id": None, "reason": None}]
    monkeypatch.setattr(center, "now", lambda: AT + timedelta(minutes=1))
    causes = center._causes(conn, match, rows)
    assert {p: (c.reason, c.source_name, c.source_url) for p, c in causes.items()} == {90: ("Knee Injury", "uno.invalid", "https://uno.invalid/0")}
    assert center._causes(conn, match, rows[1:2]) == {}
    monkeypatch.setenv(news.USERS_SWITCH, "0")
    assert center._causes(conn, match, rows) == {}
