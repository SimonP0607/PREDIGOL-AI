"""What a player did in each season of his career (BE-152): ``GET /players/{id}/career``, for «Trayectoria».

Three places say it, and each row comes from one:

* ``core.player_career_stats``: the finished seasons, wherever he played (``fbi.ingestion.careers``);
* ``core.player_season_stats``: the weekly sweep of the competitions PrediGol follows, for the seasons in play;
* PrediGol's own count of the matches it holds (``fbi.api.services.player_appearances``), the one the rest of his page shows. It is the one said when it knows as many of his
  matches as the source: the page must not give a man two numbers of goals in one season. With fewer - a league followed since half-way - the source's whole season is.

He did not play, no row. 404 while ``FBI_PROFILES`` is off, like the player's page, and for a player that does not exist. Reads only; 0 requests to the provider.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.player_career import CareerSeason, PlayerCareerOut
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services import player_appearances
from fbi.api.switches import profiles_on
from fbi.competitions.stages import FRIENDLY
from fbi.core.clock import now

CAREER_SECONDS: Final = 600
Key = tuple[int, int, int]
"""PrediGol's competition, season and PrediGol's team."""

PLAYER_SQL: Final = "SELECT p.provider_player_id AS number FROM core.players p WHERE p.id = %(id)s"
CROSSES: Final = """SELECT bool_or(extract(year FROM v.end_date) > extract(year FROM v.start_date)) AS crosses_year FROM raw.league_coverage v
                      WHERE v.provider = 'api_football' AND v.provider_league_id = s.provider_league_id
                        AND (v.season = s.season OR (v.season = s.season - 1 AND EXISTS (
                             SELECT 1 FROM raw.league_coverage n WHERE n.provider = v.provider AND n.provider_league_id = v.provider_league_id AND n.season = s.season AND n.is_current)))"""
"""Whether a season ends in another year than it begins in. The one in play is dated to its last known match, so it goes by the one before it too (UX-566)."""
SEASONS_SQL: Final = """
WITH said AS (
    SELECT w.season, w.provider_team_id, w.provider_league_id, w.appearances, w.lineups, w.minutes, w.goals, w.assists, w.yellow_cards, w.red_cards, w.penalties_scored,
           w.goals_conceded, w.saves, w.rating, w.observed_at AS read_at
      FROM core.player_season_stats_latest w WHERE w.provider_player_id = %(number)s
    UNION ALL
    SELECT k.season, k.provider_team_id, k.provider_league_id, k.appearances, k.lineups, k.minutes, k.goals, k.assists, k.yellow_cards, k.red_cards, k.penalties_scored,
           k.goals_conceded, k.saves, k.rating, k.fetched_at
      FROM core.player_career_stats k
     WHERE k.provider_player_id = %(number)s
       AND NOT EXISTS (SELECT 1 FROM core.player_season_stats w WHERE w.provider_player_id = k.provider_player_id AND w.season = k.season
                          AND w.provider_team_id = k.provider_team_id AND w.provider_league_id = k.provider_league_id)
), clubs AS (
    SELECT DISTINCT ON (x.provider_team_id) x.provider_team_id, x.team_name, x.team_logo FROM core.player_team_seasons_latest x
     WHERE x.provider_player_id = %(number)s ORDER BY x.provider_team_id, x.ordinal
)
SELECT s.*, c.id AS competition_id, COALESCE(c.name, l.league_name) AS competition, COALESCE(c.country, l.country) AS country, t.id AS team_id,
       COALESCE(t.name, x.team_name) AS team, COALESCE(t.logo_url, x.team_logo) AS team_logo, COALESCE(kind.is_national, t.is_national, false) AS national, y.crosses_year
  FROM said s
  LEFT JOIN core.competitions c ON c.provider_league_id = s.provider_league_id
  LEFT JOIN LATERAL (SELECT v.league_name, v.country FROM raw.league_coverage v
                      WHERE v.provider = 'api_football' AND v.provider_league_id = s.provider_league_id ORDER BY v.season DESC LIMIT 1) l ON true
  LEFT JOIN LATERAL (""" + CROSSES + """) y ON true
  LEFT JOIN core.teams t ON t.provider_team_id = s.provider_team_id
  LEFT JOIN core.team_kind kind ON kind.team_id = t.id
  LEFT JOIN clubs x ON x.provider_team_id = s.provider_team_id
 WHERE COALESCE(s.appearances, 0) > 0 OR COALESCE(s.minutes, 0) > 0
"""
OURS_SQL: Final = """
SELECT s.id AS competition_id, s.season, y.crosses_year
  FROM (SELECT c.id, c.provider_league_id, w.season FROM unnest(%(competitions)s::bigint[], %(seasons)s::int[]) AS w(id, season) JOIN core.competitions c ON c.id = w.id) s
  LEFT JOIN LATERAL (""" + CROSSES + """) y ON true
"""
"""The same for the seasons only PrediGol's own count knows."""
LISTED_SQL: Final = """
SELECT DISTINCT s AS season FROM core.player_team_seasons_latest x CROSS JOIN LATERAL unnest(x.seasons) s WHERE x.provider_player_id = %(number)s
"""


def told(r: Mapping[str, Any]) -> CareerSeason:
    """A row of the source. Pure."""
    return CareerSeason(
        season=int(r["season"]), crosses_year=r.get("crosses_year"), competition=r["competition"], competition_id=r["competition_id"], competition_country=r["country"],
        friendly=bool(FRIENDLY.search(r["competition"] or "")), national=bool(r["national"]), team=r["team"], team_id=r["team_id"], team_logo=r["team_logo"],
        appearances=r["appearances"], starts=r["lineups"], minutes=r["minutes"], goals=r["goals"], assists=r["assists"], yellow_cards=r["yellow_cards"],
        red_cards=r["red_cards"], penalties_scored=r["penalties_scored"], goals_conceded=r["goals_conceded"], saves=r["saves"],
        rating=round(Decimal(r["rating"]), 2) if r["rating"] else None)


def counted(man: player_appearances.Man, logos: Mapping[int, str | None]) -> dict[Key, CareerSeason]:
    """His seasons in the matches PrediGol holds, as his page counts them; without the ones whose matches mostly do not tell who played. Pure."""
    groups: dict[Key, list[player_appearances.Appearance]] = {}
    for a in man.found:
        groups.setdefault((int(a.row["competition_id"]), int(a.row["season"]), int(a.row["team_id"])), []).append(a)
    out = {}
    for key, his in groups.items():
        if not man.whole(his[0]):
            continue
        s, r = man.season(his[0]) or player_appearances.summed(his), his[0].row
        out[key] = CareerSeason(
            season=key[1], crosses_year=None, competition=str(r["competition"]), competition_id=key[0], competition_country=r["country"], friendly=bool(FRIENDLY.search(str(r["competition"]))),
            national=bool(r["national"]), team=r["team"], team_id=key[2], team_logo=logos.get(key[2]), appearances=s.apps, starts=s.starts, minutes=s.minutes,
            goals=s.figures["goals"], assists=s.figures["assists"], yellow_cards=s.figures["yellow_cards"], red_cards=s.figures["red_cards"],
            penalties_scored=s.figures["penalties_scored"], goals_conceded=None, saves=None, rating=None if s.rating is None else round(Decimal(s.rating), 2))
    return out


def joined(source: Iterable[CareerSeason], ours: Mapping[Key, CareerSeason]) -> list[CareerSeason]:
    """One row per season, club and competition, in the order of the answer. Pure."""
    rows: list[CareerSeason] = []
    left = dict(ours)
    for r in source:
        mine = left.pop((r.competition_id, r.season, r.team_id), None) if r.competition_id is not None and r.team_id is not None else None
        if mine is not None and (mine.appearances or 0) >= (r.appearances or 0):
            r = mine.model_copy(update={"team_logo": r.team_logo, "goals_conceded": r.goals_conceded, "saves": r.saves, "crosses_year": r.crosses_year})
        rows.append(r)
    rows += [r for r in left.values() if r.appearances]
    return sorted(rows, key=lambda r: (-r.season, r.national, r.friendly, -(r.appearances or 0), -(r.minutes or 0), r.competition or ""))


@shared(CAREER_SECONDS, stale=STALE_LONG)
def build(conn: Conn, player_id: int, at: datetime | None = None) -> PlayerCareerOut:
    who = fetch_one(conn, PLAYER_SQL, {"id": player_id})
    if who is None:
        raise ApiError(404, "not_found", f"no player {player_id}")
    number = int(who["number"])
    said = fetch_all(conn, SEASONS_SQL, {"number": number})
    man = player_appearances.of_player(conn, number, at or now())
    logos = {int(r["id"]): r["logo_url"] for r in fetch_all(conn, "SELECT id, logo_url FROM core.teams WHERE id = ANY(%(ids)s)",
                                                           {"ids": sorted({int(a.row["team_id"]) for a in man.found})})}
    ours = counted(man, logos)
    dates = {(int(r["competition_id"]), int(r["season"])): r["crosses_year"]
             for r in fetch_all(conn, OURS_SQL, {"competitions": [k[0] for k in ours], "seasons": [k[1] for k in ours]})} if ours else {}
    rows = joined((told(r) for r in said), {k: s.model_copy(update={"crosses_year": dates.get(k[:2])}) for k, s in ours.items()})
    held = {r.season for r in rows}
    listed = {int(r["season"]) for r in fetch_all(conn, LISTED_SQL, {"number": number})}
    return PlayerCareerOut(player_id=player_id, seasons=rows, missing=sorted(listed - held, reverse=True), updated_at=max((r["read_at"] for r in said), default=None))


def public(conn: Conn, player_id: int) -> Envelope[PlayerCareerOut]:
    if not profiles_on():
        raise ApiError(404, "not_found", "not found")
    return ok(build(conn, player_id))
