"""Competitions and teams."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from fbi.api.repositories import Conn, Row, fetch_all
from fbi.api.repositories.names import holds

_COMPETITIONS = f"""
-- The matches and the teams of each competition counted apart. In one join of the seasons, the matches and the two sides of each one, counted
-- distinct, the whole history was sorted twice: 1.6 s for a list every reader of Equipos and Partidos asks for (UX-387).
WITH listed AS MATERIALIZED (
    SELECT c.id FROM core.competitions c
     WHERE (%(tracked)s::boolean IS NULL OR c.is_tracked = %(tracked)s::boolean)
       AND (%(q)s::text IS NULL OR {holds("c.name")} OR {holds("c.country")})
       AND (%(competition_id)s::bigint IS NULL OR c.id = %(competition_id)s::bigint)
), seasons AS (
    SELECT cs.competition_id, count(*) AS seasons, max(cs.season) FILTER (WHERE cs.is_current) AS current_season
      FROM core.competition_seasons cs JOIN listed ON listed.id = cs.competition_id GROUP BY 1
), home AS MATERIALIZED (
    SELECT cs.competition_id, f.home_team_id AS team_id, count(*) AS n
      FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN listed ON listed.id = cs.competition_id
     GROUP BY 1, 2
), away AS (
    SELECT cs.competition_id, f.away_team_id AS team_id
      FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN listed ON listed.id = cs.competition_id
     GROUP BY 1, 2
), played AS (
    SELECT competition_id, sum(n)::bigint AS fixtures FROM home GROUP BY 1
), sides AS (
    SELECT competition_id, count(*) AS teams
      FROM (SELECT competition_id, team_id FROM home UNION SELECT competition_id, team_id FROM away) s GROUP BY 1
), today AS (
    SELECT cs.competition_id, count(*) AS matches
      FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN listed ON listed.id = cs.competition_id
     WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND f.status_group NOT IN ('postponed', 'cancelled') GROUP BY 1
)
SELECT c.id, c.provider_league_id, c.name, c.country, c.type, c.competition_type, c.tier, c.is_tracked,
       c.logo_url, c.flag_url, c.country_code, COALESCE(seasons.seasons, 0) AS seasons, seasons.current_season,
       COALESCE(played.fixtures, 0) AS fixtures, COALESCE(sides.teams, 0) AS teams, COALESCE(today.matches, 0) AS today
FROM listed JOIN core.competitions c ON c.id = listed.id
LEFT JOIN seasons ON seasons.competition_id = c.id
LEFT JOIN played ON played.competition_id = c.id
LEFT JOIN sides ON sides.competition_id = c.id
LEFT JOIN today ON today.competition_id = c.id
ORDER BY c.is_tracked DESC, (COALESCE(played.fixtures, 0) > 0) DESC, c.tier NULLS LAST, c.country NULLS LAST, c.name
"""


def list_competitions(conn: Conn, *, tracked: bool | None, q: str | None, since: datetime, until: datetime,
                      competition_id: int | None = None) -> list[Row]:
    """All of them: a page of the list is a slice. ``since`` and ``until`` are the day whose matches ``today`` counts."""
    return fetch_all(conn, _COMPETITIONS, {"tracked": tracked, "q": q or None, "competition_id": competition_id, "since": since,
                                           "until": until}, prepare=False)


def seasons_of(conn: Conn, competition_id: int) -> list[Row]:
    return fetch_all(conn, """
        SELECT cs.id, cs.season, cs.start_date, cs.end_date, cs.is_current, cs.has_odds,
               count(f.id) AS fixtures,
               count(f.id) FILTER (WHERE f.status_group = 'finished') AS finished,
               count(r.fixture_id) AS with_results
        FROM core.competition_seasons cs
        LEFT JOIN core.fixtures f ON f.competition_season_id = cs.id
        LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
        WHERE cs.competition_id = %s
        GROUP BY cs.id ORDER BY cs.season DESC
    """, (competition_id,))


def teams_of(conn: Conn, competition_id: int) -> list[Row]:
    return fetch_all(conn, """
        SELECT DISTINCT t.id, t.name, t.provider_team_id, t.logo_url
        FROM core.fixtures f
        JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
        JOIN core.teams t ON t.id IN (f.home_team_id, f.away_team_id)
        WHERE cs.competition_id = %s
        ORDER BY t.name
    """, (competition_id,))


_TEAMS = """
-- The teams first and then their matches, home and away, by the index of each side. Counting everybody's before looking at the name took 1.5 s
-- whatever was asked, and Equipos asks for eight national sides at once: 4 to 7 s with a cold cache on 22-dic-2026 (UX-387).
-- Never one join ON t.id IN (home, away): a nested loop of 8,165 teams by 216,000 matches that ran out of its 10 s.
WITH found AS MATERIALIZED (
    SELECT t.id FROM core.teams t
     WHERE (%(q)s::text IS NULL OR {named}) AND (%(team_id)s::bigint IS NULL OR t.id = %(team_id)s::bigint)
), apps AS (
{apps}
), agg AS (
    SELECT a.team_id, count(*) AS fixtures, count(r.fixture_id) AS results
      FROM apps a LEFT JOIN core.fixture_results r ON r.fixture_id = a.fixture_id GROUP BY a.team_id
)
SELECT t.id, t.provider_team_id, t.name, t.country, t.venue_id, t.logo_url,
       COALESCE(agg.fixtures, 0) AS fixtures, COALESCE(agg.results, 0) AS results
FROM found JOIN core.teams t ON t.id = found.id
LEFT JOIN agg ON agg.team_id = t.id
WHERE %(competition_id)s::bigint IS NULL OR agg.fixtures > 0
ORDER BY COALESCE(agg.fixtures, 0) DESC, t.name
LIMIT %(limit)s OFFSET %(offset)s
"""
_OF_THE_TEAMS = """
    SELECT f.home_team_id AS team_id, f.id AS fixture_id FROM found JOIN core.fixtures f ON f.home_team_id = found.id
    UNION ALL
    SELECT f.away_team_id, f.id FROM found JOIN core.fixtures f ON f.away_team_id = found.id"""
_OF_A_COMPETITION = """
    SELECT f.home_team_id AS team_id, f.id AS fixture_id
      FROM core.competition_seasons cs JOIN core.fixtures f ON f.competition_season_id = cs.id WHERE cs.competition_id = %(competition_id)s
    UNION ALL
    SELECT f.away_team_id, f.id
      FROM core.competition_seasons cs JOIN core.fixtures f ON f.competition_season_id = cs.id WHERE cs.competition_id = %(competition_id)s"""


def list_teams(
    conn: Conn, *, q: str | None, competition_id: int | None, limit: int, offset: int, team_id: int | None = None
) -> list[Row]:
    apps = _OF_THE_TEAMS if competition_id is None else _OF_A_COMPETITION
    return fetch_all(conn, _TEAMS.replace("{apps}", apps).replace("{named}", holds("t.name")), {
        "q": q or None, "competition_id": competition_id, "limit": limit,
        "offset": offset, "team_id": team_id,
    }, prepare=False)  # prepared, the whole list after five searches ran out of its 10 s (UX-428)


NATIONS = """
-- By the index of the name: no list is read, no match is counted (UX-630).
SELECT DISTINCT ON (lower(t.name)) t.id, t.name, t.provider_team_id, t.logo_url, t.country
  FROM core.teams t
 WHERE lower(t.name) = ANY(%(names)s) AND replace(lower(t.country), '-', ' ') = replace(lower(t.name), '-', ' ')
 ORDER BY lower(t.name), t.is_national DESC NULLS LAST, t.id
"""


def nations(conn: Conn, names: Sequence[str]) -> list[Row]:
    """The senior national side of each country that has one stored. ``names``: in English, as the provider calls them."""
    return fetch_all(conn, NATIONS, {"names": sorted({n.strip().lower() for n in names})})


TEAM_RECORDS = """
-- One row per competition-season of the team's recorded results (final score, extra time included).
WITH games AS (
    SELECT cs.id AS cs_id, c.name AS competition, c.country AS competition_country, c.type AS competition_type, cs.season, f.kickoff_at,
           CASE WHEN f.home_team_id = %(t)s THEN r.goals_home ELSE r.goals_away END AS gf,
           CASE WHEN f.home_team_id = %(t)s THEN r.goals_away ELSE r.goals_home END AS ga
      FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions c ON c.id = cs.competition_id
     WHERE %(t)s IN (f.home_team_id, f.away_team_id) AND r.goals_home IS NOT NULL AND r.goals_away IS NOT NULL
)
SELECT competition, competition_country, competition_type, season, count(*) AS played, count(*) FILTER (WHERE gf > ga) AS won,
       count(*) FILTER (WHERE gf = ga) AS drawn, count(*) FILTER (WHERE gf < ga) AS lost,
       sum(gf) AS goals_for, sum(ga) AS goals_against, min(kickoff_at) AS first, max(kickoff_at) AS last
  FROM games GROUP BY cs_id, competition, competition_country, competition_type, season
 ORDER BY max(kickoff_at) DESC
"""


def team_records(conn: Conn, team_id: int) -> list[Row]:
    """The team's record per competition and season, newest first."""
    return fetch_all(conn, TEAM_RECORDS, {"t": team_id})


def team_record(conn: Conn, team_id: int) -> Row | None:
    """W/D/L and goals over RECORDED results only, every competition and season (the lifetime figure)."""
    rows = team_records(conn, team_id)
    if not rows:
        return None
    keys = ("played", "won", "drawn", "lost", "goals_for", "goals_against")
    out: Row = {k: sum(int(r[k] or 0) for r in rows) for k in keys}
    return {**out, "since": min(r["first"] for r in rows), "competitions": len({r["competition"] for r in rows})}
