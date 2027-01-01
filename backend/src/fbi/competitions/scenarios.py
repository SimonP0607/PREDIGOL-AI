"""What each team of a competition is still playing for (plan 2026, AD-B02, ``scenarios-v2``), in SHADOW: the objectives its regulation
gives (title, next phase, play-off, continental places, promotion, avoiding relegation...), what is MATHEMATICALLY decided - proved
exactly from the table, the matches left and the points system - and, for the rest, how likely each objective is when the matches left
are played out with our goal model.

WHY
---
``stakes-v5`` (``fbi.ai.context.stakes``) reads the provider's description of a row: it does not know the regulation, treats a row
without a description as no zone, reads only the table of the match's phase and knows nothing of the other matches. It wrote "there is
nothing at stake" of teams one point from a play-off place with a match left (Doc 1: 4 of 5 cases checked were false, and the sentence
was in 82 of 432 chronicles). ``scenarios-v1`` (``fbi.intel.scenarios``) does what THIS match alone does to the table and keeps every
other team on its points. Neither can say "decided"; this module can, and only when it is proved.

WHAT IS PROVED, AND HOW
-----------------------
Each objective is "finish within the first N places of this table" (a title is N = 1; avoiding the last three of twenty is N = 17).
For a team T:

* SECURED when, in T's worst case - T loses every match it has left - fewer than N other teams can end with AS MANY points or more.
* LOST when, in T's best case - T wins every match it has left - at least N other teams end with MORE points.

Ties on points always go against the claim (a secured place counts every team level with T as above it; a lost place counts only those
strictly above), so no tie-breaker - goal difference, head-to-head, fair play, lots - is ever needed for a claim to hold: whatever the
regulation's criteria and however the goals fall, a proved claim stays true. The "how many other teams can" is a maximum (or a minimum)
over the results of the matches left: a match between two teams that both matter is enumerated exactly (home win, draw, away win) after
removing the teams the result cannot change; with more than ``ENUM_LIMIT`` such matches the engine falls back to a bound that is looser
and still safe (every contested match given to both sides, or to neither). A team with fewer matches on the calendar than its phase
says (a match not scheduled yet) gets the missing ones as matches it can win or lose against anybody. Point deductions are given as
``adjustments``. When the provider's table and the results disagree on a team's points, both versions are certified and a claim is made
only when both prove it.

A zone the regulation marks ``conditional`` (a continental place that depends on a cup winner) is positioned but NEVER decided. A table
the engine cannot compute (an average over several seasons, a table that adds knock-out rounds) or a group phase whose groups cannot be
identified is reported as such, with no objective asserted. A competition without a coded regulation (``fbi.competitions.rules``) has
status ``reglamento_no_codificado`` and no objective at all.

``SIN_OBJETIVO_DEMOSTRADO`` - the only fact that authorises "nothing is at stake for this team" (AD-F01) - is emitted for a team when
every objective of every table it is in is decided and proved, no zone it could reach is conditional, no table of the competition is
left uncomputed and the regulation has no gap on formats, places, promotion, relegation or play-offs. A language model never writes it.

WHAT IS SIMULATED
-----------------
With a score distribution for every match left (``fbi.competitions.scenario_store``: our Dixon-Coles model, refitted with the spec in
force, the same arithmetic as the real-time forecast), ``sims`` seasons are played out with a fixed seed, every final table ranked with
the regulation's own tie-breakers (``fbi.competitions.ranking``; a tie the results cannot settle - lots, fair play - is drawn at random
with the same seed), and each objective gets the share of seasons in which it is met. A proved claim must be 0 or 1 there: if it is not,
the claim is withdrawn and the reading says so (``contradicciones``). The probability is never a claim of its own: an objective at
0.999 that is not proved is "abierto".

Pure and deterministic: fixtures, rules and distributions in, a reading out. No database, no clock, no model, no network.
"""

from __future__ import annotations

import itertools
import zlib
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final, Literal

import numpy as np
from numpy.typing import NDArray

from fbi.competitions import ranking as rk
from fbi.competitions.rules import (
    Answer,
    Coded,
    CompetitionRules,
    Halved,
    Phase,
    Points,
    Ranking,
    Table,
    Tournament,
    Zone,
)
from fbi.competitions.season_strengths import Goals
from fbi.competitions.season_tables import groups_of

VERSION: Final = "scenarios-v2"
FACT_NO_OBJECTIVE: Final = "SIN_OBJETIVO_DEMOSTRADO"
NOT_CODED: Final = "reglamento_no_codificado"

DEFAULT_SIMS: Final = 4000
DEFAULT_SEED: Final = 20261116
ENUM_LIMIT: Final = 10
"""Contested matches enumerated exactly (3 ** 10 = 59,049 outcomes); with more, the safe bound."""
MAX_RIVALS: Final = 8
PAIR: Final = 10_000_000
"""What makes one number of two clubs (``off_calendar``): more than any club's."""

FAVOURABLE: Final = frozenset({"champion", "next_phase", "playoff_place", "continental", "promotion", "title_playoff"})
"""Zones a team wants to finish in: the objective is to finish within the zone's last place."""
UNFAVOURABLE: Final = frozenset({"relegation", "relegation_playoff", "eliminated"})
"""Zones a team wants to avoid: the objective is to finish above the zone's first place."""
BLOCKING_GAPS: Final = frozenset({"format", "continental", "relegation", "promotion", "playoff", "table"})
"""Topics of a regulation's ``gaps`` that keep ``SIN_OBJETIVO_DEMOSTRADO`` from being proved: something may still be at stake there."""

OBJECTIVE_NAMES: Final[dict[str, str]] = {
    "champion": "titulo", "next_phase": "clasificacion", "playoff_place": "plaza_de_playoff", "continental": "plaza_continental",
    "promotion": "ascenso", "title_playoff": "desempate_por_el_titulo", "relegation": "evitar_descenso",
    "relegation_playoff": "evitar_promocion_de_descenso", "eliminated": "evitar_eliminacion",
}

State = Literal["conseguido", "descartado", "abierto"]
Outcome = Literal["home", "draw", "away"]
OUTCOMES: Final[tuple[Outcome, ...]] = ("home", "draw", "away")


@dataclass(frozen=True, slots=True)
class Fixture:
    """A match of the competition season as known at the moment asked: with its goals when a result was recorded by then, without them
    otherwise (scheduled, postponed, suspended: a match still to be played)."""

    id: int
    round: str | None
    home: int
    away: int
    home_goals: int | None = None
    away_goals: int | None = None

    @property
    def played(self) -> bool:
        return self.home_goals is not None and self.away_goals is not None


@dataclass(frozen=True, slots=True)
class ProviderRow:
    """A row of the provider's table (``core.standings``) at the newest snapshot taken by the moment asked."""

    team: int
    points: int
    played: int


# ── the tables of a competition season ───────────────────────────────────────────────────────────────────────────────────────────────


def _result(f: Fixture) -> rk.Result:
    return rk.Result(f.home, f.away, int(f.home_goals or 0), int(f.away_goals or 0))


@dataclass(frozen=True, slots=True)
class TableSpec:
    key: str
    name: str
    kind: Literal["phase", "annual", "aggregate"]
    group: str | None
    members: tuple[int, ...]
    fixtures: tuple[Fixture, ...]
    """Every match counting for the members' rows (a conference table counts the inter-conference matches)."""
    ranking: Ranking
    zones: tuple[Zone, ...]
    legs: int | None
    matches_per_team: int | None
    provider: tuple[tuple[ProviderRow, ...], ...] = ()
    """The provider's tables of exactly these teams (two when an Apertura and a Clausura have the same clubs): the one that agrees
    with the results is the one compared."""
    carried: frozenset[int] = frozenset()
    """IA-492: the matches, among ``fixtures``, of the phases carried into this table (a championship group counts the regular season)."""
    phases: tuple[str, ...] = ()
    """The phases it adds up (``tournament.phase``): whose sanctions count in it."""
    halved: Halved | None = None
    """IA-500: its clubs start with half the points of ``before``, the phases of ``before_phases``."""
    before: tuple[Fixture, ...] = ()
    before_phases: tuple[str, ...] = ()
    start: Mapping[int, int] = field(default_factory=dict)
    """What the half adds to (or takes from) each member's points, the sanctions of ``before_phases`` counted (``_started``)."""
    exact: Mapping[int, float] = field(default_factory=dict)
    """What ``exact_points`` compares (``fbi.competitions.ranking.halved``)."""
    brought: Mapping[int, int] = field(default_factory=dict)
    """The sanctions of the phases before its own (``_started``): «the points of the regular season» are those of its table."""
    unlisted: tuple[Fixture, ...] = ()
    """IA-698: matches the league has drawn and the provider does not list yet (``fbi.competitions.drawn_calendar``), their numbers below zero:
    only to play the season out (``off_calendar``)."""

    @property
    def size(self) -> int:
        return len(self.members)

    @property
    def ranked(self) -> list[int] | None:
        """The teams to rank when the matches counted include some of teams outside the table (a conference, a group after the split)."""
        return list(self.members) if self.group is not None or self.carried else None

    @property
    def by_part(self) -> bool:
        """Whether a criterion is computed on the matches carried alone, or on the others alone."""
        chains = (self.ranking.tiebreakers, self.ranking.tiebreakers_if_two or (), self.ranking.in_progress or ())
        return bool(self.carried) and any(t.matches != "all" for chain in chains for t in chain)

    @property
    def external(self) -> dict[str, Mapping[int, float]] | None:
        return {"exact_points": self.exact} if self.exact else None

    @property
    def scope_adjustments(self) -> dict[str, Mapping[int, int]] | None:
        return {"earlier": self.brought} if self.brought else None

    def scopes(self, counted: Sequence[Fixture], results: Sequence[rk.Result]) -> dict[str, list[rk.Result]] | None:
        """The results of the phases carried and of the table's own (``counted``: the matches they are of, in the same order)."""
        if self.halved is not None and not self.halved.matches:  # the matches before the split are none of the table's
            return {"earlier": [_result(f) for f in self.before if f.played], "own": list(results)}
        if not self.by_part:
            return None
        return {"earlier": [r for f, r in zip(counted, results, strict=True) if f.id in self.carried],
                "own": [r for f, r in zip(counted, results, strict=True) if f.id not in self.carried]}


@dataclass(frozen=True, slots=True)
class Skipped:
    key: str
    name: str
    reason: str
    detail: str
    teams: tuple[int, ...] = ()
    blocking: bool = True
    """Whether it keeps ``SIN_OBJETIVO_DEMOSTRADO`` from being proved for ``teams`` (or for everybody when ``teams`` is empty)."""

    def as_json(self) -> dict[str, Any]:
        return {"key": self.key, "name": self.name, "reason": self.reason, "detail": self.detail, "blocking": self.blocking}


def _phase_groups(phase: Phase, mine: Sequence[Fixture], hint: Mapping[str, Sequence[ProviderRow]]) -> dict[str, tuple[int, ...]]:
    """Who is in each group of a phase: the provider's tables of the size the rules say that hold every club of the phase, else the clubs
    joined by the calendar (IA-492: ``fbi.competitions.season_tables.groups_of``). Empty when neither tells: nothing is guessed."""
    return groups_of(phase, mine, {label: [r.team for r in rows] for label, rows in hint.items()})


def _provider_rows(hint: Mapping[str, Sequence[ProviderRow]], members: Iterable[int], label: str | None
                   ) -> tuple[tuple[ProviderRow, ...], ...]:
    wanted = set(members)
    if label is not None:
        return (tuple(r for r in hint.get(label, ()) if r.team in wanted),)
    return tuple(tuple(rows) for _, rows in sorted(hint.items()) if {r.team for r in rows} == wanted)


def _carried(tournament: Tournament, phase: Phase, fixtures: Sequence[Fixture]) -> tuple[tuple[Fixture, ...], int | None, int | None]:
    """The matches of the earlier phases a table counts too (``Phase.carries``), and with them the matches per team and per pair."""
    before = tournament.carried(phase)
    past = tuple(f for f in fixtures if any(p.covers(f.round) for p in before))
    each, legs = [p.matches_per_team for p in (*before, phase)], [p.legs_between_pair for p in (*before, phase)]
    return (past, None if any(n is None for n in each) else sum(n for n in each if n is not None),
            None if any(n is None for n in legs) else sum(n for n in legs if n is not None))


def tables_of(rules: CompetitionRules, fixtures: Sequence[Fixture], *, provider: Mapping[str, Sequence[ProviderRow]] | None = None,
              unlisted: Sequence[Fixture] = ()) -> tuple[list[TableSpec], list[Skipped]]:
    """The tables of a competition season that decide something (they have zones) and have matches on the calendar, and those that
    cannot be computed, with the reason. ``provider``: the provider's tables by label (group membership and the check of the points).
    ``unlisted`` (IA-698): the matches the league has drawn and the provider does not list yet."""
    hint = provider or {}
    specs: list[TableSpec] = []
    skipped: list[Skipped] = []
    phase_fixtures: dict[str, list[Fixture]] = {}
    for tournament, phase in rules.phases():
        ref = f"{tournament.key}.{phase.key}"
        mine = [f for f in fixtures if phase.covers(f.round)]
        phase_fixtures[ref] = mine
        if phase.format == "knockout" or phase.ranking is None or not phase.zones or not mine:
            continue
        members = {t for f in mine for t in (f.home, f.away)}
        name = f"{tournament.name} · {phase.name}"
        if rules.points.shootout:
            skipped.append(Skipped(ref, name, "punto_de_penaltis_no_soportado",
                                   "The winner of the penalties after a level match takes one more point: not computed in scenarios-v2.",
                                   tuple(sorted(members))))
            continue
        past, per_team, legs = _carried(tournament, phase, fixtures)
        carried, refs = frozenset(f.id for f in past), (*(f"{tournament.key}.{p.key}" for p in tournament.carried(phase)), ref)
        half: dict[str, Any] = {}
        if phase.halved is not None:  # IA-500
            if any(not f.played for f in past):
                skipped.append(Skipped(ref, name, "puntos_de_partida_abiertos",
                                       "Its clubs start with half the points of a phase that still has matches to play: not computed until "
                                       "they are played.", tuple(sorted(members))))
                continue
            half = {"halved": phase.halved, "before": past, "before_phases": refs[:-1]}
            refs = refs[-1:]
            if not phase.halved.matches:
                past, carried, per_team, legs = (), frozenset(), phase.matches_per_team, phase.legs_between_pair
        if phase.format == "groups":
            if any(not z.per_group for z in phase.zones):
                skipped.append(Skipped(ref, name, "zona_entre_grupos_no_soportada",
                                       "A zone ranks teams of different groups together (best thirds): not computed in scenarios-v2.",
                                       tuple(sorted(members))))
                continue
            groups = _phase_groups(phase, mine, hint)
            if not groups:
                skipped.append(Skipped(ref, name, "grupos_no_identificados",
                                       f"Neither the provider's tables nor the calendar give {phase.groups} groups of {phase.group_size} "
                                       f"of the {len(members)} teams of the phase: nothing is asserted.", tuple(sorted(members))))
                continue
            for label, teams in sorted(groups.items()):
                specs.append(TableSpec(f"{ref}:{label}", f"{name} · {label}", "phase", label, teams, tuple(
                    f for f in (*past, *mine) if f.home in teams or f.away in teams), phase.ranking, phase.zones, legs, per_team,
                    _provider_rows(hint, teams, label if label in hint else None), carried, refs, **half))
            continue
        if phase.teams is not None and len(members) != phase.teams:
            skipped.append(Skipped(ref, name, "equipos_distintos",
                                   f"The calendar holds {len(members)} teams and the regulation says {phase.teams}: not computed.",
                                   tuple(sorted(members))))
            continue
        teams = tuple(sorted(members))
        counted = tuple(mine) if not past else tuple(f for f in (*past, *mine) if f.home in members or f.away in members)
        specs.append(TableSpec(ref, name, "phase", None, teams, counted, phase.ranking, phase.zones, legs, per_team,
                               _provider_rows(hint, teams, None), carried, refs, unlisted=tuple(f for f in unlisted if phase.covers(f.round)), **half))
    for table in rules.tables:
        if not table.zones:
            continue
        refs_of: list[str] = []
        for want in table.counts:
            tk, _, pk = want.partition(".")
            refs_of.extend(r for r in phase_fixtures if r.startswith(f"{tk}.") and (pk == "*" or r == want))
        counted = tuple(f for r in refs_of for f in phase_fixtures[r])
        members = {t for f in counted for t in (f.home, f.away)}
        key = f"table.{table.key}"
        if table.kind == "average":
            skipped.append(Skipped(key, table.name, "tabla_promedio_no_calculada",
                                   f"An average over {table.seasons} seasons ({table.metric}) is not computed in scenarios-v2.",
                                   tuple(sorted(members))))
            continue
        formats = {rules.phase(r)[1].format for r in refs_of}
        if "knockout" in formats:
            skipped.append(Skipped(key, table.name, "tabla_con_eliminatorias",
                                   "The table adds the points of knock-out rounds, whose matches are not known in advance: not computed.",
                                   tuple(sorted(members))))
            continue
        if not counted:
            continue
        total, teams = _matches_each(rules, table, refs_of), tuple(sorted(members))
        first = frozenset(f.id for f in phase_fixtures[refs_of[0]])
        whole = TableSpec(key, table.name, table.kind, None, teams, counted, table.ranking, table.zones, None, total,
                          _provider_rows(hint, teams, None), first, tuple(refs_of))
        specs.extend(_by_group(rules, table, whole, phase_fixtures, hint) or [whole])
    return specs, skipped


def _matches_each(rules: CompetitionRules, table: Table, refs: Sequence[str]) -> int | None:
    """How many matches each club of an aggregate table plays: a club plays in one of the groups of ``within``, so these count once - and
    only when they are as many in each."""
    held = [rules.phase(r)[1].matches_per_team for r in refs if r in table.within]
    rest = [rules.phase(r)[1].matches_per_team for r in refs if r not in table.within]
    if any(n is None for n in (*held, *rest)) or len(set(held)) > 1:
        return None
    return sum(n for n in (*rest, *held[:1]) if n is not None)


def _by_group(rules: CompetitionRules, table: Table, whole: TableSpec, phase_fixtures: Mapping[str, Sequence[Fixture]],
              hint: Mapping[str, Sequence[ProviderRow]]) -> list[TableSpec]:
    """IA-492: the final table of a league that has split, one table per group with the places the group holds (``Table.within``): a club of
    the second group cannot end above one of the first, whatever their points. Empty while the groups are not known."""
    groups: list[tuple[str, tuple[int, ...], int | None]] = []
    for ref in table.within:
        _tournament, phase = rules.phase(ref)
        mine = phase_fixtures.get(ref, ())
        found = (_phase_groups(phase, mine, hint) if phase.format == "groups" else
                 {phase.name: tuple(sorted({t for f in mine for t in (f.home, f.away)}))} if mine else {})
        if not found or (phase.format != "groups" and phase.teams is not None and len(next(iter(found.values()))) != phase.teams):
            return []
        before = [rules.phase(r)[1].matches_per_team for r in whole.phases if r not in table.within]
        each = [*before, phase.matches_per_team]
        total = None if any(n is None for n in each) else sum(n for n in each if n is not None)
        groups.extend((label, teams, total) for label, teams in found.items())
    if len(groups) < 2:
        return []
    first = rules.phase(whole.phases[0])[1]
    regular = [_result(f) for f in phase_fixtures[whole.phases[0]] if f.played]
    assert first.ranking is not None
    order = {t: i for i, t in enumerate(rk.rank(regular, first.ranking, points=rules.points, teams=whole.members, complete=True).order())}
    inside = {t for _label, teams, _n in groups for t in teams}
    rest = tuple(t for t in whole.members if t not in inside)
    blocks = sorted([*((label, teams, n) for label, teams, n in groups), *([("", rest, None)] if rest else [])],
                    key=lambda b: min(order[t] for t in b[1]))
    out: list[TableSpec] = []
    ahead = 0
    for label, teams, n in blocks:
        zones = [z.model_copy(update={"from_": min(at) - ahead, "to": max(at) - ahead, "last": None}) for z in table.zones
                 if (at := [p for p in z.positions(whole.size) if ahead < p <= ahead + len(teams)])]
        if label and zones:
            out.append(TableSpec(f"{whole.key}:{label}", f"{whole.name} · {label}", whole.kind, label, teams,
                                 tuple(f for f in whole.fixtures if f.home in teams or f.away in teams), whole.ranking, tuple(zones), None, n,
                                 _provider_rows(hint, teams, None), whole.carried, whole.phases))
        ahead += len(teams)
    return out


# ── certification: points only, ties against the claim ───────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Board:
    """The points of a table now and the matches left, as the certification sees them."""

    points: Mapping[int, int]
    members: tuple[int, ...]
    pending: tuple[tuple[int, int], ...]
    """(home, away) of every match left that counts for a member (the other side may be outside the table)."""
    phantom: Mapping[int, int]
    """Matches a member still has to play that are not on the calendar yet."""
    scheme: Points

    def left(self, team: int) -> int:
        return sum(1 for h, a in self.pending if team in (h, a)) + self.phantom.get(team, 0)

    def max_points(self, team: int) -> int:
        return self.points[team] + self.scheme.win * self.left(team)

    def min_points(self, team: int) -> int:
        return self.points[team] + self.scheme.loss * self.left(team)

    def fixed(self, home: int, away: int, outcome: Outcome) -> Board:
        """The board once the match ``home`` v ``away`` (one of those left) ends with ``outcome``."""
        pending = list(self.pending)
        pending.remove((home, away))
        pts = dict(self.points)
        w, d, lo = self.scheme.win, self.scheme.draw, self.scheme.loss
        gain = {"home": (w, lo), "draw": (d, d), "away": (lo, w)}[outcome]
        for team, g in ((home, gain[0]), (away, gain[1])):
            if team in pts:
                pts[team] += g
        return Board(pts, self.members, tuple(pending), self.phantom, self.scheme)


def _split(board: Board, team: int, *, worst: bool) -> tuple[dict[int, int], list[tuple[int, int]]]:
    """The other members' points once every match left that is not between two of them is given its side (to the member in the worst
    case for ``team``, against it in the best case), and the matches left between two of them."""
    pts = {u: board.points[u] for u in board.members if u != team}
    s = board.scheme
    for u in pts:
        pts[u] += (s.win if worst else s.loss) * board.phantom.get(u, 0)
    between: list[tuple[int, int]] = []
    for h, a in board.pending:
        if team in (h, a):
            other = a if h == team else h
            if other in pts:
                pts[other] += s.win if worst else s.loss
            continue
        if h in pts and a in pts:
            between.append((h, a))
        elif h in pts:
            pts[h] += s.win if worst else s.loss
        elif a in pts:
            pts[a] += s.win if worst else s.loss
    return pts, between


def _results(scheme: Points) -> tuple[tuple[int, int], ...]:
    return (scheme.win, scheme.loss), (scheme.draw, scheme.draw), (scheme.loss, scheme.win)


def rivals_level_or_above(board: Board, team: int, target: int) -> tuple[int, bool]:
    """The most other members that can end with ``target`` points or more, when ``team``'s own matches left go to its opponents.
    Second value: whether it was enumerated exactly (False: the safe upper bound)."""
    pts, between = _split(board, team, worst=True)
    s = board.scheme
    sure: set[int] = set()
    out: set[int] = set()
    changed = True
    while changed:
        changed = False
        degree: dict[int, int] = {}
        for h, a in between:
            degree[h] = degree.get(h, 0) + 1
            degree[a] = degree.get(a, 0) + 1
        for u, p in pts.items():
            if u in sure or u in out:
                continue
            if p >= target:
                sure.add(u)
                changed = True
            elif p + s.win * degree.get(u, 0) < target:
                out.add(u)
                changed = True
        keep: list[tuple[int, int]] = []
        for h, a in between:
            done_h, done_a = h in sure or h in out, a in sure or a in out
            if done_h and done_a:
                continue
            if done_h:
                pts[a] += s.win
            elif done_a:
                pts[h] += s.win
            else:
                keep.append((h, a))
                continue
            changed = True
        between = keep
    if not between:
        return len(sure), True
    if len(between) > ENUM_LIMIT:
        open_teams = {t for m in between for t in m}
        return len(sure) + len(open_teams), False
    teams = sorted({t for m in between for t in m})
    best = 0
    for combo in itertools.product(_results(s), repeat=len(between)):
        final = {u: pts[u] for u in teams}
        for (h, a), (gh, ga) in zip(between, combo, strict=True):
            final[h] += gh
            final[a] += ga
        best = max(best, sum(1 for u in teams if final[u] >= target))
    return len(sure) + best, True


def rivals_above(board: Board, team: int, target: int) -> tuple[int, bool]:
    """The fewest other members that must end with MORE than ``target`` points, when ``team`` wins every match it has left.
    Second value: whether it was enumerated exactly (False: the safe lower bound)."""
    pts, between = _split(board, team, worst=False)
    s = board.scheme
    above: set[int] = set()
    never: set[int] = set()
    changed = True
    while changed:
        changed = False
        degree: dict[int, int] = {}
        for h, a in between:
            degree[h] = degree.get(h, 0) + 1
            degree[a] = degree.get(a, 0) + 1
        for u, p in pts.items():
            if u in above or u in never:
                continue
            if p > target:
                above.add(u)
                changed = True
            elif p + s.win * degree.get(u, 0) <= target:
                never.add(u)
                changed = True
        keep: list[tuple[int, int]] = []
        for h, a in between:
            done_h, done_a = h in above or h in never, a in above or a in never
            if done_h and done_a:
                continue
            if done_h:  # the decided side takes the match: the other one gets the fewest points
                pts[h] += s.win
                pts[a] += s.loss
            elif done_a:
                pts[a] += s.win
                pts[h] += s.loss
            else:
                keep.append((h, a))
                continue
            changed = True
        between = keep
    if not between:
        return len(above), True
    if len(between) > ENUM_LIMIT:
        return len(above), False
    teams = sorted({t for m in between for t in m})
    least = len(teams)
    for combo in itertools.product(_results(s), repeat=len(between)):
        final = {u: pts[u] for u in teams}
        for (h, a), (gh, ga) in zip(between, combo, strict=True):
            final[h] += gh
            final[a] += ga
        least = min(least, sum(1 for u in teams if final[u] > target))
    return len(above) + least, True


@dataclass(frozen=True, slots=True)
class Certificate:
    state: State
    exact: bool
    """False when a bound was used instead of the exact enumeration (the state is still safe; an "abierto" may be a decided one)."""


def certify(board: Board, team: int, n: int) -> Certificate:
    """Whether ``team`` is sure to finish within the first ``n`` places of the table (``conseguido``), sure not to (``descartado``), or
    neither (``abierto``). Ties on points always count against the claim."""
    if n <= 0:
        return Certificate("descartado", True)
    if n >= len(board.members):
        return Certificate("conseguido", True)
    level, exact_up = rivals_level_or_above(board, team, board.min_points(team))
    if level <= n - 1:
        return Certificate("conseguido", exact_up)
    above, exact_down = rivals_above(board, team, board.max_points(team))
    if above >= n:
        return Certificate("descartado", exact_down)
    return Certificate("abierto", exact_up and exact_down)


def points_that_secure(board: Board, team: int, n: int) -> int | None:
    """The fewest final points with which ``team`` is sure to finish within the first ``n`` places whatever the others do (its own
    matches left are given to its opponents, so the number is safe, possibly above the least one); None when even winning every match
    left is not enough on its own."""
    if n >= len(board.members):
        return board.points[team]
    lo, hi = board.points[team], board.max_points(team)
    if rivals_level_or_above(board, team, hi)[0] > n - 1:
        return None
    while lo < hi:  # the count can only fall as the target rises: the least target that works, by bisection
        mid = (lo + hi) // 2
        if rivals_level_or_above(board, team, mid)[0] <= n - 1:
            hi = mid
        else:
            lo = mid + 1
    while rivals_level_or_above(board, team, lo)[0] > n - 1:  # never taken with an exact count; kept so the answer is always safe
        lo += 1
    return lo


def contested(board: Board, team: int) -> list[int]:
    """The other members whose range of final points overlaps ``team``'s: the results that can still move it against them."""
    lo, hi = board.min_points(team), board.max_points(team)
    return sorted((u for u in board.members if u != team and board.min_points(u) <= hi and board.max_points(u) >= lo),
                  key=lambda u: (-board.points[u], u))


Hands = Literal["de_si_mismo", "de_otros"]


def in_own_hands(board: Board, team: int, n: int) -> Hands | None:
    """IA-517: whether finishing within the first ``n`` places is in ``team``'s own hands - PROVED one way or the other, or None.

    * ``de_si_mismo``: once ``team`` has won every match it has left, no result of the other matches leaves ``n`` other teams level
      with it on points or above. Ties go against the claim, as in ``certify``: no tie-breaker is needed for it to hold.
    * ``de_otros``: once it has won them all, SOME result of the other matches leaves at least ``n`` other teams with strictly more
      points. That is a real outcome (the count is enumerated, never the bound, and no team has a match that is not on the calendar),
      so winning everything is not enough on its own: the team also needs somebody else to drop points.
    * None: neither is proved - winning everything can leave it level on points with another team for the place (the regulation's
      criteria would decide, and they are not read here), a bound was used, or a match is missing from the calendar.

    A team with no match left has nothing in its hands: None (what is decided is ``certify``'s to say)."""
    mine = [(h, a) for h, a in board.pending if team in (h, a)]
    if not mine and not board.phantom.get(team, 0):
        return None
    won = board
    for h, a in mine:
        won = won.fixed(h, a, "home" if h == team else "away")
    if board.phantom.get(team, 0):  # matches not on the calendar yet: won too, against whoever they are played
        won = Board({**won.points, team: won.points[team] + board.scheme.win * board.phantom[team]}, won.members, won.pending,
                    {t: k for t, k in won.phantom.items() if t != team}, won.scheme)
    reach = won.points[team]
    if n >= len(board.members):
        return "de_si_mismo"
    if n <= 0:
        return None
    if rivals_level_or_above(won, team, reach)[0] <= n - 1:
        return "de_si_mismo"
    above, exact = rivals_level_or_above(won, team, reach + 1)
    if exact and above >= n and not any(won.phantom.values()):
        return "de_otros"
    return None


Fate = Literal["dentro", "fuera", "igualado"]
SWING_LIMIT: Final = 5
"""The other matches left that can still move a team across the line of an objective, at most, for the one that settles it to be looked
for: every result of them is counted one by one, 3 ** 5 at most."""


def settled_by_one_match(board: Board, team: int, n: int) -> tuple[tuple[int, int], dict[str, Fate]] | None:
    """IA-518: for a ``team`` with NO match left on ``board``, THE ONE OTHER MATCH THAT SETTLES whether it ends within the first ``n``
    places - whatever every other match left gives - with what each of its results (``OUTCOMES``) makes of it. None when no single
    match does: nothing left can change it, two or more matches have a say, there are too many to count, or a match is missing from
    the calendar.

    The team's points are final. Another member can still end level with it or above only if it has a match left and its points now
    are not above the team's and its most are not below (``swing``): the matches of those are the only ones that count, and every
    result of them is played out. With all of them given a result the points that matter are final too: ``dentro`` when fewer than
    ``n`` other members end level with the team or above (no criterion for level clubs can take the place from it), ``fuera`` when at
    least ``n`` end strictly above, ``igualado`` when the place is between clubs level on points and the regulation's criteria decide,
    which are not read here. A match settles it when each of its results gives one and the same of those three whatever the rest give,
    and not the same for the three - and then no other match can: it would have to give one answer while this one changes it."""
    if board.left(team) or any(board.phantom.values()) or not 0 < n < len(board.members):
        return None
    mine = board.points[team]
    swing = {u for u in board.members if u != team and board.left(u) and board.points[u] <= mine <= board.max_points(u)}
    live = [m for m in board.pending if m[0] in swing or m[1] in swing]
    if not live or len(live) > SWING_LIMIT or len(set(live)) != len(live):
        return None
    s = board.scheme
    gains: dict[str, tuple[int, int]] = {"home": (s.win, s.loss), "draw": (s.draw, s.draw), "away": (s.loss, s.win)}
    base = {u: board.points[u] for u in board.members if u != team}
    fates: dict[tuple[str, ...], Fate] = {}
    for combo in itertools.product(OUTCOMES, repeat=len(live)):
        final = dict(base)
        for (h, a), outcome in zip(live, combo, strict=True):
            for u, gain in ((h, gains[outcome][0]), (a, gains[outcome][1])):
                if u in final:
                    final[u] += gain
        level = sum(1 for p in final.values() if p >= mine)
        above = sum(1 for p in final.values() if p > mine)
        fates[combo] = "dentro" if level <= n - 1 else "fuera" if above >= n else "igualado"
    found: list[tuple[tuple[int, int], dict[str, Fate]]] = []
    for k, match in enumerate(live):
        by = {o: {fate for combo, fate in fates.items() if combo[k] == o} for o in OUTCOMES}
        if all(len(v) == 1 for v in by.values()) and len({next(iter(v)) for v in by.values()}) > 1:
            found.append((match, {o: next(iter(by[o])) for o in OUTCOMES}))
    return found[0] if len(found) == 1 else None


def with_one_other_match(boards: Sequence[Board], match: tuple[int, int], team: int, n: int
                         ) -> dict[str, tuple[tuple[int, int], dict[str, Fate]] | None] | None:
    """IA-518: A TEAM'S LAST MATCH AND THE ONE OTHER THAT DECIDES WITH IT - the owner's «necesitan combinar su resultado con lo que
    ocurra en el otro partido del grupo». For each result of ``match`` for ``team`` (``victoria``, ``empate``, ``derrota``), the one
    other match left that then settles whether it ends within the first ``n`` places, with what each of its results gives
    (``settled_by_one_match``) - or None for that result. None altogether unless ``match`` is the only one ``team`` has left and some
    result of it has such a match; a result is None too when the versions of the points (ours, the provider's where they differ) do not
    say the same."""
    home, away = match
    if team not in match:
        return None
    out: dict[str, tuple[tuple[int, int], dict[str, Fate]] | None] = {}
    for outcome in OUTCOMES:
        rows = []
        for board in boards:
            if board.left(team) != 1 or match not in board.pending:
                return None
            rows.append(settled_by_one_match(board.fixed(home, away, outcome), team, n))
        out[_outcome_name("home" if team == home else "away", outcome)] = rows[0] if all(r == rows[0] for r in rows) else None
    return out if any(v is not None for v in out.values()) else None


Standing = Literal["detras", "igualado", "por_encima"]
RESULT_WORDS: Final = ("victoria", "empate", "derrota")
"""A result of a match for one of its sides, in the order they are told."""


@dataclass(frozen=True, slots=True)
class Rival:
    """IA-525: another member of the table whose order with a team that has no match left is still open, and what decides it."""

    team: int
    points: int
    left: int
    """The matches it has left in the table."""
    by_result: Mapping[str, Standing] | None
    """With ONE match left: where each of its results (``RESULT_WORDS``) leaves it - behind the team, level on points or above."""
    level_with: int | None
    """The points it would take from its matches left to end level (None: no results of them give exactly those)."""
    above_with: int | None
    """The fewest points from its matches left that put it above (None: it can end level at most)."""


@dataclass(frozen=True, slots=True)
class Needs:
    """IA-525: what a team with no match left needs of the others to end within the first ``n`` places: see ``needs_of_the_others``."""

    points: int
    behind: int
    not_above: int
    certain: bool
    rivals: tuple[Rival, ...]


def _gains(scheme: Points, matches: int) -> list[int]:
    """Every number of points a side can take from so many matches, fewest first."""
    sums = {0}
    for _ in range(matches):
        sums = {x + g for x in sums for g in (scheme.win, scheme.draw, scheme.loss)}
    return sorted(sums)


def needs_of_the_others(board: Board, team: int, n: int) -> Needs | None:
    """IA-525 (the owner, 23-dic-2026: the combinations of three matches or more, as a table): for a ``team`` with NO match left on
    ``board`` whose place is still open, WHAT IT NEEDS OF THE OTHERS to end within the first ``n`` places, however many matches have
    a say - counted, so that no list of combinations is needed: every one of them that serves is one where enough rivals end behind.

    ``rivals``: the members that can still end behind it or not. Every other one is already above it, level with it with no match
    left, or behind it for good. The team is in FOR SURE exactly when at least ``behind`` of the rivals end behind it, on points:
    then fewer than ``n`` others end level with it or above, and no criterion for level clubs can take the place from it. With at
    least ``not_above`` of them not above it (behind or level) and fewer than ``behind`` behind, clubs level on points share the
    place and the regulation's criteria decide, which are not read here. With fewer than ``not_above``, it is out.

    ``certain``: whether some results of the matches left do give it the place without those criteria (two rivals that play each
    other cannot both lose). None when the place is not open (``certify`` says it), a match is missing from the calendar, or whether
    it can be certain was not counted exactly."""
    if board.left(team) or any(board.phantom.values()) or not 0 < n < len(board.members):
        return None
    mine = board.points[team]
    above = level = 0
    rivals: list[Rival] = []
    for u in board.members:
        if u == team or board.max_points(u) < mine:
            continue
        if board.min_points(u) > mine:
            above += 1
            continue
        k = board.left(u)
        if not k:
            level += 1
            continue
        points, s = board.points[u], board.scheme
        short = mine - points  # the points it is short of the team's
        gains = _gains(s, k)
        by: dict[str, Standing] | None = None
        if k == 1:
            by = {word: "detras" if g < short else "igualado" if g == short else "por_encima"
                  for word, g in zip(RESULT_WORDS, (s.win, s.draw, s.loss), strict=True)}
        rivals.append(Rival(u, points, k, by, short if short in gains else None, next((g for g in gains if g > short), None)))
    behind, not_above = len(rivals) - (n - 1 - above - level), len(rivals) - (n - 1 - above)
    if behind <= 0 or not_above > len(rivals):
        return None  # in whatever they do, or out
    least, exact = rivals_above(board, team, mine - 1)
    if not exact:
        return None
    if rivals_above(board, team, mine)[0] >= n:
        return None  # out: two rivals that play each other cannot both stay below it
    rivals.sort(key=lambda r: (-r.points, r.left, r.team))
    return Needs(mine, behind, max(0, not_above), least <= n - 1, tuple(rivals))


def with_the_others(boards: Sequence[Board], match: tuple[int, int], team: int, n: int) -> dict[str, Needs | None] | None:
    """IA-525: A TEAM'S LAST MATCH AND EVERY OTHER THAT DECIDES WITH IT. For each result of ``match`` for ``team`` (``RESULT_WORDS``),
    what it then needs of the others to end within the first ``n`` places (``needs_of_the_others``), or None for a result that
    settles it on its own. None altogether unless ``match`` is the only one ``team`` has left and some result of it leaves the place
    to the others; a result is None too when the versions of the points (ours, the provider's where they differ) do not say the
    same."""
    home, away = match
    if team not in match:
        return None
    out: dict[str, Needs | None] = {}
    for outcome in OUTCOMES:
        rows = []
        for board in boards:
            if board.left(team) != 1 or match not in board.pending:
                return None
            rows.append(needs_of_the_others(board.fixed(home, away, outcome), team, n))
        out[_outcome_name("home" if team == home else "away", outcome)] = rows[0] if all(r == rows[0] for r in rows) else None
    return {w: out[w] for w in RESULT_WORDS} if any(v is not None for v in out.values()) else None


# ── the reading ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Objective:
    kind: str
    sense: Literal["lograr", "evitar"]
    within: int
    """The objective is to finish within the first ``within`` places."""
    places: tuple[int, int]
    target: str | None
    conditional: bool
    note: str | None

    @property
    def name(self) -> str:
        return OBJECTIVE_NAMES.get(self.kind, self.kind)


def objectives_of(spec: TableSpec) -> list[Objective]:
    """What there is to get or to avoid in a table. A zone nobody can miss is no objective (IA-496): in Bulgaria places 9 to 14 of 14 go on to
    the last group, and «finish within the first 14» was read as secured by every club of the league from the first day."""
    out: list[Objective] = []
    for z in spec.zones:
        pos = z.positions(spec.size)
        if not pos:
            continue
        favourable = z.kind in FAVOURABLE
        within = pos.stop - 1 if favourable else pos.start - 1
        if not 0 < within < spec.size:
            continue
        out.append(Objective(z.kind, "lograr" if favourable else "evitar", within, (pos.start, pos.stop - 1), z.target,
                             z.conditional, z.note))
    return out


def board_of(spec: TableSpec, points: Points, *, adjustments: Mapping[int, int] | None = None) -> tuple[Board, list[str]]:
    """The certification's board of a table, and what is wrong with its calendar (a team with more matches than its phase allows)."""
    members = set(spec.members)
    rows = rk.rows_of([_result(f) for f in spec.fixtures if f.played],
                      points, teams=spec.members, adjustments={t: d for t, d in (adjustments or {}).items() if t in members})
    pending = tuple((f.home, f.away) for f in spec.fixtures if not f.played)
    flags: list[str] = []
    phantom: dict[int, int] = {}
    if spec.matches_per_team is not None:
        for t in spec.members:
            on_calendar = rows[t].played + sum(1 for h, a in pending if t in (h, a))
            if on_calendar < spec.matches_per_team:
                phantom[t] = spec.matches_per_team - on_calendar
            elif on_calendar > spec.matches_per_team:
                flags.append(f"calendario_excede:{t}")
    return Board({t: rows[t].points for t in spec.members}, spec.members, pending, phantom, points), flags


def _provider_versions(spec: TableSpec, board: Board) -> tuple[list[Board], list[dict[str, Any]], bool]:
    """The boards to certify (ours, and the provider's points where they differ on the same matches played) and the differences.
    Third value: whether the provider's table was taken at another moment (played counts differ: it cannot be compared)."""
    played = {t: board.points[t] for t in board.members}
    differences: list[dict[str, Any]] = []
    lagging = False
    ours_played: dict[int, int] = dict.fromkeys(board.members, 0)
    for f in spec.fixtures:
        if f.played:
            for t in (f.home, f.away):
                if t in ours_played:
                    ours_played[t] += 1
    theirs = dict(played)
    candidates = [c for c in spec.provider if c]
    chosen: tuple[ProviderRow, ...] = max(candidates, key=lambda c: sum(
        1 for r in c if r.team in played and r.played == ours_played[r.team] and r.points == played[r.team])) if candidates else ()
    for r in chosen:
        if r.team not in played:
            continue
        if r.played != ours_played[r.team]:
            lagging = True
            continue
        if r.points != played[r.team]:
            differences.append({"team": r.team, "points_results": played[r.team], "points_provider": r.points,
                                "played": r.played})
            theirs[r.team] = r.points
    if not differences:
        return [board], differences, lagging
    return [board, Board(theirs, board.members, board.pending, board.phantom, board.scheme)], differences, lagging


def _agree(certs: Sequence[Certificate]) -> Certificate:
    states = {c.state for c in certs}
    return Certificate(certs[0].state if len(states) == 1 else "abierto", all(c.exact for c in certs))


@dataclass(frozen=True, slots=True)
class ToPlay:
    """IA-696: a match a table has to be played out with."""

    fixture: Fixture
    venue: bool = True
    """Whether who is at home is known."""


def off_calendar(spec: TableSpec, board: Board) -> tuple[ToPlay, ...] | None:
    """IA-696: the matches of a table that are not on the calendar yet, when who they are between is certain all the same: the ones the league has
    drawn (IA-698, ``TableSpec.unlisted``), when they are exactly the ones its clubs are missing; or, in a league of one or two rounds in which
    everybody meets everybody, the pairs that are missing. None when it cannot be told; empty with a whole calendar. The number of each is below
    zero and always the same for the same match. With one round and no draw, who is at home is not known. Nothing is PROVED with them: the
    certification still gives a club its missing matches against anybody."""
    if not any(board.phantom.values()):
        return ()
    if spec.unlisted and Counter(t for f in spec.unlisted for t in (f.home, f.away)) == Counter({t: n for t, n in board.phantom.items() if n}):
        return tuple(ToPlay(f) for f in spec.unlisted)
    legs, clubs = spec.legs, sorted(spec.members)
    if legs not in (1, 2) or spec.matches_per_team != legs * (len(clubs) - 1) or spec.carried or spec.halved is not None:
        return None
    met = Counter((f.home, f.away) if legs == 2 else (min(f.home, f.away), max(f.home, f.away)) for f in spec.fixtures)
    if {t for pair in met for t in pair} - set(clubs) or any(n > 1 for n in met.values()):
        return None
    return tuple(ToPlay(Fixture(-(h * PAIR + a), None, h, a), venue=legs == 2)
                 for h in clubs for a in clubs if h != a and (legs == 2 or h < a) and (h, a) not in met)


# ── the simulation ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass
class Simulation:
    status: Literal["ok", "sin_modelo", "calendario_incompleto", "sin_partidos", "desactivada"]
    sims: int = 0
    seed: int = 0
    positions: dict[int, NDArray[np.int64]] = field(default_factory=dict)
    """Each member's final place in each simulated season."""
    outcomes: dict[int, NDArray[np.int8]] = field(default_factory=dict)
    """Each match left's result in each simulated season: 0 home win, 1 draw, 2 away win."""
    points: dict[int, NDArray[np.int64]] = field(default_factory=dict)
    """IA-696: each member's points at the end of each simulated season, sanctions and starting points counted."""
    difference: dict[int, NDArray[np.int64]] = field(default_factory=dict)
    scored: dict[int, NDArray[np.int64]] = field(default_factory=dict)
    """IA-699: and its goal difference and goals, which a phase played after the table can carry."""
    missing: list[int] = field(default_factory=list)
    open_ties: int = 0
    """Seasons whose final table left a tie open (lots, fair play, a play-off) and was drawn at random."""

    def share(self, team: int, within: int, mask: NDArray[np.bool_] | None = None) -> float | None:
        pos = self.positions.get(team)
        if pos is None or self.sims == 0:
            return None
        if mask is not None:
            if not mask.any():
                return None
            pos = pos[mask]
        return float(np.mean(pos <= within))


def table_seed(seed: int, key: str) -> int:
    return (seed + zlib.crc32(key.encode())) % (2 ** 32)


def simulate(spec: TableSpec, points: Points, board: Board, scores: Mapping[int, NDArray[np.float64]], *, sims: int, seed: int,
             adjustments: Mapping[int, int] | None = None, drawn: Mapping[int, Goals] | None = None) -> Simulation:
    """Play the matches left ``sims`` times and rank every final table with the regulation: with the goals ``drawn`` for each match in each
    season (IA-696, ``fbi.competitions.season_strengths``) or, without them, from a score distribution per match."""
    unlisted = off_calendar(spec, board)
    pending = [*(f for f in spec.fixtures if not f.played), *(m.fixture for m in unlisted or ())]
    if sims <= 0:
        return Simulation("desactivada")
    if unlisted is None:
        return Simulation("calendario_incompleto")
    if not pending:
        return Simulation("sin_partidos")
    missing = [f.id for f in pending if f.id not in (scores if drawn is None else drawn)]
    if missing:
        return Simulation("sin_modelo", missing=missing)
    s = table_seed(seed, spec.key)
    rng = np.random.default_rng(s)
    played = [_result(f) for f in spec.fixtures if f.played]
    goals: list[tuple[NDArray[np.int64], NDArray[np.int64]]] = []
    outcomes: dict[int, NDArray[np.int8]] = {}
    for f in pending:
        if drawn is not None:
            gh, ga = drawn[f.id]
        else:
            m = np.asarray(scores[f.id], dtype=np.float64)
            flat = m.ravel() / m.sum()
            gh, ga = np.divmod(rng.choice(flat.size, size=sims, p=flat), m.shape[1])
        goals.append((gh.astype(np.int64), ga.astype(np.int64)))
        outcomes[f.id] = np.where(gh > ga, 0, np.where(gh == ga, 1, 2)).astype(np.int8)
    positions = {t: np.zeros(sims, dtype=np.int64) for t in spec.members}
    ends = {t: np.zeros((3, sims), dtype=np.int64) for t in spec.members}
    members = spec.ranked
    counted = [*(f for f in spec.fixtures if f.played), *pending]
    open_ties = 0
    adj = {t: d for t, d in (adjustments or {}).items() if t in set(spec.members)}
    for i in range(sims):
        results = played + [rk.Result(f.home, f.away, int(g[0][i]), int(g[1][i])) for f, g in zip(pending, goals, strict=True)]
        table = rk.rank(results, spec.ranking, points=points, teams=spec.members, complete=True, legs=spec.legs, zones=spec.zones,
                        size=spec.size, adjustments=adj, members=members, external=spec.external,
                        scopes=spec.scopes(counted, results), scope_adjustments=spec.scope_adjustments)
        order = table.order()
        if table.open_ties:
            open_ties += 1
            for group in table.open_ties:
                slots = sorted(order.index(t) for t in group)
                lots = list(group)
                rng.shuffle(lots)
                for slot, t in zip(slots, lots, strict=True):
                    order[slot] = t
        for place, t in enumerate(order, start=1):
            if t in positions:
                positions[t][i] = place
        for p in table.places:
            if p.team in ends:
                ends[p.team][:, i] = p.row.points, p.row.goal_difference, p.row.goals_for
    points_of, difference, scored = ({t: of[k] for t, of in ends.items()} for k in range(3))
    return Simulation("ok", sims, s, positions, outcomes, points_of, difference, scored, open_ties=open_ties)


# ── the whole reading ────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def _objective_json(o: Objective, cert: Certificate, decided_ok: bool, board: Board, team: int, sim: Simulation,
                    withdrawn: bool) -> dict[str, Any]:
    decided = cert.state != "abierto" and decided_ok and not o.conditional and not withdrawn
    reasons: list[str] = []
    if o.conditional:
        reasons.append("zona_condicional")
    if withdrawn:
        reasons.append("contradiccion_interna")
    secure = None if cert.state != "abierto" else points_that_secure(board, team, o.within)
    rivals = [] if cert.state != "abierto" else contested(board, team)[:MAX_RIVALS]
    return {
        "objetivo": o.name, "zona": o.kind, "sentido": o.sense, "puestos": list(o.places), "terminar_entre_los": o.within,
        "destino": o.target, "condicional": o.conditional,
        "estado": cert.state, "exacto": cert.exact,
        "decidido": {"valor": decided, "demostrado": decided, "motivos": reasons},
        "probabilidad": sim.share(team, o.within),
        "necesita": {"puntos_actuales": board.points[team], "puntos_maximos": board.max_points(team),
                     "partidos_restantes": board.left(team), "puntos_que_lo_aseguran": secure},
        "depende_de": {"tipo": "decidido" if cert.state != "abierto" else ("de_si_mismo" if secure is not None else "de_otros"),
                       "rivales": rivals},
    }


def _now_places(spec: TableSpec, points: Points, adjustments: Mapping[int, int] | None
                ) -> tuple[dict[int, int], dict[int, tuple[int, int]] | None, frozenset[int]]:
    """Each member's place now and, when every match of the table is played, the span of places it ends in (its own place, or the
    places of a tie the regulation's criteria leave open: lots, a play-off, fair play not given). Third value (IA-518): the members
    whose place now is shared - level with another after every criterion that could be applied, their order not decided."""
    played = [_result(f) for f in spec.fixtures if f.played]
    complete = all(f.played for f in spec.fixtures)
    table = rk.rank(played, spec.ranking, points=points, teams=spec.members, complete=complete, legs=spec.legs, zones=spec.zones,
                    size=spec.size, adjustments={t: d for t, d in (adjustments or {}).items() if t in set(spec.members)}, members=spec.ranked,
                    external=spec.external, scopes=spec.scopes([f for f in spec.fixtures if f.played], played),
                    scope_adjustments=spec.scope_adjustments)
    places = {p.team: p.position for p in table.places}
    shared = frozenset(p.team for p in table.places if p.shared_with)
    if not complete:
        return places, None, shared
    spans: dict[int, tuple[int, int]] = {}
    for p in table.places:
        group = (p.team, *p.shared_with)
        lo = min(places[t] for t in group)
        spans[p.team] = (lo, lo + len(group) - 1)
    return places, spans, shared


def _final(span: tuple[int, int], within: int) -> Certificate:
    """The certificate of a table whose every match is played: by its final order, the regulation's tie-breakers applied."""
    if span[1] <= within:
        return Certificate("conseguido", True)
    if span[0] > within:
        return Certificate("descartado", True)
    return Certificate("abierto", True)


@dataclass(frozen=True, slots=True)
class TableRead:
    """IA-696: a table as ``read_table`` leaves it, for whoever needs every simulated season and not only the shares of a reading
    (``fbi.competitions.season_outlook``)."""

    spec: TableSpec
    boards: tuple[Board, ...]
    """The points of the results and, where the provider's differ, its own: a thing is proved when it is in every one of them."""
    sim: Simulation
    places: Mapping[int, int]
    played: Mapping[int, int]
    final: Mapping[int, tuple[int, int]] | None
    """The places each club ends in, once every match is played."""
    sure: bool
    """Whether a proof can be told (``decidido``): not with more matches on the calendar than the regulation allows."""

    @property
    def over(self) -> bool:
        """Whether every match of the table is played and none is missing from the calendar."""
        return all(f.played for f in self.spec.fixtures) and not any(self.boards[0].phantom.values())

    def proved(self, team: int, within: int) -> State:
        """Whether the club ends within the first ``within`` places, whatever happens in the matches left."""
        if within <= 0:
            return "descartado"
        if within >= self.spec.size:
            return "conseguido"
        if not self.sure:
            return "abierto"
        if self.final is not None:
            return _final(self.final[team], within).state
        return _agree([certify(b, team, within) for b in self.boards]).state


def read_table(spec: TableSpec, points: Points, *, scores: Mapping[int, NDArray[np.float64]] | None = None,
               adjustments: Mapping[int, int] | None = None, sims: int = DEFAULT_SIMS, seed: int = DEFAULT_SEED,
               focus: Iterable[int] = (), drawn: Mapping[int, Goals] | None = None, each: Callable[[TableRead], None] | None = None
               ) -> dict[str, Any]:
    """One table: each member's objectives, certified and simulated; for each match of ``focus`` left in it, what each result does.
    ``each`` is called with the table and every season played out of it."""
    board, flags = board_of(spec, points, adjustments=adjustments)
    boards, differences, lagging = _provider_versions(spec, board)
    if differences:
        flags.append("datos_discrepantes")
    if lagging:
        flags.append("tabla_proveedor_de_otro_momento")
    decided_ok = not any(f.startswith("calendario_excede") for f in flags)
    sim = simulate(spec, points, board, scores or {}, sims=sims, seed=seed, adjustments=adjustments, drawn=drawn) \
        if scores is not None or drawn is not None else Simulation("desactivada")
    objectives = objectives_of(spec)
    places, spans, shared = _now_places(spec, points, adjustments)
    final = spans is not None and not any(board.phantom.values()) and not differences
    contradictions: list[dict[str, Any]] = []
    teams: list[dict[str, Any]] = []
    played_by: dict[int, int] = {}
    for g in spec.fixtures:
        if g.played:
            for t in (g.home, g.away):
                played_by[t] = played_by.get(t, 0) + 1
    for t in spec.members:
        rows: list[dict[str, Any]] = []
        for o in objectives:
            cert = _final(spans[t], o.within) if final and spans is not None else _agree([certify(b, t, o.within) for b in boards])
            share = sim.share(t, o.within)
            withdrawn = share is not None and ((cert.state == "conseguido" and share < 1.0) or
                                               (cert.state == "descartado" and share > 0.0))
            if withdrawn:
                contradictions.append({"team": t, "objetivo": o.name, "estado": cert.state, "probabilidad": share})
            rows.append(_objective_json(o, cert, decided_ok, board, t, sim, withdrawn))
        teams.append({"team": t, "puesto": places.get(t), "puesto_compartido": t in shared, "puntos": board.points[t],
                      "jugados": played_by.get(t, 0), "partidos_restantes": board.left(t),
                      "puntos_minimos": board.min_points(t), "puntos_maximos": board.max_points(t), "objetivos": rows})
    if each is not None:
        each(TableRead(spec, tuple(boards), sim, places, played_by, spans if final else None, decided_ok))
    matches: dict[str, Any] = {}
    focus_ids = set(focus)
    pending_by_id = {f.id: f for f in spec.fixtures if not f.played}
    pairs = Counter((g.home, g.away) for g in pending_by_id.values())
    by_pair = {(g.home, g.away): {"fixture": g.id, "home": g.home, "away": g.away} for g in pending_by_id.values()
               if pairs[(g.home, g.away)] == 1}
    for fid in sorted(focus_ids & set(pending_by_id)):
        f = pending_by_id[fid]
        sides: dict[str, Any] = {}
        for side, t in (("home", f.home), ("away", f.away)):
            if t not in set(spec.members):
                continue
            per: list[dict[str, Any]] = []
            for o in objectives:
                row: dict[str, Any] = {"objetivo": o.name, "terminar_entre_los": o.within, "condicional": o.conditional}
                for k, outcome in enumerate(OUTCOMES):
                    after = _agree([certify(b.fixed(f.home, f.away, outcome), t, o.within) for b in boards])
                    mask = None if fid not in sim.outcomes else sim.outcomes[fid] == k
                    row[_outcome_name(side, outcome)] = {"estado": after.state, "probabilidad": sim.share(t, o.within, mask)}
                hands = {in_own_hands(b, t, o.within) for b in boards}  # IA-517: proved on every version of the points, or not said
                row["en_su_mano"] = next(iter(hands)) if len(hands) == 1 and decided_ok and not o.conditional else None
                row["con_otro_partido"] = None  # IA-518: its last match and the one other that decides with it, result by result
                found = with_one_other_match(boards, (f.home, f.away), t, o.within) if decided_ok and not o.conditional else None
                if found is not None and all(hit is None or hit[0] in by_pair for hit in found.values()):
                    row["con_otro_partido"] = {name: None if hit is None else {**by_pair[hit[0]], "si": hit[1]}
                                               for name, hit in found.items()}
                row["con_los_demas"] = None  # IA-525: its last match and what it needs of every other that decides with it
                needs = with_the_others(boards, (f.home, f.away), t, o.within) if decided_ok and not o.conditional else None
                if needs is not None:
                    row["con_los_demas"] = {name: None if need is None else _needs_json(need, spec, by_pair) for name, need in needs.items()}
                per.append(row)
            sides[side] = {"team": t, "objetivos": per}
        matches[str(fid)] = sides
    return {
        "key": spec.key, "name": spec.name, "kind": spec.kind, "group": spec.group, "size": spec.size,
        "matches_per_team": spec.matches_per_team,  # IA-517: None - the calendar is trusted as it is listed, with nothing to check it against
        # IA-518: every line of the table, the ones nobody can miss too - a league that splits sends its lower half to a next phase as well
        "zones": [{"zona": z.kind, "puestos": [pos.start, pos.stop - 1], "destino": z.target, "condicional": z.conditional}
                  for z in spec.zones if (pos := z.positions(spec.size))],
        "played": sum(1 for f in spec.fixtures if f.played), "pending": len(pending_by_id),
        "phantom": dict(sorted((str(k), v) for k, v in board.phantom.items())), "complete": not pending_by_id and not any(board.phantom.values()),
        "flags": flags, "provider_differences": differences,
        "simulation": {"status": sim.status, "sims": sim.sims, "seed": sim.seed, "missing": sim.missing[:20],
                       "open_ties": sim.open_ties},
        "contradicciones": contradictions, "teams": teams, "matches": matches,
    }


def _needs_json(need: Needs, spec: TableSpec, by_pair: Mapping[tuple[int, int], Mapping[str, int]]) -> dict[str, Any]:
    """IA-525: what a team needs of the others, as a reading keeps it: each rival with the match it has left when it is one alone and
    the calendar has it once."""
    rows: list[dict[str, Any]] = []
    for r in need.rivals:
        theirs = [by_pair.get((g.home, g.away)) for g in spec.fixtures if not g.played and r.team in (g.home, g.away)]
        rows.append({"team": r.team, "puntos": r.points, "restantes": r.left, "iguala_con": r.level_with, "pasa_con": r.above_with,
                     "partido": theirs[0] if r.left == 1 and len(theirs) == 1 else None, "si": None if r.by_result is None else dict(r.by_result)})
    return {"puntos": need.points, "detras": need.behind, "sin_pasarlo": need.not_above, "seguro": need.certain, "rivales": rows}


def _outcome_name(side: str, outcome: Outcome) -> str:
    if outcome == "draw":
        return "empate"
    return "victoria" if (outcome == "home") == (side == "home") else "derrota"


def no_objective(rules: CompetitionRules, tables: Sequence[Mapping[str, Any]], skipped: Sequence[Skipped], team: int
                 ) -> dict[str, Any]:
    """Whether ``SIN_OBJETIVO_DEMOSTRADO`` holds for ``team``, and why not."""
    reasons: list[str] = []
    mine = [(t, row) for t in tables for row in t["teams"] if row["team"] == team]
    eliminated = any(o["zona"] == "eliminated" and o["estado"] == "descartado" and o["decidido"]["demostrado"]
                     for _, row in mine for o in row["objetivos"])
    for gap in rules.gaps:
        if gap.topic in BLOCKING_GAPS and not (gap.topic == "format" and eliminated):
            reasons.append(f"hueco_reglamento:{gap.topic}")
    for s in skipped:
        if s.blocking and (not s.teams or team in s.teams):
            reasons.append(f"tabla_no_calculada:{s.key}:{s.reason}")
    if not mine:
        reasons.append("sin_tabla")
    for t, row in mine:
        for o in row["objetivos"]:
            if o["decidido"]["demostrado"]:
                continue
            if o["condicional"]:
                if o["estado"] != "descartado":
                    reasons.append(f"zona_condicional:{t['key']}:{o['zona']}")
                else:
                    reasons.append(f"zona_condicional_sin_certificar:{t['key']}:{o['zona']}")
            else:
                reasons.append(f"objetivo_abierto:{t['key']}:{o['objetivo']}")
    proved = not reasons
    return {"hecho": FACT_NO_OBJECTIVE if proved else None, "demostrado": proved, "alcance": "tablas_codificadas",
            "motivos": sorted(set(reasons))}


def evaluate(answer: Answer, fixtures: Sequence[Fixture], *, at: datetime, scores: Mapping[int, NDArray[np.float64]] | None = None,
             provider: Mapping[str, Sequence[ProviderRow]] | None = None, adjustments: Mapping[int, int] | None = None,
             sims: int = DEFAULT_SIMS, seed: int = DEFAULT_SEED, focus: Iterable[int] = (), include_closed: bool = False,
             sanctions: Mapping[str, Mapping[int, int]] | None = None, drawn: Mapping[int, Goals] | None = None,
             unlisted: Sequence[Fixture] = (), each: Callable[[TableRead], None] | None = None,
             over: Callable[[TableRead], None] | None = None) -> dict[str, Any]:
    """The reading of a competition season at ``at``: every table that decides something, each team's objectives, the fact
    ``SIN_OBJETIVO_DEMOSTRADO`` where it is proved, and, for each match of ``focus``, what each result does. ``fixtures`` must be the
    season as known at ``at`` (results recorded by then; the calendar as it stood). ``adjustments``: points added or taken in every table;
    ``sanctions`` (IA-492): by phase (``tournament.phase``), counted in the tables that add that phase up. ``drawn`` (IA-696): the goals of
    every match left in each simulated season, instead of ``scores``; ``unlisted`` (IA-698): the matches drawn and not listed yet; ``each`` is
    called with every table read (``TableRead``), and ``over`` (IA-699) with the ones of the season that are over and the reading leaves out."""
    base: dict[str, Any] = {"version": VERSION, "at": at.isoformat(), "league_id": answer.league_id, "season": answer.season}
    if not isinstance(answer, Coded):
        return {**base, "status": NOT_CODED, "rules": answer.as_json(), "tables": [], "skipped": [], "teams": {}}
    rules = answer.rules
    specs, skipped = tables_of(rules, fixtures, provider=provider, unlisted=unlisted)
    live = [s for s in specs if not _closed(s, rules.points)]
    closed = [s.key for s in specs if s not in live]
    if live and not include_closed:  # a tournament already over (the Apertura while the Clausura is played) is history, not what is at stake
        if over is not None:
            for s in (_started(x, rules.points, sanctions) for x in specs if x not in live):
                read_table(s, rules.points, adjustments=_adjusted(s, adjustments, sanctions), each=over)
        specs = live
        skipped = [k for k in skipped if not k.teams or set(k.teams) & {t for s in live for t in s.members}]
    focus_ids = list(focus)
    specs = [_started(s, rules.points, sanctions) for s in specs]
    tables = [read_table(s, rules.points, scores=scores, adjustments=_adjusted(s, adjustments, sanctions), sims=sims, seed=seed,
                         focus=focus_ids, drawn=drawn, each=each) for s in specs]
    teams = sorted({t for s in specs for t in s.members} | {t for s in skipped for t in s.teams})
    return {**base, "status": "ok", "rules": answer.as_json(), "tables": tables, "skipped": [s.as_json() for s in skipped],
            "closed": closed if live and not include_closed else [], "teams": {str(t): no_objective(rules, tables, skipped, t) for t in teams},
            "contradicciones": sum(len(t["contradicciones"]) for t in tables)}


def to_simulate(answer: Answer, fixtures: Sequence[Fixture], provider: Mapping[str, Sequence[ProviderRow]] | None = None,
                unlisted: Sequence[Fixture] = ()) -> dict[int, ToPlay]:
    """The matches left a table has to be played out with (IA-492), by number: the ones of a table still being played whose whole calendar is
    known - or has been drawn (``unlisted``, IA-698) or follows from who has met whom (IA-696, ``off_calendar``: below zero). A cup has none, and a
    model fitted on the hundreds of clubs of an FA Cup to rank nothing took minutes."""
    out: dict[int, ToPlay] = {}
    if not isinstance(answer, Coded):
        return out
    for spec in tables_of(answer.rules, fixtures, provider=provider, unlisted=unlisted)[0]:
        missing = off_calendar(spec, board_of(spec, answer.rules.points)[0])
        if missing is not None:
            out |= {f.id: ToPlay(f) for f in spec.fixtures if not f.played} | {m.fixture.id: m for m in missing}
    return out


def _started(spec: TableSpec, points: Points, sanctions: Mapping[str, Mapping[int, int]] | None) -> TableSpec:
    """IA-500: the sanctions of the phases before a table's own, which count in «the points of the regular season» that break a tie; and,
    where its clubs start with half their points, that start worked out."""
    brought: dict[int, int] = {}
    for ref in spec.before_phases or (spec.phases[:-1] if spec.kind == "phase" else spec.phases[:1]):
        for team, n in (sanctions or {}).get(ref, {}).items():
            if team in spec.members:
                brought[team] = brought.get(team, 0) + n
    if spec.halved is None:
        return replace(spec, brought=brought) if brought else spec
    before = [_result(f) for f in spec.before if f.played]
    start, exact = rk.halved(before, points, spec.members, odd=spec.halved.odd, adjustments=brought)
    if spec.halved.matches:
        raw = rk.rows_of(before, points, teams=spec.members)
        start = {team: n - raw[team].points for team, n in start.items()}
    return replace(spec, start=start, exact=exact, brought=brought)


def _adjusted(spec: TableSpec, adjustments: Mapping[int, int] | None, sanctions: Mapping[str, Mapping[int, int]] | None) -> dict[int, int]:
    out = dict(adjustments or {})
    for team, n in spec.start.items():
        out[team] = out.get(team, 0) + n
    for ref in spec.phases:
        for team, n in (sanctions or {}).get(ref, {}).items():
            out[team] = out.get(team, 0) + n
    return out


def _closed(spec: TableSpec, points: Points) -> bool:
    """Every match of the table played and none missing from the calendar."""
    if any(not f.played for f in spec.fixtures):
        return False
    board, _ = board_of(spec, points)
    return not any(board.phantom.values())


def stakes_for(reading: Mapping[str, Any], team: int) -> list[dict[str, Any]]:
    """The team's objectives flattened for a reader (the ``stakes[]`` of the match contract, C-01 entrega 2): one row per objective of
    every table it is in, with ``objetivo``, ``necesita``, ``depende_de``, ``decidido`` and when it was computed."""
    if reading.get("status") != "ok":
        return []
    out: list[dict[str, Any]] = []
    for t in reading["tables"]:
        for row in t["teams"]:
            if row["team"] != team:
                continue
            for o in row["objetivos"]:
                out.append({"team": team, "tabla": t["key"], "objetivo": o["objetivo"], "puestos": o["puestos"], "estado": o["estado"],
                            "necesita": o["necesita"], "depende_de": o["depende_de"], "decidido": o["decidido"],
                            "probabilidad": o["probabilidad"], "computed_at": reading["at"], "version": reading["version"]})
    return out
