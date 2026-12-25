"""A player's matches of one competition season for readers (fase 0 del módulo Jugadores; BE-126): ``GET /players/{id}/matches``.

The «Partidos» and «Estadísticas» tabs of the player's page (UX-327, láminas J03 and J04, approved by the owner on 18-dic-2026): every
appearance of the competition season with all its figures, the result, the side and the provider's rating, and the splits
that add the sheets up (season, last 5, last 10, home, away, starter, bench).

* **The appearances** are the ones of ``fbi.api.services.player_appearances`` (UX-379): with the provider's sheet or, where his side has none,
  from the line-up and the events. Of the latter only his minutes, his goals, his assists and his cards are known; the rest is null. The
  goals, the assists and the cards of this season and the one before are what each match tells, as in the competition's list of scorers
  (IA-503): the match and the scorers' list say the same.
* **A season whose matches mostly do not tell who played** (``Man.whole``, UX-385) has his totals, and neither how many matches he played nor
  a mean: of its matches without a line-up only the ones whose goals or changes name him are known to be his, and a mean over them would be
  too high. In his latest matches of every competition those are left out.

* **The figures are read with PrediGol's rule** for the provider's NULL (``fbi.people.player_sheet``, BE-125), the same as C-13's pass:
  on a sheet with player statistics (any player of his team in that match has passes) a NULL counter is a 0 from the first match of the
  season in which the provider records it; otherwise null - not measured, never a 0. The first matches are read once per competition
  season, from the same matches as the pass (a settled score), and kept (``season_firsts``); whether a sheet has detail is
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
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal, cast

from fbi.api.cache import kept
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
from fbi.api.services.player_appearances import FIGURES as COUNTED
from fbi.api.services.player_appearances import FULL_TIME, SETTLED_SECONDS, Appearance, of_player
from fbi.api.switches import profiles_on
from fbi.people import player_sheet as ps
from fbi.statmath import formulas as fx

FIRSTS_SECONDS: Final = 600
YOUNG: Final = timedelta(days=30)
"""A season's first matches with each counter are looked for again and again while it is this young. Later they do not change, but for a rare
counter that had not been seen, and are kept like a settled count (``player_appearances.SETTLED_SECONDS``)."""
FIRSTS_STEP: Final = 24
"""How many of a season's matches ``season_firsts`` reads first, and twice as many each time after. Where the provider records every
counter, each one has its first match in the season's first days: in the Premier League, the Champions League and Brazil's Serie A of 2026,
all of them by the first match of a man who played from the start (seen on 23-dic-2026). So the sheets of a season are not read to its
end, as they were: those of every competition of a man's latest matches, each time an API process started (UX-394)."""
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
SHEETS_SQL: Final = f"""
SELECT f.id AS fixture_id, f.kickoff_at, x.side AS team_side, ps.is_captain, {", ".join("ps." + c for c in STATS_COLUMNS)},
       t.id AS team_id, t.name AS team_name, t.provider_team_id AS team_provider_id, t.logo_url AS team_logo,
       o.id AS opponent_id, o.name AS opponent_name, o.provider_team_id AS opponent_provider_id, o.logo_url AS opponent_logo,
       r.goals_home, r.goals_away,
       EXISTS (SELECT 1 FROM core.fixture_player_stats_sided m JOIN core.players mp ON mp.provider_player_id = m.provider_player_id
                WHERE m.fixture_id = f.id AND m.team_side = x.side AND m.source = 'api-football' AND m.minutes > 0
                  AND m.{ps.DETAIL_MARK} IS NOT NULL) AS detailed
  FROM unnest(%(ids)s::bigint[], %(sides)s::text[], %(numbers)s::int[]) AS x(fixture_id, side, number)
  JOIN core.fixtures f ON f.id = x.fixture_id
  JOIN core.teams t ON t.id = CASE x.side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
  JOIN core.teams o ON o.id = CASE x.side WHEN 'home' THEN f.away_team_id ELSE f.home_team_id END
  LEFT JOIN core.fixture_player_stats ps ON ps.fixture_id = f.id AND ps.provider_player_id = x.number AND ps.source = 'api-football'
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
"""
"""The matches of some of his appearances with his sheet, if any - under the number he has in each -, and whether his team's sheet has detail
(the pass's lines: minutes > 0 and a known player)."""
EXTRAS_SQL: Final = f"""
SELECT DISTINCT ON (fixture_id) fixture_id, {", ".join(EXTRA_COLUMNS)}
  FROM core.fixture_player_extras
 WHERE provider_player_id = ANY(%(numbers)s) AND fixture_id = ANY(%(ids)s)
 ORDER BY fixture_id, observed_at DESC
"""
GOAL_SQL: Final = """
SELECT k.fixture_id, count(*) FILTER (WHERE g.keeper)::int AS keepers, max(k.minutes)::int AS longest,
       bool_or(g.keeper AND k.provider_player_id = me.provider_player_id) AS his,
       bool_or(k.provider_player_id = me.provider_player_id AND NOT COALESCE(k.is_substitute, false)) AS started,
       bool_or(k.provider_player_id = me.provider_player_id AND COALESCE(k.red_cards, 0) > 0) AS sent_off
  FROM core.fixture_player_stats_sided me
  JOIN core.fixture_player_stats_sided k ON k.fixture_id = me.fixture_id AND k.team_side = me.team_side AND k.source = me.source AND k.minutes > 0
  LEFT JOIN core.fixture_lineup_players_sided l ON l.fixture_id = k.fixture_id AND l.team_side = k.team_side AND l.source = k.source
                                         AND l.provider_player_id = k.provider_player_id
  LEFT JOIN core.players p ON p.provider_player_id = k.provider_player_id
 CROSS JOIN LATERAL (SELECT COALESCE(l.position, p.position, '') IN ('G', 'Goalkeeper') AS keeper) g
 WHERE me.provider_player_id = ANY(%(numbers)s) AND me.source = 'api-football' AND me.fixture_id = ANY(%(ids)s)
 GROUP BY k.fixture_id
"""
"""Who kept goal for his side in each of his matches: how many men, the longest anyone of the side played, whether he was one of them, and
whether he started and was sent off. The position is the sheet's or, without one, the player's file's."""
SETTLED_SQL: Final = """
SELECT f.id, f.kickoff_at
  FROM core.fixtures f
  JOIN market.fixture_outcomes o ON o.fixture_id = f.id AND o.competition_season_id = %(cs)s
                                AND o.goals_ft_home IS NOT NULL AND o.goals_ft_away IS NOT NULL
 WHERE f.competition_season_id = %(cs)s
 ORDER BY f.kickoff_at, f.id
"""
"""The matches of a competition season with a settled score - the matches of C-13's pass -, the earliest first."""
FIRSTS_SQL: Final = f"""
WITH s AS (
  SELECT ps.fixture_id, ps.provider_player_id, ps.team_side, {", ".join("ps." + c for c in STATS_COLUMNS)}
    FROM core.fixture_player_stats_sided ps
    JOIN core.players p ON p.provider_player_id = ps.provider_player_id
   WHERE ps.fixture_id = ANY(%(ids)s) AND ps.source = 'api-football' AND ps.minutes > 0
),
x AS (
  SELECT DISTINCT ON (e.fixture_id, e.provider_player_id) e.fixture_id, e.provider_player_id, {", ".join("e." + c for c in EXTRA_COLUMNS)}
    FROM core.fixture_player_extras e
   WHERE e.fixture_id = ANY(%(ids)s)
   ORDER BY e.fixture_id, e.provider_player_id, e.observed_at DESC
)
SELECT s.fixture_id, s.team_side,
       {", ".join(f"bool_or(s.{c} IS NOT NULL) AS {c}" for c in STATS_COLUMNS)},
       {", ".join(f"bool_or(x.{c} IS NOT NULL) AS {c}" for c in EXTRA_COLUMNS)}
  FROM s LEFT JOIN x ON x.fixture_id = s.fixture_id AND x.provider_player_id = s.provider_player_id
 GROUP BY s.fixture_id, s.team_side
"""
"""Each team sheet of some matches folded into one line (``fbi.people.player_sheet.SideSheet``): the lines of C-13's pass (minutes > 0 and
a known player), so the first matches are the pass's."""


def _now() -> datetime:
    return datetime.now(UTC)


def first_matches(conn: Conn, cs: int, *, step: int = FIRSTS_STEP) -> dict[str, datetime]:
    """``season_firsts``, read. The sheets of the season's matches go in order, a stretch at a time, until every counter has its first
    match: a match after them is no counter's first. A counter the season never records is looked for to its end."""
    matches = [(int(r["id"]), r["kickoff_at"]) for r in fetch_all(conn, SETTLED_SQL, {"cs": cs})]
    first: dict[str, datetime] = {}
    start = 0
    while start < len(matches) and len(first) < len(ps.ZERO_COUNTS):
        stretch = dict(matches[start:start + step])
        sides = [ps.SideSheet(int(r["fixture_id"]), str(r["team_side"]), stretch[int(r["fixture_id"])],
                              {c: (1.0 if r[c] else None) for c in (*STATS_COLUMNS, *EXTRA_COLUMNS)})
                 for r in fetch_all(conn, FIRSTS_SQL, {"ids": list(stretch)})]
        for c, at in ps.first_matches(sides, ps.detailed_sides(sides)).items():
            first[c] = min(at, first.get(c, at))
        start, step = start + step, step * 2
    return first


def season_firsts(conn: Conn, cs: int) -> dict[str, datetime]:
    """Each counter's first match in the competition season, among its detailed sheets (``fbi.people.player_sheet.first_matches``)."""
    return kept("season_firsts", cs, None,
                lambda firsts: SETTLED_SECONDS if firsts and _now() - min(firsts.values()) > YOUNG else FIRSTS_SECONDS,
                lambda: first_matches(conn, cs))


@dataclass(frozen=True, slots=True)
class Goal:
    """He kept goal in a match: how many of his side did, the longest anyone of his side played, and whether he started and was sent off
    (``GOAL_SQL``)."""

    keepers: int
    longest: int
    started: bool = True
    sent_off: bool = False


@dataclass(frozen=True, slots=True)
class Line:
    """One appearance, its figures read (``MatchFigures``' fields; None: not measured)."""

    minutes: int | None
    """None: nobody knows how long he played."""
    started: bool | None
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
        counts[ps.CONCEDED] = ps.let_in(_score(row)[1], minutes=int(row["minutes"]), keepers=goal.keepers, longest=goal.longest,
                                        started=goal.started, sent_off=goal.sent_off)
    out: dict[str, float | None] = {FIELD_OF.get(c, c): v for c, v in counts.items() if c != "passes_accuracy_pct"}
    for c in EXTRA_COLUMNS:
        out.setdefault(c, None)
    out["passes_accurate"] = ps.accurate_passes(counts["passes_accuracy_pct"], counts["passes_total"])
    return out


def with_told(figures: Mapping[str, float | None], a: Appearance) -> dict[str, float | None]:
    """The sheet's figures with the goals, the assists and the cards of the appearance: what the match tells. Pure."""
    return {**figures, **{f: float(v) for f, v in a.figures.items() if v is not None}}


def without_sheet(a: Appearance, row: Mapping[str, Any]) -> dict[str, float | None]:
    """A match without his side's sheet measures nothing but, for the goalkeeper of the line-up who played all of it, the goals he let in: the
    rival's in the score (``player_sheet.let_in``'s rule). Pure."""
    out: dict[str, float | None] = dict.fromkeys(FIGURES)
    if ps.keeps_goal(a.row["position"]) and a.started and (a.minutes or 0) >= FULL_TIME:
        against = _score(row)[1]
        out[ps.CONCEDED] = None if against is None else float(against)
    return out


def _int(value: float | None) -> int | None:
    return None if value is None else round(value)


def split_of(key: SplitKey, lines: Sequence[Line], *, whole: bool = True) -> SheetSplit:
    """One split: each figure summed over the lines that measure it (per 90, over the ones whose minutes are known), each ratio over the
    lines that measure both terms. ``whole``: these are his matches, but for a few; without it, the totals that do not depend on knowing
    them (``player_appearances.FIGURES``) and nothing else. Pure."""
    figures = []
    for f in FIGURES:
        kept = [(cast(float, line.figures[f]), line.minutes) for line in lines if line.figures.get(f) is not None and (whole or f in COUNTED)]
        total, timed = sum(v for v, _ in kept), [(v, m) for v, m in kept if m is not None]
        minutes = sum(m for _, m in timed)
        figures.append(SplitFigure(
            key=f, total=_int(total) if kept else None, matches_with_data=len(kept), minutes_with_data=minutes,
            per_match=fx.half_up(total / len(kept), 3) if kept and whole else None,
            per90=fx.half_up(sum(v for v, _ in timed) * 90.0 / minutes, 3) if minutes > 0 and whole else None, short_sample=minutes < MIN_MINUTES))
    ratios = []
    for rkey, num, den in RATIOS:
        both = [line for line in lines if whole and all(line.figures.get(t) is not None for t in (num, *den))]
        n = sum(cast(float, line.figures[num]) for line in both)
        d = sum(cast(float, line.figures[t]) for line in both for t in den)
        ratios.append(SplitRatio(key=rkey, value=fx.half_up(100.0 * n / d, 3) if d > 0 else None, numerator=round(n),
                                 denominator=round(d), matches_with_data=len(both)))
    return SheetSplit(key=key, matches=len(lines) if whole else None, minutes=sum(line.minutes or 0 for line in lines) if whole else None,
                      figures=figures, ratios=ratios)


def splits_of(lines: Sequence[Line], *, whole: bool = True) -> list[SheetSplit]:
    """``lines`` the latest first."""
    pick: dict[SplitKey, Iterable[Line]] = {
        "season": lines, "last5": lines[:5], "last10": lines[:10], "home": [x for x in lines if x.venue == "home"],
        "away": [x for x in lines if x.venue == "away"], "starter": [x for x in lines if x.started],
        "bench": [x for x in lines if x.started is False]}
    return [split_of(k, list(pick[k]), whole=whole) for k in SPLITS]


def _team(r: Mapping[str, Any], prefix: str) -> TeamRef:
    return TeamRef(id=int(r[f"{prefix}_id"]), name=str(r[f"{prefix}_name"]), provider_team_id=int(r[f"{prefix}_provider_id"]),
                   logo_url=r[f"{prefix}_logo"])


def _competition(a: Appearance) -> SheetCompetition:
    return SheetCompetition(id=int(a.row["competition_id"]), name=str(a.row["competition"]), country=a.row["country"])


def _match(a: Appearance, r: Mapping[str, Any], figures: Mapping[str, float | None], *, labelled: bool = False) -> SheetMatch:
    gf, ga = _score(r)
    result: Literal["W", "D", "L"] | None = None
    if gf is not None and ga is not None:
        result = "W" if gf > ga else "L" if gf < ga else "D"
    return SheetMatch(
        fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], team=_team(r, "team"), opponent=_team(r, "opponent"),
        venue="home" if a.side == "home" else "away", goals_for=gf, goals_against=ga, result=result, started=a.started,
        minutes=a.minutes, captain=r["is_captain"], rating=None if a.rating is None else round(a.rating, 2),
        detailed=bool(r["detailed"]), figures=MatchFigures.model_validate({f: _int(figures.get(f)) for f in FIGURES}),
        competition=_competition(a) if labelled else None, season=int(a.row["season"]) if labelled else None)


def goals_kept(conn: Conn, player: Mapping[str, Any], fixtures: Sequence[int], numbers: Sequence[int]) -> dict[int, Goal]:
    """The matches in which he kept goal; nothing is asked for a player whose file gives him another position. ``numbers``: the provider's
    number he has in each."""
    if player["position"] is not None and not ps.keeps_goal(player["position"]):
        return {}
    return {int(r["fixture_id"]): Goal(int(r["keepers"]), int(r["longest"]), bool(r["started"]), bool(r["sent_off"]))
            for r in fetch_all(conn, GOAL_SQL, {"numbers": sorted(set(numbers)), "ids": list(fixtures)}) if r["his"]}


def _read(conn: Conn, player: Mapping[str, Any], found: Sequence[Appearance],
          *, labelled: bool = False) -> tuple[list[SheetMatch], list[Line]]:
    """These appearances with every figure, each sheet read with its own competition season's first matches."""
    if not found:
        return [], []
    fixtures, numbers = [a.fixture_id for a in found], [a.player for a in found]
    rows = {int(r["fixture_id"]): r for r in fetch_all(conn, SHEETS_SQL, {"ids": fixtures, "sides": [a.side for a in found], "numbers": numbers})}
    extras = {int(r["fixture_id"]): r for r in fetch_all(conn, EXTRAS_SQL, {"ids": fixtures, "numbers": sorted(set(numbers))})}
    firsts = {cs: season_firsts(conn, cs) for cs in dict.fromkeys(a.cs_id for a in found if a.sheet)}
    goal = goals_kept(conn, player, fixtures, numbers)
    matches, lines = [], []
    for a in found:
        r = {**rows[a.fixture_id], "minutes": a.minutes}
        figures = with_told(figures_of(r, extras.get(a.fixture_id), bool(r["detailed"]), firsts[a.cs_id], goal.get(a.fixture_id)) if a.sheet
                            else without_sheet(a, r), a)
        matches.append(_match(a, r, figures, labelled=labelled))
        lines.append(Line(a.minutes, a.started, a.side, figures))
    return matches, lines


def build(conn: Conn, player_id: int, *, competition_id: int | None = None, season: int | None = None,
          at: datetime | None = None, scope: Scope = "season", limit: int = ALL_LIMIT) -> PlayerMatchesOut:
    moment = at or _now()
    if scope == "all" and (competition_id is not None or season is not None):
        raise ApiError(422, "invalid_scope", "scope=all takes no competition or season")
    player = fetch_one(conn, PLAYER_SQL, {"id": player_id})
    if player is None:
        raise ApiError(404, "not_found", "not found")
    man = of_player(conn, int(player["provider_player_id"]), moment)
    seasons: dict[int, list[Appearance]] = {}
    for a in man.found:
        seasons.setdefault(a.cs_id, []).append(a)
    known = {cs: all(man.whole(a) for a in his) for cs, his in seasons.items()}
    choices = [SeasonChoice(competition=_competition(his[0]), season=int(his[0].row["season"]), matches=len(his) if known[cs] else None,
                            minutes=sum(a.minutes or 0 for a in his) if known[cs] else None) for cs, his in seasons.items()]
    if scope == "all":
        latest, lines = _read(conn, player, man.latest()[:max(1, min(limit, ALL_LIMIT_MAX))], labelled=True)
        return PlayerMatchesOut(
            version="player-matches-v1", player_id=int(player["id"]), player_name=str(player["name"]), scope="all", competition=None,
            season=None, choices=choices, matches=latest, splits=[split_of("last5", lines[:5]), split_of("last10", lines[:10])] if lines else [],
            min_minutes=MIN_MINUTES, rule=RULE_ES, rating_label=RATING_ES, source=SOURCE_ES)
    wanted = [i for i, c in enumerate(choices) if (competition_id is None or c.competition.id == competition_id)
              and (season is None or c.season == season)]
    if (competition_id is not None or season is not None) and not wanted:
        raise ApiError(404, "not_found", "no appearance in that competition season")
    shown = choices[wanted[0]] if wanted else None
    cs = list(seasons)[wanted[0]] if wanted else None
    matches, lines = _read(conn, player, seasons[cs] if cs is not None else [])
    return PlayerMatchesOut(
        version="player-matches-v1", player_id=int(player["id"]), player_name=str(player["name"]),
        competition=shown.competition if shown else None, season=shown.season if shown else None, choices=choices, matches=matches,
        splits=splits_of(lines, whole=known[cs]) if cs is not None else [], min_minutes=MIN_MINUTES, rule=RULE_ES, rating_label=RATING_ES,
        source=SOURCE_ES)


def public(conn: Conn, player_id: int, *, competition_id: int | None = None, season: int | None = None, scope: Scope = "season",
           limit: int = ALL_LIMIT) -> Envelope[PlayerMatchesOut]:
    if not profiles_on():
        raise ApiError(404, "not_found", "not found")
    return ok(build(conn, player_id, competition_id=competition_id, season=season, scope=scope, limit=limit))
