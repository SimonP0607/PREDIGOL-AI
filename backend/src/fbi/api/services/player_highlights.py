"""The best rated players of a competition's latest round, for readers (UX-373; lámina J01, «Destacados», approved by the owner on
18-dic-2026): ``GET /competitions/{id}/player-highlights``.

* **The round** is the one with most matches among those played in the ``AROUND`` days before the season's latest rated match (the later one
  at a tie): a postponed match alone does not hide the round everybody played, and a round that has just begun shows once the last one is
  ``AROUND`` days old or it has as many matches. Its matches are those played in the ``SAME_ROUND`` days before that latest match.
* **The order** is the provider's rating of each player in his match, from 1 to 10, shown as it is: PrediGol neither computes it nor uses it.
  At the same rating, goals, then assists, then minutes. Up to ``LIMIT``.
* Only the figures the provider wrote: a NULL is left as it is, and the page says what a player did, never what he did not.
* 404 while ``FBI_PROFILES`` is off and for a competition without a season with player statistics (friendlies among them).

Kept 300 s per competition (``fbi.api.cache.shared``). Reads only; writes nothing; 0 provider requests. Never a forecast.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.player_leaders import LeadersCompetition
from fbi.api.contracts.player_matches import RATING_ES, SOURCE_ES
from fbi.api.contracts.season_players import PlayerHighlight, PlayerHighlightsOut
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.season_players import chosen_season, position_of, told_matches
from fbi.api.switches import profiles_on

CACHE_SECONDS: Final = 300
LIMIT: Final = 22
AROUND: Final = timedelta(days=4)
SAME_ROUND: Final = timedelta(days=8)
CLEAN_SHEET_MINUTES: Final = 60

ROUND_SQL: Final = """
WITH played AS (
  SELECT f.id, f.round, f.kickoff_at
    FROM core.fixtures f
   WHERE f.competition_season_id = %(cs)s AND f.status_group = 'finished' AND f.kickoff_at <= %(now)s
     AND EXISTS (SELECT 1 FROM core.fixture_player_stats ps
                  WHERE ps.fixture_id = f.id AND ps.source = 'api-football' AND ps.minutes > 0 AND ps.rating > 0)
   ORDER BY f.kickoff_at DESC
   LIMIT 200
),
latest AS (SELECT max(kickoff_at) AS at FROM played),
chosen AS (
  SELECT p.round
    FROM played p, latest l
   WHERE p.kickoff_at >= l.at - %(around)s
   GROUP BY p.round
   ORDER BY count(*) DESC, max(p.kickoff_at) DESC
   LIMIT 1
)
SELECT c.round, array_agg(p.id) AS fixtures
  FROM chosen c, latest l, played p
 WHERE p.round IS NOT DISTINCT FROM c.round AND p.kickoff_at >= l.at - %(same)s
 GROUP BY c.round
"""
RATED_SQL: Final = """
SELECT p.id AS player_id, p.name, p.photo_url, p.position, ps.team_side, ps.minutes, ps.rating::float AS rating, ps.goals, ps.assists,
       ps.shots_total, ps.shots_on, ps.passes_key, ps.saves, f.id AS fixture_id, f.kickoff_at, r.goals_home, r.goals_away,
       h.id AS home_id, h.name AS home_name, h.provider_team_id AS home_provider_id, h.logo_url AS home_logo,
       a.id AS away_id, a.name AS away_name, a.provider_team_id AS away_provider_id, a.logo_url AS away_logo
  FROM core.fixture_player_stats_sided ps
  JOIN core.players p ON p.provider_player_id = ps.provider_player_id
  JOIN core.fixtures f ON f.id = ps.fixture_id
  JOIN core.teams h ON h.id = f.home_team_id
  JOIN core.teams a ON a.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE ps.fixture_id = ANY(%(fixtures)s) AND ps.source = 'api-football' AND ps.minutes > 0 AND ps.rating > 0
 ORDER BY ps.rating DESC, COALESCE(ps.goals, 0) DESC, COALESCE(ps.assists, 0) DESC, ps.minutes DESC, p.name, p.id
 LIMIT %(limit)s
"""


def _now() -> datetime:
    return datetime.now(UTC)


def _team(r: Mapping[str, Any], side: str) -> TeamRef:
    return TeamRef(id=int(r[f"{side}_id"]), name=str(r[f"{side}_name"]), provider_team_id=int(r[f"{side}_provider_id"]),
                   logo_url=r[f"{side}_logo"])


def entries_of(rows: Sequence[Mapping[str, Any]]) -> list[PlayerHighlight]:
    """The rows, already in order, with their places (equal ratings share one). Pure."""
    out: list[PlayerHighlight] = []
    for i, r in enumerate(rows):
        side = str(r["team_side"])
        against = r["goals_away"] if side == "home" else r["goals_home"]
        position = position_of(r["position"])
        rating = round(float(r["rating"]), 2)
        out.append(PlayerHighlight(
            rank=out[-1].rank if out and out[-1].rating == rating else i + 1, player_id=int(r["player_id"]), name=str(r["name"]),
            photo_url=r["photo_url"], position=position, team=_team(r, side), rating=rating, minutes=int(r["minutes"]),
            fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], home=_team(r, "home"), away=_team(r, "away"),
            goals_home=r["goals_home"], goals_away=r["goals_away"], goals=r["goals"], assists=r["assists"], shots_total=r["shots_total"],
            shots_on_target=r["shots_on"], passes_key=r["passes_key"], saves=r["saves"],
            clean_sheet=position == "Goalkeeper" and against == 0 and int(r["minutes"]) >= CLEAN_SHEET_MINUTES))
    return out


@shared(CACHE_SECONDS, stale=STALE_LONG)
def highlights(conn: Conn, competition_id: int) -> PlayerHighlightsOut:
    chosen = chosen_season(conn, competition_id, None)
    told_matches(conn, chosen)
    found = fetch_one(conn, ROUND_SQL, {"cs": int(chosen["cs_id"]), "now": _now(), "around": AROUND, "same": SAME_ROUND})
    fixtures = [int(f) for f in found["fixtures"]] if found else []
    rows = fetch_all(conn, RATED_SQL, {"fixtures": fixtures, "limit": LIMIT}) if fixtures else []
    return PlayerHighlightsOut(
        version="player-highlights-v1",
        competition=LeadersCompetition(id=int(chosen["competition_id"]), name=str(chosen["name"]), country=chosen["country"]),
        season=int(chosen["season"]), round=found["round"] if found else None, matches=len(fixtures), entries=entries_of(rows),
        rating_label=RATING_ES, source=SOURCE_ES)


def public(conn: Conn, competition_id: int) -> Envelope[PlayerHighlightsOut]:
    if not profiles_on():
        raise ApiError(404, "not_found", "not found")
    return ok(highlights(conn, competition_id))
