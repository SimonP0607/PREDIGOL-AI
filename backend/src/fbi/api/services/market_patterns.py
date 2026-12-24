"""What matches like this one went on to be, in competitions like its own (IA-535, IA-538; the owner's third axis, level A of the
chronicle: «mercados que podrían ser interesantes», 23-dic-2026).

WHY
---
The chronicle tells, of every match, in how many of each side's last ten matches there were more than 2.5 goals and in how many both
sides scored (``fbi.api.services.story.market_facts``). When the two sides are at the same end - seven or more of ten, or three or
fewer - the count reads like more than it is: eight of ten reads like eighty in a hundred. So it is never told without what such
matches went on to be.

IA-538 (the owner, 23-dic-2026: «la idea es más específicamente a la liga»). The first count was over every competition PrediGol
follows at once - 62 of a hundred against 52 for «un partido cualquiera» - and most of that distance was the competition, not the two
sides: sides with seven of ten matches over 2.5 goals play in leagues where most matches are. So the matches are counted by the
LEVEL of their own competition (``fbi.ai.market_form.level``: of a hundred of its matches of the year before, how many went that way,
in bands of five), and a pattern is told against all the matches of the competitions of that level: in the ones where 55 to 60
matches of a hundred have more than 2.5 goals, 62 of a hundred against 57. What the two sides add is about five matches in a hundred
for the goals and three or four for both sides scoring, and in some levels nothing: then the sentence says so.

WHAT
----
``config/chronicle/market_patterns.yaml`` keeps what was measured - for each market, each level of competition and each end, how
many matches came like that and how many of them were a «yes» - with the day it was measured and since when;
``scripts.market_patterns measure`` counts it again, read only, with ``MEASURE_SQL``. ``told`` gives the figures a sentence needs, or
None when the file has none for that pattern at that level, when it was counted from too few matches (``MIN_MATCHES``) or too long
ago (``MAX_AGE_DAYS``): then the paragraph says there are too few such matches to tell what followed.

A rule fixed before it was counted - both sides with ``MANY`` or more of their last ``N``, or both with ``FEW`` or fewer; the owner
chose seven of ten on 23-dic-2026 - and counted over every match since, never chosen to fit: nothing here is a model, a probability of
PrediGol's nor a price. It describes what happened, and no sentence says what will.

Pure but for ``MEASURE_SQL``: a file of the repository in, figures out. No database, no clock but the day it is given, no model.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fbi.ai import market_form

VERSION: Final = "market-patterns/2"
PATTERNS_FILE: Final = Path(__file__).resolve().parents[4] / "config" / "chronicle" / "market_patterns.yaml"

N: Final = 10
"""The matches of each side that are counted: its last ten of any competition, at 90 minutes (``fbi.intel.dossier.N``)."""
MANY: Final = 7
FEW: Final = 3
SOME: Final = 5
"""IA-538: the matches a side needs for its count to be told at all («en 3 de sus últimos 6»). With fewer the paragraph says PrediGol
does not have enough of them; an end (``MANY``, ``FEW``) is only ever told of a side with its ``N``."""
MIN_MATCHES: Final = 1000
"""The matches a pattern must have been counted over, at a level of competition, for what they went on to be to be told. Counted on
23-dic-2026 in two halves: the patterns over fewer than a thousand matches moved several matches in a hundred from one half to the
other - as much as a pattern is worth - and the ones over a thousand held (the file's own header)."""
MAX_AGE_DAYS: Final = 200
"""The days a count is told for: after them it is counted again, or what followed is not told."""

Market = Literal["goals", "btts"]
Way = Literal["many", "few"]
MARKETS: Final[tuple[Market, ...]] = ("goals", "btts")
WAYS: Final[tuple[Way, ...]] = ("many", "few")
COUNT_OF: Final[dict[str, str]] = {"goals": "over_2_5", "btts": "btts"}
"""The key of each market's count, in the dossier's block of a side and in the packet's ``market_form``."""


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


class Level(_Model):
    """The matches of the competitions of one level (``fbi.ai.market_form.level``) for a market."""

    level: int
    every: Counted
    """Every match counted at this level, whatever its sides came with: what is usual in such competitions."""
    many: Counted
    few: Counted

    @model_validator(mode="after")
    def _a_level(self) -> Level:
        if self.level not in market_form.LEVELS:
            raise ValueError(f"{self.level} is no level of a competition ({market_form.LEVELS})")
        if self.many.matches + self.few.matches > self.every.matches:
            raise ValueError("more matches with a pattern than matches")
        return self


class PatternsFile(_Model):
    version: Literal["market-patterns/2"]
    measured_on: date
    since: date
    """The first day of the matches counted."""
    days: int
    league_min: int
    """The rule a competition's level was counted with: it is the packet's own (``market_form.DAYS``, ``market_form.MIN_MATCHES``), or
    the file is of another rule and tells nothing."""
    goals: tuple[Level, ...]
    btts: tuple[Level, ...]

    @model_validator(mode="after")
    def _one_rule(self) -> PatternsFile:
        if self.since >= self.measured_on:
            raise ValueError("counted since a day that is not before the day it was counted")
        if (self.days, self.league_min) != (market_form.DAYS, market_form.MIN_MATCHES):
            raise ValueError("counted with another rule for the level of a competition than the packet's")
        for market in MARKETS:
            levels = [x.level for x in getattr(self, market)]
            if len(set(levels)) != len(levels):
                raise ValueError(f"a level of {market} counted twice")
        return self


class Told(_Model):
    """What a sentence tells of a pattern: of a hundred matches like this one, in competitions of its level, how many went the way the
    two sides' own had gone, and the matches that is counted over; of a hundred of ALL the matches of those competitions, how many
    go that way; and since when."""

    of_100: int
    matches: int
    usual_of_100: int
    since: date


@lru_cache(maxsize=4)
def load(path: Path = PATTERNS_FILE) -> PatternsFile:
    return PatternsFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def of_100(part: int, whole: int) -> int:
    """Of a hundred, to the nearest one, a half upwards - in whole numbers, so that a file read twice says the same."""
    return (200 * part + whole) // (2 * whole)


def way_of(home: int, away: int) -> Way | None:
    """The end two sides are at with their counts of ``N`` matches: both with ``MANY`` or more, both with ``FEW`` or fewer, or
    neither - one side alone says nothing of a match between two."""
    return "many" if min(home, away) >= MANY else "few" if max(home, away) <= FEW else None


def fresh(on: date, *, file: PatternsFile | None = None) -> bool:
    """Whether what was counted may be told on that day: the file loads, and was counted on that day or within ``MAX_AGE_DAYS``
    before it."""
    try:
        body = file if file is not None else load()
    except (OSError, ValueError):
        return False
    return 0 <= (on - body.measured_on).days <= MAX_AGE_DAYS


def told(market: str, way: str, level: int | None, *, on: date, file: PatternsFile | None = None) -> Told | None:
    """What matches like this one went on to be in competitions of this level, for a sentence - or None: a market, an end or a level
    the file does not have, a count over fewer than ``MIN_MATCHES``, or one older than ``MAX_AGE_DAYS`` on that day. It is told also
    when it is no more than what is usual there: that the two sides' matches meant nothing is what there is to say."""
    if market not in MARKETS or way not in WAYS or level is None:
        return None
    if not fresh(on, file=file):
        return None
    body = file if file is not None else load()
    at: Level | None = next((x for x in getattr(body, market) if x.level == level), None)
    if at is None:
        return None
    counted: Counted = getattr(at, way)
    if counted.matches < MIN_MATCHES or at.every.matches < MIN_MATCHES:
        return None
    went, usual = (counted.positive, at.every.positive) if way == "many" else (
        counted.matches - counted.positive, at.every.matches - at.every.positive)
    return Told(of_100=of_100(went, counted.matches), matches=counted.matches, usual_of_100=of_100(usual, at.every.matches),
                since=body.since)


MEASURE_SQL: Final = """
WITH played AS (
    SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id, cs.competition_id, c.is_tracked,
           COALESCE(r.reg_goals_home, r.goals_home) AS gh, COALESCE(r.reg_goals_away, r.goals_away) AS ga
      FROM core.fixtures f
      JOIN core.fixture_results r ON r.fixture_id = f.id
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions c ON c.id = cs.competition_id
     WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s::date - interval '400 days' AND f.kickoff_at < %(until)s
       AND COALESCE(r.reg_goals_home, r.goals_home) IS NOT NULL AND COALESCE(r.reg_goals_away, r.goals_away) IS NOT NULL
), sides AS (
    SELECT p.id, p.kickoff_at, t.team_id, t.gf, t.ga
      FROM played p CROSS JOIN LATERAL (VALUES (p.home_team_id, p.gh, p.ga), (p.away_team_id, p.ga, p.gh)) t(team_id, gf, ga)
), before AS (
    SELECT id, team_id, count(*) OVER w AS n, sum((gf + ga > 2)::int) OVER w AS goals, sum((gf > 0 AND ga > 0)::int) OVER w AS btts
      FROM sides
    WINDOW w AS (PARTITION BY team_id ORDER BY kickoff_at, id ROWS BETWEEN %(n)s PRECEDING AND 1 PRECEDING)
), league AS (
    SELECT p.id, count(*) OVER w AS n, sum((p.gh + p.ga > 2)::int) OVER w AS goals, sum((p.gh > 0 AND p.ga > 0)::int) OVER w AS btts
      FROM played p
    WINDOW w AS (PARTITION BY p.competition_id ORDER BY p.kickoff_at
                 RANGE BETWEEN make_interval(days => %(days)s) PRECEDING AND interval '1 microsecond' PRECEDING)
), matches AS (
    SELECT (p.kickoff_at >= %(half)s) AS later, p.gh + p.ga > 2 AS goals, (p.gh > 0 AND p.ga > 0) AS btts,
           h.goals AS h_goals, a.goals AS a_goals, h.btts AS h_btts, a.btts AS a_btts,
           CASE WHEN l.n >= %(league_min)s
                THEN LEAST(%(highest)s, GREATEST(%(lowest)s, (100 * l.goals / l.n) / %(band)s * %(band)s)) END AS goals_level,
           CASE WHEN l.n >= %(league_min)s
                THEN LEAST(%(highest)s, GREATEST(%(lowest)s, (100 * l.btts / l.n) / %(band)s * %(band)s)) END AS btts_level
      FROM played p
      JOIN before h ON h.id = p.id AND h.team_id = p.home_team_id AND h.n = %(n)s
      JOIN before a ON a.id = p.id AND a.team_id = p.away_team_id AND a.n = %(n)s
      JOIN league l ON l.id = p.id
     WHERE p.is_tracked AND p.kickoff_at >= %(since)s
)
SELECT 'goals' AS market, goals_level AS level, later,
       CASE WHEN h_goals >= %(many)s AND a_goals >= %(many)s THEN 'many' WHEN h_goals <= %(few)s AND a_goals <= %(few)s THEN 'few'
            ELSE 'rest' END AS way, count(*) AS matches, count(*) FILTER (WHERE goals) AS yes
  FROM matches GROUP BY 1, 2, 3, 4
UNION ALL
SELECT 'btts', btts_level, later,
       CASE WHEN h_btts >= %(many)s AND a_btts >= %(many)s THEN 'many' WHEN h_btts <= %(few)s AND a_btts <= %(few)s THEN 'few'
            ELSE 'rest' END, count(*), count(*) FILTER (WHERE btts)
  FROM matches GROUP BY 1, 2, 3, 4
 ORDER BY 1, 2, 3, 4
"""
"""Every finished match of a competition PrediGol follows since ``since`` whose two sides had ``n`` matches before it, by the level
of its competition for that market (``fbi.ai.market_form.level``, from the competition's matches of the ``days`` before it; NULL when
they are fewer than ``league_min``), by what the sides' matches were (both with ``many`` or more of them with more than 2.5 goals -
or with both sides scoring -, both with ``few`` or fewer, or neither) and by whether it was played in the later half of the time
counted (``half``): how many, and how many were a yes. Goals at 90 minutes, as the markets settle and as the dossier counts them. Read
only."""

