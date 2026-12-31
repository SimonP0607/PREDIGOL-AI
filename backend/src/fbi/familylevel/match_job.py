"""One pass of the counts of a match stated with its match, and its switch (sixth axis, IA-578 and IA-582): ``family-match-v1``.

WHAT IT DOES. The families state each count of a match alone: the corners under ``family-level-v1``, the shots on target and the fouls under
``family-own-v1``, the cards, the yellow cards and the shots under ``family-league-v2``. This pass is the last word on them, the one the board of prices reads
(``fbi.api.services.reader_lines``). It takes what those versions have last stored of each upcoming match, reads the mean of each side and the dispersions back
off it, multiplies each mean by

1. what the match itself says of the count (``fbi.familylevel.cross``, IA-582): how strong each side is by its rating (``features.elo_ratings``), the count of
   its rival, and another count of the same match;
2. what is missing from the two sides (``fbi.familylevel.squad``, IA-578): by the two official sheets when they are known, about an hour before the match
   (``core.fixture_lineups``); before them, by the men the provider reports out (``core.player_availability_obs``) - each as of the moment of the pass;

and stores the same markets again under a version of its own. One model per count and way of knowing who plays - ``family-corners_ft-match``,
``...-match-sheet``, ``...-match-list`` -, whose version holds the numbers it states with and the measurements they come from: each stored row says by which it
was stated.

WHAT IS NOT KNOWN IS LEFT OUT. A match with a team that has too few rated matches, or without the count another is read beside, is stated without the first; one
nobody is known to be missing from, without the second; one with neither keeps the rows it had. Once it has some of these it is always stated again: when a man
comes back from the list the next pass says so. A count whose stored rows are not a count of the families' own kind is left as it is.

WHEN. After the families' passes, every three hours (``every=True``: all the upcoming matches), and every five minutes for the matches whose two sheets have
just come in (``due``). Database only: no provider, no language model, no price.

``FBI_FAMILY_MATCH`` = ``off`` (the default; anything not understood is ``off``), ``shadow`` (the rows are kept and nobody reads them) or ``on`` (the board of
prices reads them instead of the ones they come from).
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import tuple_row

from fbi.catalog.neutral_store import rule_in_force
from fbi.families import forecast as family
from fbi.families import versioning
from fbi.families.fit import Dispersion, Prediction, prediction
from fbi.familylevel import cross, job, league, own, squad
from fbi.familylevel import level as family_level
from fbi.familylevel.cross import Sides
from fbi.familylevel.squad import BASES, Basis, Squads, Usual
from fbi.features.elo import EloParams
from fbi.forecasting.match_forecast import Stored, fit_fixtures, says_something_new, store
from fbi.market import half_corners
from fbi.people import two_numbers
from fbi.predictions.forecast import HORIZON, upcoming
from fbi.stats.rival_strength import RUN_SQL

log = structlog.get_logger(__name__)

VERSION: Final = "family-match-v1"
"""The ``version`` of the rows in the forecast table: the board of prices asks for it by name."""
SWITCH: Final = "FBI_FAMILY_MATCH"
LOCK: Final = 0x1A578
"""One pass at a time: the one of every five minutes leaves the matches to the one of every three hours while it runs."""
EVERY_MINUTES: Final = 5
"""The worker looks for new sheets this often."""
AHEAD: Final = timedelta(hours=2)
"""How long before a match its sheets are looked for: the provider gives them in the last hour and a quarter."""
SOURCE: Final = "api-football"

_SPECS: Final[Mapping[str, family.Spec]] = {s.key: s for s in (*family.SPECS, *own.SPECS)}
READ_FROM: Final[Mapping[str, str]] = {"corners_ft": family_level.VERSION, "shots_on_target_ft": own.VERSION, "fouls_ft": own.VERSION,
                                       **dict.fromkeys(league.COUNTS, league.VERSION)}
"""The version each count is stated under without its match: its rows are the ones that are stated again."""
SPECS: Final[tuple[family.Spec, ...]] = tuple(_SPECS[key] for key in READ_FROM)
DESCRIPTION: Final = ("{what} | Stated again with the mean of each side multiplied by what the match itself says of the count{how} (IA-582, IA-578, "
                      "family-match-v1). Read by the board of prices, one measured line at a time, when FBI_FAMILY_MATCH is on.")
HOW: Final[Mapping[Basis, str]] = {"sheet": " and by the men their official sheets leave out or leave on the bench",
                                   "list": " and by the men the provider reports out"}

RATINGS_SQL: Final = """
SELECT t.team_id, last.rated, last.rating
  FROM unnest(%(teams)s::bigint[]) AS t(team_id)
 CROSS JOIN LATERAL (
       SELECT count(*) AS rated, (array_agg(x.rating_after ORDER BY x.kickoff_at DESC, x.fixture_id DESC))[1] AS rating
         FROM (SELECT e.rating_after, e.kickoff_at, e.fixture_id FROM features.elo_ratings e
                WHERE e.elo_version = %(version)s AND e.run_id = %(run)s AND e.team_id = t.team_id AND e.kickoff_at < %(at)s
                ORDER BY e.kickoff_at DESC, e.fixture_id DESC LIMIT %(enough)s) x) last
"""
"""The rating of some teams after their last rated match, and whether it stands on enough of them."""
GROUND_SQL: Final = """
SELECT f.id, (f.is_neutral OR c.neutral_venue OR coalesce(k.neutral, false))
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN core.fixture_venue_class k ON k.fixture_id = f.id AND k.rule_version = %(rule)s
 WHERE f.id = ANY(%(ids)s)
"""
"""Whether a match is played on neutral ground, as the model of the result is told (``fbi.features.data.load_matches``)."""
SHEETS_SQL: Final = """
SELECT l.fixture_id, l.team_side, p.provider_player_id, p.is_starter, coalesce(p.player_name, '')
  FROM core.fixture_lineups l
  JOIN core.fixture_lineup_players p ON p.fixture_id = l.fixture_id AND p.team_side = l.team_side AND p.source = l.source
 WHERE l.fixture_id = ANY(%(ids)s) AND l.source = %(source)s AND l.fetched_at <= %(at)s AND p.provider_player_id > 0
"""
ABSENT_SQL: Final = """
SELECT fixture_id, provider_player_id
  FROM (SELECT DISTINCT ON (o.fixture_id, o.provider_player_id) o.fixture_id, o.provider_player_id, o.status, o.absence_type
          FROM core.player_availability_obs o
         WHERE o.fixture_id = ANY(%(ids)s) AND o.source = %(source)s AND o.observed_at <= %(at)s
         ORDER BY o.fixture_id, o.provider_player_id, o.observed_at DESC) last
 WHERE last.status = 'LISTED' AND lower(btrim(last.absence_type)) = 'missing fixture'
"""
"""The men the provider's newest answer by the moment says will miss the match; a doubtful one is not out."""
PAST_SQL: Final = """
SELECT t.team_id, m.id, m.kickoff_at, s.provider_player_id, coalesce(s.minutes, 0), coalesce(s.shots_total, 0), coalesce(s.player_name, '')
  FROM unnest(%(teams)s::bigint[]) AS t(team_id)
 CROSS JOIN LATERAL (
       SELECT f.id, f.kickoff_at, CASE WHEN f.home_team_id = t.team_id THEN 'home' ELSE 'away' END AS side
         FROM core.fixtures f
        WHERE (f.home_team_id = t.team_id OR f.away_team_id = t.team_id) AND f.status_group = 'finished'
          AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(at)s
          AND EXISTS (SELECT 1 FROM core.fixture_player_stats x WHERE x.fixture_id = f.id AND x.source = %(source)s AND x.fetched_at <= %(at)s)
        ORDER BY f.kickoff_at DESC LIMIT %(matches)s) m
  JOIN core.fixture_player_stats s ON s.fixture_id = m.id AND s.team_side = m.side AND s.source = %(source)s
 WHERE s.provider_player_id > 0 AND s.fetched_at <= %(at)s
 ORDER BY t.team_id, m.kickoff_at DESC, m.id
"""
"""The minutes and the shots of every man in the last matches of some teams, in any competition, the newest match first. A few matches more
than the window are read: one with half a sheet does not count."""
DUE_SQL: Final = """
SELECT f.id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN LATERAL (SELECT count(*) AS sides, max(l.fetched_at) AS came FROM core.fixture_lineups l
                 WHERE l.fixture_id = f.id AND l.source = %(source)s AND l.fetched_at <= %(at)s) l ON l.sides = 2
 WHERE c.is_tracked AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND NOT EXISTS (SELECT 1 FROM models.match_forecasts m
                    WHERE m.fixture_id = f.id AND m.version = %(version)s AND m.model_name LIKE '%%-sheet' AND m.known_at >= l.came)
 ORDER BY f.kickoff_at, f.id
"""


def mode(env: Mapping[str, str] | None = None) -> str:
    said = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return said if said in ("shadow", "on") else "off"


# ── what is read ────────────────────────────────────────────────────────────────────────────────────────────────

Sheets = dict[int, dict[str, dict[int, bool]]]
"""The official sheets: match, side, man - whether he starts."""
Names = dict[int, dict[str, dict[int, str]]]
"""How they call each man."""


def sheets_and_names(conn: psycopg.Connection[Any], ids: Collection[int], at: datetime) -> tuple[Sheets, Names]:
    """The official sheets known by ``at``, and how they call their men."""
    out: Sheets = defaultdict(lambda: defaultdict(dict))
    names: Names = defaultdict(lambda: defaultdict(dict))
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SHEETS_SQL, {"ids": list(ids), "source": SOURCE, "at": at})
        for fixture_id, side, man, starts, name in cur.fetchall():
            out[int(fixture_id)][str(side)][int(man)] = bool(starts)
            names[int(fixture_id)][str(side)][int(man)] = str(name)
    return out, names


def sheets_of(conn: psycopg.Connection[Any], ids: Collection[int], at: datetime) -> Sheets:
    """The official sheets known by ``at``: match, side, man - whether he starts."""
    return sheets_and_names(conn, ids, at)[0]


def absent_of(conn: psycopg.Connection[Any], ids: Collection[int], at: datetime) -> dict[int, set[int]]:
    """The men the provider said by ``at`` would miss each match."""
    out: dict[int, set[int]] = defaultdict(set)
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(ABSENT_SQL, {"ids": list(ids), "source": SOURCE, "at": at})
        for fixture_id, man in cur.fetchall():
            out[int(fixture_id)].add(int(man))
    return out


def usual_of(conn: psycopg.Connection[Any], teams: Collection[int], at: datetime) -> dict[int, Usual]:
    """What each man has been of each team in its last matches; a team with too few of them has no entry."""
    past: dict[int, dict[int, dict[int, tuple[int, int]]]] = defaultdict(dict)
    names: dict[int, dict[int, str]] = defaultdict(dict)
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(PAST_SQL, {"teams": sorted(teams), "at": at, "since": at - timedelta(days=squad.WINDOW_DAYS), "source": SOURCE,
                               "matches": squad.WINDOW + 5})
        for team, match, _, man, minutes, shots, name in cur.fetchall():
            past[int(team)].setdefault(int(match), {})[int(man)] = (int(minutes), int(shots))
            if name:
                names[int(team)].setdefault(int(man), str(name))  # the newest one
    found = {team: squad.usual(matches.values(), names[team]) for team, matches in past.items()}
    return {team: u for team, u in found.items() if u is not None}


def filed_twice(conn: psycopg.Connection[Any], sheets: Mapping[str, Mapping[int, bool]], names: Mapping[str, Mapping[int, str]], home: Usual | None,
                away: Usual | None) -> dict[str, dict[int, int]]:
    """Of the two sheets of a match, the men whose team has them under another number in the figures of its matches (IA-680): side of the sheet - his number on it, his number
    there. A man told by his number alone was missing from a match he starts, and his part of the shots of his side with him."""
    mine, theirs = sheets.get("home"), sheets.get("away")
    if home is None or away is None or not mine or not theirs:
        return {}
    teams = {"home": away, "away": home} if squad.crossed(home, away, mine, theirs) else {"home": home, "away": away}
    return {side: same for side, team in teams.items() if (same := two_numbers.in_match(conn, names.get(side, {}), team.names))}


def strengths(conn: psycopg.Connection[Any], sides: Mapping[int, tuple[int, int]], at: datetime) -> dict[int, float]:
    """How much stronger the home side of each match is, its ground counted, by the ratings known at ``at``; a match with a team that has too few rated
    matches has no entry."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(RUN_SQL, {"at": at})
        run = cur.fetchone()
        if run is None:
            return {}
        cur.execute(RATINGS_SQL, {"teams": sorted({t for pair in sides.values() for t in pair}), "version": run[0], "run": run[1], "at": at,
                                  "enough": cross.MIN_RATED})
        rating = {int(t): float(r) for t, rated, r in cur.fetchall() if rated >= cross.MIN_RATED}
        cur.execute(GROUND_SQL, {"ids": list(sides), "rule": rule_in_force(conn)})
        neutral = {int(f): bool(n) for f, n in cur.fetchall()}
    ground = EloParams().home_advantage
    return {f: cross.strength(rating[h], rating[a], advantage=0.0 if neutral.get(f) else ground) for f, (h, a) in sides.items() if h in rating and a in rating}


def due(conn: psycopg.Connection[Any], at: datetime) -> list[int]:
    """The matches of the next ``AHEAD`` whose two sheets came in after the last time they were stated with them."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(DUE_SQL, {"source": SOURCE, "at": at, "until": at + AHEAD, "version": VERSION})
        return [int(r[0]) for r in cur.fetchall()]


# ── a count as it is stored, and stated again ───────────────────────────────────────────────────────────────────

Sets = dict[tuple[str, Decimal], Mapping[str, Decimal]]
"""The newest rows of one count of one match: market and line, then outcome."""


@dataclass(frozen=True, slots=True)
class Told:
    """A count of a match as its stored rows say it."""

    mean_home: float
    mean_away: float
    dispersion: Dispersion

    @property
    def means(self) -> Sides:
        return self.mean_home, self.mean_away

    def with_factors(self, home: float, away: float) -> Prediction:
        return prediction(self.mean_home * home, self.mean_away * away, self.dispersion)


def told(spec: family.Spec, sets: Sets) -> Told | None:
    """The mean of each side and the dispersions behind the stored rows of a count, or None when the families' own arithmetic does not give
    every one of them back: nothing is stated again of what is not understood."""
    prefix = spec.family

    def ladder(unit: str) -> tuple[float, float] | None:
        stated = {line: float(p["Over"]) for (key, line), p in sets.items() if key == unit and "Over" in p}
        return half_corners.recover(stated)

    home, away = ladder(f"{prefix}_OU_HOME"), ladder(f"{prefix}_OU_AWAY")
    if home is None or away is None:
        return None
    total = ladder(f"{prefix}_OU")
    markets = frozenset(key for key, _ in sets)

    def distance(found: Told) -> float:
        """The furthest a stored row is from what the count says again; one it does not say at all is out of reach."""
        again = {(m.market_key, Decimal(str(m.line))): dict(m.outcomes) for m in spec.build([found.with_factors(1.0, 1.0)], markets)}
        return max((abs(float(x) - again[k][s]) if k in again and s in again[k] else 1.0 for k, p in sets.items() for s, x in p.items()), default=1.0)

    # a total with no dispersion of its own is the two sides added up
    tries = [Told(home[0], away[0], Dispersion(home[1], away[1], spread)) for spread in ([] if total is None else [total[1]]) + [0.0]]
    found = min(tries, key=distance)
    return found if distance(found) <= 2 * half_corners.TOLERANCE else None


@dataclass(frozen=True, slots=True)
class Measured:
    """The two measurements a pass states with."""

    cross: cross.Effects
    squad: squad.Effects

    @classmethod
    def load(cls) -> Measured:
        return cls(cross.load(), squad.load())


@dataclass(frozen=True, slots=True)
class Again:
    """One count of a match, stated with its match."""

    count: Told
    """As it is stored without it, with the dispersions it has with it."""
    match: Sides | None
    """What the match itself says of each side; None when it was not known."""
    men: Sides | None
    """What is missing from the two sides says of each; None when nobody is known to be."""
    basis: Basis | None

    @property
    def factors(self) -> Sides:
        a, b = self.match or (1.0, 1.0), self.men or (1.0, 1.0)
        return a[0] * b[0], a[1] * b[1]


def again(key: str, counts: Mapping[str, Told], stronger: float | None, known: Squads | None, effects: Measured) -> Again:
    """The count ``key`` of a match, whose counts are stored as ``counts``, with what is known of the match."""
    count = counts[key]
    effect = effects.cross.of(key)
    other = None if effect is None or effect.other is None else counts.get(effect.other)
    match = None
    if effect is not None and stronger is not None and (effect.other is None or other is not None):
        match = effect.factors(stronger, count.means, None if other is None else other.means)
        count = Told(count.mean_home, count.mean_away, effect.dispersion(count.dispersion))
    missing = None if known is None else effects.squad.of(key, known.basis)
    if known is None or missing is None:
        return Again(count, match, None, None)
    return Again(count, match, known.factors(missing), known.basis)


def model_of(spec: family.Spec, basis: Basis | None) -> str:
    return f"{spec.model}-match" + ("" if basis is None else f"-{basis}")


def spec_of(spec: family.Spec, basis: Basis | None, effects: Measured) -> str:
    """What a version is named after: the count's own spec, the way of knowing who plays and the measurements its numbers come from."""
    return f"{spec.spec},match={effects.cross.digest}" + ("" if basis is None else f",squad={basis}:{effects.squad.digest}") + (
        f",men={two_numbers.RULE}" if basis == "sheet" else "")


def record(conn: psycopg.Connection[Any], spec: family.Spec, basis: Basis | None, effects: Measured, *, code_version: str) -> int:
    """The version of the model of a count and a way of knowing who plays: the numbers it states with and the measurements they come from."""
    seen = [effects.cross.measured] + ([] if basis is None else [effects.squad.measured])
    said = effects.cross.measured["counts"][spec.key]
    hyper: dict[str, Any] = {"family_model": spec.model, "read_from": READ_FROM[spec.key], "match_version": VERSION, "cross_version": cross.VERSION, "cross": said,
                             "min_rated": cross.MIN_RATED}
    features, n = [f"match {name}" for name in said["weights"]], int(said["matches"])
    if basis is not None:
        men = effects.squad.measured["counts"][spec.key][basis]
        hyper |= {"squad_version": squad.VERSION, "basis": basis, "effect": men, "window": squad.WINDOW, "window_days": squad.WINDOW_DAYS,
                  "min_matches": squad.MIN_MATCHES, "hold": squad.HOLD} | ({"men": two_numbers.RULE} if basis == "sheet" else {})
        features += [f"own {name}" for name in men["own"]] + [f"rival {name}" for name in men["rival"]]
    return versioning.ensure_version(
        conn, model=model_of(spec, basis), description=DESCRIPTION.format(what=spec.description, how="" if basis is None else HOW[basis]),
        spec=spec_of(spec, basis, effects), hyper=hyper, feature_names=features, train_from=min(date.fromisoformat(m["from"]) for m in seen),
        train_to=max(date.fromisoformat(m["to"]) for m in seen), n_train=n, repo_commit=code_version)


def digest_of(said: Again, stronger: float | None, known: Squads | None, effects: Measured) -> str:
    """What the numbers of one count were computed from: the stored count, what was known of the match and what that does."""
    d = said.count.dispersion
    parts = [VERSION, effects.cross.digest, [round(x, 4) for x in (*said.count.means, d.home, d.away, d.total)], None if stronger is None else round(stronger, 4),
             None if said.match is None else [round(x, 5) for x in said.match]]
    if said.men is not None and known is not None:
        parts += [effects.squad.digest, known.basis, [round(x, 5) for x in (*known.home.row(), *known.away.row(), *said.men)]]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:32]


# ── the pass ────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class PassReport:
    at: datetime
    targets: int = 0
    crossed: int = 0
    """Matches stated with what the match itself says of at least one of their counts."""
    by_basis: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    """Matches stated with who is missing from them, by how it was known."""
    unknown: int = 0
    """Matches with neither: they keep the rows they had."""
    markets_written: int = 0
    rows_written: int = 0
    unchanged: int = 0
    not_understood: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    """Counts whose stored rows the families' arithmetic does not give back, by count."""
    factors: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    skipped: str = ""

    def as_log(self) -> dict[str, Any]:
        out: dict[str, Any] = {"version": VERSION, "targets": self.targets, "crossed": self.crossed, "unknown": self.unknown, "markets": self.markets_written,
                               "rows": self.rows_written, "unchanged": self.unchanged, **{f"by_{b}": n for b, n in sorted(self.by_basis.items())}}
        out |= {f"{key}_factor": [round(min(x), 3), round(max(x), 3)] for key, x in sorted(self.factors.items())}
        if self.not_understood:
            out["not_understood"] = dict(sorted(self.not_understood.items()))
        if self.skipped:
            out["skipped"] = self.skipped
        return out


def grouped(stored: Mapping[job.Key, Stored]) -> dict[int, Sets]:
    out: dict[int, Sets] = defaultdict(dict)
    for (fixture_id, key, line), s in stored.items():
        out[fixture_id][(key, line)] = s.p
    return out


def run_pass(conn: psycopg.Connection[Any], *, now: datetime, code_version: str, every: bool = True, commit: bool = True,
             fixture_ids: Sequence[int] | None = None, horizon: timedelta = HORIZON, effects: Measured | None = None) -> PassReport:
    """One pass: the counts of every upcoming match (``every``), or only of those whose sheets have just come in, stated again with their match, and
    what is new written. Each match is written whole or not at all."""
    report = PassReport(now)
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not got[0]:
        report.skipped = "another pass is running"
        return report
    try:
        ids = list(fixture_ids) if fixture_ids is not None else upcoming(conn, now, horizon) if every else due(conn, now)
        fit = fit_fixtures(conn, ids, now) if ids else set()
        ids = [i for i in ids if i in fit]
        report.targets = len(ids)
        if ids:
            _state(conn, ids, now=now, code_version=code_version, effects=effects or Measured.load(), report=report, commit=commit)
    finally:
        if commit:
            conn.rollback()  # what a match left half done; what was written is already committed
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return report


def _state(conn: psycopg.Connection[Any], ids: Sequence[int], *, now: datetime, code_version: str, effects: Measured, report: PassReport,
           commit: bool) -> None:
    sides = {f: (home, away) for rows in own.targets_of(conn, ids).values() for f, home, away in rows}
    stronger = strengths(conn, sides, now)
    (sheets, names), absent = sheets_and_names(conn, ids, now), absent_of(conn, ids, now)
    mine = job.stored(conn, list(ids), now, VERSION)
    stated = {f for f, _, _ in mine}
    asked = [f for f in ids if f in sides and (f in stronger or len(sheets.get(f, {})) == 2 or absent.get(f) or f in stated)]
    report.unknown = len(ids) - len(asked)
    if not asked:
        return
    usual = usual_of(conn, {t for f in asked if len(sheets.get(f, {})) == 2 or absent.get(f) for t in sides[f]}, now)
    base = {version: grouped(job.stored(conn, asked, now, version)) for version in sorted(set(READ_FROM.values()))}
    available = family.available_keys(conn)
    versions: dict[tuple[str, Basis | None], int] = {}
    if commit:
        conn.commit()
    for f in asked:
        home, away = sides[f]
        same = filed_twice(conn, sheets.get(f, {}), names.get(f, {}), usual.get(home), usual.get(away))
        listed = {side: squad.by_the_figures(sheet, same.get(side, {})) for side, sheet in sheets.get(f, {}).items()}
        known = squad.squads(usual.get(home), usual.get(away), sheets=listed, absent=absent.get(f, ()))
        rows = {spec.key: {k: p for k, p in base[READ_FROM[spec.key]].get(f, {}).items() if k[0].startswith(f"{spec.family}_")} for spec in SPECS}
        counts: dict[str, Told] = {}
        for spec in SPECS:
            if rows[spec.key]:
                found = told(spec, rows[spec.key])
                if found is None:
                    report.not_understood[spec.key] += 1
                else:
                    counts[spec.key] = found
        said = {key: again(key, counts, stronger.get(f), known, effects) for key in counts}
        if f not in stated:
            said = {key: x for key, x in said.items() if x.match is not None or x.men is not None}
        if not said:
            report.unknown += 1
            continue
        report.crossed += any(x.match is not None for x in said.values())
        for basis in {x.basis for x in said.values() if x.basis is not None}:
            report.by_basis[basis] += 1
        with conn.transaction():
            for spec in SPECS:
                if spec.key not in said:
                    continue
                x = said[spec.key]
                report.factors[spec.key] += x.factors
                if (spec.key, x.basis) not in versions:
                    versions[(spec.key, x.basis)] = record(conn, spec, x.basis, effects, code_version=code_version)
                _write(conn, spec, f, x, version_id=versions[(spec.key, x.basis)], digest=digest_of(x, stronger.get(f), known, effects), sets=rows[spec.key], mine=mine,
                       now=now, available=available, code_version=code_version, report=report)
        if commit:
            conn.commit()


def _write(conn: psycopg.Connection[Any], spec: family.Spec, fixture_id: int, said: Again, *, version_id: int, digest: str, sets: Sets,
           mine: Mapping[job.Key, Stored], now: datetime, available: frozenset[str], code_version: str, report: PassReport) -> None:
    """The markets of one count, only the ones the version it is read from has."""
    for probs in spec.build([said.count.with_factors(*said.factors)], available):
        line = Decimal(str(probs.line))
        if (probs.market_key, line) not in sets:
            continue
        f = family.market_forecast(fixture_id, probs, model=model_of(spec, said.basis), model_version_id=version_id, at=now, digest=digest)
        written = store(conn, f, at=now, code_version=code_version, version=VERSION, family=spec.family) if says_something_new(
            mine.get((fixture_id, probs.market_key, line)), f) else 0
        if written:
            report.rows_written += written
            report.markets_written += 1
        else:
            report.unchanged += 1


def bases_of(model_names: Iterable[str]) -> set[Basis]:
    """By which ways of knowing some stored rows were stated: what the name of their model ends with."""
    return {b for b in BASES if any(name.endswith(f"-match-{b}") for name in model_names)}


__all__ = ["AHEAD", "EVERY_MINUTES", "READ_FROM", "SPECS", "SWITCH", "VERSION", "Again", "Measured", "PassReport", "Told", "absent_of", "again", "bases_of",
           "due", "filed_twice", "mode", "model_of", "record", "run_pass", "sheets_and_names", "sheets_of", "strengths", "told", "usual_of"]
