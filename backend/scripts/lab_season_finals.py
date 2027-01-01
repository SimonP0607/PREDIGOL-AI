"""SA-IA699-FINALES (IA-699): where the table does not decide the title, does what is said of the END of the season come true? OFF the server, on the
matches that ``scripts.lab_season_outlook dump`` writes.

    python -m scripts.lab_season_finals split|knockout FOLDER --out result.json [--sample past|2027|2027-28] [--sims 4000] [--workers 2]

THE SAMPLES. ``past``: what ended before 2027, examined once on 31-dic-2026 (``config/competitions/season_finals_record.json`` is what this writes): any failure is a no. ``2027``: the next look, on
15-ene-2028, with what ended in 2027 - three failures are a no, one or two a doubt, as a year of finals is a small sample (the protocol has the count) -; ``2027-28``: the one after it, only then.

``split``: THE LEAGUES THAT SPLIT - the title, the first places and the last ones. A season is a league already closed whose first phase is a table from zero (the tables of ``lab_season_outlook``) and whose clubs then play in groups
by their places: every two of a group meet once or twice, and each club takes its points, or half of them, to its group. What the clubs take is read off
the provider's last table of the group, and who ended where too. A last group not made of consecutive places (Denmark until 2020) is left out, and with it
the last places.

From nine moments - before the first match, and with 10, 25, 50, 75 and 90 % of the first phase played; with the groups about to start, and with half
and 80 % of their matches played - the rest is played out with the production code (``season_strengths``, ``season_finals``) on what was known then. Until the first
phase is over nobody knows who is in each group: every simulated season has its own. THE NUMBERS of the strengths are the ones of IA-696 and none is chosen
here; the first phases of these leagues until June 2025 were among the tables they were chosen on, and what comes after them was never looked at.

``knockout``: THE TITLES AND THE PROMOTIONS that come out of a phase of knock-outs (or Colombia's quadrangulars) after ONE table - the winner of that phase.
``PLAYED_AFTER`` says what each regulation decides in it; how many clubs enter each round, and over how many matches, is read off the calendar that was
played. Seven moments: the six of the first phase, and the table over with the knock-outs about to start. Where the last match went to penalties and who
won them is not in the file, each finalist counts as half a winner.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from fbi.competitions import season_finals as sf
from fbi.competitions import season_strengths as ss
from scripts import lab_season_outlook as lab
from scripts.lab_season_outlook import Closed, Leagues, Line, Match

KEY: Final = "SA-IA699-FINALES"
FIRST: Final = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9)
SECOND: Final = (0.0, 0.5, 0.8)
SAMPLES: Final[dict[str, tuple[datetime, datetime]]] = {
    "past": (datetime(2018, 1, 1, tzinfo=UTC), lab.NEXT_SINCE), "2027": (lab.NEXT_SINCE, datetime(2028, 1, 1, 5, tzinfo=UTC)), "2027-28": (lab.NEXT_SINCE, datetime(2029, 1, 1, 5, tzinfo=UTC))}
ENOUGH: Final = {"split": 15, "knockout": 18}
NO_FROM: Final = {"past": 1, "2027": 3, "2027-28": 2}
"""How many failures of a part are a no; fewer, in a sample that is not ``past``, a doubt."""
MOMENTS: Final = (*FIRST, *(1 + m for m in SECOND))
"""Under 1, the part of the first phase played; from 1, one more than the part of the second."""
TOP, BOTTOM = (1, 2, 3, 4), (1, 2, 3)
FAMILIES: Final[dict[str, tuple[Line, ...]]] = {
    "champion": (("top", 1),), "top": tuple(("top", k) for k in TOP if k > 1), "bottom": tuple(("bottom", k) for k in BOTTOM)}
NOT_BY_PLACES: Final = re.compile(
    r"europa|conference|placement|3rd|barrage|sudamericana|plate|promotion play|relegation play|triang|play-?off|final|semi|quarter|round of|qualif|elimin|liguilla|cup|8th|16th|32nd",
    re.IGNORECASE)
CARRIED: Final[tuple[sf.Carried, ...]] = ("all", "half_up", "half_down")


@dataclass(frozen=True, slots=True)
class Split:
    """A league that split: its first phase, its groups from the top, the matches of each and where each club ended (1 = champion)."""

    table: Closed
    groups: tuple[sf.Group, ...]
    members: tuple[tuple[int, ...], ...]
    matches: tuple[Match, ...]
    ended: dict[int, int]

    @property
    def whole(self) -> bool:
        return sum(g.size for g in self.groups) == len(self.table.clubs)


def _tables(provider: Sequence[Mapping[str, str]]) -> dict[int, list[dict[int, tuple[int, int]]]]:
    """(rank, points) of each club in each table of the provider's last snapshot, by season."""
    found: dict[int, dict[str, dict[int, tuple[int, int]]]] = defaultdict(lambda: defaultdict(dict))
    for r in provider:
        found[int(r["cs"])][r["grp"]][int(r["team"])] = (int(r["rank"] or 0), int(r["points"] or 0))
    return {cs: list(groups.values()) for cs, groups in found.items()}


def splits(rows: Sequence[Mapping[str, str]], provider: Sequence[Mapping[str, str]]) -> list[Split]:
    """Every league of the matches that split by places and is over. Pure."""
    last, phases = _tables(provider), defaultdict(list)
    for r in rows:
        phases[(int(r["cs"]), re.sub(r"\s*-?\s*\d+$", "", r["round"] or "?").strip())].append(r)
    out = []
    for table in lab.closed_tables(rows, provider):
        if table.sample is None:
            continue
        clubs, end = table.clubs, table.matches[-1].kickoff_at - timedelta(days=3)
        first = dict(zip(clubs, lab.standing(clubs, table.matches)[:, 0].tolist(), strict=True))
        later = [m for (cs, phase), mine in phases.items() if cs == table.cs and phase != table.phase and not NOT_BY_PLACES.search(phase)
                 and datetime.fromtimestamp(min(int(r["ko"]) for r in mine), UTC) >= end and all(r["status"] in lab.DONE | {"CANC"} for r in mine)
                 for m in lab.played(mine) if m.home in first and m.away in first]
        found = [(g, sorted((m for m in later if m.home in g), key=lambda m: (m.kickoff_at, m.id))) for g in lab.together(later) if 4 <= len(g) < len(clubs)]
        split = _split(table, first, found, last.get(table.cs, []))
        if split is not None:
            out.append(split)
    return out


def _split(table: Closed, first: Mapping[int, int], found: Sequence[tuple[set[int], list[Match]]], tables: Sequence[Mapping[int, tuple[int, int]]]
           ) -> Split | None:
    groups: list[sf.Group] = []
    members: list[tuple[int, ...]] = []
    matches: list[Match] = []
    ended: dict[int, int] = {}
    rest = dict(first)
    for club_set, mine in sorted(found, key=lambda g: -sum(first[c] for c in g[0]) / len(g[0])):
        each, size = Counter(t for m in mine for t in (m.home, m.away)), len(club_set)
        others = [p for c, p in rest.items() if c not in club_set]
        legs, odd = divmod(next(iter(each.values())), size - 1)
        if len(set(each.values())) != 1 or odd or legs not in (1, 2) or (others and min(first[c] for c in club_set) < max(others)):
            break
        own = dict(zip(sorted(club_set), lab.standing(sorted(club_set), mine)[:, 0].tolist(), strict=True))
        said = next((t for t in tables if set(t) == club_set), None)
        if said is None:
            break
        wrong = {c: sum(said[t][1] != int(sf.start_of(np.array([first[t]]), c)[0]) + own[t] for t in club_set) for c in CARRIED}
        carried = min(CARRIED, key=lambda c: wrong[c])
        if wrong[carried] > 2:
            break
        at = len(ended)
        ended |= {t: at + rank for rank, t in enumerate(sorted(club_set, key=lambda t: said[t][0]), 1)}
        groups.append(sf.Group(at + 1, at + size, legs, carried, goals=carried != "half_up"))
        members.append(tuple(sorted(club_set)))
        matches.extend(mine)
        rest = {c: p for c, p in rest.items() if c not in club_set}
    return Split(table, tuple(groups), tuple(members), tuple(sorted(matches, key=lambda m: (m.kickoff_at, m.id))), ended) if groups else None


def truth(season: Split) -> dict[Line, NDArray[np.float64]]:
    clubs, n = season.table.clubs, len(season.table.clubs)
    at = np.array([season.ended.get(c, n + 1) for c in clubs])
    lines: list[Line] = [("top", k) for k in TOP if k < season.groups[0].size] + ([("bottom", k) for k in BOTTOM if k < season.groups[-1].size] if season.whole else [])
    return {(side, k): ((at <= k) if side == "top" else (at > n - k)).astype(np.float64) for side, k in lines}


def _ended(clubs: Sequence[int], ends: NDArray[np.int64]) -> sf.Table:
    """A table of ``ends`` (seasons x clubs x points, goal difference, goals for)."""
    place = lab.places(ends, np.random.default_rng(1)) + 1
    return sf.Table(tuple(clubs), place.T, ends[:, :, 0].T, ends[:, :, 1].T, ends[:, :, 2].T)


def _add(ends: NDArray[np.int64], index: Mapping[int, int], left: Sequence[Match], seasons: ss.Seasons) -> NDArray[np.int64]:
    for m in left:
        goals = seasons.goals(ss.Left(m.id, m.kickoff_at, m.home, m.away, m.neutral))
        if goals is None:
            raise ValueError(f"a club of {m} is not in the fit")
        gh, ga = goals
        for club, mine, theirs in ((m.home, gh, ga), (m.away, ga, gh)):
            ends[:, index[club]] += np.stack([np.where(mine > theirs, 3, np.where(mine == theirs, 1, 0)), mine - theirs, mine], axis=1)
    return ends


def _groups_ended(season: Split, first: NDArray[np.int64], own: NDArray[np.int64]) -> sf.Table:
    """The places when it is known who is in each group: ``first``, the end of the first phase (clubs x 3); ``own``, the groups' (seasons x clubs x 3)."""
    clubs, sims = season.table.clubs, own.shape[0]
    index = {t: i for i, t in enumerate(clubs)}
    place, ends = np.full((len(clubs), sims), len(clubs) + 1, dtype=np.int64), np.repeat(first[None, :, :], sims, axis=0)
    for group, members in zip(season.groups, season.members, strict=True):
        mine = [index[t] for t in members]
        ends[:, mine, 0] = sf.start_of(first[mine, 0], group.carried)[None, :] + own[:, mine, 0]
        ends[:, mine, 1:] = own[:, mine, 1:] + (first[mine, 1:][None, :, :] if group.goals else 0)
        place[mine] = (lab.places(ends[:, mine], np.random.default_rng(1)) + group.first).T
    return sf.Table(tuple(clubs), place, ends[:, :, 0].T, ends[:, :, 1].T, ends[:, :, 2].T)


def examine(leagues: Leagues, season: Split, *, sims: int) -> list[dict[str, Any]]:
    """What was said of the end of the season at each moment, and what happened."""
    table, clubs = season.table, season.table.clubs
    index, happened = {t: i for i, t in enumerate(clubs)}, truth(season)
    settings, league = ss.settings_of("women" if table.women else "men"), leagues.matches[table.league]
    start = min(m.kickoff_at for m in league if m.season == table.season)
    first = lab.standing(clubs, table.matches)
    covered = [index[t] for g in season.members for t in g]
    final_points = np.zeros(len(clubs), dtype=np.int64)
    for group, members in zip(season.groups, season.members, strict=True):
        own = lab.standing(clubs, [m for m in season.matches if m.home in members])
        for t in members:
            final_points[index[t]] = sf.start_of(first[index[t], 0:1], group.carried)[0] + own[index[t], 0]
    out = []
    for moment in MOMENTS:
        mine, part = (table.matches, moment) if moment < 1 else (season.matches, moment - 1)
        at = mine[min(math.ceil(part * len(mine)), len(mine) - 1)].kickoff_at
        seen = leagues.known(table, clubs, at=at, start=start, settings=settings)
        said: dict[str, Any] = {}
        for name, numbers in (("model", settings), ("equal", lab.EQUAL)):
            strengths = ss.fit(seen.results, clubs, seen.new, at=at, settings=numbers)
            if strengths is None:
                break
            if name == "equal":
                strengths = replace(strengths, precision=strengths.precision * 1e9)
            seasons = ss.Seasons(strengths, sims=sims, seed=lab.SEED)
            done, left = [m for m in mine if m.kickoff_at < at], [m for m in mine if m.kickoff_at >= at]
            ends = _add(np.repeat(lab.standing(clubs, done)[None, :, :], sims, axis=0), index, left, seasons)
            end = (sf.play_split(_ended(clubs, ends), season.groups, seasons, first_week=seasons.weeks_to(table.matches[-1].kickoff_at) + 1) if moment < 1
                   else _groups_ended(season, first, ends))
            n = len(clubs)
            said[name] = {(side, k): np.mean((end.place <= k) if side == "top" else (end.place > n - k), axis=1) for side, k in happened}
            if name == "model":
                low, high = np.quantile(end.points[covered], [0.1, 0.9], axis=1)
                said["inside"] = (final_points[covered] >= low) & (final_points[covered] <= high)
        if "equal" in said:
            out.append({"table": (table.cs, table.phase, clubs[0]), "season": table.cs, "league": table.league, "sample": table.sample, "moment": moment,
                        "ended_at": season.matches[-1].kickoff_at.isoformat(), "happened": happened, **said})
    return out


WHEN: Final = (lab.When("first phase", FIRST, True), lab.When("second phase", tuple(1 + m for m in SECOND), False))
"""There are not seasons enough to ask each moment by itself: with an exact calculation, one of them would be more than 3 points away by chance nine times in
ten. In the second phase the points each club brings say nearly all, and to miss less than with every club equal cannot be asked of 123 seasons."""


def failures(rows: Sequence[Mapping[str, Any]], *, interval: bool = True) -> list[str]:
    """What of the rule does not hold: the one of IA-696, with the moments of each phase together. Empty: it passes."""
    return lab.failures(rows, interval=interval, families=FAMILIES, when=WHEN)


def verdict_of(part: str, sample: str, seasons: int, failed: Sequence[str]) -> str:
    if seasons < ENOUGH[part]:
        return "too few seasons"
    return "passes" if not failed else "does not pass" if len(failed) >= NO_FROM[sample] else "in doubt"


# ── knock-outs ────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class After:
    """What a regulation says of the phase that follows the table of a league: what a tie that ends level is decided by (``last``: in the final), who
    meets whom in the first round and in the others, whether a final of one match is at a neutral ground, the first place that plays it (3: the two
    above go up without it) and, in Costa Rica, that its winner still has to beat the leader of the table."""

    level: sf.Level
    last: sf.Level
    first: sf.Pairs = "seeds"
    pairs: sf.Pairs = "seeds"
    neutral: bool = False
    place: int = 1
    challenge: bool = False
    promotion: bool = False


_UP: Final = After("extra_time", "extra_time", neutral=True, place=3, promotion=True)
PLAYED_AFTER: Final[dict[int, After]] = {
    64: After("penalties", "penalties"), 162: After("extra_time", "extra_time", challenge=True), 188: After("extra_time", "extra_time"), 190: After("extra_time", "extra_time"),
    234: After("penalties", "penalties"), 239: After("penalties", "penalties", first="halves", pairs="draw"), 240: After("penalties", "penalties"),
    242: After("penalties", "penalties"), 252: After("penalties", "penalties"), 254: After("extra_time", "extra_time", neutral=True), 262: After("better", "extra_time"),
    263: After("better", "extra_time"), 274: After("penalties", "penalties"), 299: After("penalties", "penalties", neutral=True),
    310: After("extra_time", "extra_time", neutral=True), 322: After("extra_time", "extra_time", neutral=True), 323: After("extra_time", "extra_time"),
    339: After("extra_time", "extra_time"), 370: After("extra_time", "extra_time", neutral=True), 673: After("better", "extra_time"),
    40: _UP, 41: _UP, 42: replace(_UP, place=4), 43: replace(_UP, place=2), 50: replace(_UP, place=2), 51: replace(_UP, place=2), 99: replace(_UP, level="better", last="better", neutral=False),
    136: replace(_UP, level="better", last="better", neutral=False), 141: replace(_UP, last="better", neutral=False), 204: replace(_UP, place=3)}
AFTER_WORDS: Final = re.compile(r"final|reclasif|play-?in|play-?off|play offs|quarter|semi|elimination|qualifying|preliminary|8th|round of|quadrang|triang|grand", re.IGNORECASE)
NOT_THE_TITLE: Final = re.compile(r"europa|conference league|relegation|3rd|placement|barrage|sudamericana|plate|lower|descenso|troféu|championship - final|super final", re.IGNORECASE)
OTHER_TOURNAMENT: Final = ("Apertura", "Clausura", "1st Phase", "2nd Phase")
LAST_OF_TWO: Final = ("1st Round", "2nd Round", "1° Turno", "2° Girone")
"""Ecuador until 2024: its final is between the winners of two tables, and comes out of neither."""
WON: Final[dict[str, tuple[Line, ...]]] = {"champion": (("won", 1),)}
UNTIL_THE_END: Final = (*FIRST, 1.0)
TO_THE_END: Final = (lab.When("until half-way", (0.0, 0.1, 0.25, 0.5), True), lab.When("from there to the end of the table", (0.75, 0.9, 1.0), True))


@dataclass(frozen=True, slots=True)
class Knockout:
    table: Closed
    rounds: tuple[sf.Round, ...]
    begins: datetime
    won: dict[int, float]
    promotion: bool


def _final_goals(r: Mapping[str, str]) -> tuple[int, int]:
    return int(r.get("fh") or r["gh"]), int(r.get("fa") or r["ga"])


def _winner(mine: Sequence[Mapping[str, str]]) -> dict[int, float]:
    """Who won a tie by its matches; half each when it went to penalties that are not in the file."""
    gap: Counter[int] = Counter({int(mine[0]["home"]): 0, int(mine[0]["away"]): 0})
    shootout: Counter[int] = Counter()
    for r in mine:
        h, a = _final_goals(r)
        gap[int(r["home"])] += h - a
        gap[int(r["away"])] += a - h
        if r.get("ph"):
            shootout[int(r["home"])] += int(r["ph"])
            shootout[int(r["away"])] += int(r["pa"])
    for count in (gap, shootout):
        (one, n), (other, m) = count.most_common(2) if len(count) == 2 else ((0, 0), (0, 0))
        if n != m:
            return {one: 1.0, other: 0.0}
    return dict.fromkeys(gap, 0.5)


def failures_knockout(rows: Sequence[Mapping[str, Any]], *, interval: bool = True) -> list[str]:
    """The same rule for the winner of a phase of knock-outs; nothing is said of points."""
    return lab.failures(rows, interval=interval, families=WON, when=TO_THE_END)


def _follows(phase: str, table: Closed, rule: After) -> bool:
    """Whether a phase of the season is one of the rounds after this table, by the provider's name."""
    halves = table.phase in ("Apertura", "Clausura")
    if ([w for w in OTHER_TOURNAMENT if phase.startswith(w)] and not phase.startswith(table.phase)) or (halves and phase.startswith("Championship")):
        return False  # the other tournament of the year, or the match between the champions of both
    if ("promotion" in phase.lower()) != rule.promotion and table.league != 99:
        return False
    return bool(AFTER_WORDS.search(phase)) and not NOT_THE_TITLE.search(phase.removeprefix("Championship - ").removeprefix("Promotion "))


def knockouts(rows: Sequence[Mapping[str, str]], provider: Sequence[Mapping[str, str]], *, why: Counter[str] | None = None) -> list[Knockout]:
    """Every tournament of ``PLAYED_AFTER`` that is over, with the rounds that followed its table. Pure."""
    phases: dict[tuple[int, str], list[Mapping[str, str]]] = defaultdict(list)
    for r in rows:
        phases[(int(r["cs"]), re.sub(r"\s*-?\s*\d+$", "", r["round"] or "?").strip())].append(r)
    tables = [t for t in lab.closed_tables(rows, provider) if t.sample is not None and t.league in PLAYED_AFTER and t.phase not in LAST_OF_TWO]
    out, said = [], why if why is not None else Counter()
    for table in tables:
        rule, clubs, over = PLAYED_AFTER[table.league], set(table.clubs), table.matches[-1].kickoff_at
        nexts = [t.matches[0].kickoff_at for t in tables if t.league == table.league and t.matches[0].kickoff_at > over]
        rounds = []
        for (cs, phase), mine in phases.items():
            if cs != table.cs or phase == table.phase or not _follows(phase, table, rule):
                continue
            own = [r for r in mine if r["status"] in lab.DONE and r["gh"] and {int(r["home"]), int(r["away"])} <= clubs]
            begins = datetime.fromtimestamp(min(int(r["ko"]) for r in mine), UTC)
            if own and len(own) == len([r for r in mine if r["status"] != "CANC"]) and begins > over - timedelta(days=1) and (not nexts or begins < min(nexts) + timedelta(days=5)):
                rounds.append((begins, sorted(own, key=lambda r: int(r["ko"]))))
        found = _rounds(table, rule, [mine for _, mine in sorted(rounds, key=lambda x: x[0])])
        if isinstance(found, str):
            said[found] += 1
            continue
        said["taken"] += 1
        out.append(Knockout(table, found[0], min(b for b, _ in rounds), found[1], rule.promotion))
    return out


def _rounds(table: Closed, rule: After, played: Sequence[Sequence[Mapping[str, str]]]) -> tuple[tuple[sf.Round, ...], dict[int, float]] | str:
    """The rounds as the production code takes them and who won the last one; or why not. Each round's clubs are the winners of the one before and the ones
    that enter, and of these the ones that enter last are the best placed."""
    if not played:
        return "nothing after the table"
    stages: list[tuple[str, int, int, set[int]]] = []  # kind, ties or groups, matches of each two, its clubs
    for mine in played:
        groups = lab.together([lab.match_of(r) for r in mine])
        each = Counter(frozenset((int(r["home"]), int(r["away"]))) for r in mine)
        if all(len(g) == 2 for g in groups) and len(set(each.values())) == 1 and max(each.values()) <= 2:
            stages.append(("ties", len(groups), max(each.values()), set().union(*groups)))
        elif len(groups) == 2 and all(len(g) == 4 for g in groups) and set(each.values()) == {2}:
            stages.append(("groups", 2, 2, set().union(*groups)))
        else:
            return "a round that is not of ties or of two groups of four"
    if len(stages) > 1 and stages[-1][3] == stages[-2][3] and stages[-1][2] == stages[-2][2] == 1:  # the two matches of a final, filed under two names
        stages, played = [*stages[:-2], ("ties", 1, 2, stages[-1][3])], [*played[:-2], [*played[-2], *played[-1]]]
    if rule.challenge and len(stages) > 1 and stages[-1][1] == stages[-2][1] == 1:
        stages, final = stages[:-1], played[-1]
    else:
        final = played[-1]
    if stages[-1][0] != "ties" or stages[-1][1] != 1:
        return "no final"
    enter: list[int] = []
    seen: set[int] = set()
    for _, _, _, clubs in stages:
        enter.append(len(clubs - seen))
        seen |= clubs
    if any(2 * n != (stages[i - 1][1] if i else 0) + enter[i] for i, (kind, n, _, _) in enumerate(stages) if kind == "ties"):
        return "the winners of a round are not the clubs of the next"
    places: list[tuple[int, ...]] = [()] * len(stages)
    first = rule.place
    for i in range(len(stages) - 1, -1, -1):
        places[i] = tuple(range(first, first + enter[i]))
        first += enter[i]
    rounds: list[sf.Round] = []
    for i, (kind, n, legs, _) in enumerate(stages):
        last = i == len(stages) - 1
        if kind == "groups":
            rounds.append(sf.Groups(4 * n, n))
        else:
            rounds.append(sf.Ties(places[i], 2 if legs == 2 else 1, "seeds" if last else rule.first if i == 0 else rule.pairs, rule.last if last else rule.level, neutral=rule.neutral and last))
    if rule.challenge:
        rounds.append(sf.Challenge(rule.last))
    return tuple(rounds), _winner(final)


def examine_knockout(leagues: Leagues, season: Knockout, *, sims: int) -> list[dict[str, Any]]:
    table, clubs = season.table, season.table.clubs
    index, settings = {t: i for i, t in enumerate(clubs)}, ss.settings_of("women" if season.table.women else "men")
    start = min(m.kickoff_at for m in leagues.matches[table.league] if m.season == table.season)
    happened: dict[Line, NDArray[np.float64]] = {("won", 1): np.array([season.won.get(c, 0.0) for c in clubs])}
    out = []
    for moment in UNTIL_THE_END:
        at = season.begins if moment == 1 else table.matches[min(math.ceil(moment * len(table.matches)), len(table.matches) - 1)].kickoff_at
        seen = leagues.known(table, clubs, at=at, start=start, settings=settings)
        said: dict[str, Any] = {}
        for name, numbers in (("model", settings), ("equal", lab.EQUAL)):
            strengths = ss.fit(seen.results, clubs, seen.new, at=at, settings=numbers)
            if strengths is None:
                break
            if name == "equal":
                strengths = replace(strengths, precision=strengths.precision * 1e9)
            seasons = ss.Seasons(strengths, sims=sims, seed=lab.SEED)
            done, left = [m for m in table.matches if m.kickoff_at < at], [m for m in table.matches if m.kickoff_at >= at]
            ends = _add(np.repeat(lab.standing(clubs, done)[None, :, :], sims, axis=0), index, left, seasons)
            winner = sf.play_off(_ended(clubs, ends), season.rounds, seasons, first_week=seasons.weeks_to(table.matches[-1].kickoff_at) + 1)
            said[name] = {("won", 1): np.bincount(winner, minlength=len(clubs)) / sims}
        if "equal" in said:
            out.append({"table": (table.cs, table.phase, clubs[0]), "season": table.cs, "league": table.league, "sample": table.sample, "moment": moment,
                        "promotion": season.promotion, "ended_at": season.begins.isoformat(), "happened": happened, **said})
    return out


_LEAGUES: list[Leagues] = []


def _start(folder: str) -> None:
    _LEAGUES.append(Leagues(lab.read_rows(Path(folder) / "matches.csv.gz")))


def _one(job: tuple[Split | Knockout, int]) -> list[dict[str, Any]]:
    season, sims = job
    return examine(_LEAGUES[0], season, sims=sims) if isinstance(season, Split) else examine_knockout(_LEAGUES[0], season, sims=sims)


def cmd_exam(args: argparse.Namespace) -> int:
    rows, tables = lab.read_rows(args.folder / "matches.csv.gz"), lab.read_rows(args.folder / "tables.csv.gz")
    found: Sequence[Split | Knockout] = splits(rows, tables) if args.part == "split" else knockouts(rows, tables)
    since, until = SAMPLES[args.sample]
    wanted = [s for s in found if since <= (s.matches[-1].kickoff_at if isinstance(s, Split) else s.begins) < until]
    with ProcessPoolExecutor(args.workers, initializer=_start, initargs=(str(args.folder),)) as pool:
        said = [r for some in pool.map(_one, [(s, args.sims) for s in wanted], chunksize=2) for r in some]
    families, moments = (FAMILIES, MOMENTS) if args.part == "split" else (WON, UNTIL_THE_END)
    seasons, check = len({r["table"] for r in said}), failures if args.part == "split" else failures_knockout
    failed = check(said, interval=args.sample == "past") if seasons >= ENOUGH[args.part] else []
    record = {"protocol": KEY, "part": args.part, "sample": args.sample, "model": ss.VERSION, "seasons": seasons, "leagues": len({r["league"] for r in said}),
              "moments": list(moments), "bands": lab.bands_of(said, families) if said else {}, "sims": args.sims,
              **({"points_inside": lab.inside_of(said, moments)} if args.part == "split" and said else {}),
              "verdict": verdict_of(args.part, args.sample, seasons, failed), "failures": failed}
    args.out.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: record[k] for k in ("part", "sample", "seasons", "leagues", "verdict", "failures")}, ensure_ascii=False))
    return 0 if not failed else 1


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lab_season_finals", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("part", choices=("split", "knockout"))
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sample", choices=tuple(SAMPLES), default="2027")
    ap.add_argument("--sims", type=int, default=4000)
    ap.add_argument("--workers", type=int, default=2)
    return cmd_exam(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
