"""The leaders of a competition season computed from the match sheets, for readers (fase 0 del módulo Jugadores; BE-127):
``GET /competitions/{id}/player-leaders``.

The provider lists the top scorers, assisters and carded players of a season: the first 20, in total. It lists neither shots, nor shots on target, nor key passes, nor dribbles, and gives no rate. This module ranks what
``fbi.api.services.season_players`` adds up from PrediGol's own sheets, for the «Jugadores» section (lámina J01) and the competition's page:

* **Goals, assists, shots, shots on target, key passes, dribbles and yellow cards, in total and per 90,** and the provider's mean rating.
  Per 90 only with ``MIN_MINUTES`` minutes that measure the figure (450: five full matches); the mean rating only with as many rated
  minutes. Equal values share a place; then fewer minutes, then the name, decide the order. A 0 leads nothing.
* **The total goals, assists and yellow cards are the competition's page's,** counted over every match of the season (IA-503).
* **The leaders of a team, a position or a nationality** (UX-373): the same lists among those players only.
* 404 while ``FBI_PROFILES`` is off, like the competition's page; 404 for a competition that does not exist or has no season with player
  statistics (or not the season asked), and for the friendlies.

Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final, cast

from fbi.api.contracts.player_leaders import (
    LeaderEntry,
    LeaderList,
    LeaderMetric,
    LeaderMode,
    PlayerLeadersOut,
    PlayerPosition,
)
from fbi.api.contracts.player_matches import MIN_MINUTES, RATING_ES, RULE_ES, SOURCE_ES
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn
from fbi.api.services import season_players as sp
from fbi.api.switches import profiles_on
from fbi.statmath import formulas as fx

DEFAULT_LIMIT: Final = 10
MODES: Final[tuple[tuple[LeaderMode, int], ...]] = (("total", 0), ("per90", MIN_MINUTES))
"""How a count is ranked, and the minutes a player needs to enter."""


def value_of(s: sp.Sum, mode: LeaderMode) -> float:
    """A total, a rate per 90 (3 decimals) or a mean (2 decimals)."""
    if mode == "per90":
        return fx.half_up(s.total * 90.0 / s.minutes, 3)
    if mode == "mean":
        return fx.half_up(s.total / s.matches, 2)
    return s.total


def _figure(p: sp.SeasonPlayer, metric: LeaderMetric, mode: LeaderMode) -> sp.Sum | None:
    """What a player is ranked by: the season's count in a total that has one, else what his sheets add up to; None: not measured."""
    if mode == "total" and metric in p.counted:
        return sp.Sum(float(p.counted[metric]), p.matches, p.minutes)
    s = p.sums[metric]
    return s if s.matches > 0 else None


def ranked(players: Sequence[sp.SeasonPlayer], metric: LeaderMetric, mode: LeaderMode, *, min_minutes: int, limit: int) -> list[LeaderEntry]:
    """The top ``limit``: equal values share a place, then fewer minutes - a man without a sheet last - and the name decide the order. Pure."""
    valued = [(p, s, value_of(s, mode)) for p in players if (s := _figure(p, metric, mode)) is not None and s.minutes >= min_minutes]
    valued = [x for x in valued if x[2] > 0]
    valued.sort(key=lambda x: (-x[2], x[1].matches == 0, x[1].minutes, x[0].name, x[0].id or 0))
    out: list[LeaderEntry] = []
    for i, (p, s, v) in enumerate(valued[:limit]):
        rank = out[-1].rank if out and out[-1].value == v else i + 1
        out.append(LeaderEntry(rank=rank, player_id=p.id, player_name=p.name, photo_url=p.photo_url, team=p.team, value=v,
                               total=None if mode == "mean" else round(s.total), matches_with_data=s.matches or None,
                               minutes_with_data=s.minutes if s.matches else None))
    return out


def lists_of(players: Sequence[sp.SeasonPlayer], limit: int) -> list[LeaderList]:
    """Each count in total and per 90, then the mean rating. Pure."""
    plan = [(cast(LeaderMetric, m), mode, minimum) for m, _ in sp.COUNTS for mode, minimum in MODES]
    plan.append(("rating", "mean", MIN_MINUTES))
    return [LeaderList(metric=m, mode=mode, min_minutes=minimum, entries=ranked(players, m, mode, min_minutes=minimum, limit=limit))
            for m, mode, minimum in plan]


def leaders(conn: Conn, competition_id: int, season: int | None, limit: int, *, team_id: int | None = None,
            position: PlayerPosition | None = None, nationality: str | None = None) -> PlayerLeadersOut:
    s = sp.load(conn, competition_id, season)
    players = sp.kept((*s.players, *s.others), team_id=team_id, position=position, nationality=nationality)
    return PlayerLeadersOut(
        version="player-leaders-v1", competition=s.competition, season=s.season, matches=s.matches, played=s.played, unnamed=s.unnamed,
        lists=lists_of(players, limit), min_minutes=MIN_MINUTES, rule=RULE_ES, rating_label=RATING_ES, source=SOURCE_ES)


def public(conn: Conn, competition_id: int, *, season: int | None = None, limit: int = DEFAULT_LIMIT, team_id: int | None = None,
           position: PlayerPosition | None = None, nationality: str | None = None) -> Envelope[PlayerLeadersOut]:
    if not profiles_on():
        raise ApiError(404, "not_found", "not found")
    return ok(leaders(conn, competition_id, season, limit, team_id=team_id, position=position, nationality=nationality))
