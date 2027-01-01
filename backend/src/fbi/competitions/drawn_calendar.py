"""The calendar a league has drawn and the provider does not list yet (IA-698).

WHY. The DIMAYOR draws the twenty rounds of a tournament a month before it starts and says the day of each match a round at a time; the provider
lists a round when its matches have a day. On 31-dic-2026 it listed one of the twenty of the Liga BetPlay I 2027. So for most of the tournament the
calendar of our database is not whole, and a table whose calendar is not whole is not played out (``scenarios.off_calendar``): «Cómo termina la
temporada» would say nothing of the league its owner follows. Who meets whom, at whose ground and in which round is public all the same, and
``config/competitions/drawn_calendars.yaml`` holds it, with who says it and how it was checked.

WHAT IT IS FOR: to play the season out, and nothing else. The matches the provider does not list yet are added to the ones it does
(``Calendar.left``), and a table uses them only when they make its calendar exactly whole. Nothing is PROVED with them - a club's missing match is
still against anybody -, and no page lists one: a match without a day is not on ours.

A match the provider lists is the provider's, wherever it is played in the end: if it changed grounds, the drawn one is the one it replaces.

Pure: a file in, matches out.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

CALENDARS_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "drawn_calendars.yaml"

Pair = tuple[int, int]
Listed = tuple[str | None, int, int]
"""A match the provider lists: its round's label and its two sides, the home one first."""


class DrawnCalendarError(ValueError):
    pass


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Calendar(_Model):
    league_id: int
    season: int
    competition: str = Field(min_length=5, max_length=120)
    rounds: str = Field(pattern=r"^[^{}]*\{n\}$")
    """How the provider calls each round (``Apertura - {n}``)."""
    source: str = Field(pattern=r"^https://")
    published: date
    checked_on: date
    checked: str = Field(min_length=20, max_length=900)
    """What was done to know that the list is right."""
    clubs: dict[int, str]
    """The provider's number and the name of each club."""
    matches: dict[int, str]
    """The matches of each round: ``home-away``, the provider's numbers."""

    @model_validator(mode="after")
    def _whole(self) -> Calendar:
        """Every club plays once a round and as many at home as away, and meets every other one once, or twice with the grounds changed: what a
        list copied with a mistake does not do."""
        if sorted(self.matches) != list(range(1, len(self.matches) + 1)):
            raise ValueError("the rounds are numbered from 1")
        home: Counter[int] = Counter()
        met: Counter[Pair] = Counter()
        for n in self.matches:
            pairs = self.round(n)
            if sorted(t for pair in pairs for t in pair) != sorted(self.clubs):
                raise ValueError(f"round {n}: every club plays once")
            home.update(h for h, _ in pairs)
            met.update(pairs)
        if any(k > 1 for k in met.values()):
            raise ValueError(f"the same match twice at the same ground: {[p for p, k in met.items() if k > 1]}")
        if missing := [(a, b) for a in self.clubs for b in self.clubs if a < b and not met[a, b] + met[b, a]]:
            raise ValueError(f"never meet: {missing}")
        if any(abs(2 * home[t] - len(self.matches)) > 1 for t in self.clubs):
            raise ValueError("a club plays as many at home as away")
        return self

    def round(self, n: int) -> tuple[Pair, ...]:
        out = []
        for word in self.matches[n].split():
            home, _, away = word.partition("-")
            out.append((int(home), int(away)))
        return tuple(out)

    def label(self, n: int) -> str:
        return self.rounds.format(n=n)

    def left(self, listed: Iterable[Listed]) -> list[tuple[int, int, int, int]]:
        """The drawn matches the provider does not list: (round, place in it, home, away). One it lists takes the place of the same match at the
        same ground or, when there is none, of the one of its round or the first of the two clubs."""
        drawn = {(n, k): pair for n in sorted(self.matches) for k, pair in enumerate(self.round(n))}
        labels = {self.label(n): n for n in self.matches}
        rows = [r for r in listed if r[0] in labels]
        swapped = []
        for label, home, away in rows:
            same = [at for at, pair in drawn.items() if pair == (home, away)]
            if same:
                del drawn[same[0]]
            else:
                swapped.append((labels[str(label)], away, home))
        for n, home, away in swapped:
            same = [at for at, pair in drawn.items() if pair == (home, away)]
            if same:
                del drawn[min(same, key=lambda at: (at[0] != n, at))]
        return [(n, k, home, away) for (n, k), (home, away) in drawn.items()]


class Calendars(_Model):
    schema_: Literal["drawn-calendars/1"] = Field(alias="schema")
    calendars: tuple[Calendar, ...]

    @model_validator(mode="after")
    def _once(self) -> Calendars:
        keys = [(c.league_id, c.season, c.rounds) for c in self.calendars]
        if len(set(keys)) != len(keys):
            raise ValueError("a phase has one calendar")
        return self

    def of(self, league_id: int, season: int) -> tuple[Calendar, ...]:
        return tuple(c for c in self.calendars if (c.league_id, c.season) == (league_id, season))


def read(path: Path = CALENDARS_FILE) -> Calendars:
    try:
        return Calendars.model_validate(yaml.safe_load(path.read_bytes()))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise DrawnCalendarError(f"{path.name}: {exc}") from exc


@lru_cache(maxsize=1)
def loaded() -> Calendars:
    return read()
