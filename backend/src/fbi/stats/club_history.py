"""The matches of a competition and a season as the lines of a club need them (IA-673): each one seen from its two sides, with the rest each club came with and who coached and
started, and the season before weighed by how long ago it was. Pure.

THE SEASON BEFORE counts half as much every six months (``HALF_LIFE``: the weight the exploration of ``SA-IA671-CLUB`` chose, out of none, three, six and twelve), and not at all
for a club that has changed its coach since it ended or whose line-ups are, more than half of them, of men who did not play for it in it: that is another side with the same name.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, fields, replace
from typing import Any, Final, Literal

import numpy as np

from fbi.stats import club_lines as cl

HALF_LIFE: Final = 182.6
"""Days."""
NEW_MEN: Final = 0.5
STAND_IN: Final = 2
"""Matches in a row a man may sit for another who comes back without having been the coach."""
MIN_CLUBS: Final = 8
"""A competition with fewer has no table to set a club against."""
NAN: Final = float("nan")
Restart = Literal["tecnico", "jugadores"]
Two = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Played:
    """A finished match, home side first. ``None``: nobody says."""

    match: int
    day: float
    """Its kick-off, in days since 1970."""
    clubs: tuple[int, int]
    goals: tuple[int, int]
    half: tuple[int, int] | None = None
    corners: Two | None = None
    cards: Two | None = None
    chances: Two | None = None
    first: Literal["home", "away"] | None = None
    """Who scored first; None too when there were goals and nobody says whose was the first."""
    reds: tuple[int, int] | None = None
    coaches: tuple[int | None, int | None] = (None, None)
    starters: tuple[frozenset[int], frozenset[int]] = (frozenset(), frozenset())


@dataclass(frozen=True, slots=True)
class Season:
    """A competition and a season: every match from its two sides, by date, with what does not fit in a number beside each row."""

    sides: cl.Sides
    coach: cl.Arr
    men: tuple[frozenset[int], ...]

    def __len__(self) -> int:
        return len(self.sides)

    def rows_of(self, club: int) -> cl.IntArr:
        return np.flatnonzero(self.sides.club == club)

    def until(self, day: float) -> Season:
        """The season as it stood that day, its matches included."""
        known = self.sides.day <= day
        return Season(self.sides.take(known), self.coach[known], tuple(m for m, k in zip(self.men, known, strict=True) if k))

    @property
    def clubs(self) -> list[int]:
        return [int(c) for c in np.unique(self.sides.club)]


def _sum(pair: Two | tuple[int, int] | None) -> float:
    return NAN if pair is None else float(pair[0] + pair[1])


def season(matches: Iterable[Played], days: Mapping[int, Sequence[float]]) -> Season:
    """``days``: when each club played, any competition, in order: the rest it came with."""
    cols: dict[str, list[Any]] = {f.name: [] for f in fields(cl.Sides)}
    coach, men = [], []
    for m in sorted(matches, key=lambda m: (m.day, m.match)):
        first = 0.0 if sum(m.goals) == 0 else {"home": 1.0, "away": -1.0, None: NAN}[m.first]
        for i, side in enumerate(("home", "away")):
            me, he = m.clubs[i], m.clubs[1 - i]
            mine, his = m.goals[i], m.goals[1 - i]
            before = np.searchsorted(np.asarray(days.get(me, ()), dtype=np.float64), m.day - 1e-9)
            for name, value in (
                    ("club", me), ("rival", he), ("match", m.match), ("day", m.day), ("home", side == "home"), ("points", 3.0 if mine > his else 1.0 if mine == his else 0.0),
                    ("scored", float(mine)), ("conceded", float(his)), ("half", _sum(m.half)), ("corners", _sum(m.corners)), ("cards", _sum(m.cards)),
                    ("xf", NAN if m.chances is None else m.chances[i]), ("xa", NAN if m.chances is None else m.chances[1 - i]), ("first", first if side == "home" else -first),
                    ("reds", NAN if m.reds is None else float(m.reds[i])),
                    ("rest", NAN if before == 0 else m.day - days[me][int(before) - 1]), ("third", cl.NOWHERE), ("weight", 1.0)):
                cols[name].append(value)
            coach.append(NAN if m.coaches[i] is None else float(m.coaches[i] or 0))
            men.append(m.starters[i])
    kinds: Mapping[str, Any] = {"club": np.int64, "rival": np.int64, "match": np.int64, "home": np.bool_, "third": np.int64}
    return Season(cl.Sides(**{k: np.array(v, dtype=kinds.get(k, np.float64)) for k, v in cols.items()}), np.array(coach, dtype=np.float64), tuple(men))


def days_of(fixtures: Iterable[tuple[int, int, float]]) -> dict[int, list[float]]:
    """(home, away, day) of every match of these clubs -> when each played, in order."""
    out: dict[int, list[float]] = defaultdict(list)
    for home, away, day in fixtures:
        out[home].append(day)
        out[away].append(day)
    return {club: sorted(ds) for club, ds in out.items()}


def join(a: cl.Sides, b: cl.Sides) -> cl.Sides:
    return cl.Sides(**{f.name: np.concatenate([getattr(a, f.name), getattr(b, f.name)]) for f in fields(cl.Sides)})


def restarted(now: Season, before: Season, club: int) -> Restart | None:
    """Why the season before says nothing of this club any more; None when it does. The coach: the one of its last match of each. The men: of those who started this season, more
    than half did not start one match of the season before; when nobody kept those line-ups, only the coach can be asked."""
    mine, old = now.rows_of(club), before.rows_of(club)
    if not mine.size or not old.size:
        return None
    charge = in_charge(np.concatenate([before.coach[old], now.coach[mine]]))
    a, b = float(charge[old.size - 1]), float(charge[-1])
    if not (np.isnan(a) or np.isnan(b)) and a != b:
        return "tecnico"
    veterans = frozenset().union(*(before.men[i] for i in old))
    told = [now.men[i] for i in mine if now.men[i]]
    if veterans and told and sum(len(x - veterans) for x in told) / sum(len(x) for x in told) > NEW_MEN:
        return "jugadores"
    return None


def in_charge(coach: cl.Arr) -> cl.Arr:
    """Who was in charge of a club at each of its matches, in order: a man who sat ``STAND_IN`` matches or fewer between those of another stood in for him (a suspension, an illness)."""
    out = coach.copy()
    known = np.flatnonzero(~np.isnan(coach))
    runs: list[list[int]] = []
    for i in known:
        if runs and coach[runs[-1][-1]] == coach[i]:
            runs[-1].append(int(i))
        else:
            runs.append([int(i)])
    for before, his, after in zip(runs, runs[1:], runs[2:], strict=False):
        if len(his) <= STAND_IN and coach[before[-1]] == coach[after[0]]:
            out[his] = coach[after[0]]
    return out


@dataclass(frozen=True, slots=True)
class Seen:
    """What a club is measured with: its own matches and those of its league, the season before included when it counts."""

    club: cl.Sides
    league: cl.Sides
    men: tuple[frozenset[int], ...]
    """Who started each match of ``club``."""
    old: int
    """How many of the matches of ``club`` are of the season before."""
    restart: Restart | None


def seen(now: Season, before: Season | None, club: int, half_life: float = HALF_LIFE) -> Seen:
    """``now`` with its table placed (``placed``). The season before keeps its own table: a rival stands where it ended."""
    mine = now.rows_of(club)
    own = Seen(now.sides.take(mine), now.sides, tuple(now.men[i] for i in mine), 0, None)
    if before is None or not mine.size:
        return own
    old = before.rows_of(club)
    restart = restarted(now, before, club)
    if restart is not None or not old.size:
        return replace(own, restart=restart)
    when = float(now.sides.day[mine[-1]])
    past = replace(before.sides, weight=0.5 ** ((when - before.sides.day) / half_life))
    return Seen(join(past.take(old), own.club), join(past, own.league), (*(before.men[i] for i in old), *own.men), int(old.size), None)


def placed(s: Season) -> Season:
    """Each match with the third of the table its rival stands in, by the points of these matches and no other."""
    return replace(s, sides=cl.place(s.sides, cl.table(s.sides)))


__all__ = ["HALF_LIFE", "MIN_CLUBS", "STAND_IN", "Played", "Restart", "Season", "Seen", "days_of", "in_charge", "join", "placed", "restarted", "season", "seen"]
