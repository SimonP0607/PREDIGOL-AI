"""A player's matches of one competition season for readers (fase 0 del módulo Jugadores; BE-126): ``GET /players/{id}/matches``.

The «Partidos» and «Estadísticas» tabs of the player's page (UX-327, láminas J03 and J04, approved by the owner on 18-dic-2026): every
appearance (minutes > 0) of the competition season with all its figures, the result, the side and the provider's rating, and the splits
that add the sheets up (season, last 5, last 10, home, away, starter, bench).

* **The figures are read with PrediGol's rule** for the provider's NULL (``fbi.people.player_sheet``, BE-125), the same as C-13's pass:
  on a sheet with player statistics (any player of his team in that match has passes) a NULL counter is a 0 from the first match of the
  season in which the provider records it; otherwise null - not measured, never a 0. The first matches are read once per competition
  season, from the same matches as the pass (a settled score), and kept 600 s (``fbi.api.cache.shared``); whether a sheet has detail is
  read with the player's own matches, so a match that just ended counts at once.
* **The goals a goalkeeper let in** (UX-355) are never that 0: where the provider leaves them NULL they are the rival's in the score, when
  the goal was his the whole match, and not measured otherwise (``player_sheet.let_in``, ``GOAL_SQL``). With them, his share of saves.
* **The splits** sum each figure over the matches that measure it: total, per match and per 90 (3 decimals; the season's per 90 is C-13's
  figure), and ``short_sample`` below ``MIN_MINUTES``. The ratios sum both terms over the matches that measure both.
* 404 while ``FBI_PROFILES`` is off, like the player's page; 404 for a player that does not exist, or a competition or season he has no
  appearance in.
* **All competitions** (BE-133, lámina J02, the form of the player's summary): with ``scope="all"`` the answer is his latest ``limit``
  appearances of every competition, each sheet read with the first matches of its own competition season, each match naming its
  competition and season, and the splits of the latest 5 and 10. A competition or a season does not go with it (422).

Reads only; writes nothing; 0 provider requests. Never a forecast.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final, Literal, cast

from fbi.api.cache import shared
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.player_matches import (
    MIN_MINUTES,
    RATING_ES,
    RULE_ES,
    SOURCE_ES,
    MatchFigures,
    PlayerMatchesOut,
    RatioKey,
    Scope,
    SeasonChoice,
    SheetCompetition,
    SheetMatch,
    SheetSplit,
    SplitFigure,
    SplitKey,
    SplitRatio,
)
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.switches import profiles_on
from fbi.people import player_sheet as ps
from fbi.statmath import formulas as fx

FIRSTS_SECONDS: Final = 600
ALL_LIMIT: Final = 10
"""His latest appearances of every competition that ``scope="all"`` gives by default (BE-133)."""
ALL_LIMIT_MAX: Final = 20
STATS_COLUMNS: Final[tuple[str, ...]] = (
    "goals", "assists", "shots_total", "shots_on", "passes_total", "passes_key", "passes_accuracy_pct", "tackles", "blocks",
    "interceptions", "duels_total", "duels_won", "dribbles_attempts", "dribbles_success", "fouls_drawn", "fouls_committed", "yellow_cards",
    "red_cards", "saves", "goals_conceded", "penalties_scored", "penalties_missed",
)
"""The columns of ``core.fixture_player_stats`` a sheet shows."""
EXTRA_COLUMNS: Final[tuple[str, ...]] = ("offsides", "dribbled_past", "penalties_won", "penalties_committed", "penalties_saved")
"""The columns of ``core.fixture_player_extras`` (its newest row of each player and match)."""
FIELD_OF: Final[dict[str, str]] = {"shots_on": "shots_on_target"}
"""A column whose field of ``MatchFigures`` has another name."""
FIGURES: Final[tuple[str, ...]] = tuple(MatchFigures.model_fields)
SPLITS: Final[tuple[SplitKey, ...]] = ("season", "last5", "last10", "home", "away", "starter", "bench")
RATIOS: Final[tuple[tuple[RatioKey, str, tuple[str, ...]], ...]] = (
    ("shots_on_target_pct", "shots_on_target", ("shots_total",)),
    ("conversion_pct", "goals", ("shots_total",)),
    ("pass_accuracy_pct", "passes_accurate", ("passes_total",)),
    ("duels_won_pct", "duels_won", ("duels_total",)),
    ("dribbles_success_pct", "dribbles_success", ("dribbles_attempts",)),
    ("save_pct", "saves", ("saves", "goals_conceded")),
)
"""A ratio's key, its numerator and the terms of its denominator: C-13's ratios (``fbi.stats.player``) and the two of shooting."""

PLAYER_SQL: Final = "SELECT id, provider_player_id, name, position FROM core.players WHERE id = %(id)s"
CHOICES_SQL: Final = """
SELECT cs.id AS cs_id, cs.season, c.id AS competition_id, c.name, c.country, count(*)::int AS matches,
       COALESCE(sum(ps.minutes), 0)::int AS minutes
  FROM core.fixture_player_stats ps
  JOIN core.fixtures f ON f.id = ps.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE ps.provider_player_id = %(pid)s AND ps.source = 'api-football' AND ps.minutes > 0 AND f.kickoff_at <= %(now)s
 GROUP BY cs.id, cs.season, c.id, c.name, c.country
 ORDER BY max(f.kickoff_at) DESC, cs.id DESC
"""
"""Every competition season of his appearances, the latest first."""
MATCHES_SQL: Final = f"""
SELECT ps.fixture_id, f.kickoff_at, ps.team_side, ps.minutes, NOT COALESCE(ps.is_substitute, false) AS started, ps.is_captain,
       NULLIF(ps.rating, 0)::float AS rating, {", ".join("ps." + c for c in STATS_COLUMNS)},
       t.id AS team_id, t.name AS team_name, t.provider_team_id AS team_provider_id, t.logo_url AS team_logo,
       o.id AS opponent_id, o.name AS opponent_name, o.provider_team_id AS opponent_provider_id, o.logo_url AS opponent_logo,
       r.goals_home, r.goals_away,
       EXISTS (SELECT 1 FROM core.fixture_player_stats m JOIN core.players mp ON mp.provider_player_id = m.provider_player_id
                WHERE m.fixture_id = ps.fixture_id AND m.team_side = ps.team_side AND m.source = 'api-football' AND m.minutes > 0
                  AND m.{ps.DETAIL_MARK} IS NOT NULL) AS detailed
  FROM core.fixture_player_stats ps
  JOIN core.fixtures f ON f.id = ps.fixture_id
  JOIN core.teams t ON t.id = CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
  JOIN core.teams o ON o.id = CASE ps.team_side WHEN 'home' THEN f.away_team_id ELSE f.home_team_id END
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE ps.provider_player_id = %(pid)s AND ps.source = 'api-football' AND ps.minutes > 0 AND f.competition_season_id = %(cs)s
   AND f.kickoff_at <= %(now)s
 ORDER BY f.kickoff_at DESC, ps.fixture_id DESC
"""
"""His appearances of the competition season, the latest first, with whether his team's sheet has detail (the pass's lines: minutes > 0
and a known player)."""
ALL_MATCHES_SQL: Final = f"""
SELECT ps.fixture_id, f.kickoff_at, ps.team_side, ps.minutes, NOT COALESCE(ps.is_substitute, false) AS started, ps.is_captain,
       NULLIF(ps.rating, 0)::float AS rating, {", ".join("ps." + c for c in STATS_COLUMNS)},
       t.id AS team_id, t.name AS team_name, t.provider_team_id AS team_provider_id, t.logo_url AS team_logo,
       o.id AS opponent_id, o.name AS opponent_name, o.provider_team_id AS opponent_provider_id, o.logo_url AS opponent_logo,
       r.goals_home, r.goals_away, cs.id AS cs_id, cs.season, c.id AS competition_id, c.name AS competition_name,
       c.country AS competition_country,
       EXISTS (SELECT 1 FROM core.fixture_player_stats m JOIN core.players mp ON mp.provider_player_id = m.provider_player_id
                WHERE m.fixture_id = ps.fixture_id AND m.team_side = ps.team_side AND m.source = 'api-football' AND m.minutes > 0
                  AND m.{ps.DETAIL_MARK} IS NOT NULL) AS detailed
  FROM core.fixture_player_stats ps
  JOIN core.fixtures f ON f.id = ps.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams t ON t.id = CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
  JOIN core.teams o ON o.id = CASE ps.team_side WHEN 'home' THEN f.away_team_id ELSE f.home_team_id END
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE ps.provider_player_id = %(pid)s AND ps.source = 'api-football' AND ps.minutes > 0 AND f.kickoff_at <= %(now)s
 ORDER BY f.kickoff_at DESC, ps.fixture_id DESC
 LIMIT %(limit)s
"""
"""His latest appearances of every competition (BE-133), with each one's competition season; the same columns as ``MATCHES_SQL``."""
EXTRAS_SQL: Final = f"""
SELECT DISTINCT ON (fixture_id) fixture_id, {", ".join(EXTRA_COLUMNS)}
  FROM core.fixture_player_extras
 WHERE provider_player_id = %(pid)s AND fixture_id = ANY(%(fixtures)s)
 ORDER BY fixture_id, observed_at DESC
"""
GOAL_SQL: Final = """
SELECT k.fixture_id, count(*) FILTER (WHERE g.keeper)::int AS keepers, max(k.minutes)::int AS longest,
       bool_or(g.keeper AND k.provider_player_id = me.provider_player_id) AS his
  FROM core.fixture_player_stats me
  JOIN core.fixture_player_stats k ON k.fixture_id = me.fixture_id AND k.team_side = me.team_side AND k.source = me.source AND k.minutes > 0
  LEFT JOIN core.fixture_lineup_players l ON l.fixture_id = k.fixture_id AND l.team_side = k.team_side AND l.source = k.source
                                         AND l.provider_player_id = k.provider_player_id
  LEFT JOIN core.players p ON p.provider_player_id = k.provider_player_id
 CROSS JOIN LATERAL (SELECT COALESCE(l.position, p.position, '') IN ('G', 'Goalkeeper') AS keeper) g
 WHERE me.provider_player_id = %(pid)s AND me.source = 'api-football' AND me.fixture_id = ANY(%(fixtures)s)
 GROUP BY k.fixture_id
"""
"""Who kept goal for his side in each of his matches: how many men, the longest anyone of the side played, and whether he was one of them.
The position is the sheet's or, without one, the player's file's."""
FIRSTS_SQL: Final = f"""
WITH s AS (
  SELECT ps.fixture_id, ps.provider_player_id, ps.team_side, f.kickoff_at, {", ".join("ps." + c for c in STATS_COLUMNS)}
    FROM core.fixture_player_stats ps
    JOIN core.fixtures f ON f.id = ps.fixture_id
    JOIN core.players p ON p.provider_player_id = ps.provider_player_id
    JOIN market.fixture_outcomes o ON o.fixture_id = ps.fixture_id AND o.competition_season_id = %(cs)s
                                  AND o.goals_ft_home IS NOT NULL AND o.goals_ft_away IS NOT NULL
   WHERE f.competition_season_id = %(cs)s AND ps.source = 'api-football' AND ps.minutes > 0
),
x AS (
  SELECT DISTINCT ON (e.fixture_id, e.provider_player_id) e.fixture_id, e.provider_player_id, {", ".join("e." + c for c in EXTRA_COLUMNS)}
    FROM core.fixture_player_extras e
   WHERE e.fixture_id IN (SELECT fixture_id FROM s)
   ORDER BY e.fixture_id, e.provider_player_id, e.observed_at DESC
)
SELECT s.fixture_id, s.team_side, min(s.kickoff_at) AS kickoff_at,
       {", ".join(f"bool_or(s.{c} IS NOT NULL) AS {c}" for c in STATS_COLUMNS)},
       {", ".join(f"bool_or(x.{c} IS NOT NULL) AS {c}" for c in EXTRA_COLUMNS)}
  FROM s LEFT JOIN x ON x.fixture_id = s.fixture_id AND x.provider_player_id = s.provider_player_id
 GROUP BY s.fixture_id, s.team_side
"""
"""Each team sheet of the season folded into one line (``fbi.people.player_sheet.SideSheet``): the matches of C-13's pass (a settled
score; minutes > 0 and a known player), so the first matches are the pass's."""


def _now() -> datetime:
    return datetime.now(UTC)


@shared(FIRSTS_SECONDS)
def season_firsts(conn: Conn, cs: int) -> dict[str, datetime]:
    """Each counter's first match in the competition season, among its detailed sheets (``fbi.people.player_sheet.first_matches``)."""
    sides = [ps.SideSheet(int(r["fixture_id"]), str(r["team_side"]), r["kickoff_at"],
                          {c: (1.0 if r[c] else None) for c in (*STATS_COLUMNS, *EXTRA_COLUMNS)})
             for r in fetch_all(conn, FIRSTS_SQL, {"cs": cs})]
    return ps.first_matches(sides, ps.detailed_sides(sides))


@dataclass(frozen=True, slots=True)
class Goal:
    """He kept goal in a match: how many of his side did, and the longest anyone of his side played (``GOAL_SQL``)."""

    keepers: int
    longest: int


@dataclass(frozen=True, slots=True)
class Line:
    """One appearance, its figures read (``MatchFigures``' fields; None: not measured)."""

    minutes: int
    started: bool
    venue: str
    figures: Mapping[str, float | None]


def _score(r: Mapping[str, Any]) -> tuple[int | None, int | None]:
    """(his team's goals, the rival's); (None, None) before a result is stored."""
    if r["goals_home"] is None or r["goals_away"] is None:
        return None, None
    home, away = int(r["goals_home"]), int(r["goals_away"])
    return (home, away) if r["team_side"] == "home" else (away, home)


def figures_of(row: Mapping[str, Any], extras: Mapping[str, Any] | None, detailed: bool, first: Mapping[str, datetime],
               goal: Goal | None = None) -> dict[str, float | None]:
    """A sheet's figures with the rule applied, by ``MatchFigures`` field. ``goal``: he kept goal in this match. Pure."""
    counts: dict[str, float | None] = {c: (None if row[c] is None else float(row[c])) for c in STATS_COLUMNS}
    if extras is not None:
        counts.update({c: (None if extras[c] is None else float(extras[c])) for c in EXTRA_COLUMNS})
    sheet = ps.SideSheet(int(row["fixture_id"]), str(row["team_side"]), row["kickoff_at"], counts)
    side = {(sheet.fixture_id, sheet.team_side)} if detailed else set()
    counts.update(ps.zeros(sheet, side, first, keeper=goal is not None))
    if goal is not None and counts[ps.CONCEDED] is None:
        counts[ps.CONCEDED] = ps.let_in(_score(row)[1], minutes=int(row["minutes"]), keepers=goal.keepers, longest=goal.longest)
    out: dict[str, float | None] = {FIELD_OF.get(c, c): v for c, v in counts.items() if c != "passes_accuracy_pct"}
    for c in EXTRA_COLUMNS:
        out.setdefault(c, None)
    out["passes_accurate"] = ps.accurate_passes(counts["passes_accuracy_pct"], counts["passes_total"])
    return out


def _int(value: float | None) -> int | None:
    return None if value is None else round(value)


def split_of(key: SplitKey, lines: Sequence[Line]) -> SheetSplit:
    """One split: each figure summed over the lines that measure it, each ratio over the lines that measure both terms. Pure."""
    figures = []
    for f in FIGURES:
        kept = [(line.figures[f], line.minutes) for line in lines if line.figures.get(f) is not None]
        total = sum(cast(float, v) for v, _ in kept)
        minutes = sum(m for _, m in kept)
        figures.append(SplitFigure(
            key=f, total=_int(total) if kept else None, matches_with_data=len(kept), minutes_with_data=minutes,
            per_match=fx.half_up(total / len(kept), 3) if kept else None,
            per90=fx.half_up(total * 90.0 / minutes, 3) if kept and minutes > 0 else None, short_sample=minutes < MIN_MINUTES))
    ratios = []
    for rkey, num, den in RATIOS:
        both = [line for line in lines if all(line.figures.get(t) is not None for t in (num, *den))]
        n = sum(cast(float, line.figures[num]) for line in both)
        d = sum(cast(float, line.figures[t]) for line in both for t in den)
        ratios.append(SplitRatio(key=rkey, value=fx.half_up(100.0 * n / d, 3) if d > 0 else None, numerator=round(n),
                                 denominator=round(d), matches_with_data=len(both)))
    return SheetSplit(key=key, matches=len(lines), minutes=sum(line.minutes for line in lines), figures=figures, ratios=ratios)


def splits_of(lines: Sequence[Line]) -> list[SheetSplit]:
    """``lines`` the latest first."""
    pick: dict[SplitKey, Iterable[Line]] = {
        "season": lines, "last5": lines[:5], "last10": lines[:10], "home": [x for x in lines if x.venue == "home"],
        "away": [x for x in lines if x.venue == "away"], "starter": [x for x in lines if x.started],
        "bench": [x for x in lines if not x.started]}
    return [split_of(k, list(pick[k])) for k in SPLITS]


def _team(r: Mapping[str, Any], prefix: str) -> TeamRef:
    return TeamRef(id=int(r[f"{prefix}_id"]), name=str(r[f"{prefix}_name"]), provider_team_id=int(r[f"{prefix}_provider_id"]),
                   logo_url=r[f"{prefix}_logo"])


def _match(r: Mapping[str, Any], figures: Mapping[str, float | None], *, labelled: bool = False) -> SheetMatch:
    gf, ga = _score(r)
    result: Literal["W", "D", "L"] | None = None
    if gf is not None and ga is not None:
        result = "W" if gf > ga else "L" if gf < ga else "D"
    return SheetMatch(
        fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], team=_team(r, "team"), opponent=_team(r, "opponent"),
        venue="home" if r["team_side"] == "home" else "away", goals_for=gf, goals_against=ga, result=result, started=bool(r["started"]),
        minutes=int(r["minutes"]), captain=r["is_captain"], rating=None if r["rating"] is None else round(float(r["rating"]), 2),
        detailed=bool(r["detailed"]), figures=MatchFigures.model_validate({f: _int(figures.get(f)) for f in FIGURES}),
        competition=SheetCompetition(id=int(r["competition_id"]), name=str(r["competition_name"]), country=r["competition_country"])
        if labelled else None, season=int(r["season"]) if labelled else None)


def goals_kept(conn: Conn, player: Mapping[str, Any], fixtures: Sequence[int]) -> dict[int, Goal]:
    """The matches in which he kept goal; nothing is asked for a player whose file gives him another position."""
    if player["position"] is not None and not ps.keeps_goal(player["position"]):
        return {}
    return {int(r["fixture_id"]): Goal(int(r["keepers"]), int(r["longest"]))
            for r in fetch_all(conn, GOAL_SQL, {"pid": int(player["provider_player_id"]), "fixtures": list(fixtures)}) if r["his"]}


def _all(conn: Conn, player: Mapping[str, Any], moment: datetime, limit: int) -> tuple[list[SheetMatch], list[SheetSplit]]:
    """His latest ``limit`` appearances of every competition, each sheet read with its own competition season's first matches, and the
    splits of the latest 5 and 10 (BE-133); no appearance: no matches and no splits, like a player without a competition season."""
    pid = int(player["provider_player_id"])
    found = fetch_all(conn, ALL_MATCHES_SQL, {"pid": pid, "now": moment, "limit": limit})
    if not found:
        return [], []
    fixtures = [int(m["fixture_id"]) for m in found]
    extras = {int(r["fixture_id"]): r for r in fetch_all(conn, EXTRAS_SQL, {"pid": pid, "fixtures": fixtures})}
    firsts = {cs: season_firsts(conn, cs) for cs in dict.fromkeys(int(m["cs_id"]) for m in found)}
    goal = goals_kept(conn, player, fixtures)
    read = [(m, figures_of(m, extras.get(f), bool(m["detailed"]), firsts[int(m["cs_id"])], goal.get(f)))
            for f, m in zip(fixtures, found, strict=True)]
    lines = [Line(int(m["minutes"]), bool(m["started"]), str(m["team_side"]), f) for m, f in read]
    return [_match(m, f, labelled=True) for m, f in read], [split_of("last5", lines[:5]), split_of("last10", lines[:10])]


def build(conn: Conn, player_id: int, *, competition_id: int | None = None, season: int | None = None,
          at: datetime | None = None, scope: Scope = "season", limit: int = ALL_LIMIT) -> PlayerMatchesOut:
    moment = at or _now()
    if scope == "all" and (competition_id is not None or season is not None):
        raise ApiError(422, "invalid_scope", "scope=all takes no competition or season")
    player = fetch_one(conn, PLAYER_SQL, {"id": player_id})
    if player is None:
        raise ApiError(404, "not_found", "not found")
    pid = int(player["provider_player_id"])
    rows = fetch_all(conn, CHOICES_SQL, {"pid": pid, "now": moment})
    choices = [SeasonChoice(competition=SheetCompetition(id=int(r["competition_id"]), name=str(r["name"]), country=r["country"]),
                            season=int(r["season"]), matches=int(r["matches"]), minutes=int(r["minutes"])) for r in rows]
    if scope == "all":
        latest, sums = _all(conn, player, moment, max(1, min(limit, ALL_LIMIT_MAX)))
        return PlayerMatchesOut(
            version="player-matches-v1", player_id=int(player["id"]), player_name=str(player["name"]), scope="all", competition=None,
            season=None, choices=choices, matches=latest, splits=sums, min_minutes=MIN_MINUTES, rule=RULE_ES,
            rating_label=RATING_ES, source=SOURCE_ES)
    wanted = [i for i, r in enumerate(rows) if (competition_id is None or int(r["competition_id"]) == competition_id)
              and (season is None or int(r["season"]) == season)]
    if (competition_id is not None or season is not None) and not wanted:
        raise ApiError(404, "not_found", "no appearance in that competition season")
    matches: list[SheetMatch] = []
    splits: list[SheetSplit] = []
    if wanted:
        cs = int(rows[wanted[0]]["cs_id"])
        found = fetch_all(conn, MATCHES_SQL, {"pid": pid, "cs": cs, "now": moment})
        fixtures = [int(m["fixture_id"]) for m in found]
        extras = {int(r["fixture_id"]): r for r in fetch_all(conn, EXTRAS_SQL, {"pid": pid, "fixtures": fixtures})}
        first = season_firsts(conn, cs)
        goal = goals_kept(conn, player, fixtures)
        read = [(m, figures_of(m, extras.get(f), bool(m["detailed"]), first, goal.get(f))) for f, m in zip(fixtures, found, strict=True)]
        matches = [_match(m, f) for m, f in read]
        splits = splits_of([Line(int(m["minutes"]), bool(m["started"]), str(m["team_side"]), f) for m, f in read])
    shown = choices[wanted[0]] if wanted else None
    return PlayerMatchesOut(
        version="player-matches-v1", player_id=int(player["id"]), player_name=str(player["name"]),
        competition=shown.competition if shown else None, season=shown.season if shown else None, choices=choices, matches=matches,
        splits=splits, min_minutes=MIN_MINUTES, rule=RULE_ES, rating_label=RATING_ES, source=SOURCE_ES)


def public(conn: Conn, player_id: int, *, competition_id: int | None = None, season: int | None = None, scope: Scope = "season",
           limit: int = ALL_LIMIT) -> Envelope[PlayerMatchesOut]:
    if not profiles_on():
        raise ApiError(404, "not_found", "not found")
    return ok(build(conn, player_id, competition_id=competition_id, season=season, scope=scope, limit=limit))
