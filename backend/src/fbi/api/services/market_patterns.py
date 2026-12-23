"""What matches like this one went on to be (IA-535; the owner's third axis, level A of the chronicle: «mercados que podrían ser
interesantes», 23-dic-2026).

WHY
---
The chronicle may tell what the two sides' last ten matches have in common in a market's own terms - «en 8 de los últimos 10 partidos
de X y en 7 de los últimos 10 de Y hubo más de 2,5 goles» (``fbi.api.services.story.market_facts``). Eight of ten reads like eighty in
a hundred, and it is not: counted over every match PrediGol follows since July 2024 whose two sides came with seven or more of ten,
the next match had more than 2.5 goals 62 times in a hundred, against 52 for any match. A count told without that is an invitation to
extrapolate from ten matches (the owner's rule 9), so the two go together or the count is not told.

WHAT
----
``config/chronicle/market_patterns.yaml`` keeps what was measured - for each market and each end, how many matches came like that and
how many of them were a «yes» - with the day it was measured and since when; ``scripts.market_patterns measure`` counts it again, read
only, with ``MEASURE_SQL``. ``told`` gives the figures a sentence needs, or None when the file has none for that pattern, when it was
counted from too few matches (``MIN_MATCHES``) or too long ago (``MAX_AGE_DAYS``): then nothing of that market is told.

A rule fixed before it was counted - both sides with ``MANY`` or more of their last ``N``, or both with ``FEW`` or fewer - and counted
over every match since, never chosen to fit: nothing here is a model, a probability of PrediGol's nor a price. It describes what
happened, and no sentence says what will.

Pure but for ``MEASURE_SQL``: a file of the repository in, figures out. No database, no clock but the day it is given, no model.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION: Final = "market-patterns/1"
PATTERNS_FILE: Final = Path(__file__).resolve().parents[4] / "config" / "chronicle" / "market_patterns.yaml"

N: Final = 10
"""The matches of each side that are counted: its last ten of any competition, at 90 minutes (``fbi.intel.dossier.N``)."""
MANY: Final = 7
FEW: Final = 3
MIN_MATCHES: Final = 1000
"""The matches a pattern must have been counted over for what they went on to be to be told."""
MAX_AGE_DAYS: Final = 200
"""The days a count is told for: after them it is counted again, or the market is not told."""

Market = Literal["goals", "btts"]
Way = Literal["many", "few"]
MARKETS: Final[tuple[Market, ...]] = ("goals", "btts")
WAYS: Final[tuple[Way, ...]] = ("many", "few")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Counted(_Model):
    matches: int = Field(ge=0)
    """The matches whose two sides came like that."""
    positive: int = Field(ge=0)
    """… and those that had more than 2.5 goals (``goals``) or both sides scoring (``btts``). (Not «yes»: YAML reads that as a flag.)"""

    @model_validator(mode="after")
    def _within(self) -> Counted:
        if self.positive > self.matches:
            raise ValueError("more matches with more than 2.5 goals, or with both sides scoring, than matches")
        return self


class Pattern(_Model):
    every: Counted
    """Every match counted, whatever its sides came with: what is usual."""
    many: Counted
    few: Counted


class PatternsFile(_Model):
    version: Literal["market-patterns/1"]
    measured_on: date
    since: date
    """The first day of the matches counted."""
    goals: Pattern
    btts: Pattern

    @model_validator(mode="after")
    def _dates(self) -> PatternsFile:
        if self.since >= self.measured_on:
            raise ValueError("counted since a day that is not before the day it was counted")
        return self


class Told(_Model):
    """What a sentence tells of a pattern: of a hundred matches like this one, how many went the way the two sides' own had gone; the
    matches that is counted over; of a hundred of any match, how many go that way; and since when."""

    of_100: int
    matches: int
    usual_of_100: int
    since: date


@lru_cache(maxsize=4)
def load(path: Path = PATTERNS_FILE) -> PatternsFile:
    return PatternsFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def _of_100(part: int, whole: int) -> int:
    """Of a hundred, to the nearest one, a half upwards - in whole numbers, so that a file read twice says the same."""
    return (200 * part + whole) // (2 * whole)


def told(market: str, way: str, *, on: date, file: PatternsFile | None = None) -> Told | None:
    """What matches like this one went on to be, for a sentence - or None: a market or an end the file does not have, a count over
    fewer than ``MIN_MATCHES``, one older than ``MAX_AGE_DAYS`` on that day, or one that does not point the way the sides' matches do
    (then telling it next to them would be telling two things at once)."""
    if market not in MARKETS or way not in WAYS:
        return None
    try:
        body = file if file is not None else load()
    except (OSError, ValueError):
        return None
    pattern: Pattern = getattr(body, market)
    counted: Counted = getattr(pattern, way)
    if counted.matches < MIN_MATCHES or pattern.every.matches < MIN_MATCHES or not 0 <= (on - body.measured_on).days <= MAX_AGE_DAYS:
        return None
    went, usual = (counted.positive, pattern.every.positive) if way == "many" else (
        counted.matches - counted.positive, pattern.every.matches - pattern.every.positive)
    like, any_match = _of_100(went, counted.matches), _of_100(usual, pattern.every.matches)
    if like <= any_match:
        return None
    return Told(of_100=like, matches=counted.matches, usual_of_100=any_match, since=body.since)


MEASURE_SQL: Final = """
WITH played AS (
    SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id,
           COALESCE(r.reg_goals_home, r.goals_home) AS gh, COALESCE(r.reg_goals_away, r.goals_away) AS ga
      FROM core.fixtures f
      JOIN core.fixture_results r ON r.fixture_id = f.id
     WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s::date - interval '400 days' AND f.kickoff_at < %(until)s
       AND COALESCE(r.reg_goals_home, r.goals_home) IS NOT NULL AND COALESCE(r.reg_goals_away, r.goals_away) IS NOT NULL
), sides AS (
    SELECT p.id, p.kickoff_at, t.team_id, t.gf, t.ga
      FROM played p CROSS JOIN LATERAL (VALUES (p.home_team_id, p.gh, p.ga), (p.away_team_id, p.ga, p.gh)) t(team_id, gf, ga)
), before AS (
    SELECT id, team_id, count(*) OVER w AS n, sum((gf + ga > 2)::int) OVER w AS goals, sum((gf > 0 AND ga > 0)::int) OVER w AS btts
      FROM sides
    WINDOW w AS (PARTITION BY team_id ORDER BY kickoff_at, id ROWS BETWEEN %(n)s PRECEDING AND 1 PRECEDING)
), matches AS (
    SELECT (p.kickoff_at >= %(half)s) AS later, p.gh + p.ga > 2 AS goals, (p.gh > 0 AND p.ga > 0) AS btts,
           h.goals AS h_goals, a.goals AS a_goals, h.btts AS h_btts, a.btts AS a_btts
      FROM played p
      JOIN before h ON h.id = p.id AND h.team_id = p.home_team_id AND h.n = %(n)s
      JOIN before a ON a.id = p.id AND a.team_id = p.away_team_id AND a.n = %(n)s
      JOIN core.fixtures f ON f.id = p.id
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions c ON c.id = cs.competition_id
     WHERE c.is_tracked AND p.kickoff_at >= %(since)s
)
SELECT 'goals' AS market, later,
       CASE WHEN h_goals >= %(many)s AND a_goals >= %(many)s THEN 'many' WHEN h_goals <= %(few)s AND a_goals <= %(few)s THEN 'few'
            ELSE 'rest' END AS way, count(*) AS matches, count(*) FILTER (WHERE goals) AS yes
  FROM matches GROUP BY 1, 2, 3
UNION ALL
SELECT 'btts', later,
       CASE WHEN h_btts >= %(many)s AND a_btts >= %(many)s THEN 'many' WHEN h_btts <= %(few)s AND a_btts <= %(few)s THEN 'few'
            ELSE 'rest' END, count(*), count(*) FILTER (WHERE btts)
  FROM matches GROUP BY 1, 2, 3
 ORDER BY 1, 2, 3
"""
"""Every finished match of a competition PrediGol follows since ``since`` whose two sides had ``n`` matches before it, by what those
matches were (both sides with ``many`` or more of them with more than 2.5 goals - or with both sides scoring -, both with ``few`` or
fewer, or neither) and by whether it was played in the later half of the time counted (``half``): how many, and how many were a yes.
Goals at 90 minutes, as the markets settle and as the dossier counts them. Read only."""
