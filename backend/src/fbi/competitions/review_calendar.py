"""The dates on which PrediGol goes back to read what had not been published (IA-494; the owner, 21-dic-2026: «dejar un aviso o programar una
fecha para volver a revisar las temporadas faltantes para el próximo año o cuando el proveedor abra las temporadas de 2027… no nos podemos
quedar sin esa información»).

WHY
---
A regulation of 2027 that a federation publishes in mid-January cannot be read in December. A date kept in a conversation or in somebody's
head is lost with it. ``config/competitions/review_calendar.yaml`` holds each pending reading as data: from which day to look (``since``), by
which day it is needed (``before``: the competition starts), what to read, where, and what is known today. The daily watch
(``fbi.ai.competition_watch``) says each one in the owner's morning message from its day on, until a commit writes ``done`` with its result.
What the calendar cannot foresee - the day the provider opens a season - the watch finds by itself (``fbi.competitions.season_watch``).

Pure: a file in, the readings due out. Nothing here is a rule of a competition.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

SCHEMA: Final = "competition-review-calendar/1"
CALENDAR_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "review_calendar.yaml"


class CalendarError(ValueError):
    pass


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Review(_Model):
    key: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=60)
    since: date
    """From this day the watch asks for it every morning, until it is done."""
    before: date
    """The day it is needed by: the competition starts, or its first tables appear."""
    leagues: tuple[int, ...] = Field(min_length=1)
    """The provider's ids of the competitions it is about, the ones the sheets list."""
    title: str = Field(min_length=5, max_length=90)
    """In Spanish: the owner reads it."""
    read: str = Field(min_length=20, max_length=700)
    """What to read, write or check that day, in Spanish."""
    known: str | None = Field(default=None, max_length=900)
    """What is known today of it, with who says it."""
    where: tuple[str, ...] = ()
    """The pages to look at."""
    done: date | None = None
    result: str | None = Field(default=None, max_length=500)
    """What came of it, written with ``done``."""

    @model_validator(mode="after")
    def _coherent(self) -> Review:
        if self.before < self.since:
            raise ValueError(f"{self.key}: it is needed before the day it starts to be looked for")
        if (self.done is None) != (self.result is None):
            raise ValueError(f"{self.key}: a reading done says its result, and only then")
        if len(set(self.leagues)) != len(self.leagues):
            raise ValueError(f"{self.key}: a competition is listed twice")
        if any(not u.startswith("https://") for u in self.where):
            raise ValueError(f"{self.key}: the pages are https links")
        return self

    def due(self, today: date) -> bool:
        return self.done is None and today >= self.since

    def late(self, today: date) -> bool:
        return self.done is None and today > self.before


class Calendar(_Model):
    schema_: Literal["competition-review-calendar/1"] = Field(alias="schema")
    written_on: date
    reviews: tuple[Review, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent(self) -> Calendar:
        keys = [r.key for r in self.reviews]
        if len(set(keys)) != len(keys):
            raise ValueError("a review key repeats")
        if [r.since for r in self.reviews] != sorted(r.since for r in self.reviews):
            raise ValueError("the reviews are listed by the day they start")
        return self

    def due(self, today: date) -> tuple[Review, ...]:
        return tuple(r for r in self.reviews if r.due(today))

    def pending_for(self, league_id: int) -> tuple[Review, ...]:
        """The readings of a competition not done yet, soonest first."""
        return tuple(r for r in self.reviews if r.done is None and league_id in r.leagues)


def read(path: Path = CALENDAR_FILE) -> Calendar:
    try:
        return Calendar.model_validate(yaml.safe_load(path.read_bytes()))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise CalendarError(f"{path.name}: {exc}") from exc


@lru_cache(maxsize=1)
def loaded() -> Calendar:
    return read()


def competitions(reviews: Iterable[Review]) -> set[int]:
    return {i for r in reviews for i in r.leagues}


__all__ = ["CALENDAR_FILE", "SCHEMA", "Calendar", "CalendarError", "Review", "competitions", "loaded", "read"]
