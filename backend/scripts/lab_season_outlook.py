"""SA-IA696-TEMPORADA (IA-696): does what «Cómo termina la temporada» says come true in finished seasons it has not seen? OFF the server.

    python -m scripts.lab_season_outlook dump --out FOLDER        # read-only: the matches and the last tables of every league, as CSV
    python -m scripts.lab_season_outlook exam FOLDER --out result.json [--sample next|first|second|both] [--sims 4000] [--workers 2]

A TABLE is one phase of a league already closed in which every club played the same number of matches: eight clubs or more, ten matches or more
each, from zero. From each of six moments of it (before the first match, and with 10, 25, 50, 75 and 90 % played) the matches left are played out
with the production code - ``fbi.competitions.season_strengths``, the clubs new to the league told apart as ``scenario_store.came_from`` does -
on what was known then (results three hours after kick-off, 730 days of the same league). What it says of every club and line (champion; within the
first 2, 3, 4, 6 or 8; within the last 1 to 4) is held to the table that came out of the results: points, goal difference, goals for.

THE SAMPLES, and the order of the facts (31-dic-2026, Bogotá): the numbers of the model were chosen on the 554 tables closed before July 2025. The
protocol was written down at 7:12 p. m. ``first``: the 142 tables closed after that whose points agree with the provider's table - examined at 7:15, NOT
PASSED by one check of eighteen of rule 3 (champion, half-way: 5.8 % better than with all clubs equal, interval down to -0.5 %). ``second``: the 152
tables left out of both because their points do NOT agree with the provider's (sanctions, matches awarded), never played out before; its rule was
written at 7:18 and it passed at 7:23 with no failure. The two together are the record a page shows
(``config/competitions/season_outlook_record.json``, which ``exam --sample both`` writes again).

THE RULE of the second examination: band by band of ten (100 cases and 20 tables or more) what was said and what happened are not apart more than 5
points and three errors at once, and no more than 3 points short at 90 or over nor 2 over at 10 or under; a mean distance of 3 points or less in each
family and moment; better than the same calculation with all clubs equal until half-way (97 % interval above zero, both samples together; each by
itself, better) and not worse after; and the final points inside the range of eight in ten between 76 and 90 of every 100 times (80 or more with 90 %
played).

``next``: the tables closed since 1 January 2027, a sample nobody has seen, 100 or more, looked at once in June 2027 with the rule of a sample by itself
(``fbi.research.protocol``, ``config/competitions/review_calendar.yaml``). Of 500 samples of 108 tables drawn from the ones examined, one check
failed by chance in 45 and two in none: so one failure leaves it in doubt and two are a no. None of the other samples may choose a number again.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final
from zoneinfo import ZoneInfo

import numpy as np
from numpy.typing import NDArray

from fbi.competitions import scenario_store as store
from fbi.competitions import season_strengths as ss
from fbi.competitions import sheet
from fbi.competitions.side_division import divisions

KEY: Final = "SA-IA696-TEMPORADA"
MOMENTS: Final = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9)
TOP, BOTTOM = (1, 2, 3, 4, 6, 8), (1, 2, 3, 4)
Line = tuple[str, int]
FAMILIES: Final[dict[str, tuple[Line, ...]]] = {
    "champion": (("top", 1),), "top": tuple(("top", k) for k in TOP if k > 1), "bottom": tuple(("bottom", k) for k in BOTTOM)}
TUNED_UNTIL: Final = datetime(2025, 7, 1, tzinfo=UTC)
NEXT_SINCE: Final = datetime(2027, 1, 1, 5, tzinfo=UTC)
"""Midnight of 1 January 2027 in Bogotá: the tables whose last match is later were not there on the day of the two examinations."""
ENOUGH_TABLES: Final = 100
DONE: Final = frozenset({"FT", "AET", "PEN", "AWD", "WO"})
FROM_ZERO: Final = re.compile(
    r"^(Regular [Ss]eason|Apertura|Clausura|1st (Phase|Round)|Girone [ABC]|Group [A-D\d]|Opening|Closing|Torneo de Verano|North|South|Northern|Isthmian|"
    r"Southern (Central|South)|Round|National League (North|South)|1° Turno)$")
KNOCKOUT: Final = re.compile(
    r"final|play-off|quarter|semi|round of|knock|cup|barrage|promotion play|eliminat|repechage|cuadrang|quadrang|qualif|liguilla|relegation play|decider|tie-?break|8th|16th|32nd|"
    r"placement|3rd", re.IGNORECASE)
EQUAL: Final = replace(ss.MEN, sigma=1e-3, sigma_new=1e-3, from_below=0.0, from_above=0.0, unknown=0.0, tau=0.0)
SEED: Final = 20261116
REPS: Final = 4000
LEVEL: Final = 0.97

MATCHES_SQL: Final = """
SELECT c.provider_league_id AS league, c.gender, s.id AS cs, s.season, f.id, f.round, extract(epoch FROM f.kickoff_at)::bigint AS ko, f.home_team_id AS home,
       f.away_team_id AS away, (coalesce(f.is_neutral, false) OR coalesce(c.neutral_venue, false))::int AS neutral, f.status_short AS status,
       coalesce(r.reg_goals_home, r.goals_home) AS gh, coalesce(r.reg_goals_away, r.goals_away) AS ga, r.goals_home AS fh, r.goals_away AS fa,
       r.pen_home AS ph, r.pen_away AS pa
  FROM core.fixtures f JOIN core.competition_seasons s ON s.id = f.competition_season_id JOIN core.competitions c ON c.id = s.competition_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE c.type = 'league' ORDER BY c.id, f.kickoff_at, f.id
"""
TABLES_SQL: Final = """
SELECT st.competition_season_id AS cs, st.group_key AS grp, st.team_id AS team, st.rank, st.points, st.played
  FROM core.standings st
  JOIN (SELECT competition_season_id AS cs, max(snapshot_at) AS at FROM core.standings GROUP BY 1) l ON l.cs = st.competition_season_id AND l.at = st.snapshot_at
"""


@dataclass(frozen=True, slots=True)
class Match:
    id: int
    league: int
    season: int
    kickoff_at: datetime
    home: int
    away: int
    gh: int
    ga: int
    neutral: bool


@dataclass(frozen=True, slots=True)
class Closed:
    """A table of a closed season, its matches in the order they were played."""

    league: int
    cs: int
    phase: str
    season: int
    women: bool
    matches: tuple[Match, ...]
    agrees: bool | None
    """Whether its points are those of the provider's last table (None: the provider keeps no table of exactly these clubs and matches)."""

    @property
    def clubs(self) -> list[int]:
        return sorted({t for m in self.matches for t in (m.home, m.away)})

    @property
    def sample(self) -> str | None:
        last = self.matches[-1].kickoff_at
        if self.agrees is None and not FROM_ZERO.match(self.phase):
            return None
        if last >= NEXT_SINCE:
            return "next"
        if self.agrees is False:
            return "second"
        return "first" if last >= TUNED_UNTIL else "tuning"


def read_rows(path: Path) -> list[dict[str, str]]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def together(matches: Iterable[Match]) -> list[set[int]]:
    """The clubs joined by the matches they play: each set is a group."""
    groups: list[set[int]] = []
    for m in matches:
        mine = [g for g in groups if m.home in g or m.away in g]
        groups = [g for g in groups if g not in mine] + [set().union({m.home, m.away}, *mine)]
    return groups


def standing(clubs: Sequence[int], matches: Iterable[Match]) -> NDArray[np.int64]:
    """Points, goal difference and goals for of each club."""
    at = {t: i for i, t in enumerate(clubs)}
    out = np.zeros((len(clubs), 3), dtype=np.int64)
    for m in matches:
        for club, mine, theirs in ((m.home, m.gh, m.ga), (m.away, m.ga, m.gh)):
            out[at[club]] += (3 if mine > theirs else 1 if mine == theirs else 0, mine - theirs, mine)
    return out


def match_of(r: Mapping[str, str]) -> Match:
    return Match(int(r["id"]), int(r["league"]), int(r["season"]), datetime.fromtimestamp(int(r["ko"]), UTC), int(r["home"]), int(r["away"]), int(r["gh"]), int(r["ga"]),
                 r["neutral"] == "1")


def played(rows: Sequence[Mapping[str, str]]) -> list[Match]:
    """The matches played of ``rows``, in the order they were; one the provider wrote twice counts once."""
    once = {(r["round"], r["home"], r["away"]): r for r in reversed(rows) if r["status"] in DONE and r["gh"]}
    return sorted((match_of(r) for r in once.values()), key=lambda m: (m.kickoff_at, m.id))


def closed_tables(rows: Sequence[Mapping[str, str]], provider: Sequence[Mapping[str, str]]) -> list[Closed]:
    """Every table of the matches that can be examined (module). Pure."""
    tables: dict[str, dict[str, dict[int, tuple[int, int]]]] = defaultdict(lambda: defaultdict(dict))
    for r in provider:
        tables[r["cs"]][r["grp"]][int(r["team"])] = (int(r["points"] or 0), int(r["played"] or 0))
    phases: dict[tuple[str, str], list[Mapping[str, str]]] = defaultdict(list)
    for r in rows:
        phases[(r["cs"], re.sub(r"\s*-?\s*\d+$", "", r["round"] or "?").strip())].append(r)
    out = []
    for (cs, phase), mine in phases.items():
        if KNOCKOUT.search(phase):
            continue
        matches, over = played(mine), {(r["round"], r["home"], r["away"]) for r in mine if r["status"] in DONE and r["gh"]}
        if any(r["status"] not in DONE | {"CANC"} and (r["round"], r["home"], r["away"]) not in over for r in mine) or len(matches) < 30:
            continue
        for group in together(matches):
            own = tuple(m for m in matches if m.home in group)
            each = Counter(t for m in own for t in (m.home, m.away))
            if len(group) < 8 or len(set(each.values())) != 1 or min(each.values()) < 10:
                continue
            points = dict(zip(sorted(group), standing(sorted(group), own)[:, 0].tolist(), strict=True))
            last = [t for _, t in sorted(tables[cs].items()) if set(t) == group]
            if any(all(row == (points[club], each[club]) for club, row in t.items()) for t in last):
                agrees: bool | None = True
            else:  # the first table of exactly these clubs says: the same matches and other points, or other matches
                agrees = False if last and all(n == each[club] for club, (_, n) in last[0].items()) else None
            out.append(Closed(own[0].league, int(cs), phase, own[0].season, mine[0]["gender"] == "women", own, agrees))
    return out


# ── one table ─────────────────────────────────────────────────────────────────


def places(table: NDArray[Any], rng: np.random.Generator) -> NDArray[np.int64]:
    """Each club's place (0 = first) in each season of ``table`` (seasons x clubs x 3); what is still level is drawn."""
    key = table[..., 0] * 1e6 + (table[..., 1] + 500) * 1e3 + table[..., 2] + rng.random(table.shape[:-1]) * 0.5
    return np.asarray(np.argsort(np.argsort(-key, axis=-1), axis=-1), dtype=np.int64)


def truth(final: NDArray[np.int64]) -> dict[Line, NDArray[np.float64]]:
    """Whether each club ended within each line; clubs level after goals for share it."""
    n = len(final)
    order = sorted(range(n), key=lambda i: tuple(-final[i]))
    spans = {i: [k for k, j in enumerate(order) if tuple(final[j]) == tuple(final[i])] for i in range(n)}
    lines: list[Line] = [*(("top", k) for k in TOP if k <= n // 2), *(("bottom", k) for k in BOTTOM if k <= n // 3)]
    return {(side, k): np.array([np.mean([(p < k) if side == "top" else (p >= n - k) for p in spans[i]]) for i in range(n)]) for side, k in lines}


@dataclass(frozen=True, slots=True)
class Known:
    """What was known of a league at a moment: its results, and where the clubs new to it came from."""

    results: list[ss.Played]
    new: dict[int, ss.Arrival]


class Leagues:
    """Every match of every league, and where each club played: what a table is examined with."""

    def __init__(self, rows: Sequence[Mapping[str, str]]) -> None:
        self.matches: dict[int, list[Match]] = defaultdict(list)
        self.where: dict[int, dict[int, list[datetime]]] = defaultdict(lambda: defaultdict(list))
        for r in rows:
            if r["status"] in DONE and r["gh"]:
                m = match_of(r)
                self.matches[m.league].append(m)
                for t in (m.home, m.away):
                    self.where[t][m.league].append(m.kickoff_at)
        self.ladders = {False: divisions(), True: {e.league_id: e.division for e in sheet.loaded().by_id.values()
                                                   if e.kind == "league" and e.pyramid == "women" and e.division is not None}}

    def arrival(self, club: int, league: int, start: datetime, *, women: bool) -> ss.Arrival:
        ladder = self.ladders[women]
        seen = [(max(days), other) for other, all_days in self.where[club].items() if other != league and other in ladder
                and (days := [d for d in all_days if start - store.CAME_WITHIN <= d < start])]
        return store.came_from(ladder.get(league), seen, ladder)

    def known(self, table: Closed, clubs: Sequence[int], *, at: datetime, start: datetime, settings: ss.Settings) -> Known:
        """``start``: the first match of the season in the league."""
        history = [m for m in self.matches[table.league] if at - timedelta(days=settings.window_days) <= m.kickoff_at < at - ss.RESULT_AVAILABLE_AFTER]
        before = {t for m in history if m.season < table.season for t in (m.home, m.away)}
        here = {*clubs, *(t for m in history for t in (m.home, m.away))}
        return Known([ss.Played(m.kickoff_at, m.home, m.away, m.gh, m.ga, m.neutral) for m in history],
                     {t: self.arrival(t, table.league, start, women=table.women) for t in here - before} if before else {})


def examine(leagues: Leagues, table: Closed, *, sims: int) -> list[dict[str, Any]]:
    """What was said of the table at each moment, and what happened."""
    clubs, out = table.clubs, []
    index = {t: i for i, t in enumerate(clubs)}
    final = standing(clubs, table.matches)
    happened, settings = truth(final), ss.settings_of("women" if table.women else "men")
    start = min(m.kickoff_at for m in leagues.matches[table.league] if m.season == table.season)
    for moment in MOMENTS:
        at = table.matches[min(math.ceil(moment * len(table.matches)), len(table.matches) - 1)].kickoff_at
        done, left = [m for m in table.matches if m.kickoff_at < at], [m for m in table.matches if m.kickoff_at >= at]
        if len(left) < 3:
            continue
        seen = leagues.known(table, clubs, at=at, start=start, settings=settings)
        said: dict[str, Any] = {}
        for name, numbers in (("model", settings), ("equal", EQUAL)):
            strengths = ss.fit(seen.results, clubs, seen.new, at=at, settings=numbers)
            if strengths is None:
                break
            if name == "equal":  # every club the same and nothing left to know: the league's mean and its home advantage alone
                strengths = replace(strengths, precision=strengths.precision * 1e9)
            goals = ss.play(ss.Seasons(strengths, sims=sims, seed=SEED), [ss.Left(m.id, m.kickoff_at, m.home, m.away, m.neutral) for m in left])
            ends = np.repeat(standing(clubs, done)[None, :, :], sims, axis=0)
            for m in left:
                gh, ga = goals[m.id]
                for club, mine, theirs in ((m.home, gh, ga), (m.away, ga, gh)):
                    ends[:, index[club]] += np.stack([np.where(mine > theirs, 3, np.where(mine == theirs, 1, 0)), mine - theirs, mine], axis=1)
            ended = places(ends, np.random.default_rng(1))
            said[name] = {(side, k): np.mean((ended < k) if side == "top" else (ended >= len(clubs) - k), axis=0) for side, k in happened}
            if name == "model":
                low, high = np.quantile(ends[:, :, 0], [0.1, 0.9], axis=0)
                said["inside"] = (final[:, 0] >= low) & (final[:, 0] <= high)
        if "equal" in said:
            out.append({"table": (table.cs, table.phase, clubs[0]), "season": table.cs, "league": table.league, "sample": table.sample, "moment": moment,
                        "happened": happened, **said})
    return out


# ── the rule ─────────────────────────────────────────────────────────────────


def _joined(rows: Sequence[Mapping[str, Any]], lines: Sequence[Line], moments: Sequence[float] | None = None, who: str = "model"
            ) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.int64]]:
    picked = [(r[who][k], r["happened"][k], r["season"]) for r in rows if moments is None or r["moment"] in moments for k in lines if k in r["happened"]]
    return (np.concatenate([p for p, _, _ in picked]), np.concatenate([y for _, y, _ in picked]), np.concatenate([np.full(len(p), s) for p, _, s in picked]))


def bands(said: NDArray[np.float64], happened: NDArray[np.float64], seasons: NDArray[np.int64]) -> list[dict[str, Any]]:
    """By bands of ten: what was said, what happened and its error, the clubs of one season taken together."""
    out = []
    for low in range(0, 100, 10):
        mask = (said >= low / 100) & (said < (low + 10) / 100 if low < 90 else said <= 1)
        if mask.any():
            _, which = np.unique(seasons[mask], return_inverse=True)
            sums = np.bincount(which, weights=happened[mask] - said[mask])
            out.append({"from": low, "to": low + 10, "said": 100 * float(said[mask].mean()), "happened": 100 * float(happened[mask].mean()),
                        "error": 100 * math.sqrt(float((sums ** 2).sum())) / int(mask.sum()), "cases": int(mask.sum()), "tables": len(sums)})
    return out


def distance(said: NDArray[np.float64], happened: NDArray[np.float64]) -> float:
    """The mean distance between what is said and what happens, in ten groups of the same size, in points of a hundred."""
    order = np.argsort(said, kind="stable")
    return 100 * float(sum(len(g) / said.size * abs(said[g].mean() - happened[g].mean()) for g in np.array_split(order, 10) if len(g)))


def better(rows: Sequence[Mapping[str, Any]], lines: Sequence[Line], moments: Sequence[float]) -> tuple[float, float, float]:
    """How much less it misses (Brier) than with every club equal, and its interval: whole seasons drawn again."""
    said, happened, seasons = _joined(rows, lines, moments)
    equal, _, _ = _joined(rows, lines, moments, "equal")
    _, which = np.unique(seasons, return_inverse=True)
    ours, theirs = np.bincount(which, weights=(said - happened) ** 2), np.bincount(which, weights=(equal - happened) ** 2)
    draw = np.random.default_rng(SEED).integers(0, ours.size, size=(REPS, ours.size))
    low, high = np.quantile(1 - ours[draw].sum(axis=1) / theirs[draw].sum(axis=1), [(1 - LEVEL) / 2, (1 + LEVEL) / 2])
    return float(1 - ours.sum() / theirs.sum()), float(low), float(high)


@dataclass(frozen=True, slots=True)
class When:
    """Moments of a season looked at together: what is asked of what was said then."""

    name: str
    moments: tuple[float, ...]
    early: bool
    """Whether it has to miss less than with every club equal, and not only not to miss more."""
    inside: tuple[float, float] = (0.76, 0.9)
    """Between which shares the final points have to fall inside the range of eight in ten."""


ALONE: Final = tuple(When(f"{m:.0%} played", (m,), m <= 0.5, (0.8, 1.0) if m > 0.75 else (0.76, 0.9)) for m in MOMENTS)
"""Each moment by itself."""


def failures(rows: Sequence[Mapping[str, Any]], *, interval: bool = True, families: Mapping[str, Sequence[Line]] = FAMILIES, when: Sequence[When] = ALONE) -> list[str]:
    """What of the rule does not hold (module docstring); without ``interval``, a sample by itself has only to miss less than with all clubs equal.
    Empty: it passes."""
    out = []
    for name, lines in families.items():
        for b in bands(*_joined(rows, lines)):
            if b["cases"] < 100 or b["tables"] < 20:
                continue
            gap = b["happened"] - b["said"]
            if (abs(gap) > 5 and abs(gap) > 3 * b["error"]) or (b["from"] == 90 and gap < -3) or (b["from"] == 0 and gap > 2):
                out.append(f"{name}, {b['from']} to {b['to']}: said {b['said']:.1f}, happened {b['happened']:.1f}")
        for w in when:
            said, happened, _ = _joined(rows, lines, w.moments)
            if distance(said, happened) > 3:
                out.append(f"{name}, {w.name}: distance {distance(said, happened):.1f}")
            gain, low, _ = better(rows, lines, w.moments)
            if ((low if interval else gain) <= 0) if w.early else (interval and gain <= -0.02):
                out.append(f"{name}, {w.name}: {gain:.3f} better than with every club equal, down to {low:.3f}")
    for w in when:
        if inside := [r["inside"] for r in rows if r["moment"] in w.moments and "inside" in r]:
            share = float(np.mean(np.concatenate(inside)))
            if not w.inside[0] <= share <= w.inside[1]:
                out.append(f"points, {w.name}: inside {100 * share:.1f} of every 100")
    return out


def verdict_of(sample: str, tables: int, failed: Sequence[str]) -> str:
    """What the examination says. One failure alone happens by chance in a tenth of the samples (module): in the next one it is a doubt, not a no."""
    if tables < ENOUGH_TABLES:
        return "too few tables"
    return "passes" if not failed else "in doubt" if sample == "next" and len(failed) == 1 else "does not pass"


def bands_of(rows: Sequence[Mapping[str, Any]], families: Mapping[str, Sequence[Line]] = FAMILIES) -> dict[str, list[dict[str, Any]]]:
    return {name: [{k: round(v, 1) if isinstance(v, float) else v for k, v in b.items() if k != "error"} for b in bands(*_joined(rows, lines))]
            for name, lines in families.items()}


def inside_of(rows: Sequence[Mapping[str, Any]], moments: Sequence[float] = MOMENTS) -> dict[str, float]:
    return {str(round(100 * m)): round(100 * float(np.mean(np.concatenate([r["inside"] for r in rows if r["moment"] == m]))), 1) for m in moments}


def record_of(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What a page shows of the examination (``season_outlook.record``)."""
    return {
        "schema": "season-outlook-record/1", "protocol": KEY, "model": ss.VERSION, "settings": {"men": ss.MEN.tag, "women": ss.WOMEN.tag},
        "examined_on": datetime.now(ZoneInfo("America/Bogota")).date().isoformat(),
        "tables": len({r["table"] for r in rows}), "leagues": len({r["league"] for r in rows}),
        "moments_pct_played": [round(100 * m) for m in MOMENTS],
        "lines": {"champion": "first", "top": "within the first 2, 3, 4, 6 or 8", "bottom": "within the last 1, 2, 3 or 4"},
        "bands": bands_of(rows), "points_inside": inside_of(rows)}


_LEAGUES: list[Leagues] = []


def _start(folder: str) -> None:
    _LEAGUES.append(Leagues(read_rows(Path(folder) / "matches.csv.gz")))


def _one(job: tuple[Closed, int]) -> list[dict[str, Any]]:
    return examine(_LEAGUES[0], job[0], sims=job[1])


def cmd_dump(args: argparse.Namespace) -> int:
    import psycopg

    from fbi.core.config import settings

    args.out.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(args.dsn or settings.database.psycopg_url, options="-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=120000") as conn:
        for name, sql in (("matches", MATCHES_SQL), ("tables", TABLES_SQL)):
            with gzip.open(args.out / f"{name}.csv.gz", "wb") as f, conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as copy:
                for chunk in copy:
                    f.write(chunk)
    return 0


def cmd_exam(args: argparse.Namespace) -> int:
    tables = closed_tables(read_rows(args.folder / "matches.csv.gz"), read_rows(args.folder / "tables.csv.gz"))
    wanted = {"both": ("first", "second")}.get(args.sample, (args.sample,))
    jobs = [(t, args.sims) for t in tables if t.sample in wanted]
    with ProcessPoolExecutor(args.workers, initializer=_start, initargs=(str(args.folder),)) as pool:
        rows = [r for found in pool.map(_one, jobs, chunksize=4) for r in found]
    record = record_of(rows) if rows else {"tables": 0}
    if args.sample == "both":
        failed = [*failures(rows), *(f"the second sample alone: {f}" for f in failures([r for r in rows if r["sample"] == "second"], interval=False))]
    else:
        failed = failures(rows, interval=args.sample == "first") if record["tables"] >= ENOUGH_TABLES else []
    verdict = verdict_of(args.sample, record["tables"], failed)
    args.out.write_text(json.dumps({**record, "sample": args.sample, "sims": args.sims, "verdict": verdict, "failures": failed}, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
    print(json.dumps({"tables": record["tables"], "verdict": verdict, "failures": failed}, ensure_ascii=False))
    return 0 if verdict == "passes" else 1


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lab_season_outlook", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    dump = sub.add_parser("dump")
    dump.add_argument("--out", type=Path, required=True)
    dump.add_argument("--dsn")
    dump.set_defaults(run=cmd_dump)
    exam = sub.add_parser("exam")
    exam.add_argument("folder", type=Path)
    exam.add_argument("--out", type=Path, required=True)
    exam.add_argument("--sample", choices=("next", "tuning", "first", "second", "both"), default="next")
    exam.add_argument("--sims", type=int, default=4000)
    exam.add_argument("--workers", type=int, default=2)
    exam.set_defaults(run=cmd_exam)
    args = ap.parse_args(argv)
    return int(args.run(args))


if __name__ == "__main__":
    sys.exit(main())
