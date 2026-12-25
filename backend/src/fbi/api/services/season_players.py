"""What every player of a competition season adds up to, read from the match sheets (UX-373; lámina J01, approved by the owner on
18-dic-2026): the leaders (``fbi.api.services.player_leaders``, BE-127) and the table «Explorar», ``GET /competitions/{id}/season-players``.

* **The sums are made inside the database,** one row per player, and kept per competition season while its matches are the same: 300 s with one
  of the last day, whose sheets are still arriving, and six hours without (``player_appearances.lifetime``; UX-389). Read from the disk they
  are the whole season's sheets: on 22-dic-2026 the first reader of a league waited from 1.7 to 8.5 s for them. BE-127 brought every sheet
  to the API and added them up there: 16,000 lines in the longest league and, in a season of 7,700 matches - «Friendlies Clubs», which a
  reader could pick -, 184,000 lines, 440 MB and 5 s in one API process.
* **Every sheet is read with the rule of BE-125** (``fbi.people.player_sheet``): a counter is measured on a sheet when the provider wrote it,
  or when the sheet has detail and is not before the season's first match with that counter
  (``fbi.api.services.player_matches.season_firsts``, the matches of C-13's pass). A NULL that is measured is a 0: it adds nothing to the
  total and its minutes count in the rate. A match that just finished counts at once.
* **The lines** are those of C-13's pass: minutes > 0 and a known player. A player's team is the one of his latest appearance.
* **Only a season its sheets tell** (``told_share``): the provider writes no sheet of some matches, and the leaders of a third of a season are
  not its leaders. On 22-dic-2026, 79 of the 200 competitions measured by C-16 had none, 96 had them of 80 % of their matches or more, and 25 in
  between: Sweden's second division, of 30 of 244. A season is given from ``B_SHARE`` of its finished matches (80 %: C-16's share for a
  statistic to be published), a cup's qualifying rounds aside (the Europa League: 7 of 80 in them and 108 of 108 after). Below it, 404: the
  page shows the goals, the assists and the cards, which are counted from every match.
* **Goals, assists and yellow cards are the season's count** (``fbi.knowledge.season_leaders``, IA-503), where the season records them: every
  match, sheet or no sheet, and a man the provider gives two numbers once. It is what the competition's page lists: the same number
  everywhere (D. Calvert-Lewin, 10 goals in it and 9 on the sheets). A rate per 90 divides goals and minutes of the same matches: the
  count for a man whose teams have the sheet of every match, else the goals of his sheets.
* **A share or a mean on fewer than ``MIN_MINUTES`` minutes** never comes before one with them (450: five full matches).
* Friendlies are no season to lead: 404, like a competition without player statistics. 404 too while ``FBI_PROFILES`` is off.

Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from fbi.api import cache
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
from fbi.api.services.center import leader_name
from fbi.api.services.player_appearances import lifetime, season_count, season_mark
from fbi.api.services.player_matches import season_firsts
from fbi.api.switches import profiles_on
from fbi.catalog.scopes import FRIENDLY_LEAGUES
from fbi.competitions.cup_phases import PHASE_PRE, cup_phases
from fbi.coverage.levels import B_SHARE
from fbi.knowledge import season_leaders
from fbi.people import player_sheet as ps
from fbi.statmath import formulas as fx

DEFAULT_ROWS: Final = 20
COUNTS: Final[tuple[tuple[str, str], ...]] = (
    ("goals", "goals"), ("assists", "assists"), ("shots_total", "shots_total"), ("shots_on_target", "shots_on"),
    ("passes_key", "passes_key"), ("dribbles_success", "dribbles_success"), ("yellow_cards", "yellow_cards"))
"""A figure and its column of ``core.fixture_player_stats``."""
COUNTED: Final[tuple[tuple[str, season_leaders.Kind], ...]] = (
    ("goals", "topscorers"), ("assists", "topassists"), ("yellow_cards", "topyellowcards"))
"""The figures counted over every match of the season, and their lists in ``fbi.knowledge.season_leaders``."""
RATING: Final = "rating"
PENDING: Final = timedelta(hours=24)
"""The sheet of a match arrives after it: a match that started less than this ago and has none yet says nothing of the season."""
_POSITIONS: Final[dict[str, PlayerPosition]] = {
    "g": "Goalkeeper", "goalkeeper": "Goalkeeper", "d": "Defender", "defender": "Defender", "m": "Midfielder", "midfielder": "Midfielder",
    "f": "Attacker", "attacker": "Attacker", "forward": "Attacker"}

SEASON_SQL: Final = """
SELECT cs.id AS cs_id, cs.season, c.id AS competition_id, c.name, c.country, c.type = 'cup' AS is_cup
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
MATCHES_SQL: Final = """
SELECT f.id, f.round, f.kickoff_at, f.home_team_id, f.away_team_id, f.status_group = 'finished' AND f.kickoff_at <= %(now)s AS finished,
       f.status_group = 'finished' AND EXISTS (SELECT 1 FROM core.fixture_player_stats ps
         WHERE ps.fixture_id = f.id AND ps.source = 'api-football' AND ps.minutes > 0) AS told
  FROM core.fixtures f
 WHERE f.competition_season_id = %(cs)s AND f.kickoff_at IS NOT NULL
"""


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
         p.id AS player_id, p.provider_player_id AS provider_id, CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END AS team_id,
         bool_or(ps.{ps.DETAIL_MARK} IS NOT NULL) OVER (PARTITION BY ps.fixture_id, ps.team_side) AS detailed
    FROM core.fixtures f
    JOIN core.fixture_player_stats_sided ps ON ps.fixture_id = f.id AND ps.source = 'api-football' AND ps.minutes > 0
    JOIN core.players p ON p.provider_player_id = ps.provider_player_id
   WHERE f.competition_season_id = %(cs)s AND f.kickoff_at <= %(now)s
),
a AS (
  SELECT s.player_id, s.provider_id, (array_agg(s.team_id ORDER BY s.kickoff_at DESC, s.fixture_id DESC))[1] AS team_id,
         array_agg(DISTINCT s.team_id) AS teams, max(s.kickoff_at) AS last_at, count(*)::int AS matches, sum(s.minutes)::int AS minutes, {", ".join(_sums(m, c) for m, c in COUNTS)},
         sum(s.rating)::float AS rating, count(s.rating)::int AS rating_matches,
         COALESCE(sum(s.minutes) FILTER (WHERE s.rating IS NOT NULL), 0)::int AS rating_minutes,
         sum(s.shots_on) FILTER (WHERE {_BOTH})::int AS both_on, sum(s.shots_total) FILTER (WHERE {_BOTH})::int AS both_shots
    FROM s
   GROUP BY s.player_id, s.provider_id
)
SELECT a.*, p.name, p.photo_url, p.position, p.nationality, t.name AS team_name, t.provider_team_id AS team_provider_id,
       t.logo_url AS team_logo
  FROM a
  JOIN core.players p ON p.id = a.player_id
  JOIN core.teams t ON t.id = a.team_id
"""
"""One row per player: his appearances and minutes, and of each counter its total, and the matches and minutes that measure it. A total
is NULL when nothing was ever written: a 0 where its matches are not 0, and not measured otherwise (``total_of``). ``teams``: all he has a sheet for."""
MEN_SQL: Final = """
SELECT p.provider_player_id AS provider_id, p.id AS player_id, p.name, p.photo_url, p.position, p.nationality
  FROM core.players p WHERE p.provider_player_id = ANY(%(ids)s)
"""
CLUBS_SQL: Final = """
SELECT t.id AS team_id, t.name AS team_name, t.provider_team_id AS team_provider_id, t.logo_url AS team_logo FROM core.teams t WHERE t.id = ANY(%(ids)s)
"""
"""Who the men are the count has and no sheet does, and their clubs."""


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
    id: int | None
    """None: the provider gives him no number, or PrediGol has no page of him."""
    name: str
    photo_url: str | None
    position: PlayerPosition | None
    nationality: str | None
    team: TeamRef | None
    matches: int
    minutes: int
    sums: Mapping[str, Sum]
    """By figure (``COUNTS``) and the rating, over his sheets; a figure nobody measured for him is there with 0 matches."""
    on_target: tuple[int, int]
    """His shots on target and his shots, over the matches that measure both."""
    counted: Mapping[str, int] = field(default_factory=dict)
    """His goals, assists and yellow cards over every match of the season (``COUNTED``), of the ones it records."""


@dataclass(frozen=True, slots=True)
class Season:
    """A season with player statistics and everything its players add up to."""

    competition: LeadersCompetition
    season: int
    matches: int
    """The finished matches with player statistics."""
    played: int
    """All its finished matches."""
    unnamed: int
    """The goals nobody is named for, when its scorers are counted."""
    players: Sequence[SeasonPlayer]
    others: Sequence[SeasonPlayer]
    """The men with a goal, an assist or a card of the count, and no sheet: they have a place in those lists and no row in the table."""


@dataclass(frozen=True, slots=True)
class Match:
    """A match of the season: whether it is over and whether its player statistics came."""

    id: int
    round: str | None
    kickoff_at: datetime
    teams: tuple[int, int]
    finished: bool
    told: bool


def position_of(raw: str | None) -> PlayerPosition | None:
    """The provider's position, written as a letter («F») or a word («Attacker»)."""
    return _POSITIONS.get((raw or "").strip().lower())


def told_share(matches: Sequence[Match], *, cup: bool, now: datetime) -> float:
    """Of the finished matches, the share with player statistics: a cup's qualifying rounds aside (``fbi.competitions.cup_phases``, as C-16
    does), and the ones whose sheet may still be on its way (``PENDING``). 0 with none. Pure."""
    phases = cup_phases((m.id, m.round, m.kickoff_at) for m in matches) if cup else {}
    seen = [m.told for m in matches if m.finished and phases.get(m.id) != PHASE_PRE and (m.told or now - m.kickoff_at >= PENDING)]
    return sum(seen) / len(seen) if seen else 0.0


def _no_season() -> ApiError:
    return ApiError(404, "not_found", "no season with player statistics")


def chosen_season(conn: Conn, competition_id: int, season: int | None) -> Mapping[str, Any]:
    """The competition season to read, its row of ``SEASON_SQL``; 404 without one."""
    chosen = fetch_one(conn, SEASON_SQL, {"competition": competition_id, "season": season, "friendlies": sorted(FRIENDLY_LEAGUES)})
    if chosen is None:
        raise _no_season()
    return chosen


def told_matches(conn: Conn, chosen: Mapping[str, Any]) -> list[Match]:
    """The matches of a season; 404 when its sheets do not tell it (``told_share``)."""
    now = _now()
    matches = [
        Match(int(r["id"]), r["round"], r["kickoff_at"], (int(r["home_team_id"]), int(r["away_team_id"])), bool(r["finished"]), bool(r["told"]))
        for r in fetch_all(conn, MATCHES_SQL, {"cs": int(chosen["cs_id"]), "now": now})]
    if told_share(matches, cup=bool(chosen["is_cup"]), now=now) < B_SHARE:
        raise _no_season()
    return matches


def _team(r: Mapping[str, Any]) -> TeamRef:
    return TeamRef(id=int(r["team_id"]), name=str(r["team_name"]), provider_team_id=int(r["team_provider_id"]), logo_url=r["team_logo"])


def from_sheets(rows: Sequence[Mapping[str, Any]], tally: season_leaders.Tally | None, given: Collection[str], whole: Collection[int]) -> SeasonPlayer:
    """One man: his row of ``SUMS_SQL`` - or his rows, when the count knows two numbers of his -, with his goals, assists and yellow cards of
    the season's count (``given``: the ones the season records; none of his is a 0). ``whole``: the teams with the sheet of every match, whose
    players' minutes are the ones of the count. Pure."""
    who = next((r for r in rows if tally is not None and r["provider_id"] == tally.key), max(rows, key=lambda r: int(r["minutes"])))
    matches, minutes = sum(int(r["matches"]) for r in rows), sum(int(r["minutes"]) for r in rows)
    sums = {m: Sum(sum(float(r[m] or 0) for r in rows), sum(int(r[f"{m}_matches"]) for r in rows), sum(int(r[f"{m}_minutes"]) for r in rows))
            for m in (*(m for m, _ in COUNTS), RATING)}
    counted = {m: tally.value(kind) if tally is not None else 0 for m, kind in COUNTED if m in given}
    if all(t in whole for r in rows for t in r["teams"]):
        sums |= {m: Sum(float(n), matches, minutes) for m, n in counted.items()}
    return SeasonPlayer(
        id=int(who["player_id"]), name=leader_name(who["name"], tally.name if tally else None) or str(who["name"]), photo_url=who["photo_url"],
        position=position_of(who["position"]), nationality=who["nationality"], team=_team(max(rows, key=lambda r: r["last_at"])),
        matches=matches, minutes=minutes, sums=sums, counted=counted,
        on_target=(sum(int(r["both_on"] or 0) for r in rows), sum(int(r["both_shots"] or 0) for r in rows)))


def _without_sheet(conn: Conn, tallies: Sequence[season_leaders.Tally], given: Collection[str]) -> list[SeasonPlayer]:
    """The men of the count without a sheet, with a name: their page and their club when PrediGol has them."""
    if not tallies:
        return []
    men = {int(r["provider_id"]): r for r in fetch_all(conn, MEN_SQL, {"ids": sorted({i for t in tallies for i in t.ids})})}
    clubs = {int(r["team_id"]): _team(r) for r in fetch_all(conn, CLUBS_SQL, {"ids": sorted({t.team for t in tallies if t.team is not None})})}
    nothing = dict.fromkeys((*(m for m, _ in COUNTS), RATING), Sum(0.0, 0, 0))
    out: list[SeasonPlayer] = []
    for t in tallies:
        who = men.get(t.player or 0) or next((men[i] for i in sorted(t.ids) if i in men), {})
        if (name := leader_name(who.get("name"), t.name)) is not None:
            out.append(SeasonPlayer(
                id=who.get("player_id"), name=name, photo_url=who.get("photo_url"), position=position_of(who.get("position")),
                nationality=who.get("nationality"), team=clubs.get(t.team or 0), matches=0, minutes=0, sums=nothing, on_target=(0, 0),
                counted={m: t.value(kind) for m, kind in COUNTED if m in given}))
    return out


def load(conn: Conn, competition_id: int, season: int | None) -> Season:
    """The season asked, or the newest with player statistics, and what its players add up to: kept while its matches are the same (UX-389)."""
    chosen = chosen_season(conn, competition_id, season)
    cs = int(chosen["cs_id"])
    mark = season_mark(conn, cs)
    return cache.kept("season_players", cs, mark, lambda _: lifetime(mark[1]), lambda: _added(conn, chosen))


def _added(conn: Conn, chosen: Mapping[str, Any]) -> Season:
    matches, cs = told_matches(conn, chosen), int(chosen["cs_id"])
    first = season_firsts(conn, cs)
    conn.execute("SET LOCAL jit = off")  # some thirty sums over a few thousand sheets: compiling them costs more than adding them
    rows = fetch_all(conn, SUMS_SQL, {"cs": cs, "now": _now(), **{f"first_{c}": first.get(c) for _, c in COUNTS}})
    count, _newest = season_count(conn, cs)
    given = {m for m, kind in COUNTED if count.given(kind)}
    tallies = {i: t for t in count.players.values() for i in t.ids}
    men: dict[season_leaders.Key, list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        number = int(r["provider_id"])
        men[tallies[number].key if number in tallies else number].append(r)
    finished = [m for m in matches if m.finished]
    whole = {t for m in finished for t in m.teams} - {t for m in finished if not m.told for t in m.teams}
    alone = [t for t in count.players.values() if t.key not in men and any(t.value(kind) for m, kind in COUNTED if m in given)]
    return Season(
        competition=LeadersCompetition(id=int(chosen["competition_id"]), name=str(chosen["name"]), country=chosen["country"]),
        season=int(chosen["season"]), matches=sum(m.told for m in finished), played=len(finished),
        unnamed=count.unnamed if "goals" in given else 0,
        players=[from_sheets(his, count.players.get(key), given, whole) for key, his in men.items()], others=_without_sheet(conn, alone, given))


def kept(players: Iterable[SeasonPlayer], *, team_id: int | None = None, position: PlayerPosition | None = None,
         nationality: str | None = None) -> list[SeasonPlayer]:
    """The players of a team, a position and a nationality; None: any."""
    return [p for p in players if (team_id is None or (p.team is not None and p.team.id == team_id))
            and (position is None or p.position == position) and (nationality is None or p.nationality == nationality)]


def total_of(p: SeasonPlayer, metric: str) -> int | None:
    """A count over the season: of every match when it is one of ``COUNTED`` and the season records it, else of his sheets; None: not measured."""
    if metric in p.counted:
        return p.counted[metric]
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
    """The row of a man with a sheet: PrediGol has a page of all of them."""
    assert p.id is not None
    return SeasonPlayerRow(
        player_id=p.id, name=p.name, photo_url=p.photo_url, team=p.team, position=p.position, nationality=p.nationality,
        matches=p.matches, minutes=p.minutes, **{m: total_of(p, m) for m, _ in COUNTS}, shots_on_target_pct=on_target_pct(p),
        rating=mean_rating(p), short_sample=p.minutes < MIN_MINUTES)


SORTS: Final[dict[SeasonSort, Callable[[SeasonPlayer], float | None]]] = {
    "matches": lambda p: p.matches, "minutes": lambda p: p.minutes, "goals": lambda p: total_of(p, "goals"),
    "assists": lambda p: total_of(p, "assists"), "shots_total": lambda p: total_of(p, "shots_total"),
    "shots_on_target": lambda p: total_of(p, "shots_on_target"), "shots_on_target_pct": on_target_pct,
    "passes_key": lambda p: total_of(p, "passes_key"), "dribbles_success": lambda p: total_of(p, "dribbles_success"),
    "yellow_cards": lambda p: total_of(p, "yellow_cards"), "rating": mean_rating}
OVER_MINIMUM: Final[frozenset[SeasonSort]] = frozenset({"shots_on_target_pct", "rating"})
"""The columns where a short sample goes after the rest: one shot on target is 100 %."""


def ordered(players: Iterable[SeasonPlayer], sort: SeasonSort) -> list[SeasonPlayer]:
    """The highest first; a figure not measured last; at the same value fewer minutes first (more, among the matches), then the name. Pure."""
    read = SORTS[sort]

    def key(p: SeasonPlayer) -> tuple[bool, bool, float, int, str, int]:
        value = read(p)
        minutes = -p.minutes if sort == "matches" else p.minutes
        return (value is None, sort in OVER_MINIMUM and p.minutes < MIN_MINUTES, -(value or 0.0), minutes, p.name, p.id or 0)

    return sorted(players, key=key)


def table(conn: Conn, competition_id: int, *, season: int | None = None, team_id: int | None = None, position: PlayerPosition | None = None,
          nationality: str | None = None, sort: SeasonSort = "shots_on_target", limit: int = DEFAULT_ROWS,
          offset: int = 0) -> tuple[SeasonPlayersOut, int]:
    """The page asked of the season's table, and how many players the filters keep."""
    s = load(conn, competition_id, season)
    found = ordered(kept(s.players, team_id=team_id, position=position, nationality=nationality), sort)
    nations = Counter(p.nationality for p in s.players if p.nationality)
    teams = {p.team.id: p.team for p in s.players if p.team is not None}
    return SeasonPlayersOut(
        version="season-players-v1", competition=s.competition, season=s.season, matches=s.matches, played=s.played, sort=sort,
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
