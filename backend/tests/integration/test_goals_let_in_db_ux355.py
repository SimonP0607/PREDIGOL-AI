"""UX-355 against a real database: a goalkeeper whose sheets come without the goals he let in reads them from the score in his matches
(``GET /players/{id}/matches``) and in the match center; never a 0, and nothing when two shared the goal."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg

from fbi.api.cache import clear as clear_cache
from fbi.api.services import center
from fbi.api.services import player_matches as svc

from .conftest import Seed
from .test_stats_documents_db import T0, _league

AT = T0 + timedelta(days=120)
STATS = ("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, is_substitute, saves, "
         "goals_conceded, passes_total, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, %s, %s, %s, false, %s, %s, %s, %s, %s)")
SHEET = ("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)")
MAN = ("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, position, is_starter) "
       "VALUES (%s, %s, 'api-football', %s, %s, %s, %s)")
KEEPER, OTHER, BACK = 987801, 987802, 987803


def world(db: psycopg.Connection[Any], seed: Seed) -> tuple[int, list[int]]:
    """Liga EA (the home side wins 2-1). Away side of the first six matches: a goalkeeper (3 saves; the goals he let in only in the first
    sheet, 2) and a defender; in the third match a second goalkeeper plays the last 30 minutes; the fourth has no line-up."""
    _cs, _ids, _ = _league(db, seed)
    cur = db.cursor()
    ids = {}
    for provider, name, position in ((KEEPER, "Portero UX355", "Goalkeeper"), (OTHER, "Suplente UX355", "Goalkeeper"),
                                     (BACK, "Defensa UX355", "Defender")):
        cur.execute("INSERT INTO core.players (provider_player_id, name, position) VALUES (%s, %s, %s) RETURNING id", (provider, name, position))
        ids[provider] = int(cur.fetchone()[0])  # type: ignore[index]
    cur.execute("SELECT f.id, f.kickoff_at FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id WHERE f.kickoff_at < %s "
                "ORDER BY f.kickoff_at LIMIT 6", (AT,))
    fixtures = []
    for k, (fid, ko) in enumerate(cur.fetchall(), start=1):
        fixtures.append(int(fid))
        shared = k == 3
        cur.execute(STATS, (fid, KEEPER, "away", "Portero UX355", 60 if shared else 90, 3, 2 if k == 1 else None, 25, seed.payload_hash, ko))
        cur.execute(STATS, (fid, BACK, "away", "Defensa UX355", 90, None, None, 40, seed.payload_hash, ko))
        if shared:
            cur.execute(STATS, (fid, OTHER, "away", "Suplente UX355", 30, 1, None, 9, seed.payload_hash, ko))
        if k != 4:
            cur.execute(SHEET, (fid, "away", seed.payload_hash, ko))
            cur.execute(MAN, (fid, "away", KEEPER, "Portero UX355", "G", True))
            cur.execute(MAN, (fid, "away", OTHER, "Suplente UX355", "G", False))
            cur.execute(MAN, (fid, "away", BACK, "Defensa UX355", "D", True))
        for provider, position in ((KEEPER, "G"), (BACK, "D")):
            cur.execute("INSERT INTO core.fixture_player_extras (fixture_id, provider_player_id, observed_at, team_side, position_played, "
                        "payload_hash, normalizer_version) VALUES (%s, %s, %s, 'away', %s, %s, 't')",
                        (fid, provider, ko + timedelta(hours=3), position, seed.payload_hash))
    return ids[KEEPER], fixtures


def test_his_matches_read_the_goals_from_the_score(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    keeper, fixtures = world(db, seed)
    for scope in ("season", "all"):
        got = svc.build(db, keeper, at=AT, scope=scope)  # type: ignore[arg-type]
        by_k = {fixtures.index(m.fixture_id) + 1: m for m in got.matches}
        assert [by_k[k].figures.goals_conceded for k in range(1, 7)] == [2, 2, None, 2, 2, 2], "written; the score; shared; no line-up; the score"
        assert by_k[3].figures.saves == 3 and by_k[2].goals_against == 2
        five = next(s for s in got.splits if s.key == "last5")
        conceded = next(f for f in five.figures if f.key == "goals_conceded")
        assert conceded.total == 8 and conceded.matches_with_data == 4, "the match he shared is not measured"
        share = next(r for r in five.ratios if r.key == "save_pct")
        assert (share.numerator, share.denominator, share.value) == (12, 20, 60.0)


def test_a_defender_asks_nothing_and_reads_as_before(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    world(db, seed)
    defender = db.execute("SELECT id FROM core.players WHERE provider_player_id = %s", (BACK,)).fetchone()
    got = svc.build(db, int(defender[0]), at=AT)  # type: ignore[index]
    assert {m.figures.goals_conceded for m in got.matches} == {0}


def test_the_match_center_says_it_on_his_card(db: psycopg.Connection[Any], seed: Seed) -> None:
    _keeper, fixtures = world(db, seed)
    body = center.match_center(db, fixtures[1]).data
    assert body is not None
    card = {p.provider_player_id: p for p in body.players.data or []}
    assert card[KEEPER].goals_conceded == 2 and card[KEEPER].saves == 3
    assert card[BACK].goals_conceded is None
