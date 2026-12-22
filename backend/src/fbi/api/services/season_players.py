"""What every player of a competition season adds up to, read from the match sheets (UX-373; lámina J01, approved by the owner on
18-dic-2026): the leaders (``fbi.api.services.player_leaders``, BE-127) and the table «Explorar», ``GET /competitions/{id}/season-players``.

* **The sums are made inside the database,** one row per player, and kept 300 s per competition season (``fbi.api.cache.shared``). BE-127
  brought every sheet of the season to the API and added them up there: 16,000 lines in the longest league and, in a season of 7,700
  matches - «Friendlies Clubs», which a reader could pick -, 184,000 lines, 440 MB and 5 s in one API process.
* **Every sheet is read with the rule of BE-125** (``fbi.people.player_sheet``): a counter is measured on a sheet when the provider wrote it,
  or when the sheet has detail and is not before the season's first match with that counter
  (``fbi.api.services.player_matches.season_firsts``, the matches of C-13's pass). A NULL that is measured is a 0: it adds nothing to the
  total and its minutes count in the rate. A match that just finished counts at once.
* **The lines** are those of C-13's pass: minutes > 0 and a known player. A player's team is the one of his latest appearance.
* **The provider's own figures where it lists him.** Its lists of scorers, assisters and booked players give 20 players' matches, minutes,
  goals, assists and yellow cards. They and the sheets differ by one now and then (22-dic-2026: 4 of 24 figures of the first three of four
  leagues; D. Calvert-Lewin, 10 goals in the list and 9 on the sheets), and the competition's page shows the list. So a listed player's five
  figures are the list's, once it counts every match the sheets have (``officially``): the same number everywhere.
* **A share or a mean on fewer than ``MIN_MINUTES`` minutes** never comes before one with them (450: five full matches).
* Friendlies are no season to lead: 404, like a competition without player statistics. 404 too while ``FBI_PROFILES`` is off.

Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Final

from fbi.api.cache import shared
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.player_leaders import LeadersCompetition, PlayerPosition
from fbi.api.contracts.player_matches import MIN_MINUTES, RATING_ES, RULE_ES, SOURCE_ES
from fbi.api.contracts.season_players import (
    NationalityChoice,
    SeasonPlayerRow,
    SeasonPlayersOut,
    SeasonSort,
)
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.player_matches import season_firsts
from fbi.api.switches import profiles_on
from fbi.catalog.scopes import FRIENDLY_LEAGUES
from fbi.people import player_sheet as ps
from fbi.statmath import formulas as fx

CACHE_SECONDS: Final = 300
DEFAULT_ROWS: Final = 20
COUNTS: Final[tuple[tuple[str, str], ...]] = (
    ("goals", "goals"), ("assists", "assists"), ("shots_total", "shots_total"), ("shots_on_target", "shots_on"),
    ("passes_key", "passes_key"), ("dribbles_success", "dribbles_success"), ("yellow_cards", "yellow_cards"))
"""A figure and its column of ``core.fixture_player_stats``."""
RATING: Final = "rating"
_POSITIONS: Final[dict[str, PlayerPosition]] = {
    "g": "Goalkeeper", "goalkeeper": "Goalkeeper", "d": "Defender", "defender": "Defender", "m": "Midfielder", "midfielder": "Midfielder",
    "f": "Attacker", "attacker": "Attacker", "forward": "Attacker"}

SEASON_SQL: Final = """
SELECT cs.id AS cs_id, cs.season, c.id AS competition_id, c.name, c.country
  FROM core.competition_seasons cs
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.id = %(competition)s AND (%(season)s::int IS NULL OR cs.season = %(season)s::int)
   AND c.provider_league_id <> ALL(%(friendlies)s)
   AND EXISTS (SELECT 1 FROM core.fixtures f JOIN core.fixture_player_stats ps ON ps.fixture_id = f.id
                WHERE f.competition_season_id = cs.id AND ps.source = 'api-football' AND ps.minutes > 0)
 ORDER BY cs.season DESC, cs.id DESC
 LIMIT 1
"""
"""The season asked, or the newest with player statistics."""


def _measured(column: str) -> str:
    """Whether a sheet measures a counter: the rule of BE-125 in SQL (a counter the season never records has a NULL first match)."""
    return f"(s.{column} IS NOT NULL OR (s.detailed AND s.kickoff_at >= %(first_{column})s::timestamptz))"


def _sums(metric: str, column: str) -> str:
    return (f"sum(s.{column})::int AS {metric}, count(*) FILTER (WHERE {_measured(column)})::int AS {metric}_matches, "
            f"COALESCE(sum(s.minutes) FILTER (WHERE {_measured(column)}), 0)::int AS {metric}_minutes")


_BOTH: Final = f"{_measured('shots_on')} AND {_measured('shots_total')}"
SUMS_SQL: Final = f"""
WITH s AS MATERIALIZED (
  SELECT ps.fixture_id, ps.minutes, NULLIF(ps.rating, 0) AS rating, {", ".join("ps." + c for _, c in COUNTS)}, f.kickoff_at,
         p.id AS player_id, CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END AS team_id,
         bool_or(ps.{ps.DETAIL_MARK} IS NOT NULL) OVER (PARTITION BY ps.fixture_id, ps.team_side) AS detailed
    FROM core.fixtures f
    JOIN core.fixture_player_stats ps ON ps.fixture_id = f.id AND ps.source = 'api-football' AND ps.minutes > 0
    JOIN core.players p ON p.provider_player_id = ps.provider_player_id
   WHERE f.competition_season_id = %(cs)s AND f.kickoff_at <= %(now)s
),
a AS (
  SELECT s.player_id, (array_agg(s.team_id ORDER BY s.kickoff_at DESC, s.fixture_id DESC))[1] AS team_id, count(*)::int AS matches,
         sum(s.minutes)::int AS minutes, {", ".join(_sums(m, c) for m, c in COUNTS)},
         sum(s.rating)::float AS rating, count(s.rating)::int AS rating_matches,
         COALESCE(sum(s.minutes) FILTER (WHERE s.rating IS NOT NULL), 0)::int AS rating_minutes,
         sum(s.shots_on) FILTER (WHERE {_BOTH})::int AS both_on, sum(s.shots_total) FILTER (WHERE {_BOTH})::int AS both_shots
    FROM s
   GROUP BY s.player_id
)
SELECT a.*, p.name, p.photo_url, p.position, p.nationality, t.name AS team_name, t.provider_team_id AS team_provider_id,
       t.logo_url AS team_logo, (SELECT count(DISTINCT s.fixture_id) FROM s)::int AS season_matches
  FROM a
  JOIN core.players p ON p.id = a.player_id
  JOIN core.teams t ON t.id = a.team_id
"""
"""One row per player: his appearances and minutes, and of each counter its total, and the matches and minutes that measure it. A total
is NULL when nothing was ever written: a 0 where its matches are not 0, and not measured otherwise (``_total``)."""
LISTED_SQL: Final = """
SELECT DISTINCT ON (p.id) p.id AS player_id, p.name, COALESCE(p.photo_url, l.photo_url) AS photo_url, p.position, p.nationality,
       t.id AS team_id, t.name AS team_name, t.provider_team_id AS team_provider_id, t.logo_url AS team_logo,
       l.appearances, l.minutes, l.goals, l.assists, l.yellow_cards
  FROM unnest(ARRAY['topscorers', 'topassists', 'topyellowcards']) AS k(list)
 CROSS JOIN LATERAL (SELECT max(x.observed_at) AS observed_at FROM core.season_leaders x
                      WHERE x.competition_season_id = %(cs)s AND x.list = k.list) r
  JOIN core.season_leaders l ON l.competition_season_id = %(cs)s AND l.list = k.list AND l.observed_at = r.observed_at
  JOIN core.players p ON p.provider_player_id = l.provider_player_id
  JOIN core.teams t ON t.provider_team_id = l.provider_team_id
 WHERE l.appearances > 0 AND l.minutes > 0
 ORDER BY p.id, l.observed_at DESC
"""
"""The players of the provider's lists as last read, each once, with what the list says of his season (the newest list, when in two)."""
LISTED: Final = ("goals", "assists", "yellow_cards")


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class Sum:
    """A figure added up over the season: its total, and the matches and minutes that measure it (for the rating, the rated ones)."""

    total: float
    matches: int
    minutes: int


@dataclass(frozen=True, slots=True)
class SeasonPlayer:
    id: int
    name: str
    photo_url: str | None
    position: PlayerPosition | None
    nationality: str | None
    team: TeamRef
    matches: int
    minutes: int
    sums: Mapping[str, Sum]
    """By figure (``COUNTS``) and the rating; a figure nobody measured for him is there with 0 matches."""
    on_target: tuple[int, int]
    """His shots on target and his shots, over the matches that measure both."""


@dataclass(frozen=True, slots=True)
class Season:
    """A season with player statistics and everything its players add up to."""

    competition: LeadersCompetition
    season: int
    matches: int
    players: Sequence[SeasonPlayer]


def position_of(raw: str | None) -> PlayerPosition | None:
    """The provider's position, written as a letter («F») or a word («Attacker»)."""
    return _POSITIONS.get((raw or "").strip().lower())


def season_of(conn: Conn, competition_id: int, season: int | None) -> Mapping[str, Any]:
    """The competition season to read: its row of ``SEASON_SQL``; 404 without one."""
    chosen = fetch_one(conn, SEASON_SQL, {"competition": competition_id, "season": season, "friendlies": sorted(FRIENDLY_LEAGUES)})
    if chosen is None:
        raise ApiError(404, "not_found", "no season with player statistics")
    return chosen


def _player(r: Mapping[str, Any], *, matches: int, minutes: int, sums: Mapping[str, Sum], on_target: tuple[int, int]) -> SeasonPlayer:
    return SeasonPlayer(
        id=int(r["player_id"]), name=str(r["name"]), photo_url=r["photo_url"], position=position_of(r["position"]),
        nationality=r["nationality"], matches=matches, minutes=minutes, sums=sums, on_target=on_target,
        team=TeamRef(id=int(r["team_id"]), name=str(r["team_name"]), provider_team_id=int(r["team_provider_id"]), logo_url=r["team_logo"]))


def _from_sheets(r: Mapping[str, Any]) -> SeasonPlayer:
    sums = {m: Sum(float(r[m] or 0), int(r[f"{m}_matches"]), int(r[f"{m}_minutes"])) for m in (*(m for m, _ in COUNTS), RATING)}
    return _player(r, matches=int(r["matches"]), minutes=int(r["minutes"]), sums=sums,
                   on_target=(int(r["both_on"] or 0), int(r["both_shots"] or 0)))


def officially(p: SeasonPlayer | None, listed: Mapping[str, Any]) -> SeasonPlayer:
    """A player with his row of the provider's lists (``LISTED_SQL``): his matches, minutes, goals, assists and yellow cards are the list's
    once it counts every match the sheets have; before that - a list read before his latest match - the sheets'. A listed player without a
    sheet has only the list's figures. Pure."""
    matches, minutes = int(listed["appearances"]), int(listed["minutes"])
    if p is not None and matches < p.matches:
        return p
    told = {m: Sum(float(listed[m]), matches, minutes) for m in LISTED if listed[m] is not None}
    if p is None:
        nothing = dict.fromkeys((*(m for m, _ in COUNTS), RATING), Sum(0.0, 0, 0))
        return _player(listed, matches=matches, minutes=minutes, sums=nothing | told, on_target=(0, 0))
    return replace(p, matches=matches, minutes=minutes, sums={**p.sums, **told})


@shared(CACHE_SECONDS)
def load(conn: Conn, competition_id: int, season: int | None) -> Season:
    """The season asked, or the newest with player statistics, and its players' sums."""
    chosen = season_of(conn, competition_id, season)
    cs = int(chosen["cs_id"])
    first = season_firsts(conn, cs)
    conn.execute("SET LOCAL jit = off")  # some thirty sums over a few thousand sheets: compiling them costs more than adding them
    rows = fetch_all(conn, SUMS_SQL, {"cs": cs, "now": _now(), **{f"first_{c}": first.get(c) for _, c in COUNTS}})
    players = {int(r["player_id"]): _from_sheets(r) for r in rows}
    for r in fetch_all(conn, LISTED_SQL, {"cs": cs}):
        players[int(r["player_id"])] = officially(players.get(int(r["player_id"])), r)
    return Season(
        competition=LeadersCompetition(id=int(chosen["competition_id"]), name=str(chosen["name"]), country=chosen["country"]),
        season=int(chosen["season"]), matches=int(rows[0]["season_matches"]) if rows else 0, players=list(players.values()))


def kept(players: Iterable[SeasonPlayer], *, team_id: int | None = None, position: PlayerPosition | None = None,
         nationality: str | None = None) -> list[SeasonPlayer]:
    """The players of a team, a position and a nationality; None: any."""
    return [p for p in players if (team_id is None or p.team.id == team_id) and (position is None or p.position == position)
            and (nationality is None or p.nationality == nationality)]


def _total(p: SeasonPlayer, metric: str) -> int | None:
    s = p.sums[metric]
    return round(s.total) if s.matches else None


def on_target_pct(p: SeasonPlayer) -> float | None:
    """Of his shots, the share on target (1 decimal); None without a shot. The provider writes more on target than shots now and then."""
    on, shots = p.on_target
    return fx.half_up(min(100.0, 100.0 * on / shots), 1) if shots else None


def mean_rating(p: SeasonPlayer) -> float | None:
    s = p.sums[RATING]
    return fx.half_up(s.total / s.matches, 2) if s.matches else None


def row_of(p: SeasonPlayer) -> SeasonPlayerRow:
    return SeasonPlayerRow(
        player_id=p.id, name=p.name, photo_url=p.photo_url, team=p.team, position=p.position, nationality=p.nationality,
        matches=p.matches, minutes=p.minutes, **{m: _total(p, m) for m, _ in COUNTS}, shots_on_target_pct=on_target_pct(p),
        rating=mean_rating(p), short_sample=p.minutes < MIN_MINUTES)


SORTS: Final[dict[SeasonSort, Callable[[SeasonPlayer], float | None]]] = {
    "matches": lambda p: p.matches, "minutes": lambda p: p.minutes, "goals": lambda p: _total(p, "goals"),
    "assists": lambda p: _total(p, "assists"), "shots_total": lambda p: _total(p, "shots_total"),
    "shots_on_target": lambda p: _total(p, "shots_on_target"), "shots_on_target_pct": on_target_pct,
    "passes_key": lambda p: _total(p, "passes_key"), "dribbles_success": lambda p: _total(p, "dribbles_success"),
    "yellow_cards": lambda p: _total(p, "yellow_cards"), "rating": mean_rating}
OVER_MINIMUM: Final[frozenset[SeasonSort]] = frozenset({"shots_on_target_pct", "rating"})
"""The columns where a short sample goes after the rest: one shot on target is 100 %."""


def ordered(players: Iterable[SeasonPlayer], sort: SeasonSort) -> list[SeasonPlayer]:
    """The highest first; a figure not measured last; at the same value fewer minutes first (more, among the matches), then the name. Pure."""
    read = SORTS[sort]

    def key(p: SeasonPlayer) -> tuple[bool, bool, float, int, str, int]:
        value = read(p)
        minutes = -p.minutes if sort == "matches" else p.minutes
        return (value is None, sort in OVER_MINIMUM and p.minutes < MIN_MINUTES, -(value or 0.0), minutes, p.name, p.id)

    return sorted(players, key=key)


def table(conn: Conn, competition_id: int, *, season: int | None = None, team_id: int | None = None, position: PlayerPosition | None = None,
          nationality: str | None = None, sort: SeasonSort = "shots_on_target", limit: int = DEFAULT_ROWS,
          offset: int = 0) -> tuple[SeasonPlayersOut, int]:
    """The page asked of the season's table, and how many players the filters keep."""
    s = load(conn, competition_id, season)
    found = ordered(kept(s.players, team_id=team_id, position=position, nationality=nationality), sort)
    nations = Counter(p.nationality for p in s.players if p.nationality)
    teams = {p.team.id: p.team for p in s.players}
    return SeasonPlayersOut(
        version="season-players-v1", competition=s.competition, season=s.season, matches=s.matches, sort=sort,
        rows=[row_of(p) for p in found[offset:offset + limit]], teams=sorted(teams.values(), key=lambda t: (t.name, t.id)),
        nationalities=[NationalityChoice(name=n, players=k) for n, k in sorted(nations.items())], min_minutes=MIN_MINUTES, rule=RULE_ES,
        rating_label=RATING_ES, source=SOURCE_ES), len(found)


def public(conn: Conn, competition_id: int, *, season: int | None = None, team_id: int | None = None, position: PlayerPosition | None = None,
           nationality: str | None = None, sort: SeasonSort = "shots_on_target", limit: int = DEFAULT_ROWS,
           offset: int = 0) -> Envelope[SeasonPlayersOut]:
    if not profiles_on():
        raise ApiError(404, "not_found", "not found")
    out, total = table(conn, competition_id, season=season, team_id=team_id, position=position, nationality=nationality, sort=sort,
                       limit=limit, offset=offset)
    return ok(out, count=len(out.rows), total=total, limit=limit, offset=offset)
