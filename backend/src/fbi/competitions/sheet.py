"""The sheet of a competition (IA-483, Plan Maestro 4.1 and 4.2): what PrediGol knows about a competition in ONE reading, and what it does not.

WHY
---
What is known about a competition lives in five places: its row of the catalogue (name, country, type, the quality tier), its rules as data
(``fbi.competitions.rules``: coded, coded in shadow or not coded, with the reason), the seasons whose table zones were read against the rules
(``fbi.ai.context``), its formats and phases, and the owner's priority list. Nobody could ask «what do we know of this league, where from, since
when» - and one fact was nowhere: the DIVISION. ``core.competitions.tier`` is a tier of quality (1 = the big five and the Champions League; 2 = other
good leagues, first and second divisions mixed), so a rule «first divisions first» could not be written. On 17-dec-2026 the owner asked for exactly
that: «no hay que arriesgarnos tanto por la regla de que si la liga es de menor valor».

WHAT IT HOLDS
-------------
* ``config/competitions/sheets.yaml`` - the versioned base of what no table gives: each tracked domestic league's division in its country's pyramid
  (men's or women's), whether it is national or regional, and whether it is a second division with heavy press. The file says where it was read,
  on which day, by when it must be read again and whether a person compared it with the federation's own document (``review_state``). A change is a
  new ``version``; git keeps the earlier ones. Nothing in it is a rule of the competition.
* ``sheet_of`` - the sheet itself, put together (pure) from a row of the catalogue and what the other modules answer: identity, division, the state
  of its rules, whether the zones of its season were reviewed, the level its division gives, and ``gaps`` - what is NOT known, said as such.
* ``level_for`` - the research level a league's division gives (``fbi.ai.research_order``, behind its own switch): a men's national first division
  is A, and so is a second division with heavy press; every other men's national league is B. A women's league, a regional championship, a cup and
  a competition without a sheet answer None: their level is the one they had.

Nothing here reads the database, a model or the web, and nothing is inferred: a league the file does not list has no division.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from fbi.competitions import rules as rl

SCHEMA: Final = "competition-sheets/1"
SHEETS_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "sheets.yaml"

Pyramid = Literal["men", "women"]
Scope = Literal["national", "regional"]
ReviewState = Literal["annotated", "reviewed"]
Level = Literal["A", "B"]


class SheetError(ValueError):
    pass


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class LeagueEntry(_Model):
    league_id: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=120)
    country: str = Field(min_length=2, max_length=60)
    division: int = Field(ge=1, le=12)
    pyramid: Pyramid
    scope: Scope
    press: Literal["high"] | None = None
    note: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _press(self) -> LeagueEntry:
        if self.press is not None and not (self.division == 2 and self.pyramid == "men" and self.scope == "national"):
            raise ValueError(f"{self.league_id}: heavy press is said of a men's national second division only")
        return self


class Sheets(_Model):
    schema_: Literal["competition-sheets/1"] = Field(alias="schema")
    version: int = Field(ge=1)
    checked_on: date
    review_by: date
    source: str = Field(min_length=20, max_length=400)
    review_state: ReviewState
    press_source: str = Field(min_length=20, max_length=400)
    leagues: tuple[LeagueEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent(self) -> Sheets:
        ids = [e.league_id for e in self.leagues]
        if len(set(ids)) != len(ids):
            raise ValueError("a league id is listed twice")
        if self.review_by <= self.checked_on:
            raise ValueError("review_by comes after checked_on")
        return self


def _index(sheets: Sheets) -> dict[int, LeagueEntry]:
    return {e.league_id: e for e in sheets.leagues}


@dataclass(frozen=True, slots=True)
class Loaded:
    sheets: Sheets
    sha256: str
    by_id: Mapping[int, LeagueEntry] = field(repr=False, compare=False, default_factory=dict)


def read(path: Path = SHEETS_FILE) -> Loaded:
    try:
        raw = path.read_bytes()
        sheets = Sheets.model_validate(yaml.safe_load(raw))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise SheetError(f"{path.name}: {exc}") from exc
    return Loaded(sheets, hashlib.sha256(raw).hexdigest(), _index(sheets))


@lru_cache(maxsize=1)
def loaded() -> Loaded:
    return read()


def entry_of(league_id: int | None, *, base: Loaded | None = None) -> LeagueEntry | None:
    if league_id is None:
        return None
    return (base or loaded()).by_id.get(league_id)


def division_of(league_id: int | None, *, base: Loaded | None = None) -> int | None:
    e = entry_of(league_id, base=base)
    return None if e is None else e.division


def level_for(league_id: int | None, *, base: Loaded | None = None) -> Level | None:
    """The research level a league's division gives, or None when the division says nothing of it (module docstring)."""
    e = entry_of(league_id, base=base)
    if e is None or e.pyramid != "men" or e.scope != "national":
        return None
    if e.division == 1 or (e.division == 2 and e.press == "high"):
        return "A"
    return "B"


Gap = Literal["division", "rules", "zones", "review"]


@dataclass(frozen=True, slots=True)
class Sheet:
    league_id: int
    name: str
    country: str | None
    kind: str
    """The catalogue's type: domestic_league, domestic_cup, continental, international."""
    quality_tier: int | None
    gender: str | None
    age_group: str | None
    season: int | None
    division: int | None
    pyramid: Pyramid | None
    scope: Scope | None
    press: str | None
    note: str | None
    rules_status: str
    """coded, or ``reglamento_no_codificado``."""
    rules_version: int | None
    rules_reason: str | None
    rules_gaps: tuple[str, ...]
    zones_reviewed: bool | None
    """Whether the table zones of its newest season were read against the rules; None for a competition that is not a league, or without a season."""
    level_by_division: Level | None
    base_version: int
    base_checked_on: date
    base_review_by: date
    base_review_state: ReviewState
    review_due: bool
    gaps: tuple[Gap, ...]
    """What is NOT known of it: the division (a league the base does not list), the rules (not coded for its season), the zones (not reviewed), and
    ``review`` when the base itself is past its date or was never compared with the federation's document."""

    def as_json(self) -> dict[str, Any]:
        return {"league_id": self.league_id, "name": self.name, "country": self.country, "kind": self.kind, "quality_tier": self.quality_tier,
                "gender": self.gender, "age_group": self.age_group, "season": self.season, "division": self.division, "pyramid": self.pyramid,
                "scope": self.scope, "press": self.press, "note": self.note,
                "rules": {"status": self.rules_status, "version": self.rules_version, "reason": self.rules_reason, "gaps": list(self.rules_gaps)},
                "zones_reviewed": self.zones_reviewed, "level_by_division": self.level_by_division,
                "base": {"version": self.base_version, "checked_on": self.base_checked_on.isoformat(),
                         "review_by": self.base_review_by.isoformat(), "review_state": self.base_review_state, "review_due": self.review_due},
                "gaps": list(self.gaps)}


LEAGUE: Final = "domestic_league"


def sheet_of(row: Mapping[str, Any], *, today: date, zones_reviewed: Callable[[tuple[int, int]], bool] | None = None,
             base: Loaded | None = None, library: rl.Library | None = None) -> Sheet:
    """The sheet of one competition (pure). ``row``: provider_league_id, name, country, competition_type, tier, gender, age_group and ``season`` (its
    newest season's key, or None). ``zones_reviewed``: ``fbi.ai.context.zone_review_of`` - given by the caller, so that this package does not
    import the AI layer."""
    b = base or loaded()
    league = int(row["provider_league_id"])
    season = None if row.get("season") is None else int(row["season"])
    kind = str(row["competition_type"])
    e = b.by_id.get(league)
    answer: rl.Answer | None = None if season is None else (library or rl.library()).rules_for(league, season)
    coded = isinstance(answer, rl.Coded)
    zones: bool | None = None
    if kind == LEAGUE and season is not None and zones_reviewed is not None:
        zones = bool(zones_reviewed((league, season)))
    due = today > b.sheets.review_by
    gaps: list[Gap] = []
    if kind == LEAGUE and e is None:
        gaps.append("division")
    if not coded:
        gaps.append("rules")
    if zones is False:
        gaps.append("zones")
    if due or (e is not None and b.sheets.review_state != "reviewed"):
        gaps.append("review")
    return Sheet(
        league_id=league, name=str(row["name"]), country=None if row.get("country") is None else str(row["country"]), kind=kind,
        quality_tier=None if row.get("tier") is None else int(row["tier"]),
        gender=None if row.get("gender") is None else str(row["gender"]),
        age_group=None if row.get("age_group") is None else str(row["age_group"]), season=season,
        division=None if e is None else e.division, pyramid=None if e is None else e.pyramid, scope=None if e is None else e.scope,
        press=None if e is None else e.press, note=None if e is None else e.note,
        rules_status="coded" if coded else "reglamento_no_codificado",
        rules_version=answer.rules.version if isinstance(answer, rl.Coded) else None,
        rules_reason=answer.reason if isinstance(answer, rl.NotCoded) else ("no_season" if answer is None else None),
        rules_gaps=tuple(str(g.topic) for g in answer.rules.gaps) if isinstance(answer, rl.Coded) else (),
        zones_reviewed=zones, level_by_division=level_for(league, base=b),
        base_version=b.sheets.version, base_checked_on=b.sheets.checked_on, base_review_by=b.sheets.review_by,
        base_review_state=b.sheets.review_state, review_due=due, gaps=tuple(gaps))


def coverage(sheets: list[Sheet]) -> dict[str, Any]:
    """How much is known, counted: per kind of competition, how many have each thing and how many lack it."""
    leagues = [s for s in sheets if s.kind == LEAGUE]
    return {"competitions": len(sheets), "leagues": len(leagues),
            "leagues_with_division": sum(s.division is not None for s in leagues),
            "leagues_without_division": sorted(s.league_id for s in leagues if s.division is None),
            "rules_coded": sum(s.rules_status == "coded" for s in sheets),
            "leagues_zones_reviewed": sum(s.zones_reviewed is True for s in leagues),
            "level_by_division": {lv: sum(s.level_by_division == lv for s in leagues) for lv in ("A", "B")},
            "first_divisions": sum(s.division == 1 and s.pyramid == "men" and s.scope == "national" for s in leagues),
            "review_due": any(s.review_due for s in sheets)}


__all__ = ["LEAGUE", "SCHEMA", "SHEETS_FILE", "LeagueEntry", "Loaded", "Sheet", "SheetError", "Sheets", "coverage", "division_of", "entry_of",
           "level_for", "loaded", "read", "sheet_of"]
