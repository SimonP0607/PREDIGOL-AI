"""The tables of a competition season that are not a phase's table - an annual or accumulated table, an average over several
seasons and the places they give - computed from the results and the competition's rules file (BE-075, plan PM, PM-09-01,
OP-20). Colombia first: the reclasificación (arts. 27-28), the relegation table by average (arts. 32-34) and the places in the
Libertadores and the Sudamericana (arts. 30-31), all from ``config/rules/239_primera_a_colombia/``.

WHY
---
In Colombia the year is decided by tables the provider does not give: the reclasificación (the provider's «Tabla Anual» is it,
but only for the current season), the average over three seasons with a window per club, and the places it allocates.
``fbi.competitions.scenarios`` skips both (``tabla_promedio_no_calculada``, ``tabla_con_eliminatorias``). This module computes
them, and nothing of them is fixed in code: which phases count, the earlier seasons and their round labels, the clubs whose
average counts fewer seasons, the scope of the tie-breakers and the order of the places are all in the rules file.

WHAT IT GUARANTEES
------------------
* Only what the results and the rules prove. A table is ``complete`` when every match of every phase it counts is decided; a
  zone is ``definitivo`` only then, and only when no tie the regulation leaves open (a play-off, lots) straddles its edge. A
  zone marked ``conditional`` in the rules is never ``definitivo`` by the table alone: it becomes the places the table gives once
  every one of them is known (IA-508).
* A place is never guessed: a champion or a cup winner not known yet is ``pendiente`` and the places after it are
  ``provisional``; a club that would take two places is a case the regulation settles in a paragraph that is not coded, and
  the allocation stops there (``parrafo_sin_codificar``).
* Results changed off the pitch (an awarded match, a score replaced by a decision) are applied from the competition's
  ``decisions/<season>.yaml``, each with its evidence; one not verified by the owner is counted and said
  (``decisiones_sin_verificar``). A match decided off the pitch with no score and no decision is left out and said.
* The average is the exact quotient (``fractions.Fraction``); the order never depends on a rounding. Whether rounding to two or
  three decimals would change who is in a zone is measured and said (``redondeo``), because the regulation states none. An average
  whose rules do not list the earlier seasons it counts is not computed at all (IA-508: Liga MX's was given on one season of three).

Pure: matches, rules and decisions in, a reading out. No database, no clock, no model, no network. Nothing here is shown to a
reader: the switch ``FBI_COMPETITION_TABLES`` is OFF and stays so until the owner signs the cotejo of the regulation (DOC-008)
and the publication (DM-14). ``scripts/competition_tables.py`` runs it in shadow against the database and the provider's tables.
"""

from __future__ import annotations

import fnmatch
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any, Final, Literal, Protocol

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from fbi.competitions import ranking as rk
from fbi.competitions.rules import (
    RULES_DIR,
    CompetitionRules,
    Phase,
    Ranking,
    RulesError,
    Table,
    Tournament,
    Zone,
)
from fbi.core.env import environment

VERSION: Final = "season-tables-v1"
SWITCH: Final = "FBI_COMPETITION_TABLES"
"""OFF while the line is absent: no reader sees a table of this module. Turned on only with the owner's signature (DOC-008 acta and
DM-14), with an audited kit, like every other switch of plan PM (PM-15-03)."""
DECISIONS_SCHEMA: Final = "competition-decisions/1"
DECISIONS_DIR: Final = "decisions"
DECIDED: Final = frozenset({"FT", "AET", "PEN", "AWD", "WO"})
"""Statuses of a match that counts: played to the end, or decided off the pitch (as ``fbi.competitions.tables.DECIDED``)."""
TO_REPLAY: Final = "PST"
"""IA-618: the status of a match annulled and not played again yet: put off, one more to play."""
CALLED_OFF: Final = "CANC"
"""The status of a match that is not one any more: every one of a club that left the season (IA-618)."""
OFF_PITCH: Final = frozenset({"AWD", "WO"})
ROUNDINGS: Final = ((2, "half_up"), (3, "half_up"), (2, "down"), (3, "down"))
"""The roundings whose effect on the zones is measured: the regulation states none (art. 32: «Excel»), and the published tables
of 20-nov-2026 show three decimals cut, not rounded (204/116 shown 1.758)."""


def switch_on() -> bool:
    """Whether a reader may be shown these tables (``FBI_COMPETITION_TABLES``, off by default)."""
    return environment().get(SWITCH, "").strip().lower() in {"1", "on", "true", "yes"}


# ── the matches and the decisions ─────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Match:
    season: int
    fixture: int
    """The provider's fixture id."""
    round: str | None
    status: str
    home: int
    away: int
    """Provider team ids."""
    home_goals: int | None
    away_goals: int | None
    pen_home: int | None = None
    pen_away: int | None = None
    decision: Literal["verified", "unverified"] | None = None
    """Set when the score is a decision's (``decisions/<season>.yaml``), not the stored one."""
    day: date | None = None
    """IA-661: the day it is played (UTC), when the reader gave it: a rulebook in force for some days judges the matches of those days."""

    @property
    def decided(self) -> bool:
        return self.status in DECIDED

    @property
    def counts(self) -> bool:
        return self.decided and self.home_goals is not None and self.away_goals is not None

    def result(self) -> rk.Result:
        assert self.home_goals is not None and self.away_goals is not None
        winner: int | None = None
        if self.home_goals == self.away_goals and self.pen_home is not None and self.pen_away is not None and self.pen_home != self.pen_away:
            winner = self.home if self.pen_home > self.pen_away else self.away
        return rk.Result(self.home, self.away, self.home_goals, self.away_goals, winner)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Score(_Model):
    home: int = Field(ge=0, le=30)
    away: int = Field(ge=0, le=30)


class Decision(_Model):
    fixture: int = Field(ge=1)
    round: str = Field(min_length=2, max_length=80)
    home: int = Field(ge=1)
    away: int = Field(ge=1)
    kind: Literal["awarded", "result_changed", "annulled"]
    """``annulled`` (IA-618): a match played that counts for nothing and has to be played again. It is one more to play until its score is
    another one than the one annulled."""
    result: Score | None = None
    stored: Score | None = None
    """The score ``core.fixture_results`` keeps when it was read (None: no row, as for a match the provider marks AWD)."""
    evidence: str = Field(min_length=20, max_length=1200)
    verified: bool = False
    """True only when the owner confirmed the change; his words go beside it, in the file (BE-129: the four of 2024 to 2026, 18-dic-2026)."""

    @model_validator(mode="after")
    def _a_result_or_none(self) -> Decision:
        if (self.result is None) != (self.kind == "annulled"):
            raise ValueError("a decision gives a result, and an annulled match has none")
        return self


class Adjustment(_Model):
    """IA-490: points a disciplinary body added to or took from a club in a phase's table (a sanction), with the decision it comes from.
    The table counts them in the club's points (``fbi.competitions.ranking.rows_of``); its row keeps its results as they were."""

    team: int = Field(ge=1)
    """The provider's team id."""
    points: int = Field(ge=-60, le=60)
    phase: str = Field(pattern=r"^[a-z0-9_]{2,40}\.[a-z0-9_]{2,40}$")
    """The phase's table it applies to: ``<tournament key>.<phase key>`` of the rules file."""
    source: str = Field(pattern=r"^https://[^\s]+$", max_length=600)
    decided_on: date
    evidence: str = Field(min_length=20, max_length=1200)
    verified: bool = False
    """True only when the owner confirmed it, as for a decision on a match (kept for the record; the reader's note on results decided off
    the pitch does not count adjustments)."""

    @model_validator(mode="after")
    def _not_zero(self) -> Adjustment:
        if self.points == 0:
            raise ValueError("an adjustment adds or takes points")
        return self


class Withdrawal(_Model):
    """IA-618: a club that left the season with its results annulled: every match of its, played or to come, counts for nobody."""

    team: int = Field(ge=1)
    """The provider's team id."""
    source: str = Field(pattern=r"^https://[^\s]+$", max_length=600)
    decided_on: date
    evidence: str = Field(min_length=20, max_length=1200)
    verified: bool = False


class Decisions(_Model):
    schema_: Literal["competition-decisions/1"] = Field(alias="schema")
    league_id: int = Field(ge=1)
    season: int = Field(ge=1990, le=2100)
    decisions: tuple[Decision, ...] = ()
    adjustments: tuple[Adjustment, ...] = ()
    withdrawn: tuple[Withdrawal, ...] = ()


def load_decisions(league_id: int, root: Path = RULES_DIR) -> dict[int, Decisions]:
    """``<root>/<league_id>_*/decisions/<season>.yaml`` by season (empty when the competition has none)."""
    out: dict[int, Decisions] = {}
    for path in sorted(root.glob(f"{league_id}_*/{DECISIONS_DIR}/*.yaml")):
        try:
            d = Decisions.model_validate(yaml.safe_load(path.read_bytes()))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise RulesError(f"{path.relative_to(root)}: {exc}") from exc
        if d.league_id != league_id or path.stem != str(d.season):
            raise RulesError(f"{path.relative_to(root)}: the file of league {d.league_id} season {d.season} is "
                             f"{d.league_id}_*/{DECISIONS_DIR}/{d.season}.yaml")
        if len({x.fixture for x in d.decisions}) != len(d.decisions):
            raise RulesError(f"{path.relative_to(root)}: a fixture is listed twice")
        out[d.season] = d
    return out


@dataclass(frozen=True, slots=True)
class Applied:
    matches: tuple[Match, ...]
    applied: tuple[dict[str, Any], ...]
    problems: tuple[str, ...]
    adjustments: tuple[dict[str, Any], ...] = ()
    """IA-490: the points adjustments of the season applied to a phase's table (``Adjustment``). Not counted in ``unverified``: the
    reader's note for those speaks of results decided off the pitch, and an adjustment is no result; each keeps its source."""

    @property
    def unverified(self) -> int:
        return sum(1 for a in self.applied if not a["verified"])


def apply_decisions(matches: Sequence[Match], decisions: Mapping[int, Decisions]) -> Applied:
    """The matches with each decision's result in place of the stored score. A decision whose match is missing, whose teams
    differ, or whose stored score is no longer what the database keeps is not applied and is said (the data moved: re-read)."""
    by_fixture = {m.fixture: m for m in matches}
    changed: dict[int, Match] = {}
    applied: list[dict[str, Any]] = []
    problems: list[str] = []
    for season, d in sorted(decisions.items()):
        for x in d.decisions:
            m = by_fixture.get(x.fixture)
            if m is None:
                if any(mm.season == season for mm in matches):
                    problems.append(f"decision {season}/{x.fixture}: the match is not among the matches read")
                continue
            if (m.home, m.away, m.season) != (x.home, x.away, season):
                problems.append(f"decision {season}/{x.fixture}: the match is {m.home} v {m.away} ({m.season}), the decision says "
                                f"{x.home} v {x.away}: not applied")
                continue
            now = None if m.home_goals is None or m.away_goals is None else (m.home_goals, m.away_goals)
            then = None if x.stored is None else (x.stored.home, x.stored.away)
            if now != then:
                problems.append(f"decision {season}/{x.fixture}: the stored score is now {now}, the decision was written over "
                                f"{then}: not applied")
                continue
            word: Literal["verified", "unverified"] = "verified" if x.verified else "unverified"
            if x.result is None:
                changed[x.fixture] = replace(m, status=TO_REPLAY, home_goals=None, away_goals=None, pen_home=None, pen_away=None, decision=word)
            else:
                changed[x.fixture] = replace(m, status="AWD" if x.kind == "awarded" else m.status, home_goals=x.result.home,
                                             away_goals=x.result.away, decision=word)
            applied.append({"season": season, "fixture": x.fixture, "round": x.round, "home": x.home, "away": x.away,
                            "kind": x.kind, "result": None if x.result is None else [x.result.home, x.result.away],
                            "stored": None if then is None else list(then),
                            "verified": x.verified})
        for w in d.withdrawn:
            own = [m for m in matches if m.season == season and w.team in (m.home, m.away)]
            word = "verified" if w.verified else "unverified"
            changed.update({m.fixture: replace(m, status=CALLED_OFF, home_goals=None, away_goals=None, pen_home=None, pen_away=None, decision=word) for m in own})
            applied.append({"season": season, "team": w.team, "kind": "withdrawn", "matches": len(own), "result": None, "verified": w.verified})
    out = tuple(changed.get(m.fixture, m) for m in matches)
    for m in out:
        if m.decided and not m.counts:
            problems.append(f"match {m.season}/{m.fixture} ({m.round}, {m.home} v {m.away}) is {m.status} with no score and no "
                            "decision: left out of every table")
    return Applied(out, tuple(applied), tuple(problems))


# ── phases ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def _refs(rules: CompetitionRules, counts: Iterable[str]) -> list[tuple[Tournament, Phase]]:
    out: list[tuple[Tournament, Phase]] = []
    for ref in counts:
        tk, _, pk = ref.partition(".")
        out.extend((t, p) for t, p in rules.phases() if t.key == tk and (pk == "*" or p.key == pk))
    return out


def _of_phase(phase: Phase, matches: Iterable[Match], season: int) -> list[Match]:
    """The phase's matches. Where the rules say that a club withdrew, the cancelled ones - its own - are none of them: a club that did not
    play is in no group."""
    return [m for m in matches if m.season == season and phase.covers(m.round) and not (phase.withdrawn and m.status == "CANC")]


def phase_complete(phase: Phase, ms: Sequence[Match]) -> bool:
    """Every match of the phase is on the calendar and decided: a league or group phase by its size, a knock-out phase when it
    has matches, all decided, and every pairing has its legs."""
    if not ms or any(not m.counts for m in ms):
        return False
    if phase.format in ("league", "league_phase") and phase.teams and phase.matches_per_team:
        return len(ms) == phase.teams * phase.matches_per_team // 2
    if phase.format == "groups" and phase.withdrawn:  # a club that left was not replaced: its matches are not on the calendar
        found, legs = groups_of(phase, ms), phase.legs_between_pair or 0
        return bool(found) and len(ms) == sum(len(g) * (len(g) - 1) // 2 * legs for g in found.values())
    if phase.format == "groups" and phase.groups and phase.group_size and phase.matches_per_team:
        return len(ms) == phase.groups * phase.group_size * phase.matches_per_team // 2
    if phase.format == "knockout" and phase.knockout is not None:
        pairs: dict[frozenset[int], int] = {}
        for m in ms:
            pairs[frozenset((m.home, m.away))] = pairs.get(frozenset((m.home, m.away)), 0) + 1
        return all(n == phase.knockout.legs for n in pairs.values())
    return False


class Pairing(Protocol):
    """A match as far as its two clubs go (``Match`` here, ``Fixture`` in the scenarios)."""

    @property
    def home(self) -> int: ...

    @property
    def away(self) -> int: ...


def groups_of(phase: Phase, ms: Sequence[Pairing], compositions: Mapping[str, Iterable[int]] | None = None
              ) -> dict[str, tuple[int, ...]]:
    """IA-492: who is in each group of a group phase. ``compositions`` (the provider's tables, by label) are used when some of them, apart
    from each other and of the size the rules say, hold every club of the phase: a conference or a zone whose clubs also play the
    other's cannot be read from the matches. Else, who plays whom: clubs joined by a match are one group, and only when that gives
    the number and the size of groups the rules say (one of them shorter where the rules say that clubs withdrew). Empty when neither
    does: a group is never guessed."""
    teams = {t for m in ms for t in (m.home, m.away)}
    size, wanted = phase.group_size, phase.groups
    if not teams or size is None or wanted is None:
        return {}

    def as_written(groups: Iterable[Sequence[int]]) -> bool:
        sizes = [len(g) for g in groups]
        return (len(sizes) == wanted and all(2 <= n <= size for n in sizes)
                and sum(size - n for n in sizes) == phase.withdrawn)

    named: dict[str, tuple[int, ...]] = {}
    for label, members in sorted((compositions or {}).items()):
        own = tuple(sorted(set(members)))
        if (size - phase.withdrawn <= len(own) <= size and set(own) <= teams
                and not any(set(own) & set(x) for x in named.values())):
            named[label] = own
    if as_written(named.values()) and set().union(*map(set, named.values())) == teams:
        return named
    parent = {t: t for t in teams}

    def root(t: int) -> int:
        while parent[t] != t:
            t = parent[t]
        return t

    for m in ms:
        parent[root(m.home)] = root(m.away)
    joined: dict[int, list[int]] = {}
    for t in sorted(teams):
        joined.setdefault(root(t), []).append(t)
    found = sorted(joined.values())
    if as_written(found):
        return {str(i): tuple(g) for i, g in enumerate(found, start=1)}
    return {}


def _tie_winner(phase: Phase, ms: Sequence[Match]) -> tuple[int | None, str]:
    """The winner of the one pairing of a knock-out phase under its rules (``points_over_legs``, ``aggregate``, ``penalties``,
    in the regulation's order), or None with the reason."""
    assert phase.knockout is not None
    teams = {t for m in ms for t in (m.home, m.away)}
    if not teams:
        return None, "the phase has no match on the calendar yet"
    if len(teams) != 2:
        return None, "the phase is not a single pairing"
    if not phase_complete(phase, ms):
        return None, "the pairing is not decided yet"
    a, b = sorted(teams)
    for how in phase.knockout.level:
        if how == "points_over_legs":
            pa = pb = 0
            for m in ms:
                r = rk.rows_of([m.result()], rk.THREE_ONE_ZERO)
                pa, pb = pa + r[a].points, pb + r[b].points
            va, vb = pa, pb
        elif how == "aggregate":
            va = sum(((m.home_goals or 0) if m.home == a else (m.away_goals or 0)) for m in ms)
            vb = sum(((m.home_goals or 0) if m.home == b else (m.away_goals or 0)) for m in ms)
        elif how == "penalties":
            last = ms[-1]
            if last.pen_home is None or last.pen_away is None:
                return None, "level and no shoot-out stored"
            va, vb = (last.pen_home, last.pen_away) if last.home == a else (last.pen_away, last.pen_home)
        else:
            return None, f"{how} is not computed here"
        if va != vb:
            return (a if va > vb else b), how
    return None, "level after every criterion of the rules"


def champions(rules: CompetitionRules, season: int, matches: Sequence[Match]) -> dict[str, dict[str, Any]]:
    """The champion of each tournament whose last phase is a knock-out pairing, or why it is not known. A tournament that says which table
    gives its title (``Tournament.titled_by``) is answered once that table is computed (``_titles``)."""
    out: dict[str, dict[str, Any]] = {}
    for t in rules.tournaments:
        last = t.phases[-1]
        if t.titled_by is not None or last.format != "knockout":
            out[t.key] = {"team": None, "reason": f"the title is the first place of {t.titled_by}" if t.titled_by is not None
                          else "the tournament does not end in a knock-out phase"}
            continue
        ms = _of_phase(last, matches, season)
        team, how = _tie_winner(last, ms)
        out[t.key] = {"team": team, "decided_by": how if team is not None else None,
                      "reason": None if team is not None else how}
    return out


def _titles(rules: CompetitionRules, champs: dict[str, dict[str, Any]], readings: Sequence[TableReading]) -> None:
    """IA-492: the champion of a tournament whose title is a table's first place, once every match of the table is decided and nobody shares
    that place."""
    for t in rules.tournaments:
        key = t.titled_by
        if key is None:
            continue
        at = next((x for x in readings if x.key in (key, f"{t.key}.{key}")), None)
        if at is None or not at.complete or not at.rows:
            champs[t.key]["reason"] = f"the title is the first place of {key}, not complete yet"
        elif at.rows[0]["shared_with"]:
            champs[t.key]["reason"] = f"the first place of {key} is shared"
        else:
            champs[t.key] = {"team": int(at.rows[0]["team"]), "decided_by": "table", "reason": None}


# ── the reading ──────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(slots=True)
class TableReading:
    key: str
    name: str
    kind: str
    complete: bool
    rows: list[dict[str, Any]]
    zones: list[dict[str, Any]] = field(default_factory=list)
    places: list[dict[str, Any]] = field(default_factory=list)
    rounding: dict[str, str] = field(default_factory=dict)
    pending: int = 0
    """Matches of the phases counted that are on the calendar and not decided."""
    unverified_decisions: int = 0
    note: str | None = None
    fixtures: frozenset[int] = frozenset()
    """The matches it adds up (the provider's fixture ids): what tells a provider table some hours behind from another scope of the same
    clubs (``fbi.competitions.table_check``). Not in ``as_json``."""

    def order(self) -> list[int]:
        return [int(r["team"]) for r in self.rows]

    def as_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"key": self.key, "name": self.name, "kind": self.kind, "complete": self.complete,
                               "pending_matches": self.pending, "decisiones_sin_verificar": self.unverified_decisions,
                               "rows": self.rows, "zones": self.zones}
        if self.places:
            out["places"] = self.places
        if self.rounding:
            out["redondeo"] = self.rounding
        if self.note:
            out["note"] = self.note
        return out


def _row_json(position: int, row: rk.Row, place: rk.Place | None) -> dict[str, Any]:
    return {"position": position, "team": row.team, "played": row.played, "wins": row.wins, "draws": row.draws,
            "losses": row.losses, "goals_for": row.goals_for, "goals_against": row.goals_against,
            "goal_difference": row.goal_difference, "points": row.points,
            "shared_with": [] if place is None else list(place.shared_with),
            "decided_by": None if place is None else place.decided_by, "open_on": None if place is None else place.open_on}


def _zone_states(zones: Sequence[Zone], rows: Sequence[dict[str, Any]], complete: bool) -> list[dict[str, Any]]:
    size = len(rows)
    out: list[dict[str, Any]] = []
    for z in zones:
        positions = list(z.positions(size))
        if not positions:
            continue
        inside = {rows[p - 1]["team"] for p in positions}
        straddles = any(set(rows[p - 1]["shared_with"]) - inside for p in positions)
        if z.conditional:
            state = "condicional"
        elif not complete:
            state = "provisional"
        elif straddles:
            state = "empate_abierto"
        else:
            state = "definitivo"
        out.append({"kind": z.kind, "target": z.target, "positions": positions,
                    "teams": [rows[p - 1]["team"] for p in positions], "state": state, "note": z.note})
    return out


def _count_pending(ms: Iterable[Match]) -> int:
    return sum(1 for m in ms if not m.decided)


def _unverified(ms: Iterable[Match]) -> int:
    return sum(1 for m in ms if m.decision == "unverified")


def prior_places(reading: TableReading) -> dict[int, float]:
    """IA-492: the places of a phase already computed, for a later phase or table whose ties the regulation settles by them (Serbia
    art. 26: the better place after the preliminary phase). Clubs that share a place there keep the same number: still level."""
    at = {int(r["team"]): int(r["position"]) for r in reading.rows}
    return {int(r["team"]): float(min(at[x] for x in (int(r["team"]), *map(int, r["shared_with"])))) for r in reading.rows}


def _uses(ranking: Ranking, criterion: str) -> bool:
    chains = (ranking.tiebreakers, ranking.tiebreakers_if_two or (), ranking.in_progress or ())
    return any(t.criterion == criterion for chain in chains for t in chain)


def _uses_prior(ranking: Ranking) -> bool:
    return _uses(ranking, "prior_phase_rank")


def seeds(places: Mapping[int, float], groups: int) -> dict[int, float]:
    """IA-514: ``seed_priority`` in the groups that follow a table: its first clubs, one for each group they head, go before the others level
    with them (the Colombian cuadrangulares: the 1st and 2nd of Fase I; in 2026 Deportivo Cali before Santa Fe in the women's league, both
    on 11). 1 for a seed, 0 for any other."""
    return {team: 1.0 if place <= groups else 0.0 for team, place in places.items()}


def _aggregate(rules: CompetitionRules, table: Table, season: int, matches: Sequence[Match],
               external: Mapping[str, Mapping[int, float]] | None = None,
               adjusted: Mapping[str, Mapping[int, int]] | None = None) -> TableReading:
    """``adjusted`` (IA-492): the points a sanction added or took in each phase (``tournament.phase``); a table that adds the phase up
    counts them too."""
    refs = _refs(rules, table.counts)
    points: dict[int, int] = {}
    for t, p in refs:
        for team, n in (adjusted or {}).get(f"{t.key}.{p.key}", {}).items():
            points[team] = points.get(team, 0) + n
    counted = [m for _t, p in refs for m in _of_phase(p, matches, season)]
    complete = bool(refs) and all(phase_complete(p, _of_phase(p, matches, season)) for _t, p in refs)
    results = [m.result() for m in counted if m.counts]
    members = sorted({t for m in counted for t in (m.home, m.away)})
    ranked = rk.rank(results, table.ranking, points=rules.points, teams=members, complete=complete, zones=table.zones,
                     adjustments=points or None, external=external,
                     scopes={"earlier": [m.result() for m in _of_phase(refs[0][1], matches, season) if m.counts]},
                     scope_adjustments={"earlier": (adjusted or {}).get(f"{refs[0][0].key}.{refs[0][1].key}", {})})
    rows = [_row_json(p.position, p.row, p) for p in ranked.places]
    return TableReading(table.key, table.name, table.kind, complete, rows, _zone_states(table.zones, rows, complete),
                        pending=_count_pending(counted),
                        unverified_decisions=_unverified(counted), note=table.note, fixtures=frozenset(m.fixture for m in counted))


def _legs(phase: Phase, carried: Sequence[Phase]) -> int | None:
    """How many matches two clubs of a group play each other in all, the phases it carries included (None when a schedule does not say)."""
    each = [p.legs_between_pair for p in (*carried, phase)]
    return None if any(n is None for n in each) else sum(n for n in each if n is not None)


def _hold_places(table: Table, reading: TableReading, phases: Sequence[TableReading]) -> None:
    """IA-492: once the season has split, the places of the final table are those of its groups, whatever the points (``Table.within``):
    each group's table as computed, one after the other in the order of the first phase; the clubs of no group (the Czech places 7 to 10,
    played for in knock-out ties) between them, their order left open. Nothing changes while a group is not known."""
    first = next((x for x in phases if x.key == table.counts[0]), None)
    groups = [x for ref in table.within for x in phases if x.key == ref or x.key.startswith(f"{ref}:")]
    if first is None or len(groups) < 2:
        return
    prior = prior_places(first)
    blocks: list[list[dict[str, Any]]] = [x.rows for x in groups]
    inside = {int(r["team"]) for b in blocks for r in b}
    rest = [r for r in reading.rows if int(r["team"]) not in inside]
    if len(rest) > 1:
        blocks.append([{**r, "shared_with": [int(x["team"]) for x in rest if x is not r], "open_on": "playoff"} for r in rest])
    elif rest:
        blocks.append(rest)
    if len(inside) + len(rest) != len(prior):
        return
    blocks.sort(key=lambda b: min(prior[int(r["team"])] for r in b))
    reading.rows = [{**r, "position": i} for i, r in enumerate((r for b in blocks for r in b), start=1)]
    reading.zones = _zone_states(table.zones, reading.rows, reading.complete)


def _rounded(value: Fraction, digits: int, mode: str = "half_up") -> Decimal:
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return exact.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP if mode == "half_up" else ROUND_DOWN)


def _order_by(values: Mapping[int, Any], scope: Callable[[Sequence[int]], Sequence[rk.Result]], table: Table, rules: CompetitionRules
              ) -> list[tuple[int, rk.Place | None]]:
    """Teams by ``values`` (higher first); a group level on it ranked among themselves on the tie scope's results (``scope`` of those teams)
    with the table's tie-breakers."""
    order = sorted(values, key=lambda t: (-values[t], t))
    out: list[tuple[int, rk.Place | None]] = []
    i = 0
    while i < len(order):
        level = [t for t in order[i:] if values[t] == values[order[i]]]
        if len(level) == 1:
            out.append((level[0], None))
        else:
            sub = rk.rank(scope(level), table.ranking, points=rules.points, members=level, complete=True)
            out.extend((p.team, p) for p in sub.places)
        i += len(level)
    return out


def _average(rules: CompetitionRules, table: Table, season: int, matches: Sequence[Match]) -> TableReading:
    refs = _refs(rules, table.counts)
    current = [m for _t, p in refs for m in _of_phase(p, matches, season)]
    complete = bool(refs) and all(phase_complete(p, _of_phase(p, matches, season)) for _t, p in refs)
    members = sorted({t for m in current for t in (m.home, m.away)})
    seasons_all = [p.season for p in table.past] + [season]
    window = {w.team: set(w.seasons) for w in table.windows}
    past_rounds = {p.season: p.rounds for p in table.past}

    def counted_in(m: Match) -> bool:
        if m.season == season:
            return any(p.covers(m.round) for _t, p in refs)
        pats = past_rounds.get(m.season, ())
        return bool(m.round) and any(fnmatch.fnmatchcase(str(m.round), pat) for pat in pats)

    pts: dict[int, int] = dict.fromkeys(members, 0)
    played: dict[int, int] = dict.fromkeys(members, 0)
    by_season: dict[int, dict[int, list[int]]] = {t: {s: [0, 0] for s in seasons_all} for t in members}
    unverified = 0
    for m in matches:
        if not m.counts or m.season not in seasons_all or not counted_in(m):
            continue
        r = rk.rows_of([m.result()], rules.points)
        touched = False
        for t in (m.home, m.away):
            if t in pts and m.season in window.get(t, set(seasons_all)):
                pts[t] += r[t].points
                played[t] += 1
                by_season[t][m.season][0] += 1
                by_season[t][m.season][1] += r[t].points
                touched = True
        unverified += int(touched and m.decision == "unverified")
    average = {t: Fraction(pts[t], played[t]) if played[t] else Fraction(0) for t in members}
    if table.ties_over == "seasons":
        of_season = {s: [m.result() for m in matches if m.counts and m.season == s and counted_in(m)] for s in seasons_all}

        def scope(level: Sequence[int]) -> list[rk.Result]:
            """The seasons every one of ``level`` has played and counts."""
            shared = [s for s in seasons_all if all(by_season[t][s][0] for t in level)]
            return [r for s in shared for r in of_season[s]]

        scope_rows = {t: rk.rows_of(scope([t]), rules.points, teams=[t])[t] for t in members}
    else:
        ties_refs = _refs(rules, table.ties_on) if table.ties_on else refs
        this_season = [m.result() for _t, p in ties_refs for m in _of_phase(p, matches, season) if m.counts]

        def scope(level: Sequence[int]) -> list[rk.Result]:
            return this_season

        scope_rows = rk.rows_of(this_season, rules.points, teams=members)

    ordered = _order_by(average, scope, table, rules)
    rows: list[dict[str, Any]] = []
    for pos, (t, place) in enumerate(ordered, start=1):
        rows.append({"position": pos, "team": t, "points": pts[t], "played": played[t],
                     "average": f"{average[t].numerator}/{average[t].denominator}",
                     "average_3": str(_rounded(average[t], 3)),
                     "average_3_cut": str(_rounded(average[t], 3, "down")),
                     "seasons": {str(s): {"played": v[0], "points": v[1]} for s, v in by_season[t].items() if v[0]},
                     "window": sorted(window.get(t, set(seasons_all))),
                     "tie_scope": {"points": scope_rows[t].points, "goal_difference": scope_rows[t].goal_difference,
                                   "goals_for": scope_rows[t].goals_for, "wins": scope_rows[t].wins},
                     "shared_with": [] if place is None else list(place.shared_with),
                     "decided_by": None if place is None else (place.decided_by or "points"),
                     "open_on": None if place is None else place.open_on})
    zones = _zone_states(table.zones, rows, complete)
    rounding: dict[str, str] = {}
    for digits, mode in ROUNDINGS:
        alt = [t for t, _p in _order_by({t: _rounded(a, digits, mode) for t, a in average.items()}, scope, table, rules)]
        changes = any({alt[p - 1] for p in z["positions"]} != set(z["teams"]) for z in zones)
        rounding[f"{digits}_{mode}"] = "cambia_una_zona" if changes else "igual"
    return TableReading(table.key, table.name, table.kind, complete, rows, zones, rounding=rounding,
                        pending=_count_pending(current), unverified_decisions=unverified, note=table.note)


def _places(table: Table, reading: TableReading, champs: Mapping[str, dict[str, Any]],
            cup_winners: Mapping[str, int], relegated: frozenset[int] = frozenset()) -> list[dict[str, Any]]:
    """``relegated``: the clubs another table of the season sends down for certain. A cup winner that is one of them, or is no club of this
    table, is a case the regulation settles in a paragraph (Copa Colombia, art. 18): the allocation stops there."""
    order = reading.order()
    shared = {int(r["team"]): bool(r["shared_with"]) for r in reading.rows}
    placed: set[int] = set()
    out: list[dict[str, Any]] = []
    certain = reading.complete
    stop: str | None = None
    for comp in table.places:
        for s in comp.slots:
            entry: dict[str, Any] = {"competition": comp.competition, "article": comp.article, "slot": s.slot,
                                     "source": s.source, "team": None}
            if stop is not None:
                out.append({**entry, "state": "no_calculado", "reason": stop})
                continue
            team: int | None
            if s.source in ("champion", "cup_winner"):
                assert s.of is not None
                team = champs.get(s.of, {}).get("team") if s.source == "champion" else cup_winners.get(s.of)
                if team is None:
                    certain = False
                    out.append({**entry, "of": s.of, "state": "pendiente",
                                "reason": f"{'the champion of' if s.source == 'champion' else 'the winner of'} {s.of} is not known"})
                    continue
                if team in placed or (s.source == "cup_winner" and (team not in order or team in relegated)):
                    why = "already has a place" if team in placed else "won the cup and does not play the next season in this division"
                    stop = f"{team} {why}: the regulation settles it in a paragraph that is not coded (parrafo_sin_codificar)"
                    out.append({**entry, "of": s.of, "team": team, "state": "no_calculado", "reason": stop})
                    continue
                placed.add(team)
                out.append({**entry, "of": s.of, "team": team, "state": "calculado"})
                continue
            team = next((t for t in order if t not in placed), None)
            if team is None:
                out.append({**entry, "state": "no_calculado", "reason": "no team left in the table"})
                continue
            placed.add(team)
            ok = certain and not shared.get(team, False)
            out.append({**entry, "team": team, "position": order.index(team) + 1,
                        "state": "calculado" if ok else "provisional",
                        "reason": None if ok else ("the table is not complete or an earlier place is pending"
                                                   if not certain else "the team shares its place (tie open)")})
    return out


def _settled(table: Table, reading: TableReading) -> list[dict[str, Any]]:
    """IA-508: the zones of a table whose places are all known. The rules mark a zone ``conditional`` because who takes it hangs on a champion
    or on a cup (Colombia: «1 to 8»); once every match is decided and every place has its club, the zone is the places themselves - the
    clubs that hold them, wherever they stand - and nothing of it is open. Until then the zones stay as they were."""
    if not reading.complete or not reading.places or any(p["state"] != "calculado" for p in reading.places):
        return reading.zones
    at = {int(r["team"]): int(r["position"]) for r in reading.rows}
    if any(p["team"] not in at for p in reading.places):
        return reading.zones
    kinds = {c.kind for c in table.places}
    given = []
    for c in table.places:
        teams = sorted((int(p["team"]) for p in reading.places if p["competition"] == c.competition), key=at.__getitem__)
        given.append({"kind": c.kind, "target": c.competition, "positions": [at[t] for t in teams], "teams": teams, "state": "definitivo",
                      "note": None})
    return [*given, *(z for z in reading.zones if z["state"] != "condicional" or z["kind"] not in kinds)]


@dataclass(frozen=True, slots=True)
class Reading:
    league_id: int
    season: int
    rules_version: int
    tables: tuple[TableReading, ...]
    phases: tuple[TableReading, ...]
    champions: dict[str, dict[str, Any]]
    decisions: Applied
    version: str = VERSION

    def table(self, key: str) -> TableReading:
        return next(t for t in (*self.tables, *self.phases) if t.key == key)

    def as_json(self) -> dict[str, Any]:
        return {"version": self.version, "league_id": self.league_id, "season": self.season,
                "rules_version": self.rules_version, "champions": self.champions,
                "tables": [t.as_json() for t in self.tables], "phases": [t.as_json() for t in self.phases],
                "decisions": {"applied": list(self.decisions.applied), "adjustments": list(self.decisions.adjustments),
                              "sin_verificar": self.decisions.unverified},
                "problems": list(self.decisions.problems)}


def compute(rules: CompetitionRules, season: int, matches: Sequence[Match], *,
            decisions: Mapping[int, Decisions] | None = None, cup_winners: Mapping[str, int] | None = None,
            compositions: Mapping[str, Iterable[int]] | None = None) -> Reading:
    """Every table of the rules file (``tables``) and every phase of ``season`` that is ranked - a league, a league phase, each group of a
    group phase (IA-492) - from ``matches`` (the season's and, for an average, the earlier seasons it names) with the decisions
    applied. ``cup_winners``: the winner of another competition a place names (``Copa BetPlay DIMAYOR 2026``), when known.
    ``compositions``: who is in each group, by the provider's tables (``groups_of``); a phase whose groups cannot be told gives none."""
    if season not in rules.seasons:
        raise ValueError(f"the rules of league {rules.league_id} version {rules.version} do not cover season {season}")
    applied = apply_decisions(matches, decisions or {})
    ms = applied.matches
    champs = champions(rules, season, ms)
    phases: list[TableReading] = []
    season_adjustments = () if decisions is None or season not in decisions else decisions[season].adjustments
    keys = {f"{t.key}.{p.key}" for t, p in rules.phases()}
    used: list[dict[str, Any]] = []
    problems = list(applied.problems)
    for a in season_adjustments:
        if a.phase not in keys:
            problems.append(f"adjustment {season}/{a.team} ({a.points:+d}): the rules have no phase {a.phase}: not applied")
    adjusted: dict[str, dict[int, int]] = {}
    before: tuple[str, TableReading] | None = None
    """The phase computed last and its tournament: what ``prior_phase_rank`` reads in the next phase of the same tournament, unless that one
    says which phase it carries."""
    for t, p in rules.phases():
        if p.ranking is None:
            continue
        own = _of_phase(p, ms, season)
        if not own:
            continue
        carried = t.carried(p)
        past = [m for q in carried for m in _of_phase(q, ms, season)]
        """IA-492: the matches of the regular season a championship or relegation group is ranked on too (``Phase.carries``)."""
        complete = phase_complete(p, own) and all(phase_complete(q, _of_phase(q, ms, season)) for q in carried)
        teams = sorted({x for m in own for x in (m.home, m.away)})
        external: dict[str, Mapping[int, float]] | None = None
        prior = (next((x for x in phases if x.key == f"{t.key}.{carried[0].key}"), None) if carried
                 else before[1] if before is not None and before[0] == t.key else None)
        if prior is not None and _uses_prior(p.ranking):
            external = {"prior_phase_rank": prior_places(prior)}
        if prior is not None and p.format == "groups" and p.groups is not None and _uses(p.ranking, "seed_priority"):
            external = {**(external or {}), "seed_priority": seeds(prior_places(prior), p.groups)}
        adjust: dict[int, int] = {}
        mine = [a for a in season_adjustments if a.phase == f"{t.key}.{p.key}"]
        for a in mine:
            if a.team not in teams:
                problems.append(f"adjustment {season}/{a.team} ({a.points:+d}): the club plays no match of {a.phase}: not applied")
                continue
            adjust[a.team] = adjust.get(a.team, 0) + a.points
            used.append({"season": season, "team": a.team, "points": a.points, "phase": a.phase, "decided_on": a.decided_on.isoformat(),
                         "source": a.source, "verified": a.verified})
        adjusted[f"{t.key}.{p.key}"] = adjust
        adjust = dict(adjust)
        brought: dict[int, int] = {}
        """The sanctions of the phases carried: they go with the club into its group."""
        for q in carried:
            for club, n in adjusted.get(f"{t.key}.{q.key}", {}).items():
                brought[club] = brought.get(club, 0) + n
        earlier = [m.result() for m in past if m.counts]
        whole = [*past, *own]
        """The matches whose goals the table counts."""
        if p.halved is None:
            for club, n in brought.items():
                adjust[club] = adjust.get(club, 0) + n
        else:  # IA-500: the points before the split count half, their goals only where the regulation keeps them
            start, exact = rk.halved(earlier, rules.points, teams, odd=p.halved.odd, adjustments={c: n for c, n in brought.items() if c in teams})
            if p.halved.matches:
                raw = rk.rows_of(earlier, rules.points, teams=teams)
                start = {club: n - raw[club].points for club, n in start.items()}
            else:
                whole = list(own)
            for club, n in start.items():
                adjust[club] = adjust.get(club, 0) + n
            external = {**(external or {}), "exact_points": exact}
        results = [m.result() for m in whole if m.counts]
        scopes = {"earlier": earlier, "own": [m.result() for m in own if m.counts]} if carried else None
        sanctioned = {"earlier": brought} if brought else None
        legs = _legs(p, carried) if p.halved is None or p.halved.matches else p.legs_between_pair
        if p.format == "groups":
            for label, members in groups_of(p, own, compositions).items():
                ranked = rk.rank(results, p.ranking, points=rules.points, members=members, complete=complete, legs=legs,
                                 zones=p.zones, size=len(members), adjustments={a: n for a, n in adjust.items() if a in members} or None,
                                 external=external, scopes=scopes, scope_adjustments=sanctioned)
                rows = [_row_json(pl.position, pl.row, pl) for pl in ranked.places]
                mine_only = [m for m in whole if m.home in members or m.away in members]
                phases.append(TableReading(f"{t.key}.{p.key}:{label}", f"{t.name} · {p.name} · {label}", "group", complete, rows,
                                           _zone_states(p.zones, rows, complete), pending=_count_pending(mine_only),
                                           unverified_decisions=_unverified(mine_only), fixtures=frozenset(m.fixture for m in mine_only)))
            continue
        ranked = rk.rank(results, p.ranking, points=rules.points, teams=teams, complete=complete, legs=legs, zones=p.zones, size=p.teams,
                         adjustments={a: n for a, n in adjust.items() if a in teams} or None, external=external,
                         members=teams if carried else None, scopes=scopes, scope_adjustments=sanctioned)
        rows = [_row_json(pl.position, pl.row, pl) for pl in ranked.places]
        counted = own if not carried else [m for m in whole if m.home in teams or m.away in teams]
        phases.append(TableReading(f"{t.key}.{p.key}", f"{t.name} · {p.name}", "phase", complete, rows,
                                   _zone_states(p.zones, rows, complete), pending=_count_pending(counted),
                                   unverified_decisions=_unverified(counted), fixtures=frozenset(m.fixture for m in counted)))
        before = (t.key, phases[-1])
    by_phase = {x.key: x for x in phases}
    tables: list[TableReading] = []
    for table in rules.tables:
        if table.kind == "average" and table.seasons > 1 and not table.past:
            problems.append(f"table {table.key}: an average over {table.seasons} seasons whose rules do not list the earlier ones: not computed")
            continue
        if table.kind == "average":
            reading = _average(rules, table, season, ms)
        else:
            first = by_phase.get(table.counts[0]) if _uses_prior(table.ranking) else None
            reading = _aggregate(rules, table, season, ms, None if first is None else {"prior_phase_rank": prior_places(first)}, adjusted)
            if table.within:
                _hold_places(table, reading, phases)
        tables.append(reading)
    relegated = frozenset(int(t) for x in tables for z in x.zones if z["kind"] == "relegation" and z["state"] == "definitivo" for t in z["teams"])
    for reading in tables:
        table = rules.table(reading.key)
        if table.places:
            reading.places = _places(table, reading, champs, cup_winners or {}, relegated)
            reading.zones = _settled(table, reading)
    _titles(rules, champs, (*tables, *phases))
    if used or problems != list(applied.problems):
        applied = replace(applied, adjustments=tuple(used), problems=tuple(problems))
    return Reading(rules.league_id, season, rules.version, tuple(tables), tuple(phases), champs, applied)
