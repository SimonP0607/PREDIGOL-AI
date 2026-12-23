"""BE-125 against a real database: the pass reads the provider's NULL as 0 on a detailed sheet (from the first match with the counter) and
C-13 serves the figure that the coverage hid; a sheet without detail stays not measured."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg

from fbi.api.contracts.intelligence.base import Missing
from fbi.api.services import stats_profile
from fbi.stats import data as sd
from fbi.stats import job
from fbi.stats import player as sp

from .conftest import Seed
from .test_stats_documents_db import T0, _league, _season

INSERT: str = ("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, "
               "is_substitute, goals, shots_total, passes_total, payload_hash, fetched_at) "
               "VALUES (%s, 'api-football', %s, %s, %s, 90, false, %s, %s, %s, %s, %s)")


def _players(db: psycopg.Connection[Any], seed: Seed, cs: int) -> dict[str, int]:
    """Home side, every match: a forward (passes; a goal every third match and two shots every second one, NULL otherwise) and a
    midfielder (passes only). Away side, the first five matches: a defender whose sheet is all NULL - no detail."""
    cur = db.cursor()
    ids = {}
    for provider, name, position in ((987601, "Delantero BE125", "Attacker"), (987602, "Medio BE125", "Midfielder"),
                                     (987603, "Defensa BE125", "Defender")):
        cur.execute("INSERT INTO core.players (provider_player_id, name, position) VALUES (%s, %s, %s) RETURNING id",
                    (provider, name, position))
        ids[name] = cur.fetchone()[0]  # type: ignore[index]
    cur.execute("SELECT id, kickoff_at FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'finished' "
                "ORDER BY kickoff_at", (cs,))
    for k, (fid, ko) in enumerate(cur.fetchall(), start=1):
        cur.execute(INSERT, (fid, 987601, "home", "Delantero BE125", 1 if k % 3 == 0 else None, 2 if k % 2 == 0 else None, 20,
                             seed.payload_hash, ko))
        cur.execute(INSERT, (fid, 987602, "home", "Medio BE125", None, None, 30, seed.payload_hash, ko))
        if k <= 5:
            cur.execute(INSERT, (fid, 987603, "away", "Defensa BE125", None, None, None, seed.payload_hash, ko))
    return ids


def test_the_pass_reads_the_null_as_zero_and_c13_serves_the_figure(db: psycopg.Connection[Any], seed: Seed) -> None:
    cs, _ids, _ = _league(db, seed)
    ids = _players(db, seed, cs)
    data = sd.load_season(db, _season(db, cs))
    forward = sorted((p for p in data.players if p.player_id == ids["Delantero BE125"]), key=lambda p: p.kickoff_at)
    assert [p.counts["goals"] for p in forward[:4]] == [None, None, 1.0, 0.0], "goals counted from the first match that has one"
    assert [p.counts["shots_total"] for p in forward[:4]] == [None, 2.0, 0.0, 2.0]
    assert forward[0].counts["assists"] is None, "a counter the season never records stays None"
    defender = [p for p in data.players if p.player_id == ids["Defensa BE125"]]
    assert len(defender) == 5 and all(p.counts["goals"] is None and p.counts["passes_total"] is None for p in defender)

    job.write_season(db, data, 7, T0 + timedelta(days=120))
    entity = stats_profile.build_player(db, ids["Delantero BE125"], at=T0 + timedelta(days=120, hours=1)).entities[0]
    assert entity.calc_version == sp.CALC_VERSION == "player-agg-v3"
    player = entity.player
    assert not isinstance(player, Missing)
    figures = {f.key: f for f in player.figures}
    assert figures["goals"].value == 0.341 and figures["goals"].matches_with_data == 88, "30 goals over 88 matches of 90 minutes"
    assert figures["shots"].value == 1.011 and figures["shots"].matches_with_data == 89
    assistance = figures["assists"].value
    assert isinstance(assistance, Missing) and assistance.missing_reason == "sin_datos"
    league = db.execute("SELECT doc FROM analytics.stat_documents WHERE kind = 'league' AND entity_id = %s", (cs,)).fetchone()
    cover = {c["key"]: c for c in league[0]["coverage"]}  # type: ignore[index]
    assert cover["player_goals"]["share"] == 0.9514 and cover["player_goals"]["publishable"] is True, "176 of 185 appearances"
