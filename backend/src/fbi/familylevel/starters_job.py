"""One pass of what each man who starts will do, its switch and its week (sixth axis, IA-584): ``starters-v1``. SHADOW.

``FBI_FAMILY_STARTERS`` = ``off`` (the default; anything not understood is ``off``) or ``shadow``: the rows are kept in ``intel.starter_forecasts`` and nobody
but the owner's command reads them. Showing them to a reader is a decision of the owner's (n.º 7).

WHEN. Every five minutes, right after the counts of the matches whose two official sheets have just come in were stated again with them
(``fbi.familylevel.match_job``): some of the figures of a man are his side's. A match is said once per pair of sheets - when one comes in again, corrected,
it is said again -, and nothing is said before the sheets or after the kick-off.

WHAT IS READ, as of the moment and nothing later: the sheets; the newest count of each side (``family-match-v1`` or, where there is none, the version it
starts from; the goals, the two halves of ``family-level-v1`` added up); and every match of the last year and a half of the men who start, with the counts of
all the men of their side. A count is left out of a match when its side's is not known, or when the competition's last matches do not bring it
(``MIN_SHOWN``). Database only: no provider, no language model, no price.

THE WEEK. The first pass of a week with time for it (the three-hourly one) learns the correction again (``fbi.familylevel.starters.learnt``) from what was
stored and what happened, and RECORDS it: a version of the model ``family-starters``, immutable, whose id each row names. Until a week is learnt the newest
one is used, and before the first the measurement file itself.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Final

import numpy as np
import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row

from fbi.families import versioning
from fbi.familylevel import job, match_job, squad, starters
from fbi.familylevel import level as family_level
from fbi.familylevel.level import block_start
from fbi.familylevel.starters import Known, Line, Past, Said
from fbi.forecasting.match_forecast import fit_fixtures
from fbi.people import two_numbers

log = structlog.get_logger(__name__)

VERSION: Final = starters.VERSION
SWITCH: Final = "FBI_FAMILY_STARTERS"
LOCK: Final = 0x1A584
MODEL: Final = "family-starters"
SOURCE: Final = match_job.SOURCE
MIN_SHOWN: Final = 0.8
"""The part of a competition's last matches that must bring a count for it to be said there."""
SHOWN_DAYS: Final = 90
MIN_MATCHES_SHOWN: Final = 5
WAIT: Final = timedelta(hours=6)
"""A match is learnt from when its men's counts have had this long to come in."""
DESCRIPTION: Final = ("What each man of the official sheet does when he starts: the count of his side in the match x his part of it x his minutes, corrected every "
                      "week by line, position and competition (IA-584, starters-v1). Shadow: only the owner's command reads it.")
TEAM_COUNT: Final[Mapping[str, str]] = {"shots_on": "shots_on_target_ft", "fouls": "fouls_ft", "cards": "cards_lines_ft"}
"""The count of a side behind each count of its men; the goals behind the goals and the assists come from the two halves."""

DUE_SQL: Final = """
SELECT f.id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN LATERAL (SELECT count(*) AS sides, max(l.fetched_at) AS came FROM core.fixture_lineups l
                 WHERE l.fixture_id = f.id AND l.source = %(source)s AND l.fetched_at <= %(at)s) l ON l.sides = 2
 WHERE c.is_tracked AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND NOT EXISTS (SELECT 1 FROM intel.starter_forecasts s WHERE s.fixture_id = f.id AND s.version = %(version)s AND s.known_at >= l.came)
 ORDER BY f.kickoff_at, f.id
"""
MATCHES_SQL: Final = """
SELECT f.id, f.kickoff_at, cs.competition_id, f.home_team_id, f.away_team_id
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE f.id = ANY(%(ids)s)
"""
SHEETS_SQL: Final = """
SELECT l.fixture_id, l.team_side, p.provider_player_id, p.is_starter, upper(left(btrim(coalesce(p.position, '')), 1)), coalesce(p.player_name, '')
  FROM core.fixture_lineups l
  JOIN core.fixture_lineup_players p ON p.fixture_id = l.fixture_id AND p.team_side = l.team_side AND p.source = l.source
 WHERE l.fixture_id = ANY(%(ids)s) AND l.source = %(source)s AND l.fetched_at <= %(at)s AND p.provider_player_id > 0
"""
PAST_SQL: Final = """
WITH mine AS (
  SELECT s.provider_player_id AS man, s.fixture_id, s.team_side AS side, f.kickoff_at, s.minutes, coalesce(s.is_substitute, false) AS sat,
         coalesce(s.goals, 0) AS goals, coalesce(s.assists, 0) AS assists, coalesce(s.shots_on, 0) AS shots_on,
         coalesce(s.fouls_committed, 0) AS fouls, coalesce(s.yellow_cards, 0) + coalesce(s.red_cards, 0) AS cards
    FROM core.fixture_player_stats s JOIN core.fixtures f ON f.id = s.fixture_id
   WHERE s.provider_player_id = ANY(%(men)s) AND s.source = %(source)s AND s.minutes > 0 AND s.fetched_at <= %(at)s
     AND f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(at)s),
sides AS (
  SELECT s.fixture_id, s.team_side AS side, count(*) AS men, sum(coalesce(s.goals, 0)) AS goals, sum(coalesce(s.assists, 0)) AS assists,
         sum(coalesce(s.shots_on, 0)) AS shots_on, sum(coalesce(s.fouls_committed, 0)) AS fouls,
         sum(coalesce(s.yellow_cards, 0) + coalesce(s.red_cards, 0)) AS cards
    FROM core.fixture_player_stats s
   WHERE s.fixture_id = ANY(ARRAY(SELECT DISTINCT fixture_id FROM mine)) AND s.source = %(source)s AND s.minutes > 0 AND s.fetched_at <= %(at)s
   GROUP BY 1, 2),
matches AS (SELECT fixture_id, sum(men) AS men, max(shots_on) AS shots_on, max(fouls) AS fouls FROM sides GROUP BY 1)
SELECT m.man, m.kickoff_at, m.minutes, m.sat, m.goals, m.assists, m.shots_on, m.fouls, m.cards, d.goals, d.assists, d.shots_on, d.fouls, d.cards, t.shots_on > 0, t.fouls > 0
  FROM mine m JOIN sides d ON d.fixture_id = m.fixture_id AND d.side = m.side JOIN matches t ON t.fixture_id = m.fixture_id
 WHERE t.men >= %(min_men)s
 ORDER BY m.man, m.kickoff_at
"""
"""Every match of some men in the window with their counts and their side's. An empty count is a zero; whether the match brings it is said apart."""
SHOWN_SQL: Final = """
SELECT competition_id, count(*), avg((shots_on > 0)::int), avg((fouls > 0)::int)
  FROM (SELECT cs.competition_id, f.id, sum(coalesce(s.shots_on, 0)) AS shots_on, sum(coalesce(s.fouls_committed, 0)) AS fouls
          FROM core.fixtures f
          JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
          JOIN core.fixture_player_stats s ON s.fixture_id = f.id AND s.source = %(source)s AND s.minutes > 0 AND s.fetched_at <= %(at)s
         WHERE cs.competition_id = ANY(%(competitions)s) AND f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(at)s
         GROUP BY 1, 2 HAVING count(*) >= %(min_men)s) x
 GROUP BY 1
"""
"""Of the last matches of some competitions, how many bring the shots on target and the fouls of the men."""
INSERT_SQL: Final = """
INSERT INTO intel.starter_forecasts (fixture_id, team_id, side, provider_player_id, position, stat, known_at, kickoff_at, side_mean, part, minutes, mean, p_over,
                                     past_matches, side_version, version, model_version_id, input_hash, code_version)
VALUES (%(fixture_id)s, %(team_id)s, %(side)s, %(man)s, %(position)s, %(stat)s, %(known_at)s, %(kickoff_at)s, %(side_mean)s, %(part)s, %(minutes)s, %(mean)s,
        %(p_over)s, %(past)s, %(side_version)s, %(version)s, %(model_version_id)s, %(input_hash)s, %(code_version)s)
ON CONFLICT ON CONSTRAINT starter_forecasts_once DO NOTHING
"""
WEEK_SQL: Final = """
SELECT v.id, v.hyperparameters
  FROM models.model_versions v JOIN models.model_registry r ON r.id = v.model_id
 WHERE r.name = %(model)s AND v.hyperparameters->>'starters_version' = %(version)s AND v.hyperparameters->>'file' = %(file)s
   AND (v.hyperparameters->>'week')::timestamptz <= %(at)s
 ORDER BY (v.hyperparameters->>'week')::timestamptz DESC, v.id DESC LIMIT 1
"""
SAID_SQL: Final = """
SELECT DISTINCT ON (s.fixture_id, s.provider_player_id, s.stat) s.stat, s.position, cs.competition_id, s.kickoff_at, s.mean, p.goals, p.assists, p.shots_on,
       p.fouls_committed, coalesce(p.yellow_cards, 0) + coalesce(p.red_cards, 0), s.fixture_id, s.provider_player_id, s.p_over
  FROM intel.starter_forecasts s
  JOIN core.fixtures f ON f.id = s.fixture_id AND f.status_group = 'finished'
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.fixture_player_stats p ON p.fixture_id = s.fixture_id AND p.provider_player_id = s.provider_player_id AND p.source = %(source)s AND p.minutes > 0
   AND NOT coalesce(p.is_substitute, false)
 WHERE s.version = %(version)s AND s.kickoff_at >= %(since)s AND s.kickoff_at < %(until)s
 ORDER BY s.fixture_id, s.provider_player_id, s.stat, s.known_at DESC
"""
"""The last thing said of each man who did start, and what he did."""
BRINGS_SQL: Final = """
SELECT s.fixture_id, sum(coalesce(s.shots_on, 0)) > 0, sum(coalesce(s.fouls_committed, 0)) > 0
  FROM core.fixture_player_stats s
 WHERE s.fixture_id = ANY(%(ids)s) AND s.source = %(source)s AND s.minutes > 0
 GROUP BY 1 HAVING count(*) >= %(min_men)s
"""


def mode(env: Mapping[str, str] | None = None) -> str:
    return "shadow" if (os.environ if env is None else env).get(SWITCH, "off").strip().lower() == "shadow" else "off"


# ── what is read ────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Man:
    """A man who starts, as his official sheet has him."""

    id: int
    side: str
    position: str
    also: int | None = None
    """His number in the figures of his team's matches, when the sheet has him under another (IA-680): what he has done is filed under the two."""

    @property
    def numbers(self) -> tuple[int, ...]:
        return (self.id,) if self.also is None else (self.id, self.also)


@dataclass(frozen=True, slots=True)
class Match:
    id: int
    kickoff: datetime
    competition: int
    home: int
    away: int

    def team(self, side: str) -> int:
        return self.home if side == "home" else self.away


def matches_of(conn: psycopg.Connection[Any], ids: Collection[int]) -> dict[int, Match]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(MATCHES_SQL, {"ids": list(ids)})
        return {int(r[0]): Match(int(r[0]), r[1], int(r[2]), int(r[3]), int(r[4])) for r in cur.fetchall()}


def due(conn: psycopg.Connection[Any], at: datetime) -> list[int]:
    """The matches of the next two hours whose two sheets came in after the last time their men were said."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(DUE_SQL, {"source": SOURCE, "at": at, "until": at + match_job.AHEAD, "version": VERSION})
        return [int(r[0]) for r in cur.fetchall()]


def starting(conn: psycopg.Connection[Any], matches: Mapping[int, Match], at: datetime) -> dict[int, list[Man]]:
    """The eleven men of each side, of the matches whose two sheets have them. Two sheets filed under the other side (one match of 1,500) are put right with
    what the men have been of each team."""
    sheets: dict[int, dict[str, dict[int, tuple[bool, str]]]] = defaultdict(lambda: defaultdict(dict))
    names: match_job.Names = defaultdict(lambda: defaultdict(dict))
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SHEETS_SQL, {"ids": list(matches), "source": SOURCE, "at": at})
        for fixture_id, side, man, starts, position, name in cur.fetchall():
            sheets[int(fixture_id)][str(side)][int(man)] = (bool(starts), str(position) if str(position) in starters.POSITIONS else "?")
            names[int(fixture_id)][str(side)][int(man)] = str(name)
    whole = {f: s for f, s in sheets.items() if all(sum(starts for starts, _ in s.get(side, {}).values()) == squad.MIN_MEN for side in ("home", "away"))}
    usual = match_job.usual_of(conn, {t for f in whole for t in (matches[f].home, matches[f].away)}, at) if whole else {}
    out: dict[int, list[Man]] = {}
    for f, by_side in whole.items():
        home, away = usual.get(matches[f].home), usual.get(matches[f].away)
        sheet = {side: {m: x[0] for m, x in men.items()} for side, men in by_side.items()}
        crossed = home is not None and away is not None and squad.crossed(home, away, sheet["home"], sheet["away"])
        same = match_job.filed_twice(conn, sheet, names[f], home, away)
        out[f] = [Man(man, {"home": "away", "away": "home"}[side] if crossed else side, position, same.get(side, {}).get(man))
                  for side in ("home", "away") for man, (starts, position) in sorted(by_side[side].items()) if starts]
    return out


def past_of(conn: psycopg.Connection[Any], men: Collection[int], at: datetime) -> dict[int, list[tuple[Past, float]]]:
    """Every match of each man in the window, with what it weighs."""
    out: dict[int, list[tuple[Past, float]]] = defaultdict(list)
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(PAST_SQL, {"men": sorted(men), "source": SOURCE, "at": at, "since": at - timedelta(days=starters.HISTORY_DAYS), "min_men": starters.MIN_MEN})
        for man, kickoff, minutes, sat, *rest in cur.fetchall():
            his, side, brings = rest[:5], rest[5:10], {"shots_on": bool(rest[10]), "fouls": bool(rest[11])}
            known = [i for i, s in enumerate(starters.STATS) if brings.get(s, True)]
            past = Past(kickoff, int(minutes), not sat, {starters.STATS[i]: int(his[i]) for i in known}, {starters.STATS[i]: int(side[i]) for i in known})
            out[int(man)].append((past, starters.weight(kickoff, at)))
    return out


def shown_in(conn: psycopg.Connection[Any], competitions: Collection[int], at: datetime) -> dict[int, frozenset[str]]:
    """The counts of the men that the last matches of each competition bring; none of a competition with too few of them."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SHOWN_SQL, {"competitions": sorted(competitions), "source": SOURCE, "at": at, "since": at - timedelta(days=SHOWN_DAYS), "min_men": starters.MIN_MEN})
        out: dict[int, frozenset[str]] = {}
        for competition, n, shots_on, fouls in cur.fetchall():
            if n >= MIN_MATCHES_SHOWN:
                seen = {"shots_on": float(shots_on), "fouls": float(fouls)}
                out[int(competition)] = frozenset(s for s in starters.STATS if seen.get(s, 1.0) >= MIN_SHOWN)
    return out


def side_counts(conn: psycopg.Connection[Any], ids: Collection[int], at: datetime) -> dict[int, dict[str, tuple[float, float, str]]]:
    """What each side of each match is said to count by ``at``: by count of the men, the home side's, the away side's and the version that says it."""
    out: dict[int, dict[str, tuple[float, float, str]]] = defaultdict(dict)
    versions = (match_job.VERSION, *sorted(set(match_job.READ_FROM.values()) | {family_level.VERSION}))
    said = {v: match_job.grouped(job.stored(conn, list(ids), at, v)) for v in versions}
    specs = {s.key: s for s in match_job.SPECS}
    for f in ids:
        for stat, key in TEAM_COUNT.items():
            spec = specs[key]
            for version in (match_job.VERSION, match_job.READ_FROM[key]):
                sets = {k: p for k, p in said[version].get(f, {}).items() if k[0].startswith(f"{spec.family}_")}
                told = match_job.told(spec, sets) if sets else None
                if told is not None:
                    out[f][stat] = (told.mean_home, told.mean_away, version)
                    break
        halves = {k[0]: -float(np.log(1.0 - min(float(p["Over"]), 0.999))) for k, p in said[family_level.VERSION].get(f, {}).items()
                  if k[0] in ("OU_HOME_1H", "OU_AWAY_1H", "OU_HOME_2H", "OU_AWAY_2H") and float(k[1]) == 0.5 and "Over" in p}
        if len(halves) == 4:  # each half is a Poisson: the chance of a goal gives its mean back
            out[f]["goals"] = out[f]["assists"] = (halves["OU_HOME_1H"] + halves["OU_HOME_2H"], halves["OU_AWAY_1H"] + halves["OU_AWAY_2H"], family_level.VERSION)
    return out


# ── the week ────────────────────────────────────────────────────────────────────────────────────────────────────

def _file_week(known: Known) -> datetime:
    return datetime.fromisoformat(str(known.measured["at"]))


def _hyper(known: Known, week: datetime, *, starts: int, own_since: datetime | None) -> dict[str, Any]:
    return {"starters_version": VERSION, "men": two_numbers.RULE, "file": known.file, "week": week.isoformat(), "starts": starts, "own_since": None if own_since is None else own_since.isoformat(),
            "half_life_days": starters.HALF_LIFE_DAYS, "history_days": starters.HISTORY_DAYS, "learn_days": starters.LEARN_DAYS,
            "league_days": starters.LEAGUE_DAYS, "league_hold": starters.LEAGUE_HOLD,
            "stats": {s: {"hold": h.hold, "phi": h.phi, "base": dict(h.base)} for s, h in known.stats.items()},
            "lines": {f"{s}:{ln}": starters.line_as_json(x) for (s, ln), x in known.lines.items()}}


def record(conn: psycopg.Connection[Any], known: Known, week: datetime, *, starts: int, own_since: datetime | None, code_version: str) -> int:
    """Write what a week says with and return the id of its version."""
    since: date = (week - timedelta(days=starters.LEAGUE_DAYS)).date()
    return versioning.ensure_version(conn, model=MODEL, description=DESCRIPTION, spec=f"{VERSION}@{week:%Y-%m-%d}:{known.digest}",
                                     hyper=_hyper(known, week, starts=starts, own_since=own_since),
                                     feature_names=["side's count", "his part of it", "his minutes", "position", "competition level"], train_from=since,
                                     train_to=week.date(), n_train=max(starts, 1), repo_commit=code_version)


def in_force(conn: psycopg.Connection[Any], at: datetime, base: Known, *, code_version: str) -> tuple[int, Known]:
    """What is said with at ``at``: the newest week that was learnt from this measurement file or, before the first, the file itself (recorded the first time)."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(WEEK_SQL, {"model": MODEL, "version": VERSION, "file": base.file, "at": at})
        row = cur.fetchone()
    if row is None:
        return record(conn, base, _file_week(base), starts=int(base.measured["starts"]), own_since=None, code_version=code_version), base
    lines: dict[tuple[str, float], Line] = {}
    for key, body in dict(row[1])["lines"].items():
        stat, line = key.split(":")
        lines[(stat, float(line))] = starters.line_from_json(body)
    return int(row[0]), Known(base.stats, lines, base.left_out, base.measured, starters.digest_of(lines, base.stats), base.file)


def said_and_done(conn: psycopg.Connection[Any], *, since: datetime, until: datetime) -> dict[str, list[tuple[Any, ...]]]:
    """By count, of each man who did start a match between two moments: (match, man, position, competition, kick-off, mean, chances, his count); a match that
    does not bring a count has none of it."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SAID_SQL, {"version": VERSION, "source": SOURCE, "since": since, "until": until})
        rows = cur.fetchall()
        cur.execute(BRINGS_SQL, {"ids": sorted({int(r[10]) for r in rows}), "source": SOURCE, "min_men": starters.MIN_MEN})
        brings = {int(f): {"shots_on": bool(on), "fouls": bool(fouls)} for f, on, fouls in cur.fetchall()}
    out: dict[str, list[tuple[Any, ...]]] = defaultdict(list)
    for stat, position, competition, kickoff, mean, goals, assists, shots_on, fouls, cards, f, man, chances in rows:
        if int(f) not in brings or not brings[int(f)].get(stat, True):
            continue
        count = {"goals": goals, "assists": assists, "shots_on": shots_on, "fouls": fouls, "cards": cards}[stat]
        out[str(stat)].append((int(f), int(man), str(position), int(competition), kickoff, float(mean), {float(k): float(v) for k, v in chances.items()}, int(count or 0)))
    return out


def learn_week(conn: psycopg.Connection[Any], *, now: datetime, code_version: str, base: Known | None = None) -> dict[str, Any]:
    """Learn and record the correction of the week ``now`` is in, once. The measurement file counts for the days of its windows that what was stored here does
    not cover yet, and weighs nothing once it covers them."""
    known = base or starters.load()
    week = block_start(now)
    if week <= _file_week(known):
        return {"week": week.isoformat(), "learnt": False, "why": "the measurement file is of this week"}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(WEEK_SQL, {"model": MODEL, "version": VERSION, "file": known.file, "at": now})
        row = cur.fetchone()
    if row is not None and datetime.fromisoformat(str(dict(row[1])["week"])) >= week:
        return {"week": week.isoformat(), "learnt": False, "why": "already learnt"}
    got = said_and_done(conn, since=week - timedelta(days=starters.LEAGUE_DAYS), until=min(week, now - WAIT))
    every = [r[4] for rows in got.values() for r in rows]
    if not every:
        return {"week": week.isoformat(), "learnt": False, "why": "nothing stored has been played yet"}
    covered = (week - min(every)).total_seconds() / 86400.0
    kept, kept_leagues = max(0.0, 1.0 - covered / starters.LEARN_DAYS), max(0.0, 1.0 - covered / starters.LEAGUE_DAYS)
    lines: dict[tuple[str, float], Line] = {}
    for stat, how in known.stats.items():
        rows = got.get(stat, [])
        said = Said(np.array([r[5] for r in rows], dtype=float), np.array([starters.POSITIONS.index(r[2]) for r in rows], dtype=float),
                    np.array([r[3] for r in rows], dtype=float), np.array([(week - r[4]).total_seconds() / 86400.0 for r in rows], dtype=float),
                    np.array([r[7] for r in rows], dtype=float))
        for line in starters.LINES[stat]:
            before = known.lines[(stat, line)]
            lines[(stat, line)] = starters.learnt(line, how, said, before, kept=kept, kept_leagues=kept_leagues) if len(said) else before
    new = Known(known.stats, lines, known.left_out, known.measured, starters.digest_of(lines, known.stats), known.file)
    starts = max((len(rows) for rows in got.values()), default=0)
    version_id = record(conn, new, week, starts=starts, own_since=min(every), code_version=code_version)
    return {"week": week.isoformat(), "learnt": True, "starts": starts, "file_weighs": round(kept, 3), "model_version_id": version_id}


# ── the pass ────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class PassReport:
    at: datetime
    due: int = 0
    matches: int = 0
    men: int = 0
    rows: int = 0
    not_said: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    """Matches, by what kept them (or one of their counts) from being said."""
    skipped: str = ""

    def as_log(self) -> dict[str, Any]:
        out: dict[str, Any] = {"version": VERSION, "due": self.due, "matches": self.matches, "men": self.men, "rows": self.rows}
        if self.not_said:
            out["not_said"] = dict(sorted(self.not_said.items()))
        if self.skipped:
            out["skipped"] = self.skipped
        return out


def hash_of(row: Mapping[str, Any], digest: str) -> str:
    """What the numbers of a row were computed from."""
    said = [VERSION, digest, row["fixture_id"], row["man"], row["side"], row["position"], row["stat"], round(float(row["side_mean"]), 4), round(float(row["part"]), 6),
            round(float(row["minutes"]), 1), row["past"], row["side_version"]]
    return hashlib.sha256(json.dumps(said).encode()).hexdigest()


def rows_of(match: Match, men: Sequence[Man], *, sides: Mapping[str, tuple[float, float, str]], past: Mapping[int, Sequence[tuple[Past, float]]], known: Known,
            shown: frozenset[str]) -> list[dict[str, Any]]:
    """What is said of the men of one match. Pure."""
    out: list[dict[str, Any]] = []
    for man in men:
        his = sorted((p for number in man.numbers for p in past.get(number, ())), key=lambda p: p[0].kickoff)
        minutes = starters.minutes_when_starting(his, man.position)
        for stat in starters.STATS:
            if stat not in sides or stat not in shown:
                continue
            home, away, version = sides[stat]
            c = starters.says(known, stat, side=home if man.side == "home" else away, past=his, position=man.position, competition=match.competition, minutes=minutes)
            if not c.over:
                continue
            row = {"fixture_id": match.id, "team_id": match.team(man.side), "side": man.side, "man": man.id, "position": man.position, "stat": stat,
                   "kickoff_at": match.kickoff, "side_mean": round(c.side, 4), "part": round(c.part, 6), "minutes": round(c.minutes, 1), "mean": round(c.mean, 5),
                   "p_over": json.dumps({str(line): round(p, 5) for line, p in c.over.items()}), "past": len(his), "side_version": version, "version": VERSION}
            out.append(row | {"input_hash": hash_of(row, known.digest)})
    return out


def run_pass(conn: psycopg.Connection[Any], *, now: datetime, code_version: str, commit: bool = True, fixture_ids: Sequence[int] | None = None,
             base: Known | None = None) -> PassReport:
    """One pass: the men who start the matches whose sheets have just come in. Each match is written whole or not at all."""
    report = PassReport(now)
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not got[0]:
        report.skipped = "another pass is running"
        return report
    try:
        ids = list(fixture_ids) if fixture_ids is not None else due(conn, now)
        fit = fit_fixtures(conn, ids, now) if ids else set()
        report.due = len(ids)
        matches = {f: m for f, m in matches_of(conn, [i for i in ids if i in fit]).items() if m.kickoff > now}
        if matches:
            _say(conn, matches, now=now, code_version=code_version, base=base or starters.load(), report=report, commit=commit)
    finally:
        if commit:
            conn.rollback()  # what a match left half done; what was written is already committed
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return report


def _say(conn: psycopg.Connection[Any], matches: Mapping[int, Match], *, now: datetime, code_version: str, base: Known, report: PassReport, commit: bool) -> None:
    men = starting(conn, matches, now)
    report.not_said["no whole sheet"] += len(matches) - len(men)
    if not men:
        return
    sides = side_counts(conn, list(men), now)
    shown = shown_in(conn, {matches[f].competition for f in men}, now)
    past = past_of(conn, {number for eleven in men.values() for m in eleven for number in m.numbers}, now)
    with conn.transaction():
        version_id, known = in_force(conn, now, base, code_version=code_version)
    if commit:
        conn.commit()
    for f, eleven in men.items():
        match = matches[f]
        brought = shown.get(match.competition, frozenset())
        for why, missing in (("its side's count is not known", [s for s in starters.STATS if s not in sides.get(f, {})]),
                             ("its competition does not bring it", [s for s in starters.STATS if s not in brought])):
            for stat in missing:
                report.not_said[f"{stat}: {why}"] += 1
        rows = rows_of(match, eleven, sides=sides.get(f, {}), past=past, known=known, shown=brought)
        if not rows:
            continue
        with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
            for row in rows:
                cur.execute(INSERT_SQL, row | {"known_at": now, "model_version_id": version_id, "code_version": code_version})
                report.rows += cur.rowcount
        report.matches += 1
        report.men += len(eleven)
        if commit:
            conn.commit()


__all__ = ["MODEL", "SWITCH", "VERSION", "Man", "Match", "PassReport", "due", "in_force", "learn_week", "matches_of", "mode", "past_of", "rows_of", "run_pass",
           "said_and_done", "shown_in", "side_counts", "starting"]
