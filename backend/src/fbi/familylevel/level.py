"""The level of a family for one week (IA-564, ``family-level-v1``): observed over predicted, each side on its own.

THE WEEK. A week begins on Monday at 00:00 UTC (``block_start``) and its level does not move until the next one: every match stated
during the week carries the same factor, measured with what was known when the week began.

THE FACTOR. For one count (the corners, the cards, the goals of a half) and one side: the sum of what happened over the sum of what the
family predicted, over the matches that kicked off in the ``LEVEL_DAYS`` before the week and whose outcome was known by its start
(``fbi.families.variants.level_at``: all the competitions together, no fewer than ``MIN_PAST`` matches). What the family predicted is
read as it is measured everywhere else - the families' own walk-forward (``fbi.families.evaluate.walk_forward``): refitted at the start
of each of the four weeks before, on what was known then, with the time decay, the penalty and the referee's multiplier of the family -
so nothing a factor is made of had seen the matches it is measured on, and nothing of the week it is for enters it.

WHEN IT IS LEFT AT ONE. With fewer than ``MIN_PAST`` matches in the window (a summer week), or with a ratio outside ``BOUNDS`` - the 54
weeks measured in IA-560 went from 0.81 to 1.19, so a ratio beyond 0.75 or 1.35 is a failure of the data and not a level - the count is
stated as the family states it, and the record of the week says why.

This is the research variant ``recent-level:28`` of ``fbi.families.variants`` with one difference, measured before it was built
(IA-564): the variant measures the dispersion again with the corrected means, this states with the dispersion the family measures. On
the same twelve months no line of the corners moves by more than 0.09 points between the two, none of the cards by more than 0.6, and
the gaps and the log loss of every ladder are the same to the second decimal - so the shadow changes ONE thing, the means, and what the
scoreboard reads is the effect of that one thing.

THE LEVEL OF A COMPETITION (IA-575, ``leagues_at``). One factor for every competition puts the mean of all of them right and leaves each
where it was: over twelve months the cards of the Spanish second division were said 8 % short and those of Serie A 9 % long, and between
74 competitions the true level spreads by 3.5 % (the shots', 2 %; the corners and the shots on target show none). So a count can be stated
with a second factor, its competition's own: what was observed over what was predicted once the week's level was in, over the
``LEAGUE_DAYS`` before the week, a match counting for half as much every ``LEAGUE_HALF_LIFE`` days and the ratio held to one by
``LEAGUE_HOLD`` matches - a competition that plays forty in that time moves a third of the way, one that plays a hundred and fifty, half.
On the matches that came after, it says the cards and the yellow cards better by some 0.9 thousandths a match and the shots by 2.3 (two and
four sampling errors), and what is left between one competition and another is about what chance leaves (2.3, 2.1 and 2.6 times it
before; 0.9, 0.9 and 1.2 after). The corners and the shots on target it says no better, so those two do not carry it
(``fbi.familylevel.league``).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from fbi.families import evaluate, forecast, variants
from fbi.families.fit import Match

VERSION: Final = "family-level-v1"
"""The ``version`` of the rows in the forecast table. No reader asks for it."""
LEVEL_DAYS: Final = variants.LEVEL_DAYS
"""The memory of the factor: the 28 days the hypothesis proposed and IA-560 measured."""
STEP_DAYS: Final = variants.STEP_DAYS
"""A week: the level is measured again at the start of each, and the walk-forward it is read on is refitted as often."""
MIN_PAST: Final = variants.MIN_PAST
BOUNDS: Final = (0.75, 1.35)
"""A ratio outside these is not applied (the 54 weeks of IA-560 went from 0.81 to 1.19)."""
EPOCH: Final = datetime(2024, 1, 1, tzinfo=UTC)
"""A Monday at 00:00 UTC: the weeks are counted from it."""
FEW: Final = "fewer than {minimum} matches in the window"
OUT_OF_BOUNDS: Final = "a ratio outside {low} to {high}"
NOTHING_PREDICTED: Final = "nothing predicted to compare with"
PLACES: Final = 6
"""A factor is kept to six decimals, so the one read back from its record is the one that was applied."""
LEAGUE_DAYS: Final = 126
LEAGUE_HALF_LIFE: Final = 60.0
LEAGUE_HOLD: Final = 60.0
"""The memory of the level of a competition, in days, and the matches of its own mean that hold it to one."""
MODEL_SUFFIX: Final = "-level"
"""The name of the levelled model is the family's with this at the end (``family-corners_ft-level``)."""


def model_of(spec: forecast.Spec) -> str:
    return f"{spec.model}{MODEL_SUFFIX}"


def block_start(at: datetime) -> datetime:
    """The Monday 00:00 UTC of the week ``at`` is in."""
    step = timedelta(days=STEP_DAYS)
    return EPOCH + ((at - EPOCH) // step) * step


@dataclass(frozen=True, slots=True)
class Factor:
    """What the means of one count are multiplied by during a week. ``why`` is empty when it was measured and applied; otherwise both are
    one and it says why. ``matches`` is how many the window held; ``observed`` the ratios read (None with too few matches)."""

    home: float
    away: float
    matches: int
    why: str = ""
    observed: tuple[float, float] | None = None

    @property
    def applied(self) -> bool:
        return not self.why

    def as_json(self) -> dict[str, Any]:
        return {"home": self.home, "away": self.away, "matches": self.matches, "why": self.why,
                "observed": None if self.observed is None else list(self.observed)}

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Factor:
        observed = data.get("observed")
        return cls(float(data["home"]), float(data["away"]), int(data["matches"]), str(data.get("why") or ""),
                   None if observed is None else (float(observed[0]), float(observed[1])))


NO_FACTOR: Final = Factor(1.0, 1.0, 0, FEW.format(minimum=MIN_PAST))


@dataclass(frozen=True, slots=True)
class WeekLevel:
    """The factors of one family for the week that begins at ``block``, by count (a family of two counts - the goals of each half - has two)."""

    block: datetime
    factors: Mapping[str, Factor]

    def of(self, measure: str) -> tuple[float, float]:
        """The factor of the home side and of the away side for ``measure``: one and one when it has none."""
        found = self.factors.get(measure)
        return (1.0, 1.0) if found is None else (found.home, found.away)

    @property
    def matches(self) -> int:
        return sum(f.matches for f in self.factors.values())

    @property
    def applied(self) -> bool:
        return any(f.applied for f in self.factors.values())

    def as_json(self) -> dict[str, Any]:
        return {measure: f.as_json() for measure, f in sorted(self.factors.items())}

    @classmethod
    def from_json(cls, block: datetime, data: Mapping[str, Any]) -> WeekLevel:
        return cls(block, {str(measure): Factor.from_json(entry) for measure, entry in data.items()})


@dataclass(frozen=True, slots=True)
class League:
    """What the means of one count are multiplied by in one competition during a week, both sides alike: ``matches`` it was read on and the
    ratio ``observed`` in them before it was held to one."""

    factor: float
    matches: int
    observed: float

    def as_json(self) -> list[float | int]:
        return [self.factor, self.matches, self.observed]

    @classmethod
    def from_json(cls, data: Sequence[float]) -> League:
        return cls(float(data[0]), int(data[1]), float(data[2]))


def leagues_at(levelled: Sequence[evaluate.Row], *, block: datetime) -> dict[int, League]:
    """The level of each competition for the week that begins at ``block``, from the family's out-of-sample predictions with the level of
    THEIR week already in, and what happened. Pure."""
    since = block - timedelta(days=LEAGUE_DAYS)
    seen: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for r in levelled:
        if since <= r.kickoff_at and variants.known(r) <= block:
            weight = 0.5 ** ((block - r.kickoff_at) / timedelta(days=LEAGUE_HALF_LIFE))
            for i, x in enumerate((1.0, weight, weight * (r.y_home + r.y_away), weight * (r.mu_home + r.mu_away))):
                seen[r.competition_id][i] += x
    out = {}
    for competition, (matches, weight, observed, predicted) in sorted(seen.items()):
        if predicted > 0.0:
            held = LEAGUE_HOLD * predicted / weight
            out[competition] = League(round((observed + held) / (predicted + held), PLACES), int(matches), round(observed / predicted, PLACES))
    return out


def factor_of(rows: Sequence[evaluate.Row], *, block: datetime) -> Factor:
    """The factor a week states with, from the family's out-of-sample predictions ``rows`` and what happened. Pure."""
    since = block - timedelta(days=LEVEL_DAYS)
    matches = sum(1 for r in rows if since <= r.kickoff_at and variants.known(r) <= block)
    found = variants.level_at(rows, at=block, days=LEVEL_DAYS)
    if found is None:
        return Factor(1.0, 1.0, matches, FEW.format(minimum=MIN_PAST) if matches < MIN_PAST else NOTHING_PREDICTED)
    observed = (round(found.home, PLACES), round(found.away, PLACES))
    low, high = BOUNDS
    if not all(low <= x <= high for x in observed):
        return Factor(1.0, 1.0, found.matches, OUT_OF_BOUNDS.format(low=low, high=high), observed)
    return Factor(observed[0], observed[1], found.matches, "", observed)


def measure_factor(by_competition: Mapping[int, Sequence[Match]], *, measure: str, block: datetime, xi: float, penalty: float,
                   referee_kappa: float = 0.0) -> Factor:
    """The factor of ``measure`` for the week that begins at ``block``: the family refitted at the start of each of the weeks before it, on
    what was known then, and read against what happened. A competition with more sides than the family fits is left out, as the family
    leaves it out."""
    usable = {c: ms for c, ms in by_competition.items() if forecast.teams(ms) <= forecast.MAX_TEAMS}
    walked = evaluate.walk_forward(usable, measure=measure, start=block - timedelta(days=LEVEL_DAYS), end=block, step_days=STEP_DAYS,
                                   xi=xi, penalty=penalty, referee_kappa=referee_kappa or None)
    return factor_of(walked.rows, block=block)


def measure_week(spec: forecast.Spec, loaded: Mapping[str, Mapping[int, Sequence[Match]]], *, block: datetime) -> WeekLevel:
    """The factors of every count of a family for the week that begins at ``block``, from the history ``loaded`` (by count, by competition)."""
    return WeekLevel(block, {measure: measure_factor(loaded[measure], measure=measure, block=block, xi=spec.xi, penalty=spec.penalty,
                                                     referee_kappa=spec.referee_kappa) for measure in spec.measures})


__all__ = [
    "BOUNDS",
    "EPOCH",
    "FEW",
    "LEAGUE_DAYS",
    "LEAGUE_HALF_LIFE",
    "LEAGUE_HOLD",
    "LEVEL_DAYS",
    "MIN_PAST",
    "MODEL_SUFFIX",
    "NOTHING_PREDICTED",
    "NO_FACTOR",
    "OUT_OF_BOUNDS",
    "PLACES",
    "STEP_DAYS",
    "VERSION",
    "Factor",
    "League",
    "WeekLevel",
    "block_start",
    "factor_of",
    "leagues_at",
    "measure_factor",
    "measure_week",
    "model_of",
]
