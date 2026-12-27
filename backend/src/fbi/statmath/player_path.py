"""El reto del día (UX-526): where a player has been, told one club at a time. Pure rules: no database, no clock.

A player's streaks at clubs (``core.player_spells``; ``fbi.people.spells`` says how they are built) become the STOPS of the game, the
oldest first. What would confuse the reader is not told: a national side, a reserve or junior side, and a hop - under two months at a
club without one match, which is how a transfer and the loan that follows it look on paper. The same club twice in a row is one stop;
a club he came back to is told again.

A player can be the day's when he is at a club today and his story has ``MIN_STOPS`` stops or more, of ``MIN_CLUBS`` different clubs or
more, and no more than ``MAX_STOPS``: each miss then opens something.

WHAT EACH MISS OPENS (``TRIES`` tries, so four misses before the last one)
--------------------------------------------------------------------------
At the start: his position, his age, his first club and the year he arrived at each of the others. Then, in order: his country; half of
the clubs in the middle; the rest of them; his club today.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

TRIES: Final = 5
MIN_CLUBS: Final = 3
MIN_STOPS: Final = 4
MAX_STOPS: Final = 10
HOP: Final = timedelta(days=60)

COUNTRY_AT: Final = 1
HALF_AT: Final = 2
REST_AT: Final = 3
TODAY_AT: Final = 4
"""The miss that opens each thing."""


@dataclass(frozen=True, slots=True)
class Streak:
    """One row of ``core.player_spells``, with the club it names."""

    team_id: int | None
    name: str | None
    aside: bool
    """A national side, or a reserve or junior one: not told."""
    valid_from: date | None
    valid_to: date | None
    matches: int


@dataclass(frozen=True, slots=True)
class Stop:
    """A club he was at, and the year he arrived; None when the facts begin with him already there."""

    team_id: int | None
    name: str
    since: int | None


def _same(stop: Stop, streak: Streak) -> bool:
    if stop.team_id is not None and streak.team_id is not None:
        return stop.team_id == streak.team_id
    return stop.name == streak.name


def _hop(streak: Streak) -> bool:
    return (streak.matches == 0 and streak.valid_from is not None and streak.valid_to is not None
            and streak.valid_to - streak.valid_from < HOP)


def path(streaks: Iterable[Streak]) -> tuple[Stop, ...]:
    """The stops of a player whose streaks come the oldest first; none when his story is not one for the game."""
    rows = list(streaks)
    if not rows or rows[-1].valid_to is not None:  # nobody knows where he is today
        return ()
    stops: list[Stop] = []
    for place, row in enumerate(rows, start=1):
        if row.name is None:
            return ()
        if place == len(rows) and row.aside:
            return ()
        if row.aside or (place < len(rows) and _hop(row)) or (stops and _same(stops[-1], row)):
            continue
        stops.append(Stop(row.team_id, row.name, None if row.valid_from is None else row.valid_from.year))
    clubs = {s.team_id if s.team_id is not None else s.name for s in stops}
    if len(clubs) < MIN_CLUBS or not MIN_STOPS <= len(stops) <= MAX_STOPS:
        return ()
    return tuple(stops)


def stops_open(stops: int, misses: int) -> int:
    """How many of his clubs are told after that many misses, from the first one on."""
    middle = stops - 2
    if misses >= TODAY_AT:
        return stops
    if misses >= REST_AT:
        return 1 + middle
    return 1 + ((middle + 1) // 2 if misses >= HALF_AT else 0)


def opens_at(stop: int, stops: int) -> int:
    """The miss that opens a club, counted from 0: 0 is open from the start."""
    return next(m for m in range(TRIES) if stops_open(stops, m) > stop)


def country_open(misses: int) -> bool:
    return misses >= COUNTRY_AT


def age_on(born: date, day: date) -> int:
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


_INITIAL: Final = re.compile(r"^(\w)\.\s*(?=\S)")


def _plain(letter: str) -> str:
    return unicodedata.normalize("NFD", letter)[:1].casefold()


def spoken_name(name: str, first_names: str | None) -> str:
    """«L. Díaz», of first names «Luis Fernando», is «Luis Díaz»; «E. Martínez», of «Damián Emiliano», «Emiliano Martínez». Any other name
    stays as it is written."""
    short = _INITIAL.match(name)
    word = None if short is None else next(
        (w for w in (first_names or "").split() if len(w.rstrip(".")) > 1 and _plain(w) == _plain(short[1])), None)
    return name if short is None or word is None else f"{word} {name[short.end():]}"


def _key(name: str) -> str:
    folded = unicodedata.normalize("NFD", name).casefold()
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c))))


def same_name(one: str, other: str) -> bool:
    """The same name, whatever its accents, capitals and hyphens."""
    return bool(_key(one)) and _key(one) == _key(other)


__all__ = ["COUNTRY_AT", "HOP", "MAX_STOPS", "MIN_CLUBS", "MIN_STOPS", "TRIES", "Stop", "Streak", "age_on", "country_open", "opens_at", "path",
           "same_name", "spoken_name", "stops_open"]
