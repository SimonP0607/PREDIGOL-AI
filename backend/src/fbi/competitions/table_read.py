"""What the check of a rulebook against the provider's tables needs from the database (IA-494): the season's matches, the provider's newest
table of each group and the clubs' names. BE-075's queries, moved here from ``scripts/competition_tables.py`` so that the daily watch
(``fbi.ai.competition_watch``) reads exactly what the command reads. Read-only; the comparison is ``fbi.competitions.table_check``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st

MATCHES_SQL: Final = """
SELECT s.season, f.provider_fixture_id, f.round, f.status_short, th.provider_team_id, ta.provider_team_id,
       r.goals_home, r.goals_away, r.pen_home, r.pen_away, (f.kickoff_at AT TIME ZONE 'UTC')::date
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE c.provider_league_id = %(league)s AND s.season = ANY(%(seasons)s)
 ORDER BY f.kickoff_at, f.id
"""

NAMES_SQL: Final = """
SELECT DISTINCT t.provider_team_id, t.name
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
  JOIN core.teams t ON t.id IN (f.home_team_id, f.away_team_id)
 WHERE c.provider_league_id = %(league)s AND s.season = %(season)s
"""

PROVIDER_SQL: Final = """
WITH cs AS (SELECT s.id FROM core.competitions c JOIN core.competition_seasons s ON s.competition_id = c.id
             WHERE c.provider_league_id = %(league)s AND s.season = %(season)s),
     last AS (SELECT st.group_key, max(st.snapshot_at) AS at FROM core.standings st JOIN cs ON cs.id = st.competition_season_id
               WHERE st.payload_hash IS NOT NULL
                  OR NOT EXISTS (SELECT 1 FROM core.standings x WHERE x.competition_season_id = st.competition_season_id AND x.payload_hash IS NOT NULL)
               GROUP BY 1)
SELECT st.group_key, st.snapshot_at, st.rank, t.provider_team_id, st.points, st.played, st.goals_for, st.goals_against
  FROM core.standings st JOIN cs ON cs.id = st.competition_season_id
  JOIN last l ON l.group_key = st.group_key AND l.at = st.snapshot_at
  JOIN core.teams t ON t.id = st.team_id
 WHERE st.rank IS NOT NULL
 ORDER BY 1, 3
"""


def seasons_needed(rules: rl.CompetitionRules, season: int) -> list[int]:
    """The season and every earlier season an average of the rules counts."""
    past = {p.season for t in rules.tables for p in t.past}
    return sorted({season, *past})


def matches(conn: psycopg.Connection[Any], league: int, seasons: Sequence[int]) -> list[st.Match]:
    """In the order they kick off."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(MATCHES_SQL, {"league": league, "seasons": list(seasons)})
        return [st.Match(int(s), int(f), None if rd is None else str(rd), str(stt), int(h), int(a),
                         None if gh is None else int(gh), None if ga is None else int(ga),
                         None if ph is None else int(ph), None if pa is None else int(pa), day=day)
                for s, f, rd, stt, h, a, gh, ga, ph, pa, day in cur.fetchall()]


def cup_winners(conn: psycopg.Connection[Any], rules: rl.CompetitionRules, season: int) -> dict[str, int]:
    """IA-508: the winner of each cup that gives a place of the season's tables (``Slot.league``), by the cup's own rulebook and matches: who
    won the last knock-out phase of its last tournament. A cup with no rulebook, or whose final is not decided, is not in the answer: its
    place stays pending. On 22-dec-2026 the page still said «El campeón de Copa BetPlay: pendiente» three days after Once Caldas won it."""
    out: dict[str, int] = {}
    for slot in (s for t in rules.tables for p in t.places for s in p.slots):
        if slot.league is None or slot.of is None or slot.of in out:
            continue
        answer = rl.rules_for(slot.league, season)
        if not isinstance(answer, rl.Coded):
            continue
        played = st.apply_decisions(matches(conn, slot.league, [season]), st.load_decisions(slot.league)).matches
        team = st.champions(answer.rules, season, played)[answer.rules.tournaments[-1].key]["team"]
        if team is not None:
            out[slot.of] = int(team)
    return out


def names(conn: psycopg.Connection[Any], league: int, season: int) -> dict[int, str]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(NAMES_SQL, {"league": league, "season": season})
        return {int(t): str(n) for t, n in cur.fetchall()}


def provider_tables(conn: psycopg.Connection[Any], league: int, season: int) -> dict[str, list[dict[str, Any]]]:
    """The provider's newest table of each group, its rows in the provider's order. Never one of ours (``fbi.ingestion.own_table``, no payload): the watch
    compares the rulebook with what the provider says, or a table put right would agree with itself for ever."""
    out: dict[str, list[dict[str, Any]]] = {}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(PROVIDER_SQL, {"league": league, "season": season})
        for g, at, rank, team, pts, pl, gf, ga in cur.fetchall():
            if None in (pts, pl, gf, ga):
                continue
            out.setdefault(str(g), []).append({"snapshot_at": at.isoformat(), "rank": int(rank), "team": int(team),
                                               "points": int(pts), "played": int(pl), "goals_for": int(gf),
                                               "goals_against": int(ga)})
    return out


__all__ = ["cup_winners", "matches", "names", "provider_tables", "seasons_needed"]
