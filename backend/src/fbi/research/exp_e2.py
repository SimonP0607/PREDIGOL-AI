"""EXP-E2 of the plan (RP-9.2): does a KEY player's confirmed absence in the official line-up move the result more than the price before the line-up already did?

The protocol is ``fbi.research.exp_protocol.E2`` (registered and fingerprinted on 2026-11-26). This module COUNTS the cases and RUNS the measurement. It adjusts
nothing and reads no model: it measures a residual of the market. Everything it reads exists already (0 provider requests, 0 AI).

THE DEFINITIONS THE PROTOCOL LEFT TO THE CODE, fixed here before any residual was computed (the cases were counted, never a residual looked at):

* A CASE is a team of a finished match (90 minutes) for which the OFFICIAL LINE-UP was seen by us (``core.fixture_lineups.first_seen_at``) and which has at least one
  KEY absentee. A match can give two cases (one per team); the interval resamples whole days, so the two are not counted as independent.
* A KEY ABSENTEE is a player the provider had LISTED as missing (not «Questionable») in the last answer we had at the moment the line-up was seen, who is NOT among
  the starters of that line-up, and who had started ``KEY_STARTS`` matches or more for that team (``core.player_season_stats.lineups``, the last observation at or
  before that moment): a regular starter. Ten, not «a star»: a looser or a tighter rule would be another experiment. A man the provider reports under one number and
  has in the eleven under another is among the starters (IA-688, before any residual was computed: ``fbi.people.two_numbers``, by his name inside that eleven).
* The PRIOR PRICE is the last Shin consensus of the 1X2 (three books or more) before the moment the line-up was seen: the price that did not know it.
* The RESIDUAL of a case is «the team won in 90 minutes» (1 or 0) minus the fair probability of its win in that price. Above zero: the team did better than that price
  said; below zero, worse.
* The TYPE of a case is the position of its key absentees (goalkeeper, attacker, defender, midfielder); a case can be in several. They are described, not judged:
  the protocol fixes 500 cases in all.

The verdict (500 cases, ``REQUIRED``): SUCCESS if the mean residual's interval by days excludes zero, its two-sided p-value is under ``ALPHA`` and both halves of
the period have the same sign; ABANDONMENT if the sample is there and it does not (a residual within the error is what is expected); INSUFFICIENT before. Only
matches from the signature on count (the protocol: «solo partidos posteriores a la firma»). A success promotes nothing by itself.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.people.two_numbers import number_in
from fbi.research import exp_conditions, exp_protocol
from fbi.research.exp_protocol import ALPHA, Judgement

KEY: Final = "EXP-E2"
REQUIRED: Final = 500
KEY_STARTS: Final = 10
MIN_BOOKS: Final = 3
NAN: Final = float("nan")
TYPES: Final = exp_protocol.E2.segments
"""«baja clave de un portero», «de un delantero», «de un defensa», «de un centrocampista»."""
GOALKEEPER, FORWARD, DEFENDER, MIDFIELDER = TYPES
TYPE_OF_POSITION: Final = {"Goalkeeper": GOALKEEPER, "Attacker": FORWARD, "Forward": FORWARD, "Defender": DEFENDER, "Midfielder": MIDFIELDER}

CASES_SQL: Final = """
WITH seen AS (
  SELECT l.fixture_id, l.team_side, min(l.first_seen_at) AS at
    FROM core.fixture_lineups l WHERE l.first_seen_at IS NOT NULL GROUP BY 1, 2
), sides AS (
  SELECT f.id AS fixture_id, f.kickoff_at, s.team_side, s.at,
         CASE s.team_side WHEN 'home' THEN th.provider_team_id ELSE ta.provider_team_id END AS provider_team_id,
         CASE s.team_side WHEN 'home' THEN r.reg_goals_home - r.reg_goals_away ELSE r.reg_goals_away - r.reg_goals_home END AS margin,
         CASE s.team_side WHEN 'home' THEN 'Home' ELSE 'Away' END AS selection
    FROM core.fixtures f
    JOIN seen s ON s.fixture_id = f.id AND s.at < f.kickoff_at
    JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
    JOIN core.fixture_results r ON r.fixture_id = f.id
   WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
     AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
     AND NOT EXISTS (SELECT 1 FROM analytics.fixture_validation v WHERE v.fixture_id = f.id AND v.state IN ('QUARANTINED', 'INGESTED'))
)
SELECT x.fixture_id, x.kickoff_at, x.team_side, x.margin,
       (SELECT c.p_fair::float8 FROM market.market_consensus c
         WHERE c.fixture_id = x.fixture_id AND c.market_key = '1X2' AND c.selection = x.selection AND c.devig_method = 'shin' AND c.line = 0
           AND c.as_of < x.at AND c.n_bookmakers >= %(books)s ORDER BY c.as_of DESC LIMIT 1) AS q_win,
       (SELECT jsonb_object_agg(lp.provider_player_id, lp.player_name) FROM core.fixture_lineup_players lp
         WHERE lp.fixture_id = x.fixture_id AND lp.team_side = x.team_side AND lp.source = 'api-football' AND lp.is_starter) AS eleven,
       jsonb_agg(jsonb_build_object('man', a.provider_player_id, 'name', a.player_name, 'position', coalesce(a.position, '')) ORDER BY a.provider_player_id) AS absent
  FROM sides x
  JOIN LATERAL (
        SELECT o.provider_player_id, o.player_name,
               (SELECT st.position FROM core.player_season_stats st WHERE st.provider_player_id = o.provider_player_id AND st.provider_team_id = x.provider_team_id
                   AND st.observed_at <= x.at AND st.lineups >= %(starts)s ORDER BY st.observed_at DESC LIMIT 1) AS position,
               (SELECT st.lineups FROM core.player_season_stats st WHERE st.provider_player_id = o.provider_player_id AND st.provider_team_id = x.provider_team_id
                   AND st.observed_at <= x.at ORDER BY st.observed_at DESC LIMIT 1) AS starts
          FROM (SELECT DISTINCT ON (p.provider_player_id) p.* FROM core.player_availability_obs p
                 WHERE p.fixture_id = x.fixture_id AND p.provider_team_id = x.provider_team_id AND p.observed_at <= x.at
                 ORDER BY p.provider_player_id, p.observed_at DESC) o
         WHERE o.status = 'LISTED' AND coalesce(o.absence_type, '') <> 'Questionable'
           AND NOT EXISTS (SELECT 1 FROM core.fixture_lineup_players lp WHERE lp.fixture_id = x.fixture_id AND lp.team_side = x.team_side
                              AND lp.provider_player_id = o.provider_player_id AND lp.is_starter)
       ) a ON a.starts >= %(starts)s
 GROUP BY x.fixture_id, x.kickoff_at, x.team_side, x.margin, x.at, x.selection
 ORDER BY x.kickoff_at, x.fixture_id, x.team_side
"""
"""Every team of a finished match, from the signature on, with a key absentee in the line-up that was seen before kick-off, its margin in 90 minutes, the last Shin
consensus of its win before the line-up was seen (NULL when it has none), its eleven and its key absentees with their positions."""


@dataclass(frozen=True, slots=True)
class Case:
    """A team with a key absentee: its match, its day, the types of its absentees and the residual (it won, minus the price's probability that it would)."""

    fixture: int
    side: str
    day: date
    types: tuple[str, ...]
    residual: float


def residual(margin: int, q_win: float) -> float:
    return (1.0 if margin > 0 else 0.0) - q_win


def cases_of(rows: Sequence[Mapping[str, Any]]) -> list[Case]:
    """The cases of the rows ``CASES_SQL`` returns: a row with no prior price is not a case (nothing to measure the residual against), nor one whose absentees are all in
    the eleven under another number."""
    out: list[Case] = []
    for r in rows:
        eleven = {int(number): name for number, name in (r["eleven"] or {}).items()}
        absent = [a for a in r["absent"] if number_in(eleven, int(a["man"]), a["name"]) is None]
        if r["q_win"] is None or not absent:
            continue
        types = tuple(sorted({TYPE_OF_POSITION[a["position"]] for a in absent if a["position"] in TYPE_OF_POSITION}, key=TYPES.index))
        out.append(Case(int(r["fixture_id"]), str(r["team_side"]), r["kickoff_at"].date(), types, residual(int(r["margin"]), float(r["q_win"]))))
    return out


def load(conn: psycopg.Connection[Any], *, since: date, until: datetime) -> list[Case]:
    """The cases from ``since`` (the signature) to ``until``. Reads only."""
    start = datetime(since.year, since.month, since.day, tzinfo=UTC)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CASES_SQL, {"since": start, "until": until, "books": MIN_BOOKS, "starts": KEY_STARTS})
        return cases_of(cur.fetchall())


def two_sided_p(values: Sequence[float], days: Sequence[date], *, seed: int) -> float:
    above = exp_protocol.one_sided_p(values, days, below=0.0, seed=seed)
    below = exp_protocol.one_sided_p([-v for v in values], days, below=0.0, seed=seed)
    return float(min(1.0, 2.0 * min(above, below)))


def describe(found: Sequence[Case]) -> dict[str, Any]:
    """The cases by type (a case can be in several), with their mean residual: described, never judged."""
    by: dict[str, list[float]] = defaultdict(list)
    for c in found:
        for t in c.types:
            by[t].append(c.residual)
    return {t: {"n": len(by[t]), "mean": (sum(by[t]) / len(by[t])) if by[t] else None} for t in TYPES}


def judge(found: Sequence[Case], *, required: int = REQUIRED, seed: int) -> tuple[Judgement, dict[str, Any]]:
    """The verdict over all the cases together and the figures behind it (and the description by type)."""
    values, days = [c.residual for c in found], [c.day for c in found]
    n = len(values)
    figures: dict[str, Any] = {"n": n, "matches_judged": len({c.fixture for c in found}), "types": describe(found)}
    if n < required:
        return Judgement("insuficiente", f"muestra {n} de {required}", NAN, NAN, NAN, n), figures
    mean, low, high = exp_protocol.day_bootstrap_ci(values, days, seed=seed)
    p = two_sided_p(values, days, seed=seed)
    halves = exp_protocol.same_sign_in_halves(values, days, centre=0.0)
    figures.update({"mean": mean, "low": low, "high": high, "p": p, "same_sign_halves": halves})
    if (low > 0.0 or high < 0.0) and p < ALPHA and halves:
        return Judgement("exito", "residuo distinto de cero, con intervalo, p-valor y mismo signo en las dos mitades", mean, low, high, n, p), figures
    return Judgement("abandono", "el residuo tras una baja clave queda dentro del error, que es lo esperable", mean, low, high, n, p), figures


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The sample of the experiment: the cases from the signature on."""
    return len(load(conn, since=since, until=datetime(2100, 1, 1, tzinfo=UTC)))


def run(conn: psycopg.Connection[Any], at: datetime) -> tuple[Judgement, dict[str, Any]]:
    protocol = exp_protocol.EXPERIMENTS[KEY]
    found = load(conn, since=exp_conditions.SIGNED_ON, until=at)
    judgement, figures = judge(found, seed=protocol.seed)
    population = {**figures, "key_starts": KEY_STARTS, "required": REQUIRED, "comparator": "last Shin consensus of the 1X2 (three books or more) before the line-up was seen"}
    return judgement, population


def register() -> exp_conditions.Spec:
    """Say how the experiment counts and runs (``scripts.exp_run`` calls it for each module of its ``PLUGINS``)."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=run)


__all__ = ["KEY", "KEY_STARTS", "REQUIRED", "TYPES", "Case", "cases_of", "count", "describe", "judge", "load", "register", "residual", "run"]
