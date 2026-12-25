"""A match's statistics by half served (plan PM, PM-10-03): the match, the first half and the second half of the statistics its
competition has built in the match's season (``fbi.core.period_rules``: >= 90 % of the matches asked carry the statistic in both halves for
both teams, at least 5; a season with fewer goes by the one before it, BE-143; where a cup's season builds none, the phase the match
belongs to decides by the same rule, BE-149). Read only: ``core.fixture_team_stats_period`` and
``core.fixture_team_stats`` (the match's total, the same provider and the same columns). A statistic that is not built is not in the answer,
and a figure the provider did not send is null - the page says «información no disponible», it never draws a zero. Every route answers 404
while ``FBI_MATCH_HALVES`` is off (the default)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from decimal import Decimal
from typing import Final

from fbi.api.cache import shared
from fbi.api.contracts.period_stats import MatchPeriodStats, PeriodBlock, PeriodFigure
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.switches import match_halves_on
from fbi.competitions.cup_phases import ROUNDS_SQL, cup_phases
from fbi.core.period_rules import STATS, decide, deciding

CACHE_SECONDS: Final = 60
SHOWN: Final[tuple[str, ...]] = (
    "possession_pct", "expected_goals", "shots", "shots_on_target", "corners", "fouls", "offsides", "yellow_cards", "red_cards", "saves",
)
"""What the card draws, in its order (a built statistic outside this list is kept in the table and not drawn here)."""

SEASON_SQL: Final = """
SELECT cs.id AS season_id, cs.competition_id, cs.season FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE f.id = %(id)s
"""
ASKED_SQL: Final = """
SELECT cs.id AS season_id, cs.season, count(*) AS asked FROM core.fixture_period_asks a JOIN core.fixtures f ON f.id = a.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE cs.competition_id = %(competition)s GROUP BY 1, 2
"""
FILLED_SQL: Final = """
SELECT s AS stat, count(*) AS n FROM core.fixture_period_asks a JOIN core.fixtures f ON f.id = a.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 CROSS JOIN LATERAL unnest(a.filled) AS s WHERE cs.competition_id = %(competition)s AND cs.season = %(season)s GROUP BY 1
"""
PHASE_SQL: Final = """
SELECT a.fixture_id, a.filled FROM core.fixture_period_asks a JOIN core.fixtures f ON f.id = a.fixture_id WHERE f.competition_season_id = %(season)s
"""
_COLUMNS: Final = ", ".join(STATS)
PERIOD_SQL: Final = f"SELECT team_side, period, fetched_at, {_COLUMNS} FROM core.fixture_team_stats_period WHERE fixture_id = %(id)s AND source = 'api-football'"
TOTAL_SQL: Final = f"SELECT team_side, {_COLUMNS} FROM core.fixture_team_stats WHERE fixture_id = %(id)s AND source = 'api-football'"


def _guard() -> None:
    if not match_halves_on():
        raise ApiError(404, "not_found", "not found")


def _number(value: object) -> float | None:
    return None if value is None else float(value) if isinstance(value, Decimal | int | float) else None


def _of_its_phase(conn: Conn, fixture_id: int, *, own: int, decides: int) -> tuple[int, Counter[str]]:
    """What the season that ``decides`` was asked of the phase a match of a cup belongs to, and how many carried each statistic. Nothing for
    a match with no phase (a league, a label nobody reads)."""
    rounds: dict[int, list[tuple[int, str | None, datetime]]] = {own: [], decides: []}
    for r in fetch_all(conn, ROUNDS_SQL, (list(rounds),)):
        rounds[int(r["competition_season_id"])].append((int(r["id"]), r["round"], r["kickoff_at"]))
    phases = {season_id: cup_phases(seen) for season_id, seen in rounds.items()}
    phase = phases[own].get(fixture_id)
    if phase is None:
        return 0, Counter()
    asks = [r for r in fetch_all(conn, PHASE_SQL, {"season": decides}) if phases[decides].get(int(r["fixture_id"])) == phase]
    return len(asks), Counter(str(stat) for r in asks for stat in r["filled"] or ())


def match(conn: Conn, fixture_id: int) -> Envelope[MatchPeriodStats]:
    _guard()
    return _cached(conn, fixture_id)


@shared(CACHE_SECONDS)
def _cached(conn: Conn, fixture_id: int) -> Envelope[MatchPeriodStats]:
    row = fetch_one(conn, SEASON_SQL, {"id": fixture_id})
    if row is None:
        raise ApiError(404, "not_found", "not found")
    competition, own = int(row["competition_id"]), int(row["season"])
    seasons = fetch_all(conn, ASKED_SQL, {"competition": competition})
    by_season = {int(r["season"]): int(r["asked"]) for r in seasons}
    season = deciding(by_season, own)
    filled = Counter({} if season is None else {str(r["stat"]): int(r["n"]) for r in fetch_all(
        conn, FILLED_SQL, {"competition": competition, "season": season})})
    asked = by_season.get(own if season is None else season, 0)
    decisions = decide(asked, filled)
    built = [stat for stat in SHOWN if decisions[stat].build]
    if not built and season is not None:
        decides = next(int(r["season_id"]) for r in seasons if int(r["season"]) == season)
        of_phase, carried = _of_its_phase(conn, fixture_id, own=int(row["season_id"]), decides=decides)
        decisions = decide(of_phase, carried)
        built = [stat for stat in SHOWN if decisions[stat].build]
        asked = of_phase if built else asked
    empty = MatchPeriodStats(fixture_id=fixture_id, built=built, asked=asked, periods=[])
    if not built:
        return unavailable(empty, "sin_estadisticas_por_mitad", status=DataStatus.NOT_AVAILABLE)
    halves = fetch_all(conn, PERIOD_SQL, {"id": fixture_id})
    if not halves:
        return unavailable(empty, "partido_sin_mitades", status=DataStatus.NOT_AVAILABLE)
    totals = {str(r["team_side"]): r for r in fetch_all(conn, TOTAL_SQL, {"id": fixture_id})}
    by_period: dict[str, dict[str, dict[str, object]]] = {"1h": {}, "2h": {}}
    for r in halves:
        by_period[str(r["period"])][str(r["team_side"])] = r
    blocks: list[PeriodBlock] = []
    for period, source in (("total", totals), ("1h", by_period["1h"]), ("2h", by_period["2h"])):
        figures = [PeriodFigure(key=stat, home=_number(source.get("home", {}).get(stat)), away=_number(source.get("away", {}).get(stat)))
                   for stat in built]
        blocks.append(PeriodBlock(period=period, figures=figures))  # type: ignore[arg-type]
    as_of = max((r["fetched_at"] for r in halves), default=None)
    return ok(MatchPeriodStats(fixture_id=fixture_id, built=built, asked=asked, periods=blocks, as_of=as_of), data_as_of=as_of)
