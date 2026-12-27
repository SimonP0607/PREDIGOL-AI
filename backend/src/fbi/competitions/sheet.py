"""The sheet of a competition (IA-483, IA-488; Plan Maestro 4.1 and 4.2): what PrediGol knows about a competition in ONE reading, and what it
does not.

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
  a competition without a sheet answer None: their level is the one they had. So does a league whose entry says ``research: C`` (IA-605).

IA-488 (the owner's first axis, 21-dic-2026: «Cada competición debe tener una ficha estructurada»): the base covers every tracked
competition, not only the leagues - 200 on 21-dic-2026, leagues, cups, super cups, continental, intercontinental and national-team
competitions - and says of each its official name and its other names, its kind (a super cup and a friendly are kinds of their own: the
catalogue's four types do not say them), its confederation (the international ones too, which the country «World» does not give), the body
that runs it, how the season is decided (``format``, ``legs``, ``final_phase``), whether an annual table or averages decide places, whether
reserve sides may play or go up, the competitions it is linked to (``feeds``: the division above and below, the continental competitions its
places lead to, the super cup its winner plays), its official source and the date by which ITS entry must be read again (``review_by``).
A field nobody could confirm is in ``unconfirmed``; the sheet lists it among the gaps. IA-498 read, on 22-dic-2026, the fields the first
reading had left so (71 entries): each says in ``evidence`` the page that confirms it. What the provider gives (teams, rounds, dates, tables,
statistics) is not written here: ``fbi.competitions.card`` reads it from the database beside this sheet.

Nothing here reads the database, a model or the web, and nothing is inferred: a competition the file does not list has no sheet.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal, get_args

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from fbi.competitions import rules as rl
from fbi.competitions.confederation import Continent, continent

SCHEMA: Final = "competition-sheets/2"
SHEETS_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "sheets.yaml"

Pyramid = Literal["men", "women"]
Scope = Literal["national", "regional"]
ReviewState = Literal["annotated", "reviewed"]
Level = Literal["A", "B"]
Kind = Literal["league", "cup", "league_cup", "supercup", "continental_clubs", "continental_supercup", "intercontinental",
               "national_teams", "national_teams_qualifiers", "friendlies"]
"""What a competition is. ``league_cup``: a cup for the league's clubs only (EFL Cup, Taça da Liga); ``continental_supercup``: UEFA Super
Cup, Recopa, CAF Super Cup; ``intercontinental``: the Club World Cup and the Intercontinental Cup."""
Confederation = Literal["UEFA", "CONMEBOL", "CONCACAF", "CAF", "AFC", "OFC", "FIFA"]
Format = Literal["league", "league_then_split", "league_then_playoffs", "split_season", "groups_then_knockout", "ties_then_groups",
                 "league_phase_then_knockout", "knockout", "single_match", "friendlies"]
"""How the season is decided. ``league``: the table, nothing after it (a play-off against another division does not count);
``league_then_split``: the table splits into groups that go on (championship and relegation groups); ``league_then_playoffs``: play-offs,
a finals series, a liguilla or cuadrangulares decide the title or the competition's own promotion places; ``split_season``: two or more
tournaments in one season, each with its champion (Apertura and Clausura); ``league_phase_then_knockout``: one league phase of all the
teams (UEFA since 2024); ``ties_then_groups`` (IA-496): a round of ties and then groups whose places qualify (the qualifiers of the Africa
Cup of Nations and of the CONCACAF World Cup places)."""
Legs = Literal["single", "two_legged", "mixed"]
Aggregate = Literal["annual_table", "averages", "annual_and_averages"]
"""Tables beyond the season's own that decide places: an annual table of the season's tournaments, averages of several seasons. Left out:
there is none, unless the field is in ``unconfirmed``."""
Reserves = Literal["barred", "allowed", "none_playing"]
"""Whether reserve and B sides may play in it (``allowed``) or, by a rule somebody read, may not play in it or go up to it or from it
(``barred``). ``none_playing`` (IA-498): none plays in it this season, and the rule was not found - what a list of clubs says, no more."""
Via = Literal["promotion", "relegation", "qualification", "winner"]
Field_ = Literal["official", "aka", "kind", "organiser", "format", "legs", "final_phase", "aggregate", "reserves", "feeds", "source",
                 "confederation"]


class SheetError(ValueError):
    pass


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Feed(_Model):
    to: str = Field(min_length=2, max_length=120)
    via: Via


class Source(_Model):
    publisher: str = Field(min_length=2, max_length=160)
    url: str = Field(pattern=r"^https://[^\s]+$", max_length=300)


class Evidence(_Model):
    """IA-498 (4.2: «fuente oficial y fecha de verificación»): the page that says a field, where it is not the entry's own source."""

    field: Field_
    url: str = Field(pattern=r"^https://[^\s]+$", max_length=400)
    official: bool = True
    """False: the press or an encyclopaedia says it; the organiser's own page did not, or was not found."""


class Change(_Model):
    """IA-494 (4.1: «Cambios reglamentarios entre temporadas»; 4.2: «Cambios históricos»): what a season changed against the one before."""

    season: int = Field(ge=1990, le=2100)
    """The provider's season key: 2026 is 2026-27 where the season crosses the year."""
    what: str = Field(min_length=10, max_length=400)
    """In Spanish, for a person: of the competition and never of whose the data are (the owner, 23-dic-2026)."""
    what_en: str | None = Field(default=None, min_length=10, max_length=400)
    """The same in English (IA-592)."""
    source: str | None = Field(default=None, pattern=r"^https://[^\s]+$", max_length=300)
    """The page that says it; without one, the rulebook of that season or the entry's own source does."""
    official: bool = True
    """False: the press says it and the organiser had not published it when it was read."""


class CompetitionEntry(_Model):
    league_id: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=120)
    """The provider's name, as the catalogue spells it."""
    country: str = Field(min_length=2, max_length=60)
    official: str = Field(min_length=2, max_length=160)
    aka: tuple[str, ...] = Field(default=(), max_length=6)
    kind: Kind
    confederation: Confederation | None = None
    organiser: str | None = Field(default=None, max_length=160)
    division: int | None = Field(default=None, ge=1, le=12)
    pyramid: Pyramid | None = None
    scope: Scope | None = None
    press: Literal["high"] | None = None
    format: Format | None = None
    legs: Legs | None = None
    final_phase: str | None = Field(default=None, max_length=300)
    aggregate: Aggregate | None = None
    reserves: Reserves | None = None
    feeds: tuple[Feed, ...] = ()
    source: Source | None = None
    evidence: tuple[Evidence, ...] = ()
    """The page that says each field confirmed one by one (22-dic-2026 on)."""
    review_by: date
    """The day by which this entry must be read again: the date its next reading is needed by in the calendar
    (``config/competitions/review_calendar.yaml``, IA-494)."""
    unconfirmed: tuple[Field_, ...] = ()
    note: str | None = Field(default=None, max_length=500)
    research: Literal["B", "C"] | None = None
    """IA-605: the highest research level its division gives it, when it is not the one of the rule (``level_for``). ``C``: none yet. The 43
    leagues of the first batch of the prediction markets (27-dic-2026) wait there: followed as the rest, they are researched with what the
    leagues followed before leave of the month's envelope, until the owner orders the leagues (his eleventh axis)."""
    changes: tuple[Change, ...] = ()
    """What each season changed, the newest first or in the order they were read."""

    @model_validator(mode="after")
    def _coherent(self) -> CompetitionEntry:
        league = self.kind == "league"
        if league and (self.division is None or self.pyramid is None or self.scope is None):
            raise ValueError(f"{self.league_id}: a league says its division, its pyramid and its scope")
        if not league and (self.division is not None or self.pyramid is not None or self.scope is not None or self.press is not None):
            raise ValueError(f"{self.league_id}: only a league has a division")
        if self.press is not None and not (self.division == 2 and self.pyramid == "men" and self.scope == "national"):
            raise ValueError(f"{self.league_id}: heavy press is said of a men's national second division only")
        if len(set(self.aka)) != len(self.aka) or self.official in self.aka:
            raise ValueError(f"{self.league_id}: a name is listed twice")
        if len(set(self.unconfirmed)) != len(self.unconfirmed):
            raise ValueError(f"{self.league_id}: an unconfirmed field is listed twice")
        said = [e.field for e in self.evidence]
        if len(set(said)) != len(said) or set(said) & set(self.unconfirmed):
            raise ValueError(f"{self.league_id}: a field has one page that says it, and is then not unconfirmed")
        if self.source is None and "source" not in self.unconfirmed:
            raise ValueError(f"{self.league_id}: an entry without its official source says so (unconfirmed: source)")
        return self


LeagueEntry = CompetitionEntry
"""IA-483's name, kept for its readers."""


class Sheets(_Model):
    schema_: Literal["competition-sheets/2"] = Field(alias="schema")
    version: int = Field(ge=1)
    checked_on: date
    review_by: date
    source: str = Field(min_length=20, max_length=400)
    review_state: ReviewState
    press_source: str = Field(min_length=20, max_length=400)
    competitions: tuple[CompetitionEntry, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent(self) -> Sheets:
        ids = [e.league_id for e in self.competitions]
        if len(set(ids)) != len(ids):
            raise ValueError("a competition id is listed twice")
        if self.review_by <= self.checked_on:
            raise ValueError("review_by comes after checked_on")
        if any(e.review_by <= self.checked_on for e in self.competitions):
            raise ValueError("an entry's review_by comes after checked_on")
        return self

    @property
    def leagues(self) -> tuple[CompetitionEntry, ...]:
        return tuple(e for e in self.competitions if e.kind == "league")


def _index(sheets: Sheets) -> dict[int, CompetitionEntry]:
    return {e.league_id: e for e in sheets.competitions}


@dataclass(frozen=True, slots=True)
class Loaded:
    sheets: Sheets
    sha256: str
    by_id: Mapping[int, CompetitionEntry] = field(repr=False, compare=False, default_factory=dict)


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


def entry_of(league_id: int | None, *, base: Loaded | None = None) -> CompetitionEntry | None:
    if league_id is None:
        return None
    return (base or loaded()).by_id.get(league_id)


def division_of(league_id: int | None, *, base: Loaded | None = None) -> int | None:
    e = entry_of(league_id, base=base)
    return None if e is None else e.division


def level_for(league_id: int | None, *, base: Loaded | None = None) -> Level | None:
    """The research level a league's division gives, or None when the division says nothing of it (module docstring)."""
    e = entry_of(league_id, base=base)
    if e is None or e.kind != "league" or e.pyramid != "men" or e.scope != "national" or e.research == "C":
        return None
    if e.research is None and (e.division == 1 or (e.division == 2 and e.press == "high")):
        return "A"
    return "B"


Gap = Literal["sheet", "division", "rules", "zones", "review", "unconfirmed"]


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
    entry: CompetitionEntry | None
    """The base's entry (identity, format, links, source), or None for a competition the base does not list."""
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
    """The base is past its date, or this entry is past its own ``review_by``."""
    gaps: tuple[Gap, ...]
    """What is NOT known of it: its sheet (a competition the base does not list), the division (a league without one), the rules (not coded
    for its season), the zones (not reviewed), ``review`` when the entry is past its date or was never compared with the organiser's
    document, and ``unconfirmed`` when a field of the entry could not be confirmed."""

    @property
    def continent(self) -> Continent | None:
        """IA-494: of its country, or of the confederation that runs an international competition; the whole world for one nobody runs
        (club friendlies)."""
        e = self.entry
        found = continent(self.country, None if e is None else e.confederation)
        return "Mundial" if found is None and e is not None and self.country == "World" else found

    @property
    def division(self) -> int | None:
        return None if self.entry is None else self.entry.division

    @property
    def pyramid(self) -> Pyramid | None:
        return None if self.entry is None else self.entry.pyramid

    @property
    def scope(self) -> Scope | None:
        return None if self.entry is None else self.entry.scope

    @property
    def press(self) -> str | None:
        return None if self.entry is None else self.entry.press

    @property
    def note(self) -> str | None:
        return None if self.entry is None else self.entry.note

    def as_json(self) -> dict[str, Any]:
        e = self.entry
        identity: dict[str, Any] | None = None if e is None else {
            "official": e.official, "aka": list(e.aka), "kind": e.kind, "confederation": e.confederation, "organiser": e.organiser,
            "format": e.format, "legs": e.legs, "final_phase": e.final_phase, "aggregate": e.aggregate, "reserves": e.reserves,
            "feeds": [f.model_dump() for f in e.feeds], "source": None if e.source is None else e.source.model_dump(),
            "evidence": [v.model_dump() for v in e.evidence],
            "review_by": e.review_by.isoformat(), "unconfirmed": list(e.unconfirmed),
            "changes": [c.model_dump(exclude_none=True) for c in e.changes]}
        return {"league_id": self.league_id, "name": self.name, "country": self.country, "continent": self.continent, "kind": self.kind,
                "quality_tier": self.quality_tier,
                "gender": self.gender, "age_group": self.age_group, "season": self.season, "division": self.division, "pyramid": self.pyramid,
                "scope": self.scope, "press": self.press, "note": self.note, "sheet": identity,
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
    due = today > b.sheets.review_by or (e is not None and today > e.review_by)
    gaps: list[Gap] = []
    if e is None:
        gaps.append("sheet")
    if kind == LEAGUE and (e is None or e.division is None):
        gaps.append("division")
    if not coded:
        gaps.append("rules")
    if zones is False:
        gaps.append("zones")
    if due or (e is not None and b.sheets.review_state != "reviewed"):
        gaps.append("review")
    if e is not None and e.unconfirmed:
        gaps.append("unconfirmed")
    return Sheet(
        league_id=league, name=str(row["name"]), country=None if row.get("country") is None else str(row["country"]), kind=kind,
        quality_tier=None if row.get("tier") is None else int(row["tier"]),
        gender=None if row.get("gender") is None else str(row["gender"]),
        age_group=None if row.get("age_group") is None else str(row["age_group"]), season=season, entry=e,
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
    with_entry = [s for s in sheets if s.entry is not None]
    return {"competitions": len(sheets), "leagues": len(leagues),
            "with_sheet": len(with_entry), "without_sheet": sorted(s.league_id for s in sheets if s.entry is None),
            "kinds": {k: sum(1 for s in with_entry if s.entry is not None and s.entry.kind == k) for k in get_args(Kind)},
            "with_confederation": sum(1 for s in with_entry if s.entry is not None and s.entry.confederation is not None),
            "with_continent": sum(1 for s in sheets if s.continent is not None),
            "with_format": sum(1 for s in with_entry if s.entry is not None and s.entry.format is not None),
            "with_source": sum(1 for s in with_entry if s.entry is not None and s.entry.source is not None),
            "with_unconfirmed": sum(1 for s in with_entry if s.entry is not None and s.entry.unconfirmed),
            "with_changes": sum(1 for s in with_entry if s.entry is not None and s.entry.changes),
            "leagues_with_division": sum(s.division is not None for s in leagues),
            "leagues_without_division": sorted(s.league_id for s in leagues if s.division is None),
            "rules_coded": sum(s.rules_status == "coded" for s in sheets),
            "leagues_zones_reviewed": sum(s.zones_reviewed is True for s in leagues),
            "level_by_division": {lv: sum(s.level_by_division == lv for s in leagues) for lv in ("A", "B")},
            "first_divisions": sum(s.division == 1 and s.pyramid == "men" and s.scope == "national" for s in leagues),
            "review_due": sorted(s.league_id for s in sheets if s.review_due)}


__all__ = ["LEAGUE", "SCHEMA", "SHEETS_FILE", "Change", "CompetitionEntry", "Evidence", "Feed", "LeagueEntry", "Loaded", "Sheet", "SheetError", "Sheets", "Source",
           "coverage", "division_of", "entry_of", "level_for", "loaded", "read", "sheet_of"]
