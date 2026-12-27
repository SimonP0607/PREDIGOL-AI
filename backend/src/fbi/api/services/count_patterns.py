"""IA-590: what the matches whose two sides came alike in the corners, the cards, the shots or the goals of the first half went on to be.

As ``fbi.api.services.market_patterns`` with the goals: a count of ten reads like more than it is, so the chronicle never argues one without what such
matches went on to be. Here the line of each competition is its own (``fbi.ai.count_form.central``), so half of its matches or so go over it whatever
the competition, and the matches need no levels: they are counted together, and next to them how many would have gone that way at the pace of their
competitions (``usual``).

``config/chronicle/count_patterns.yaml`` keeps what was measured, with the day it was and since when; ``scripts.count_patterns measure`` counts it again,
read only, with the rules of the packet's own block. ``told`` gives the figures a sentence needs, or None when the file has none, when it was counted
over fewer than ``market_patterns.MIN_MATCHES`` matches or more than ``market_patterns.MAX_AGE_DAYS`` ago. A count of what happened: no model, no
probability of PrediGol's, no price. Pure: a file of the repository in, figures out."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fbi.ai import count_form
from fbi.api.services.market_patterns import MAX_AGE_DAYS, MIN_MATCHES

VERSION: Final = "count-patterns/1"
PATTERNS_FILE: Final = Path(__file__).resolve().parents[4] / "config" / "chronicle" / "count_patterns.yaml"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Counted(_Model):
    matches: int = Field(ge=0)
    """The matches whose two sides came like that."""
    positive: int = Field(ge=0)
    """... those that went the same way,"""
    usual: float = Field(ge=0)
    """... and those that would have at the pace of each match's own competition."""

    @model_validator(mode="after")
    def _within(self) -> Counted:
        if self.positive > self.matches or self.usual > self.matches:
            raise ValueError("more matches that went one way than matches")
        return self


class Pattern(_Model):
    many: Counted
    few: Counted


class PatternsFile(_Model):
    version: Literal["count-patterns/1"]
    measured_on: date
    since: date
    days: int
    league_min: int
    n: int
    many: int
    few: int
    apart: int
    """The rule it was counted with: the packet's own (``fbi.ai.count_form``), or the file is of another rule and tells nothing."""
    counts: dict[count_form.Count, Pattern]

    @model_validator(mode="after")
    def _one_rule(self) -> PatternsFile:
        if self.since >= self.measured_on:
            raise ValueError("counted since a day that is not before the day it was counted")
        if (self.days, self.league_min, self.n, self.many, self.few, self.apart) != (
                count_form.DAYS, count_form.MIN_MATCHES, count_form.N, count_form.MANY, count_form.FEW, count_form.APART):
            raise ValueError("counted with another rule than the packet's")
        if set(self.counts) != set(count_form.COUNTS):
            raise ValueError("not the counts of the packet")
        return self


@dataclass(frozen=True, slots=True)
class Told:
    of_100: int
    """Of a hundred matches whose two sides came like that, how many went the same way,"""
    usual_of_100: int
    """... how many would have at the pace of their competitions,"""
    matches: int
    since: date


@lru_cache(maxsize=1)
def patterns_file() -> PatternsFile:
    return PatternsFile.model_validate(yaml.safe_load(PATTERNS_FILE.read_text(encoding="utf-8")))


def told(count: str, way: str, *, on: date, file: PatternsFile | None = None) -> Told | None:
    """What a sentence tells of two sides that came ``way`` in a count, on the day ``on``; None when it may not tell it."""
    found = file or patterns_file()
    if not 0 <= (on - found.measured_on).days <= MAX_AGE_DAYS:
        return None
    pattern = next((p for key, p in found.counts.items() if key == count), None)
    counted = None if pattern is None else pattern.many if way == "many" else pattern.few if way == "few" else None
    if counted is None or counted.matches < MIN_MATCHES:
        return None
    return Told(round(100 * counted.positive / counted.matches), round(100 * counted.usual / counted.matches), counted.matches, found.since)


__all__ = ["PATTERNS_FILE", "VERSION", "Counted", "Pattern", "PatternsFile", "Told", "patterns_file", "told"]
