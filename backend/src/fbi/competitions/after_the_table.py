"""What comes after the table of a league, as the calculation of how its season ends plays it out (IA-699, protocol ``SA-IA699-FINALES``).

A table does not always decide the title, or the last place to go up. Two things can follow it:

* THE LEAGUE SPLITS into groups by places (Scotland, Denmark, Austria, Serbia...): read straight from its regulation - the later phases that carry its
  first one say who is in each group, how many matches they play and whether the points count whole or by half, and the places at the end come from the
  table of the file that holds both phases (``Table.within``) or from the zones of each group;
* KNOCK-OUTS (Mexico's liguilla, Australia's Finals Series, a promotion play-off): a regulation writes them in prose as much as in data, so the rounds a
  calculation needs are in ``config/competitions/after_the_table.yaml``, league by league, and a test holds them to ``config/rules``. What a regulation
  does not say and is taken as usual is written there too (``assumed``).

WHAT IS LEFT OUT, because nobody can say it yet with what is measured: a play-off with clubs of another division (Germany's, France's, the relegation ones:
the table says who plays it), a title between the winners of two tournaments, and a phase whose places depend on a ranking of another table.

A SECOND TEAM CANNOT GO UP (IA-699): the place is the next club's. It counts for the places that take a club up and for the play-offs that lead there.

Pure, once the file is read.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal, Self

import numpy as np
import yaml
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fbi.competitions import season_finals as sf
from fbi.competitions.rules import CompetitionRules, Phase, Tournament, Zone
from fbi.competitions.season_strengths import Seasons

SCHEMA: Final = "after-the-table/1"
FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "after_the_table.yaml"
Decides = Literal["title", "promotion"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RoundSpec(_Model):
    """A round of the file: the clubs of ``places`` and the winners of the one before, in ties or in ``groups`` of four whose first goes on; or the winner so
    far against the ``leader`` of the table."""

    places: tuple[int, int] | None = None
    groups: int | None = Field(default=None, ge=2, le=4)
    leader: bool = False
    legs: Literal[1, 2] = 2
    pairs: sf.Pairs = "seeds"
    level: sf.Level | None = None
    neutral: bool = False

    @property
    def enter(self) -> tuple[int, ...]:
        return () if self.places is None else tuple(range(self.places[0], self.places[1] + 1))


class FinalSpec(_Model):
    leagues: tuple[int, ...] = Field(min_length=1)
    seasons: tuple[int, ...] = Field(min_length=1)
    tournaments: tuple[str, ...] = Field(min_length=1)
    phase: str
    """The phase whose table decides who plays."""
    decides: Decides
    says: str = Field(min_length=5)
    """Where the regulation says it."""
    assumed: str | None = None
    gap: int | None = None
    """It is not played when the first club of it finished more than these points ahead of the next (Serie B): that club goes up."""
    rounds: tuple[RoundSpec, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _whole(self) -> Self:
        before, seen = 0, set[int]()
        for i, r in enumerate(self.rounds):
            last = i == len(self.rounds) - 1
            if r.leader:
                if not last or before != 1 or r.places is not None or r.level is None:
                    raise ValueError("the leader of the table waits for one club, in the last round")
                continue
            if set(r.enter) & seen:
                raise ValueError(f"round {i + 1}: a place enters twice")
            clubs = len(r.enter) + before
            seen |= set(r.enter)
            if r.groups is not None:
                if i or r.level is not None or clubs != 4 * r.groups or min(r.enter) != 1:
                    raise ValueError("groups of four, of the first clubs of the table, before any tie")
                before = r.groups
            elif clubs % 2 or not clubs or r.level is None:
                raise ValueError(f"round {i + 1}: {clubs} clubs, or a tie that nothing decides")
            else:
                before = clubs // 2
        if before != 1:
            raise ValueError("the last round has one winner")
        if sorted(seen) != list(range(min(seen), max(seen) + 1)):
            raise ValueError("the places that play it are not in a row")
        return self

    @property
    def played(self) -> tuple[sf.Round, ...]:
        out: list[sf.Round] = []
        for r in self.rounds:
            if r.groups is not None:
                out.append(sf.Groups(4 * r.groups, r.groups))
            elif r.level is not None:
                out.append(sf.Challenge(r.level) if r.leader else sf.Ties(r.enter, r.legs, r.pairs, r.level, r.neutral))
        return tuple(out)


class Finals(_Model):
    schema_: str = Field(alias="schema", pattern=f"^{SCHEMA}$")
    finals: tuple[FinalSpec, ...]

    def of(self, league_id: int, seasons: Collection[int], tournament: str, phase: str) -> FinalSpec | None:
        return next((f for f in self.finals if league_id in f.leagues and set(f.seasons) & set(seasons) and tournament in f.tournaments and f.phase == phase), None)


@lru_cache(maxsize=1)
def loaded() -> Finals:
    return Finals.model_validate(yaml.safe_load(FILE.read_text(encoding="utf-8")))


@dataclass(frozen=True, slots=True)
class Place:
    """What the places ``first`` to ``last`` of the end of a season give, in a league that splits."""

    kind: str
    target: str | None
    first: int
    last: int
    conditional: bool


@dataclass(frozen=True, slots=True)
class After:
    """What follows a table. ``groups``: of a league that splits, with the phase each is played in (``group_phases``) and what the places at the end give
    (``places``). ``rounds``: the knock-outs, what they decide and the phases they are (``knockout_phases``)."""

    groups: tuple[sf.Group, ...] = ()
    group_phases: tuple[str, ...] = ()
    places: tuple[Place, ...] = ()
    rounds: tuple[sf.Round, ...] = ()
    decides: Decides | None = None
    knockout_phases: tuple[str, ...] = ()
    gap: int | None = None
    target: str | None = None
    """Where the winner of a promotion play-off goes."""

    @property
    def enter(self) -> range:
        """The places of the table that play the knock-outs."""
        places = [p for r in self.rounds for p in (r.enter if isinstance(r, sf.Ties) else range(1, r.clubs + 1) if isinstance(r, sf.Groups) else ())]
        return range(min(places), max(places) + 1) if places else range(0)


def of_a_tie(zone: Zone) -> bool:
    """Whether a line of a regulation is not about places: a match between two clubs level on points (Italy's for the title and for staying up).
    To finish in one of those places is not to play it."""
    return zone.kind == "title_playoff" or (zone.kind == "relegation_playoff" and zone.conditional and zone.target is None)


def _groups(tournament: Tournament, phase: Phase, taken: range) -> tuple[list[sf.Group], list[str]]:
    """The groups of the later phases that carry this one, in the order of the places they take. None when a regulation does not say one of them whole."""
    free = [(z.start, z.stop - 1) for zone in phase.zones if zone.kind == "next_phase" and (z := zone.positions(phase.teams or 0)) and not set(z) & set(taken)]
    groups: list[sf.Group] = []
    phases: list[str] = []
    for later in tournament.phases:
        if later.carries != (phase.key,) or later.format not in ("league", "groups"):
            continue
        size, each = later.table_size, later.matches_per_team
        mine = [p for p in free if size is not None and p[1] - p[0] + 1 == size][:later.groups or 1]
        legs = later.legs_between_pair or (each // (size - 1) if size and each and each % (size - 1) == 0 else None)
        if len(mine) < (later.groups or 1) or legs is None or (later.format == "groups" and later.zones):
            return [], []
        carried: sf.Carried = "all" if later.halved is None else "half_up" if later.halved.odd == "up" else "half_down"
        for first, last in mine:
            groups.append(sf.Group(first, last, legs, carried, goals=later.halved is None or later.halved.matches))
            phases.append(f"{tournament.key}.{later.key}")
            free.remove((first, last))
    order = sorted(range(len(groups)), key=lambda g: groups[g].first)
    return [groups[g] for g in order], [phases[g] for g in order]


def _places(rules: CompetitionRules, tournament: Tournament, teams: int, groups: Sequence[sf.Group], phases: Sequence[str]) -> tuple[Place, ...]:
    """What the places at the end give: the zones of each group and the ones of the table that holds every phase."""
    zones = [(z, 0, teams) for t in rules.tables if t.within and set(t.within) == set(phases) for z in t.zones]
    for group, ref in zip(groups, phases, strict=True):
        zones += [(z, group.first - 1, group.size) for z in tournament.phases[[p.key for p in tournament.phases].index(ref.partition(".")[2])].zones]
    return tuple(Place(z.kind, z.target, before + pos.start, before + pos.stop - 1, z.conditional) for z, before, size in zones
                 if not of_a_tie(z) and (pos := z.positions(size)))


def after(rules: CompetitionRules, tournament: Tournament, phase: Phase) -> After | None:
    """What follows the table of a phase; None when nothing does, or nothing this calculation can play out."""
    if phase.format != "league" or phase.teams is None or phase.carries:
        return None
    spec = loaded().of(rules.league_id, rules.seasons, tournament.key, phase.key)
    later = tournament.phases[[p.key for p in tournament.phases].index(phase.key) + 1:]
    rounds: tuple[sf.Round, ...] = () if spec is None else spec.played
    taken = After(rounds=rounds).enter
    groups, phases = _groups(tournament, phase, taken)
    if spec is None and not groups:
        return None
    return After(groups=tuple(groups), group_phases=tuple(phases), places=_places(rules, tournament, phase.teams, groups, phases), rounds=rounds,
                 decides=None if spec is None else spec.decides, gap=None if spec is None else spec.gap,
                 knockout_phases=() if spec is None else tuple(ref for p in later if (ref := f"{tournament.key}.{p.key}") not in phases),
                 target=next((z.target for z in phase.zones if z.kind == "promotion"), None))


def every(rules: CompetitionRules) -> dict[str, After]:
    """What follows each table of a season, by phase (``tournament.phase``)."""
    return {f"{t.key}.{p.key}": found for t, p in rules.phases() if (found := after(rules, t, p)) is not None}


def winner(a: After, table: sf.Table, seasons: Seasons, *, first_week: int, barred: Collection[int] = ()) -> NDArray[np.bool_]:
    """Who wins the title, or goes up - straight from the table or by the play-off -: a row per club and a column per season."""
    who = sf.without(table, barred) if a.decides == "promotion" else table
    won = sf.play_off(who, a.rounds, seasons, first_week=first_week)
    first, season = a.enter.start, np.arange(seasons.sims)
    if a.gap is not None:
        order = np.argsort(who.place, axis=0, kind="stable")
        ahead = table.points[order[first - 1], season] - table.points[order[first], season] > a.gap
        won = np.where(ahead, order[first - 1], won)
    out: NDArray[np.bool_] = np.arange(len(table.clubs))[:, None] == won
    straight: NDArray[np.bool_] = who.place < first
    return out | straight if a.decides == "promotion" else out
