"""The leaders of a competition season computed from the match sheets, for readers (fase 0 del módulo Jugadores; BE-127):
``GET /competitions/{id}/player-leaders``.

The provider lists the top scorers, assisters and carded players of a season (``core.season_leaders``, the competition's page); it lists
neither shots, nor shots on target, nor key passes, nor dribbles. This module sums them from PrediGol's own sheets, with the provider's
mean rating, for the «Jugadores» section (lámina J01) and the competition's page:

* **Every sheet is read with the rule of BE-125** (``fbi.people.player_sheet``): on a sheet with player statistics a NULL counter is a 0
  from the season's first match with it (the first matches of ``fbi.api.services.player_matches.season_firsts``, the ones of C-13's
  pass); otherwise not measured. A just-finished match counts at once.
* **Total and per 90** for each count. Per 90 only with ``MIN_MINUTES`` minutes that measure it (450: five full matches); the mean rating
  only with as many rated minutes. Equal values share a place; then fewer minutes, then the name, decide the order.
* 404 while ``FBI_PROFILES`` is off, like the competition's page; 404 for a competition that does not exist or has no season with player
  statistics (or not the season asked).

Kept 300 s per competition season and length (``fbi.api.cache.shared``). Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from fbi.api.cache import shared
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.player_leaders import (
    LeaderEntry,
    LeaderList,
    LeaderMetric,
    LeaderMode,
    LeadersCompetition,
    PlayerLeadersOut,
)
from fbi.api.contracts.player_matches import MIN_MINUTES, RATING_ES, RULE_ES, SOURCE_ES
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.player_matches import season_firsts
from fbi.api.switches import profiles_on
from fbi.people import player_sheet as ps
from fbi.statmath import formulas as fx

CACHE_SECONDS: Final = 300
DEFAULT_LIMIT: Final = 10
COUNTS: Final[tuple[tuple[LeaderMetric, str], ...]] = (
    ("shots_total", "shots_total"), ("shots_on_target", "shots_on"), ("passes_key", "passes_key"), ("dribbles_success", "dribbles_success"))
"""A list's metric and its column of ``core.fixture_player_stats``."""
COLUMNS: Final[tuple[str, ...]] = (ps.DETAIL_MARK, *(c for _, c in COUNTS))

SEASON_SQL: Final = """
SELECT cs.id AS cs_id, cs.season, c.id AS competition_id, c.name, c.country
  FROM core.competition_seasons cs
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.id = %(competition)s AND (%(season)s::int IS NULL OR cs.season = %(season)s::int)
   AND EXISTS (SELECT 1 FROM core.fixtures f JOIN core.fixture_player_stats ps ON ps.fixture_id = f.id
                WHERE f.competition_season_id = cs.id AND ps.source = 'api-football' AND ps.minutes > 0)
 ORDER BY cs.season DESC, cs.id DESC
 LIMIT 1
"""
"""The season asked, or the newest with player statistics."""
ROWS_SQL: Final = f"""
SELECT ps.fixture_id, ps.team_side, f.kickoff_at, p.id AS player_id, p.name AS player_name, ps.minutes,
       NULLIF(ps.rating, 0)::float AS rating, {", ".join("ps." + c for c in COLUMNS)},
       t.id AS team_id, t.name AS team_name, t.provider_team_id AS team_provider_id, t.logo_url AS team_logo
  FROM core.fixture_player_stats ps
  JOIN core.fixtures f ON f.id = ps.fixture_id
  JOIN core.players p ON p.provider_player_id = ps.provider_player_id
  JOIN core.teams t ON t.id = CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
 WHERE f.competition_season_id = %(cs)s AND ps.source = 'api-football' AND ps.minutes > 0 AND f.kickoff_at <= %(now)s
 ORDER BY f.kickoff_at, ps.fixture_id
"""
"""Every appearance of the season (the lines of C-13's pass: minutes > 0 and a known player)."""


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class Tally:
    """One player's sums over the season."""

    name: str
    team: TeamRef | None = None
    latest: datetime | None = None
    total: dict[str, float] = field(default_factory=lambda: defaultdict(float))
    matches: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    minutes: dict[str, int] = field(default_factory=lambda: defaultdict(int))


def tallies(rows: Sequence[Mapping[str, Any]], first: Mapping[str, datetime]) -> dict[int, Tally]:
    """Each player's sums, every sheet read with the rule (``rating``: the sum of his ratings over his rated appearances). Pure."""
    sheets = [ps.SideSheet(int(r["fixture_id"]), str(r["team_side"]), r["kickoff_at"],
                           {c: (None if r[c] is None else float(r[c])) for c in COLUMNS}) for r in rows]
    detailed = ps.detailed_sides(sheets)
    out: dict[int, Tally] = {}
    for r, sheet in zip(rows, sheets, strict=True):
        pid = int(r["player_id"])
        t = out.setdefault(pid, Tally(str(r["player_name"])))
        if t.latest is None or sheet.kickoff_at >= t.latest:
            t.latest = sheet.kickoff_at
            t.team = TeamRef(id=int(r["team_id"]), name=str(r["team_name"]), provider_team_id=int(r["team_provider_id"]),
                             logo_url=r["team_logo"])
        counts = {**sheet.counts, **ps.zeros(sheet, detailed, first)}
        minutes = int(r["minutes"])
        for metric, column in COUNTS:
            value = counts.get(column)
            if value is not None:
                t.total[metric] += value
                t.matches[metric] += 1
                t.minutes[metric] += minutes
        if r["rating"] is not None:
            t.total["rating"] += float(r["rating"])
            t.matches["rating"] += 1
            t.minutes["rating"] += minutes
    return out


def value_of(t: Tally, metric: str, mode: LeaderMode) -> float:
    """A total, a rate per 90 (3 decimals) or a mean (2 decimals)."""
    if mode == "per90":
        return fx.half_up(t.total[metric] * 90.0 / t.minutes[metric], 3)
    if mode == "mean":
        return fx.half_up(t.total[metric] / t.matches[metric], 2)
    return t.total[metric]


def ranked(players: Mapping[int, Tally], metric: str, mode: LeaderMode, *, min_minutes: int, limit: int) -> list[LeaderEntry]:
    """The top ``limit``: equal values share a place, then fewer minutes and the name decide the order. Pure."""
    kept = [(pid, t, value_of(t, metric, mode)) for pid, t in players.items()
            if t.matches[metric] > 0 and t.minutes[metric] >= min_minutes]
    kept.sort(key=lambda x: (-x[2], x[1].minutes[metric], x[1].name, x[0]))
    out: list[LeaderEntry] = []
    for i, (pid, t, v) in enumerate(kept[:limit]):
        rank = out[-1].rank if out and out[-1].value == v else i + 1
        out.append(LeaderEntry(rank=rank, player_id=pid, player_name=t.name, team=t.team, value=v, matches_with_data=t.matches[metric],
                               minutes_with_data=t.minutes[metric]))
    return out


def lists_of(players: Mapping[int, Tally], limit: int) -> list[LeaderList]:
    """Each count in total and per 90, then the mean rating. Pure."""
    modes: tuple[tuple[LeaderMode, int], ...] = (("total", 0), ("per90", MIN_MINUTES))
    plan: list[tuple[LeaderMetric, LeaderMode, int]] = [(m, mode, minimum) for m, _ in COUNTS for mode, minimum in modes]
    plan.append(("rating", "mean", MIN_MINUTES))
    return [LeaderList(metric=m, mode=mode, min_minutes=minimum, entries=ranked(players, m, mode, min_minutes=minimum, limit=limit))
            for m, mode, minimum in plan]


@shared(CACHE_SECONDS)
def leaders(conn: Conn, competition_id: int, season: int | None, limit: int) -> PlayerLeadersOut:
    chosen = fetch_one(conn, SEASON_SQL, {"competition": competition_id, "season": season})
    if chosen is None:
        raise ApiError(404, "not_found", "no season with player statistics")
    cs = int(chosen["cs_id"])
    rows = fetch_all(conn, ROWS_SQL, {"cs": cs, "now": _now()})
    players = tallies(rows, season_firsts(conn, cs))
    return PlayerLeadersOut(
        version="player-leaders-v1",
        competition=LeadersCompetition(id=int(chosen["competition_id"]), name=str(chosen["name"]), country=chosen["country"]),
        season=int(chosen["season"]), matches=len({int(r["fixture_id"]) for r in rows}), lists=lists_of(players, limit),
        min_minutes=MIN_MINUTES, rule=RULE_ES, rating_label=RATING_ES, source=SOURCE_ES)


def public(conn: Conn, competition_id: int, *, season: int | None = None, limit: int = DEFAULT_LIMIT) -> Envelope[PlayerLeadersOut]:
    if not profiles_on():
        raise ApiError(404, "not_found", "not found")
    return ok(leaders(conn, competition_id, season, limit))
