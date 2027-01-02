"""Does the table a rulebook gives match the one the provider publishes? (IA-494; the comparison is BE-075's, moved here from
``scripts/competition_tables.py`` so the daily watch runs it too.)

WHY
---
A rulebook is active only while its table is the official one (IA-489, IA-491). That was checked by hand, once, on the day it was
written. A sanction decided later, a result changed off the pitch or a tie-break nobody had seen applied would go unnoticed until
somebody ran the sweep again. ``check`` answers for one competition season; ``fbi.ai.competition_watch`` asks it every morning for
every rulebook, active or in shadow.

WHAT IT GUARANTEES
------------------
* The provider's table is often some hours behind the results (its snapshot of 21-dic-2026 22:28 UTC did not count three matches
  already over). Such a table is compared with the matches it counts: when every club has played at most one match more here than
  there, and those matches are the newest ones between those very clubs, they are left out and the table is computed again
  (``behind`` says how many). A table that differs in more than that is another scope of the same clubs, and is not compared.
* Clubs our rules leave level - a criterion the results cannot settle: fair play, lots, a card count - are one place: the order the
  provider gives them inside it is no disagreement (``shared``).
* Figures first: an order that differs while the points or the goals differ too says nothing about the tie-breakers
  (``Check.wrong_points`` / ``Check.wrong_order`` tell the two apart).

* IA-615: a row of a club that is not in the season is not compared: no match counted, and none of its own in the calendar, played or to come.
  The provider kept Municipal Liberia, of 2025/26, eleventh of ten in the Apertura of Costa Rica, and no table of that size was the rulebook's.

* A cup has no table to compare: what is checked is its calendar (``calendar``) - every round the provider files is one of the
  rulebook's phases, and each pairing has the matches the phase says. The rulebook of the Primera B of Colombia had expected the label
  «Clausura - Final» for the final of its second tournament; the provider filed the play-off for promotion under it and the final as
  «Final», which no phase covered, so the year's table counted the wrong two matches for three weeks (IA-492).

Pure: rules, matches and the provider's rows in, the comparison out. No database, no clock, no model, no network.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, Final

from fbi.competitions import season_tables as st
from fbi.competitions.rules import CompetitionRules, Phase

VERSION: Final = "table-check-v1"
FIGURES: Final = ("played", "points", "goals_for", "goals_against")
SAME_SCOPE: Final = 0.9
"""Rows of the provider's table with the same matches played as ours, out of all: under it the two are different scopes of the same clubs
(a tournament's table against a phase's) - unless the provider is only some hours behind (``behind``)."""

Provider = Mapping[str, Sequence[Mapping[str, Any]]]
"""The provider's newest table of each group: label -> rows ``{team, rank, points, played, goals_for, goals_against, snapshot_at}``."""


@dataclass(frozen=True, slots=True)
class Check:
    table: str
    provider_table: str
    snapshot_at: str | None
    rows: int
    differences: tuple[dict[str, Any], ...]
    """The clubs whose played, points or goals are not the provider's."""
    same_order: bool
    agrees: bool
    """The order is the provider's, clubs our rules leave level counted as one place."""
    shared: int
    behind: int = 0
    """Matches already over that the provider's table does not count yet, left out to compare."""
    places: tuple[tuple[int, int, int], ...] = ()
    """The places the two give to different clubs: (place, the provider's club, ours). Empty when they agree."""
    computed: st.TableReading | None = field(default=None, compare=False, repr=False)

    @property
    def wrong_points(self) -> tuple[dict[str, Any], ...]:
        """The clubs with the same matches and goals and other points: a sanction, or a result decided off the pitch, not read here."""
        return tuple(d for d in self.differences if _same(d, "played", "goals_for", "goals_against") and not _same(d, "points"))

    @property
    def wrong_order(self) -> bool:
        """Same figures for every club and another order: a tie-breaker applied otherwise (here or there)."""
        return not self.differences and not self.agrees

    def as_json(self) -> dict[str, Any]:
        return {"table": self.table, "provider_table": self.provider_table, "snapshot_at": self.snapshot_at, "rows_compared": self.rows,
                "differences": list(self.differences), "same_order": self.same_order, "agrees": self.agrees, "shared": self.shared,
                "behind": self.behind, "places": [list(p) for p in self.places]}


def _same(difference: Mapping[str, Any], *keys: str) -> bool:
    at = [FIGURES.index(k) for k in keys]
    return all(difference["provider"][i] == difference["computed"][i] for i in at)


def in_season(provider: Provider, matches: Sequence[st.Match], season: int) -> dict[str, list[Mapping[str, Any]]]:
    """The provider's tables without the rows of clubs that are not in the season (IA-615): no match counted there, and none in the calendar."""
    clubs = {t for m in matches if m.season == season for t in (m.home, m.away)}
    return {label: [r for r in rows if int(r["played"]) > 0 or int(r["team"]) in clubs] for label, rows in provider.items()}


def compositions(provider: Provider) -> dict[str, list[int]]:
    """Who is in each of the provider's tables (what ``season_tables.compute`` reads the groups of a phase from)."""
    return {label: [int(r["team"]) for r in rows] for label, rows in provider.items()}


def compare_one(reading: st.TableReading, label: str, rows: Sequence[Mapping[str, Any]], behind: int = 0) -> Check:
    """One computed table against one provider table of the same clubs."""
    mine = {int(r["team"]): r for r in reading.rows}
    diffs = tuple({"team": int(r["team"]), "provider": [r[k] for k in FIGURES], "computed": [mine[int(r["team"])][k] for k in FIGURES]}
                  for r in rows if [r[k] for k in FIGURES] != [mine[int(r["team"])][k] for k in FIGURES])
    theirs = [int(r["team"]) for r in sorted(rows, key=lambda r: int(r["rank"]))]
    ours = reading.order()
    level = {int(r["team"]): frozenset((int(r["team"]), *map(int, r["shared_with"]))) for r in reading.rows}
    agrees = [level[t] for t in theirs] == [level[t] for t in ours]
    return Check(reading.key, label, None if not rows else str(rows[0].get("snapshot_at")), len(rows), diffs, theirs == ours, agrees,
                 sum(1 for r in reading.rows if r["shared_with"]), behind,
                 () if agrees else tuple((i, a, b) for i, (a, b) in enumerate(zip(theirs, ours, strict=True), start=1) if a != b),
                 reading)


def _same_scope(reading: st.TableReading, rows: Sequence[Mapping[str, Any]]) -> bool:
    mine = {int(r["team"]): int(r["played"]) for r in reading.rows}
    return sum(1 for r in rows if int(r["played"]) == mine[int(r["team"])]) >= SAME_SCOPE * len(rows)


def late(reading: st.TableReading, rows: Sequence[Mapping[str, Any]], matches: Sequence[st.Match]) -> list[int] | None:
    """The fixtures of this table the provider's does not count yet, or None when the two do not differ by that: every club has played as
    many matches there or one fewer, and the newest matches between the clubs one short account for all of them. ``matches`` come in
    the order they kick off."""
    short = {int(r["team"]) for r in rows}
    played = {int(r["team"]): int(r["played"]) for r in reading.rows}
    excess = {int(r["team"]): played[int(r["team"])] - int(r["played"]) for r in rows}
    if set(played) != short or any(n not in (0, 1) for n in excess.values()):
        return None
    out: list[int] = []
    for m in reversed(matches):
        if m.fixture not in reading.fixtures or not m.counts:
            continue
        if excess.get(m.home, 0) > 0 and excess.get(m.away, 0) > 0:
            excess[m.home] -= 1
            excess[m.away] -= 1
            out.append(m.fixture)
        elif excess.get(m.home, 0) > 0 or excess.get(m.away, 0) > 0:
            return None  # the newest match of a club one short was not against another club one short: it is not a delay
    return out if not any(excess.values()) else None


def compare(reading: st.Reading, provider: Provider) -> list[dict[str, Any]]:
    """Every computed table (not the average) against the provider's table of the same clubs and the same matches played (nine rows in
    ten at least) that agrees best with it - an Apertura and a Clausura have the same clubs and the same number of matches, so the
    closest one is the one compared. A computed table with no such provider table is not listed. ``check`` does the same and also
    compares a provider's table that is some hours behind."""
    out: list[dict[str, Any]] = []
    for t in _ranked(reading):
        clubs = {int(r["team"]) for r in t.rows}
        found = [compare_one(t, label, rows) for label, rows in sorted(provider.items())
                 if {int(r["team"]) for r in rows} == clubs and _same_scope(t, rows)]
        if found:
            out.append(min(found, key=lambda c: len(c.differences)).as_json())
    return out


def _ranked(reading: st.Reading) -> Iterable[st.TableReading]:
    return (*reading.phases, *(x for x in reading.tables if x.kind != "average"))


def check(rules: CompetitionRules, season: int, matches: Sequence[st.Match], provider: Provider, *,
          decisions: Mapping[int, st.Decisions] | None = None, cup_winners: Mapping[str, int] | None = None) -> list[Check]:
    """Every ranked phase and aggregate table of the season against the provider's table of the same clubs, each compared on the matches
    the provider's counts. Of several provider tables that qualify, the closest."""
    provider = in_season(provider, matches, season)
    groups = compositions(provider)

    def read(ms: Sequence[st.Match]) -> st.Reading:
        return st.compute(rules, season, ms, decisions=decisions, cup_winners=cup_winners, compositions=groups)

    whole = read(matches)
    counted = st.apply_decisions(matches, decisions or {}).matches
    out: list[Check] = []
    for t in _ranked(whole):
        clubs = {int(r["team"]) for r in t.rows}
        found: list[Check] = []
        for label, rows in sorted(provider.items()):
            if {int(r["team"]) for r in rows} != clubs:
                continue
            missing = late(t, rows, counted)
            if missing:
                off = frozenset(missing)
                then = read([replace(m, status="NS", home_goals=None, away_goals=None) if m.fixture in off else m for m in matches])
                again = next((x for x in _ranked(then) if x.key == t.key), None)
                if again is not None:
                    found.append(compare_one(again, label, rows, behind=len(missing)))
            elif _same_scope(t, rows):
                found.append(compare_one(t, label, rows))
        if found:
            out.append(min(found, key=lambda c: (len(c.differences), not c.agrees, c.behind)))
    return out


NEVER_PLAYED: Final = frozenset({"CANC", "ABD"})
"""A match called off or abandoned is not one of the matches of its pairing (the one that replaces it is)."""


@dataclass(frozen=True, slots=True)
class Calendar:
    uncovered: tuple[tuple[str, int], ...]
    """The provider's round labels no phase of the rulebook covers, and how many matches each has."""
    pairings: int
    """Pairings of knock-out phases looked at."""
    legs: tuple[dict[str, Any], ...]
    """The pairings with more matches than their phase says (a replay is one more), or with fewer when one of the two has already played its
    next tie."""
    crowded: tuple[dict[str, Any], ...] = ()
    """IA-661: the knock-out phases whose labels hold more clubs than the phase has: two series filed under one name. Costa Rica's Gran Final of
    the Apertura 2026 was filed under «Apertura - Final», the label of the final before it - three clubs in a phase of two -, and for three
    days the first leg of the tie for the title was told as that final (IA-659). Every pairing had its two matches: ``legs`` saw nothing."""

    @property
    def holds(self) -> bool:
        return not self.uncovered and not self.legs and not self.crowded

    def as_json(self) -> dict[str, Any]:
        return {"uncovered": [list(u) for u in self.uncovered], "pairings": self.pairings, "legs": list(self.legs), "crowded": list(self.crowded)}


def calendar(rules: CompetitionRules, season: int, matches: Sequence[st.Match], *, since: date | None = None) -> Calendar:
    """The season's calendar against the rulebook's phases. ``matches`` come in the order they kick off. ``since`` (IA-661): a phase is asked
    whether it holds more clubs than it has only when one of its matches is of that day or later - a round of last August is nobody's reading
    today -; None: every phase. A version in force for some days (``valid_from``, ``valid_to``) is asked of the matches of those days."""
    mine = [m for m in matches if m.season == season and m.status not in NEVER_PLAYED]
    lo, hi = rules.valid_from or date.min, rules.valid_to or date.max
    labels: dict[str, int] = {}
    for m in mine:
        if rules.phase_of_round(m.round) is None:
            labels[str(m.round)] = labels.get(str(m.round), 0) + 1
    looked = 0
    wrong: list[dict[str, Any]] = []
    crowded: list[dict[str, Any]] = []
    for t in rules.tournaments:
        filed = [(i, next((p for p in t.phases if p.covers(m.round)), None), m) for i, m in enumerate(mine)]
        bracket = [(i, p, m) for i, p, m in filed if p is not None and p.knockout is not None]
        for phase in (p for p in t.phases if p.knockout is not None and p.teams is not None):
            inside = [m for _i, p, m in bracket if p is phase and (m.day is None or lo <= m.day <= hi)]
            clubs = {m.home for m in inside} | {m.away for m in inside}
            assert phase.teams is not None
            if len(clubs) > phase.teams and (since is None or any(m.day is None or m.day >= since for m in inside)):
                crowded.append({"phase": f"{t.key}.{phase.key}", "round": " / ".join(sorted({str(m.round) for m in inside})), "clubs": len(clubs),
                                "teams": phase.teams})
        ties: dict[tuple[str, frozenset[int]], list[tuple[int, Phase, st.Match]]] = {}
        for i, p, m in bracket:
            ties.setdefault((p.key, frozenset((m.home, m.away))), []).append((i, p, m))  # by phase: the provider can file the two legs of
            # a tie under two labels (Liga de Expansión, May 2026: «Clausura - Play Offs» and «Clausura - Final»)
        for (key, pair), found in ties.items():
            looked += 1
            last, phase, _m = found[-1]
            assert phase.knockout is not None
            seen = sorted({str(m.round) for _i, _p, m in found})
            legs, replayed = phase.knockout.legs, "replay" in phase.knockout.level or any("replay" in x.lower() for x in seen)
            least = 2 if legs == 3 else legs  # a best-of-three ends in two when one side wins both
            went_on = any(i > last and m.decided and p.key != key and pair & {m.home, m.away} for i, p, m in bracket)
            if (len(found) > legs and not replayed) or (len(found) < least and went_on):
                wrong.append({"phase": f"{t.key}.{phase.key}", "round": " / ".join(seen), "teams": sorted(pair), "matches": len(found),
                              "legs": phase.knockout.legs})
    return Calendar(tuple(sorted(labels.items())), looked, tuple(wrong), tuple(crowded))
