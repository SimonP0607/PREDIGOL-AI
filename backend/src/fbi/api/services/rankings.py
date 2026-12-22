"""Elo rankings from the stored rating history - the same ratings the models read."""

from __future__ import annotations

from fbi.api.cache import shared
from fbi.api.contracts.rankings import Rankings, RatingRow
from fbi.api.envelope import Envelope, ok, unavailable
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.backtesting.walkforward import MIN_ELO_HISTORY
from fbi.catalog.segments import YOUTH_PATTERN

POOLS = ("men", "women", "youth", "all")
"""Rating pools that never play each other: a women's or an under-21 rating next to a men's one compares numbers from
separate walks (Barcelona W at 2126 above Manchester City at 2111 said nothing). A team's pool is read from its last
rated match's competition and from its own name (the provider names women's sides "... W" and youth sides "... U19")."""

LATEST_RUN = """
WITH RECURSIVE runs AS (
    (SELECT elo_version, run_id, computed_at FROM features.elo_ratings ORDER BY elo_version DESC, run_id DESC LIMIT 1)
    UNION ALL
    SELECT nxt.elo_version, nxt.run_id, nxt.computed_at FROM runs, LATERAL (
        SELECT e.elo_version, e.run_id, e.computed_at FROM features.elo_ratings e
         WHERE (e.elo_version, e.run_id) < (runs.elo_version, runs.run_id)
         ORDER BY e.elo_version DESC, e.run_id DESC LIMIT 1) nxt
)
SELECT elo_version, run_id, computed_at FROM runs ORDER BY computed_at DESC, run_id DESC LIMIT 1
"""
"""The newest run, walked on the primary key: a run is written whole, so one of its rows tells when it was computed."""

RATINGS = """
WITH RECURSIVE team AS (
    (SELECT e.team_id FROM features.elo_ratings e WHERE e.elo_version = %(v)s AND e.run_id = %(run)s ORDER BY e.team_id LIMIT 1)
    UNION ALL
    SELECT (SELECT e.team_id FROM features.elo_ratings e
             WHERE e.elo_version = %(v)s AND e.run_id = %(run)s AND e.team_id > team.team_id ORDER BY e.team_id LIMIT 1)
      FROM team WHERE team.team_id IS NOT NULL
),
latest AS (
    SELECT team.team_id, l.fixture_id, l.kickoff_at, l.rating_after
      FROM team CROSS JOIN LATERAL (
            SELECT e.fixture_id, e.kickoff_at, e.rating_after FROM features.elo_ratings e
             WHERE e.elo_version = %(v)s AND e.run_id = %(run)s AND e.team_id = team.team_id
             ORDER BY e.kickoff_at DESC, e.fixture_id DESC LIMIT 1) l
     WHERE team.team_id IS NOT NULL
),
top AS (
    SELECT r.team_id, t.name AS team, r.rating_after, r.kickoff_at, last.competition
      FROM (SELECT * FROM latest ORDER BY rating_after DESC, team_id OFFSET 0) r
     CROSS JOIN LATERAL (SELECT x.name FROM core.teams x WHERE x.id = r.team_id OFFSET 0) t
     CROSS JOIN LATERAL (
            SELECT c.id AS competition_id, c.name AS competition, c.gender, c.age_group
              FROM core.fixtures f
              JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
              JOIN core.competitions c ON c.id = cs.competition_id
             WHERE f.id = r.fixture_id OFFSET 0) last
     WHERE (%(comp)s::bigint IS NULL OR last.competition_id = %(comp)s)
       AND (%(pool)s = 'all'
            OR (%(pool)s = 'women' AND (last.gender = 'women' OR t.name ~ ' W$'))
            OR (%(pool)s = 'youth' AND (last.age_group = 'youth' OR t.name ~* %(youth)s))
            OR (%(pool)s = 'men' AND last.gender = 'men' AND last.age_group = 'senior' AND t.name !~ ' W$'
                AND t.name !~* %(youth)s))
     ORDER BY r.rating_after DESC, r.team_id
     LIMIT %(limit)s
)
SELECT top.team_id, top.team, top.rating_after AS rating, played.n AS matches, top.kickoff_at AS last_match_at,
       top.competition AS last_competition, top.rating_after - fifth.rating_before AS change_last5
  FROM top
 CROSS JOIN LATERAL (
        SELECT count(*) AS n FROM features.elo_ratings e
         WHERE e.elo_version = %(v)s AND e.run_id = %(run)s AND e.team_id = top.team_id) played
  LEFT JOIN LATERAL (
        SELECT e.rating_before FROM features.elo_ratings e
         WHERE e.elo_version = %(v)s AND e.run_id = %(run)s AND e.team_id = top.team_id
         ORDER BY e.kickoff_at DESC, e.fixture_id DESC OFFSET 4 LIMIT 1) fifth ON true
 ORDER BY top.rating_after DESC, top.team_id
"""
"""UX-378: each team's latest rating off the index, best first, and the match behind it only until the page is full; how many matches it
has and its change over the last five, only for the teams shown. Before, the whole run was read and, for every team shown, read again to
find its fifth match back: the page ended in a 500 at the ten seconds the API allows (22-dec-2026)."""


@shared(300)
def rankings(conn: Conn, *, competition_id: int | None, limit: int, pool: str = "men") -> Envelope[Rankings | None]:
    latest = fetch_one(conn, LATEST_RUN)
    if latest is None:
        return unavailable(None, "No Elo history has been computed: run scripts.build_features --apply.")
    rows = fetch_all(conn, RATINGS, {"v": latest["elo_version"], "run": latest["run_id"], "comp": competition_id,
                                     "limit": limit, "pool": pool if pool in POOLS else "men",
                                     "youth": YOUTH_PATTERN})
    body = Rankings(
        elo_version=latest["elo_version"], run_id=latest["run_id"], computed_at=latest["computed_at"],
        parameters="World Football Elo: K=20, home advantage 65, initial 1500, goal-margin multiplier",
        rows=[RatingRow(rank=i + 1, **r, provisional=int(r["matches"]) < MIN_ELO_HISTORY) for i, r in enumerate(rows)],
    )
    return ok(body)
