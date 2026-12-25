"""Which competitions and statistics by half are built (plan PM, PM-05-01, decision DM-13): the rule the probe of PM-01-05 closed with.

A statistic of a competition is **built** in a season when, of the matches of that season whose halves were asked, at least ``BUILD_SHARE``
carry that statistic - the figure of the match and of both halves, for both teams - and at least ``MIN_SAMPLE`` were asked. Anything less
is not built, however close: the probe's rule is not lowered. The share is over every match asked, not only those that answered: a match
whose answer lacked the halves counts against every statistic.

**Season by season (BE-143).** Until 24-dic-2026 the share was over every match ever asked of the competition. In almost every league the
provider gives the halves from the season that starts in 2024, and the night's fill asks from 1-jan-2024: it asked the second half of the
season before, which has none (0 of 100 in the Premier League, 0 of 101 in La Liga), and by the fill's last nights, 5 and 6-dic-2026, the share
of 47 competitions had fallen below 90 % with their seasons of 380 out of 380 inside it. Nothing of theirs was asked or shown from then on. What
the provider gave in one season says nothing of another: each season is decided by its own matches.

A season with fewer than ``MIN_SAMPLE`` matches asked has no decision of its own yet: a reader's page goes by the newest season before it
that has one (``deciding``), and the closing pass asks it (*probation*). A season with five or more and no statistic built is *closed* (it is
not asked again) - unless the season before it did build something, and then only once ``CLOSE_SAMPLE`` of its own matches say so: one bad
answer among the first five of August does not shut a league that gave the halves all year.

**A season that can still get there stays open (BE-149).** The FA Cup of 2026 was closed by one bad answer out of nine, a month before its
third round. While a statistic has missed no more matches than 90 % of ``CLOSE_SAMPLE`` allows (three), the season is asked up to that many.

**And the phases of a cup (BE-149).** The qualifying rounds of the Champions League leave its season at 88 % (226 of 256), and nothing was
shown of the 189 matches from its league phase to its final, all of them with their halves. Where a season as a whole builds nothing, the
same rule - the same share, the same five matches - is asked of the phase the match belongs to (``fbi.competitions.cup_phases``).

Pure: no database, no clock, no environment. ``scripts.coverage_probe`` (PM-01-05) holds the same two numbers; a test holds them equal.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

BUILD_SHARE: Final = 0.90
"""DM-13 and the PM-01-05 report: 90 % of the matches asked."""
MIN_SAMPLE: Final = 5
"""Matches asked a season of a competition needs before it is decided."""
CLOSE_SAMPLE: Final = 30
"""Matches asked a season needs before it is closed when the decided season before it built something (BE-143). It lowers nothing: a statistic
below ``BUILD_SHARE`` is not built and not shown; the season is only asked a little longer."""
CLOSE_MISSES: Final = CLOSE_SAMPLE * (100 - round(BUILD_SHARE * 100)) // 100
"""How many of the matches asked a statistic can miss and still reach ``BUILD_SHARE`` with ``CLOSE_SAMPLE`` of them (BE-149): three of thirty."""

STATS: Final[tuple[str, ...]] = (
    "shots", "shots_on_target", "shots_off_target", "shots_blocked", "shots_inside_box", "shots_outside_box", "corners", "fouls",
    "offsides", "yellow_cards", "red_cards", "saves", "possession_pct", "passes", "passes_accurate", "expected_goals",
)
"""The statistics of ``core.fixture_team_stats_period`` (a test holds them equal to ``fbi.providers.api_football.period_stats``)."""

Gate = Literal["probation", "build", "closed"]


@dataclass(frozen=True, slots=True)
class StatDecision:
    stat: str
    asked: int
    filled: int
    build: bool

    @property
    def share(self) -> float | None:
        return self.filled / self.asked if self.asked else None


def decide(asked: int, filled: Mapping[str, int]) -> dict[str, StatDecision]:
    """The decision of each statistic of one season of a competition: ``filled[stat]`` of ``asked`` matches carry it in both halves for both
    teams."""
    return {stat: StatDecision(stat, asked, filled.get(stat, 0),
                               asked >= MIN_SAMPLE and filled.get(stat, 0) * 100 >= round(BUILD_SHARE * 100) * asked)
            for stat in STATS}


def gate(asked: int, filled: Mapping[str, int], *, before_built: bool = False) -> Gate:
    """What the closing pass and the fill do with a season: ask it while it has no decision (``probation``), ask it when at least one
    statistic is built (``build``), leave it alone when it has a decision and none is built (``closed``). It is closed only on
    ``CLOSE_SAMPLE`` of its own matches when ``before_built`` (the decided season before it built something) or while a statistic can still
    reach the share with that many (``CLOSE_MISSES``)."""
    if asked < MIN_SAMPLE:
        return "probation"
    if any(d.build for d in decide(asked, filled).values()):
        return "build"
    within_reach = asked - max(filled.get(stat, 0) for stat in STATS) <= CLOSE_MISSES
    return "probation" if asked < CLOSE_SAMPLE and (before_built or within_reach) else "closed"


def deciding(asked_by_season: Mapping[int, int], season: int) -> int | None:
    """The season whose matches decide what is shown of ``season`` (both by the year they start): its own once ``MIN_SAMPLE`` of its matches
    were asked, else the newest one before it that has them. None: nothing is decided yet."""
    return max((s for s, asked in asked_by_season.items() if s <= season and asked >= MIN_SAMPLE), default=None)


def built(asked: int, filled: Mapping[str, int], stat: str) -> bool:
    """Whether ``stat`` of a season is built: the only question a reader of the data by half asks before showing a figure."""
    return stat in STATS and decide(asked, filled)[stat].build
