from __future__ import annotations

from fbi.api.repositories import Conn, Row, fetch_all
from fbi.api.repositories.names import holds

# The teams first, once (8k rows), then their fixtures through the (team, kick-off) indexes. Joining every fixture to both teams' names
# first scanned all 245k fixtures per keystroke: 0.25 s alone, 6-11 s under the rehearsal's load (7 Oct 2026); this takes ~40 ms.
_SEARCH = f"""
WITH tm AS MATERIALIZED (
    SELECT t.id, t.name, t.country FROM core.teams t WHERE {holds("t.name")}
), fx AS (
    SELECT f.id FROM core.fixtures f WHERE f.home_team_id IN (SELECT id FROM tm)
    UNION
    SELECT f.id FROM core.fixtures f WHERE f.away_team_id IN (SELECT id FROM tm)
)
(SELECT 'competition' AS type, c.id, c.name AS label, COALESCE(c.country, '') AS sublabel, 0 AS rank
   FROM core.competitions c WHERE {holds("c.name")} ORDER BY c.is_tracked DESC, c.name LIMIT %(l)s)
UNION ALL
(SELECT 'team', tm.id, tm.name, COALESCE(tm.country, ''), 1 FROM tm ORDER BY tm.name LIMIT %(l)s)
UNION ALL
(SELECT 'fixture', f.id, th.name || ' v ' || ta.name, to_char(f.kickoff_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') || ' UTC', 2
   FROM fx JOIN core.fixtures f ON f.id = fx.id
   JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  ORDER BY abs(extract(epoch FROM f.kickoff_at - now())), f.id LIMIT %(l)s)
"""


def search(conn: Conn, q: str, limit: int) -> list[Row]:
    return fetch_all(conn, _SEARCH, {"q": q, "l": limit})
