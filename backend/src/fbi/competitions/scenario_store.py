"""The database side of the scenarios engine (plan 2026, AD-B02, IA-082): a competition season as it could be known at a moment, the
strengths of its clubs to play the matches left with, and the append-only record of the readings (``intel.scenario_readings``,
migration 0147). The engine itself is ``fbi.competitions.scenarios`` (pure).

AS OF A MOMENT. A result counts only when it was recorded by then (``settled_at <= at`` and kick-off before it, the convention of
``fbi.competitions.context``), and the calendar is the one that existed (a fixture created later is not on it). The provider's table
is its newest snapshot taken by then; it is used to identify the groups of a group phase and to check the points, never as the source
of the points.

THE MODEL (IA-696). ``fbi.competitions.season_strengths``: how strong each club is on the results of its league known three hours after
kick-off, how sure we are of it, and how it may change until the day of each match. It replaces the Dixon-Coles model of the real-time
forecast (``fit_scores``, still here for the study that measured it, IA-156), which took the strengths as known and promised too much. A club
that was not in the league the seasons before starts where the ones that come from the same place start (``arrivals``: from the division
below, from the one above). Fitting is in memory: no row is written to ``models``.

HOW THE SEASON ENDS (IA-696). Every reading that played the season out leaves its figures in ``intel.season_outlooks`` too
(``fbi.competitions.season_outlook``, migration 0221): the same seasons, so the two never say different things. IA-699: and what comes after a table
(``after_the_table``) is played on from them. A season with nothing left to play is worked out once more, so that the last thing said of it is how it
ended (``last_word``). ``rebuild`` works out a past day with the results of that day, for the line of the season.

IN SHADOW. ``FBI_SCENARIOS`` is ``off`` by default (and anything unknown means off): the worker's job does nothing. With ``shadow``
it writes, every hour, one reading per live coded competition season (not computed when nothing changed since the newest one). Since
IA-517 the readers' chronicle is told what a reading proved of a match (``fbi.ai.match_stakes_store``), and only from a reading made from
the season as it stands (``proofs``); the private view and AD-F01 read the table behind their own switches.

BETWEEN TWO STEPS (IA-639). A result that enters leaves the newest reading out of date for up to an hour. A match whose packet is built in
that hour has its season's PROOFS read there and then, without the model nor the simulation (``proofs_now``): a second at most for nearly
every season, against the minutes of the whole step. Such a reading says so (``PROOFS_ONLY``), and whoever wants the probabilities reads the
newest one that has them.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import numpy as np
import psycopg
from numpy.typing import NDArray
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from fbi.competitions import after_the_table, drawn_calendar, sheet
from fbi.competitions import rules as rl
from fbi.competitions import scenarios as sc
from fbi.competitions import season_outlook as so
from fbi.competitions import season_strengths as ss
from fbi.competitions.reserves import cannot_go_up
from fbi.competitions.season_tables import DECIDED, load_decisions
from fbi.competitions.side_division import divisions
from fbi.core.env import environment
from fbi.models.goals import GoalModel, GoalObs, InvalidCorrectionError, fit_goal_model

SWITCH: Final = "FBI_SCENARIOS"
MODES: Final = ("off", "shadow")
EVERY_MINUTES: Final = 60
"""IA-517: every hour (it was every six). The chronicle tells what the engine proved only from a reading made from the season as it
stands (``proofs``), so a reading must follow a result closely. A run in which nothing changed costs eight seconds (109 seasons read on
23-dic-2026: 104 unchanged); a season that changed is computed once, whatever the cadence."""
READING: Final = 4
"""The shape of a reading. 2 (IA-517): ``certified_from``, each table's ``matches_per_team`` and, for each match read one by one,
``en_su_mano``. 3 (IA-518): each table's ``zones``, each team's ``jugados`` and ``puesto_compartido`` and, for a side's last match of
its table, ``con_otro_partido``. 4 (IA-525): for that same match, ``con_los_demas`` - what it needs of every other side that decides with
it. It is part of ``input_hash``, so the first run after it changes writes every live season again."""
FOCUS_AHEAD: Final = timedelta(days=7)
"""The matches whose three results are read one by one: those that kick off in the next week."""
PROOFS_AHEAD: Final = timedelta(days=4)
"""IA-639: the same for a reading of the proofs alone: the matches a cycle builds packets of (72 hours) and a day more."""
PROOFS_ONLY: Final = "proofs_only"
"""IA-639: the key of a reading made between two steps of the engine: what is proved of the season as it stands, with no model and no
simulation behind it. A reader of the probabilities (the owner's view, the v4 chronicle and its review, the stakes as evidence) leaves it out."""
Played = ss.Played
"""A result of the competition the strengths are fitted on: regulation score where there is one."""
RESULT_AVAILABLE_AFTER: Final = ss.RESULT_AVAILABLE_AFTER
MIN_TRAIN: Final = 100
ROUND: Final = 1000
"""IA-698: a drawn match that is not listed is number ``-(round * ROUND + its place in the round)``: always the same one."""
MODEL: Final = "dixon_coles"
FALLBACK: Final = "poisson"
TABLE: Final = "intel.scenario_readings"
LIVE_WINDOW: Final = timedelta(days=45)
"""A season is live when it has a match left and a match within this window of the moment (either side)."""
ENDED_WITHIN: Final = timedelta(days=30)
"""IA-699: how long after its last figures a season with no match left is still looked at."""
CAME_WITHIN: Final = timedelta(days=400)
"""A club new to a league comes from the one it played in during the year before."""
LEFT_BEHIND_AFTER: Final = timedelta(days=2)
"""A match with no result this long after its kick-off can be one the provider wrote again (``left_behind``)."""


def mode() -> str:
    """``FBI_SCENARIOS``: ``off`` (the default, and what anything unknown means) or ``shadow``. Read at the start of each run."""
    value = environment().get(SWITCH, "off").strip().lower()
    return value if value in MODES else "off"


# ── the model of the first version ──────────────────────────────────────────────────
#
# What the engine played a season out with until IA-696, and two studies still read (``scripts.lab_season_sim``, ``scripts.lab_portfolio``): the
# Dixon-Coles model of the real-time forecast, its strengths taken as known. Nothing that is told comes from it.


@dataclass(frozen=True, slots=True)
class Target:
    fixture_id: int
    home: int
    away: int
    neutral: bool = False


@dataclass(frozen=True, slots=True)
class GoalSpec:
    xi: float
    penalty: float
    history_days: int

    @property
    def tag(self) -> str:
        return f"xi={self.xi:g},penalty={self.penalty:g},window={self.history_days}d"


def _fit(train: Sequence[Played], kind: str, spec: GoalSpec, at: datetime) -> GoalModel | None:
    obs = [GoalObs(m.home, m.away, m.home_goals, m.away_goals,
                   weight=math.exp(-spec.xi * (at - m.kickoff_at).total_seconds() / 86400), neutral=m.neutral) for m in train]
    try:
        model = fit_goal_model(obs, kind=kind, xi=spec.xi, penalty=spec.penalty, with_covariance=False)
    except (ValueError, np.linalg.LinAlgError):
        return None
    return model if model.converged else None


def known_results(history: Iterable[Played], *, at: datetime, spec: GoalSpec) -> list[Played]:
    """The results the model trains on at ``at``: known three hours after kick-off, inside the spec's window."""
    return [m for m in history if m.kickoff_at + RESULT_AVAILABLE_AFTER < at and m.kickoff_at >= at - timedelta(days=spec.history_days)]


def fit_scores(history: Iterable[Played], targets: Sequence[Target], *, at: datetime, spec: GoalSpec
               ) -> tuple[dict[int, NDArray[np.float64]], dict[str, Any]]:
    """The score distribution of each target from our goal model fitted at ``at`` on ``history`` (results known three hours after
    kick-off, inside the spec's window), and what was done: model, training size, fallbacks, targets not covered and why."""
    train = known_results(history, at=at, spec=spec)
    info: dict[str, Any] = {"model": MODEL, "fallback": FALLBACK, "spec": spec.tag, "n_train": len(train), "fallbacks": 0,
                            "uncovered": {}}
    if len(train) < MIN_TRAIN:
        info["error"] = f"fewer than {MIN_TRAIN} results in the training window"
        return {}, info
    main = _fit(train, MODEL, spec, at)
    if main is None:
        info["error"] = "the model fit failed or did not converge"
        return {}, info
    second: GoalModel | None = None
    out: dict[int, NDArray[np.float64]] = {}
    for t in targets:
        if not (main.knows(t.home) and main.knows(t.away)):
            info["uncovered"][str(t.fixture_id)] = "a team has no result in the training window"
            continue
        try:
            out[t.fixture_id] = main.score_matrix(t.home, t.away, neutral=t.neutral)[0]
        except InvalidCorrectionError:
            if second is None:
                second = _fit(train, FALLBACK, spec, at)
            if second is None or not (second.knows(t.home) and second.knows(t.away)):
                info["uncovered"][str(t.fixture_id)] = "Dixon-Coles correction invalid and no Poisson fit"
                continue
            out[t.fixture_id] = second.score_matrix(t.home, t.away, neutral=t.neutral)[0]
            info["fallbacks"] += 1
    return out, info


# ── reading the database (read-only) ────────────────────────────────────────────────────────────────────────────────────────────────

SEASON_SQL: Final = """
SELECT s.id, c.id, c.gender FROM core.competitions c JOIN core.competition_seasons s ON s.competition_id = c.id
 WHERE c.provider_league_id = %(league)s AND s.season = %(season)s
"""

FIXTURES_SQL: Final = """
SELECT f.id, f.round, f.home_team_id, f.away_team_id, f.kickoff_at,
       CASE WHEN f.kickoff_at <= %(at)s AND f.status_short = ANY(%(decided)s) THEN r.goals_home END,
       CASE WHEN f.kickoff_at <= %(at)s AND f.status_short = ANY(%(decided)s) THEN r.goals_away END
  FROM core.fixtures f
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
        AND (r.settled_at <= %(at)s OR (%(rebuilt)s AND f.kickoff_at + %(after)s < %(at)s))
 WHERE f.competition_season_id = %(cs)s AND (f.created_at <= %(at)s OR %(rebuilt)s)
 ORDER BY f.kickoff_at, f.id
"""
"""The season as known at ``at``: the fixtures that existed, each with the result recorded by then (none otherwise). IA-696: to work out a past
day now (``rebuilt``) the day a result was RECORDED says nothing - the season was loaded long after -, and it counts from three hours after its
kick-off; the calendar is the one of today.

IA-518: A STORED SCORE IS A RESULT ONLY OF A MATCH THAT COUNTS (``season_tables.DECIDED``: played to the end, or decided off the pitch).
A match abandoned or interrupted keeps the score it had when it stopped, and it is no result: on 23-dic-2026 the Northern Premier League
had one (Regular Season - 21, 28-nov, abandoned at 2-3) that the provider's table and the table the web computes did not count, and the
engine did - three points and a match more for a club, and every proof of that table made on them. Such a match is one still to be
played, as its league will say; counted so, no proof can rest on a result that never was."""

TEAMS_SQL: Final = """
SELECT DISTINCT t.provider_team_id, t.id FROM core.fixtures f JOIN core.teams t ON t.id IN (f.home_team_id, f.away_team_id)
 WHERE f.competition_season_id = %(cs)s AND t.provider_team_id = ANY(%(teams)s)
"""
"""The clubs of the season's sanctions, which the decisions files name by the provider's id (IA-492), and of a calendar drawn (IA-698)."""

NAMES_SQL: Final = """
SELECT DISTINCT t.id, t.name FROM core.fixtures f JOIN core.teams t ON t.id IN (f.home_team_id, f.away_team_id)
 WHERE f.competition_season_id = %(cs)s
"""
"""IA-699: the clubs of a season by name, which tells a second team (``reserves.cannot_go_up``)."""

PROVIDER_SQL: Final = """
SELECT st.group_key, st.team_id, st.points, st.played
  FROM core.standings st
 WHERE st.competition_season_id = %(cs)s
   AND st.snapshot_at = (SELECT max(snapshot_at) FROM core.standings WHERE competition_season_id = %(cs)s AND snapshot_at <= %(at)s)
"""
"""The provider's tables of the season in its newest snapshot taken by ``at`` - the one every page reads.

IA-518: THE NEWEST SNAPSHOT, NOT THE NEWEST OF EACH NAME. For two days (25 and 26-nov-2026) the provider answered the groups of the AFC
Champions League Two without their names («#2» to «#8») and then gave them back («Group A» to «Group H»). Read by name, the tables of
26-nov stayed for ever beside the newest ones, with the same clubs: the engine took its groups from them and compared its points with
tables of that day, and the replay took them as the final ones - 32 «false» claims in a season with none."""

HISTORY_SQL: Final = """
SELECT f.kickoff_at, f.home_team_id, f.away_team_id, coalesce(r.reg_goals_home, r.goals_home), coalesce(r.reg_goals_away, r.goals_away),
       (f.is_neutral OR c.neutral_venue), s.season
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
  JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE c.id = %(comp)s AND f.status_group = 'finished' AND r.goals_home IS NOT NULL AND r.goals_away IS NOT NULL
   AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND (r.settled_at <= %(at)s OR %(rebuilt)s)
"""
"""The competition's results the model trains on, every season of it, and the season each is of."""

CAME_FROM_SQL: Final = """
SELECT x.team, c.provider_league_id, max(f.kickoff_at)
  FROM unnest(%(teams)s::bigint[]) AS x(team)
  JOIN core.fixtures f ON f.home_team_id = x.team OR f.away_team_id = x.team
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
 WHERE c.id <> %(comp)s AND c.provider_league_id = ANY(%(leagues)s) AND f.kickoff_at < %(start)s AND f.kickoff_at >= %(since)s
 GROUP BY 1, 2
"""
"""IA-696: the leagues whose division is known that a club played in during the year before a season."""

ENDED_SQL: Final = f"""
SELECT DISTINCT o.league_id, o.season, o.competition_season_id FROM {so.TABLE} o
 WHERE o.as_of > %(since)s AND NOT o.rebuilt
   AND NOT EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = o.competition_season_id AND f.status_group = 'scheduled'
                      AND f.kickoff_at > %(at)s)
 ORDER BY 1, 2
"""
"""IA-699: the seasons that had figures in the last weeks and have no match left on their calendar: over, or waiting for the next phase to be listed."""

LIVE_SQL: Final = """
SELECT s.season FROM core.competitions c JOIN core.competition_seasons s ON s.competition_id = c.id
 WHERE c.provider_league_id = %(league)s
   AND EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = s.id AND f.status_group = 'scheduled'
                  AND f.kickoff_at > %(at)s)
   AND EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = s.id
                  AND f.kickoff_at BETWEEN %(lo)s AND %(hi)s)
 ORDER BY s.season
"""

NEWEST_SQL: Final = f"SELECT input_hash FROM {TABLE} WHERE competition_season_id = %(cs)s ORDER BY id DESC LIMIT 1"
NEWEST_PROOFS_SQL: Final = f"""
SELECT reading->>'certified_from' FROM {TABLE}
 WHERE competition_season_id = %(cs)s AND computed_at <= %(at)s AND status = 'ok' ORDER BY id DESC LIMIT 1
"""

INSERT_SQL: Final = f"""
INSERT INTO {TABLE} (computed_at, league_id, season, competition_season_id, status, engine_version, rules_version, rules_sha256,
                     model, sims, seed, input_hash, contradictions, reading, code_version)
VALUES (%(at)s, %(league)s, %(season)s, %(cs)s, %(status)s, %(engine)s, %(rules_version)s, %(rules_sha)s, %(model)s, %(sims)s,
        %(seed)s, %(hash)s, %(contradictions)s, %(reading)s, %(code)s)
RETURNING id
"""


@dataclass(frozen=True, slots=True)
class SeasonInputs:
    competition_season_id: int
    competition_id: int
    fixtures: list[sc.Fixture]
    kickoffs: dict[int, datetime]
    provider: dict[str, list[sc.ProviderRow]]
    gender: str | None = None
    unlisted: tuple[sc.Fixture, ...] = ()
    """IA-698: the matches the league has drawn and the provider does not list yet."""
    barred: frozenset[int] = frozenset()
    """IA-699: the second teams, which cannot go up."""


def left_behind(fixtures: Sequence[sc.Fixture], kickoffs: Mapping[int, datetime], at: datetime) -> set[int]:
    """IA-492: the matches the provider wrote again under another number and left on its calendar: their day went by with no result, and the
    same clubs have the same round at the same ground on a later day (Rangers - Aberdeen of 31-oct-2026, played on 24-nov). Counted twice,
    they gave each club one match too many and no table of its league could say what is already decided."""
    newest: dict[tuple[str | None, int, int], datetime] = {}
    for f in fixtures:
        key = (f.round, f.home, f.away)
        newest[key] = max(newest.get(key, kickoffs[f.id]), kickoffs[f.id])
    return {f.id for f in fixtures if not f.played and kickoffs[f.id] + LEFT_BEHIND_AFTER < at
            and newest[(f.round, f.home, f.away)] > kickoffs[f.id]}


def season_inputs(conn: psycopg.Connection[Any], league_id: int, season: int, at: datetime, *, rebuilt: bool = False) -> SeasonInputs | None:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SEASON_SQL, {"league": league_id, "season": season})
        row = cur.fetchone()
        if row is None:
            return None
        cs, comp, gender = int(row[0]), int(row[1]), row[2]
        cur.execute(FIXTURES_SQL, {"cs": cs, "at": at, "decided": sorted(DECIDED), "rebuilt": rebuilt, "after": RESULT_AVAILABLE_AFTER})
        fixtures: list[sc.Fixture] = []
        kickoffs: dict[int, datetime] = {}
        for fid, rd, h, a, ko, gh, ga in cur.fetchall():
            fixtures.append(sc.Fixture(int(fid), None if rd is None else str(rd), int(h), int(a),
                                       None if gh is None or ga is None else int(gh), None if gh is None or ga is None else int(ga)))
            kickoffs[int(fid)] = ko
        gone = left_behind(fixtures, kickoffs, at)
        fixtures = [f for f in fixtures if f.id not in gone]
        # a past day worked out now takes from the table of today who is in each group; its points are of another moment and are not compared
        cur.execute(PROVIDER_SQL, {"cs": cs, "at": datetime.now(UTC) if rebuilt else at})
        provider: dict[str, list[sc.ProviderRow]] = {}
        for g, team, pts, played in cur.fetchall():
            provider.setdefault(str(g), []).append(sc.ProviderRow(int(team), int(pts or 0), int(played or 0)))
        cur.execute(NAMES_SQL, {"cs": cs})
        barred = frozenset(int(t) for t, name in cur.fetchall() if cannot_go_up(name, (league_id, season)))
    return SeasonInputs(cs, comp, fixtures, kickoffs, provider, gender, drawn_matches(conn, league_id, season, cs, fixtures), barred)


def drawn_matches(conn: psycopg.Connection[Any], league_id: int, season: int, competition_season_id: int, fixtures: Sequence[sc.Fixture]
                  ) -> tuple[sc.Fixture, ...]:
    """IA-698: the matches of the calendar a league has drawn (``fbi.competitions.drawn_calendar``) that the provider does not list yet, by our
    numbers. None of a calendar one of whose clubs is in no match of the season: its number would be wrong, and nobody is guessed."""
    out: list[sc.Fixture] = []
    for calendar in drawn_calendar.loaded().of(league_id, season):
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute(TEAMS_SQL, {"cs": competition_season_id, "teams": sorted(calendar.clubs)})
            ours = {int(p): int(t) for p, t in cur.fetchall()}
        if len(ours) < len(calendar.clubs):
            continue
        theirs = {t: p for p, t in ours.items()}
        listed = [(f.round, theirs[f.home], theirs[f.away]) for f in fixtures if f.home in theirs and f.away in theirs]
        out.extend(sc.Fixture(-(n * ROUND + k), calendar.label(n), ours[h], ours[a]) for n, k, h, a in calendar.left(listed))
    return tuple(out)


@dataclass(frozen=True, slots=True)
class History:
    """The results the strengths are fitted on and, of its clubs, the ones that were in the league in a season before (``before``; empty when
    no earlier season is known: then nobody is new)."""

    played: tuple[Played, ...]
    before: frozenset[int]


def history(conn: psycopg.Connection[Any], competition_id: int, season: int, at: datetime, settings: ss.Settings, *, rebuilt: bool = False
            ) -> History:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(HISTORY_SQL, {"comp": competition_id, "since": at - timedelta(days=settings.window_days),
                                  "until": at - RESULT_AVAILABLE_AFTER, "at": at, "rebuilt": rebuilt})
        rows = cur.fetchall()
    return History(tuple(Played(ko, int(h), int(a), int(gh), int(ga), bool(n)) for ko, h, a, gh, ga, n, _ in rows),
                   frozenset(int(t) for r in rows if r[6] < season for t in r[1:3]))


def came_from(division: int | None, leagues: Sequence[tuple[datetime, int]], ladder: Mapping[int, int]) -> ss.Arrival:
    """Where a club new to a league comes from, by the newest league of the ladder it played in (``leagues``: last match, division). Nobody comes
    from above a first division. Pure."""
    for _, league in sorted(leagues, reverse=True):
        theirs = ladder.get(league)
        if division is not None and theirs is not None and theirs != division:
            return ss.Arrival.FROM_ABOVE if theirs < division else ss.Arrival.FROM_BELOW
    return ss.Arrival.FROM_BELOW if division == 1 else ss.Arrival.UNKNOWN


def arrivals(conn: psycopg.Connection[Any], league_id: int, competition_id: int, clubs: Iterable[int], *, start: datetime, gender: str | None
             ) -> dict[int, ss.Arrival]:
    """IA-696: of the clubs new to a league, which have just gone up and which have just come down."""
    teams = sorted(set(clubs))
    if not teams:
        return {}
    ladder = divisions() if gender != "women" else {e.league_id: e.division for e in sheet.loaded().by_id.values()
                                                    if e.kind == "league" and e.pyramid == "women" and e.division is not None}
    found: dict[int, list[tuple[datetime, int]]] = {t: [] for t in teams}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(CAME_FROM_SQL, {"teams": teams, "comp": competition_id, "leagues": sorted(ladder), "start": start,
                                    "since": start - CAME_WITHIN})
        for team, league, last in cur.fetchall():
            found[int(team)].append((last, int(league)))
    return {t: came_from(ladder.get(league_id), rows, ladder) for t, rows in found.items()}


def sanctions(conn: psycopg.Connection[Any], league_id: int, season: int, competition_season_id: int, at: datetime) -> dict[str, dict[int, int]]:
    """IA-492: the points a disciplinary body had added or taken by ``at`` (``decisions/<season>.yaml``), by phase and by our team id. The
    provider's table already has them; without them every table of a sanctioned club said its data disagreed."""
    found = load_decisions(league_id).get(season)
    known = [] if found is None else [a for a in found.adjustments if a.decided_on <= at.date()]
    if not known:
        return {}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(TEAMS_SQL, {"cs": competition_season_id, "teams": sorted({a.team for a in known})})
        ours = {int(p): int(t) for p, t in cur.fetchall()}
    out: dict[str, dict[int, int]] = {}
    for a in known:
        if a.team in ours:
            row = out.setdefault(a.phase, {})
            row[ours[a.team]] = row.get(ours[a.team], 0) + a.points
    return out


def input_hash(answer: rl.Answer, fixtures: Sequence[sc.Fixture], provider: Mapping[str, Sequence[sc.ProviderRow]],
               model: Mapping[str, Any], *, sims: int, seed: int, focus: Sequence[int],
               docked: Mapping[str, Mapping[int, int]] | None = None) -> str:
    """What a reading was computed from: a reading with the same inputs is the same reading (and is not written again)."""
    doc = {"engine": sc.VERSION, "reading": READING, "rules": answer.as_json(), "sims": sims, "seed": seed, "focus": sorted(focus),
           "fixtures": [(f.id, f.round, f.home, f.away, f.home_goals, f.away_goals) for f in sorted(fixtures, key=lambda x: x.id)],
           "provider": {k: sorted((r.team, r.points, r.played) for r in v) for k, v in sorted(provider.items())},
           "model": {k: v for k, v in model.items() if k in ("model", "spec", "n_train", "train_hash", "new", "unlisted", "after")}}
    if docked:
        doc["sanctions"] = {k: sorted(v.items()) for k, v in sorted(docked.items())}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, default=str).encode()).hexdigest()


def proofs(answer: rl.Answer, fixtures: Sequence[sc.Fixture], provider: Mapping[str, Sequence[sc.ProviderRow]],
           docked: Mapping[str, Mapping[int, int]] | None = None) -> str:
    """IA-517: what the PROOFS of a reading are made from - the rules, every match of the season with the result known, the provider's
    points and the sanctions - and nothing of what only the simulation or the window of matches read one by one depends on (the model,
    its training results, the seed, which matches kick off this week). Two moments with the same ``proofs`` have the same things proved:
    a reader of the store (``fbi.ai.match_stakes``) takes a reading only when its ``certified_from`` is the ``proofs`` of the season as
    it stands, so nothing proved before a result is told after it."""
    doc = {"engine": sc.VERSION, "reading": READING, "rules": answer.as_json(),
           "fixtures": [(f.id, f.round, f.home, f.away, f.home_goals, f.away_goals) for f in sorted(fixtures, key=lambda x: x.id)],
           "provider": {k: sorted((r.team, r.points, r.played) for r in v) for k, v in sorted(provider.items())},
           "sanctions": {k: sorted(v.items()) for k, v in sorted((docked or {}).items())}}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, default=str).encode()).hexdigest()


def begun(answer: rl.Answer, fixtures: Sequence[sc.Fixture]) -> frozenset[str]:
    """IA-699: the phases of a season with a result. Pure."""
    if not isinstance(answer, rl.Coded):
        return frozenset()
    return frozenset(f"{t.key}.{p.key}" for t, p in answer.rules.phases() if any(f.played and p.covers(f.round) for f in fixtures))


def finishing(answer: rl.Answer, inputs: SeasonInputs, after: Mapping[str, after_the_table.After]) -> frozenset[int]:
    """IA-699: the clubs of the tables that are over and whose next phase has not begun: their strengths are needed though their table has no match left.
    Pure."""
    if not isinstance(answer, rl.Coded) or not after:
        return frozenset()
    done, out = begun(answer, inputs.fixtures), set[int]()
    for spec in sc.tables_of(answer.rules, inputs.fixtures, provider=inputs.provider, unlisted=inputs.unlisted)[0]:
        a = after.get(spec.phases[-1]) if spec.kind == "phase" and spec.group is None and spec.phases else None
        if a is not None and all(f.played for f in spec.fixtures) and any(phases and not set(phases) & done for phases in (a.group_phases, a.knockout_phases)):
            out |= set(spec.members)
    return frozenset(out)


@dataclass(frozen=True, slots=True)
class Prepared:
    """IA-501: everything a reading is computed from, read from the database, and the hash of it - known before the strengths are fitted or
    anything is proved. The hash is the reading's own (``input_hash``): what the fit adds to it (the model, its numbers, how many results it is
    fitted on and which, who is new) is already decided by what was read."""

    league_id: int
    season: int
    at: datetime
    answer: rl.Answer
    inputs: SeasonInputs
    focus: tuple[int, ...]
    wanted: Mapping[int, sc.ToPlay]
    """The matches to play out, by number; none when no table still being played needs them."""
    settings: ss.Settings
    train: tuple[Played, ...]
    new: Mapping[int, ss.Arrival]
    """IA-696: the clubs that were not in the league in the seasons before, and where they come from."""
    model: Mapping[str, Any]
    docked: Mapping[str, Mapping[int, int]]
    sims: int
    seed: int
    hash: str
    played_out: bool = False
    """IA-699: whether the season is played out (a reading of the proofs alone is not)."""
    after: Mapping[str, after_the_table.After] = field(default_factory=dict)
    """IA-699: what follows each of its tables, by phase."""
    finishing: frozenset[int] = frozenset()
    """IA-699: the clubs of a table that is over and whose next phase has not begun."""

    @property
    def proofs(self) -> str:
        """What its proofs are made from (``proofs``)."""
        return proofs(self.answer, self.inputs.fixtures, self.inputs.provider, self.docked)


def prepare(conn: psycopg.Connection[Any], league_id: int, season: int, *, at: datetime, sims: int = sc.DEFAULT_SIMS,
            seed: int = sc.DEFAULT_SEED, simulate: bool = True, focus: Sequence[int] | None = None, ahead: timedelta = FOCUS_AHEAD,
            rebuilt: bool = False) -> Prepared | None:
    """What the reading of a competition season at ``at`` is made of (read-only). None when the season is not in the database. The matches
    read one by one are the ones of ``focus`` or, without it, those that kick off within ``ahead``. ``rebuilt`` (IA-696): a past day worked out
    now, with the results of that day."""
    answer = rl.rules_for(league_id, season, on=at.date())
    inputs = season_inputs(conn, league_id, season, at, rebuilt=rebuilt)
    if inputs is None:
        return None
    if focus is None:
        focus = [f.id for f in inputs.fixtures if not f.played and at < inputs.kickoffs[f.id] <= at + ahead]
    wanted = sc.to_simulate(answer, inputs.fixtures, inputs.provider, inputs.unlisted) if simulate else {}
    after = after_the_table.every(answer.rules) if simulate and isinstance(answer, rl.Coded) else {}
    ending = finishing(answer, inputs, after)
    settings = ss.settings_of(inputs.gender)
    past, new, model = History((), frozenset()), dict[int, ss.Arrival](), dict[str, Any](model=None)
    if wanted or ending:
        past = history(conn, inputs.competition_id, season, at, settings, rebuilt=rebuilt)
        clubs = ending | {t for m in wanted.values() for t in (m.fixture.home, m.fixture.away)}
        if past.before:
            new = arrivals(conn, league_id, inputs.competition_id, clubs - past.before, start=min(inputs.kickoffs.values()), gender=inputs.gender)
        digest = sorted((m.kickoff_at.isoformat(), m.home, m.away, m.home_goals, m.away_goals) for m in past.played)
        model = {"model": ss.VERSION, "spec": settings.tag, "n_train": len(ss.known(past.played, at=at, settings=settings)),
                 "train_hash": hashlib.sha256(json.dumps(digest).encode()).hexdigest()[:16],
                 "new": {str(t): a.name.lower() for t, a in sorted(new.items())}}
        if inputs.unlisted:  # IA-698: another calendar drawn is another reading
            drawn = json.dumps([(f.round, f.home, f.away) for f in inputs.unlisted])
            model["unlisted"] = hashlib.sha256(drawn.encode()).hexdigest()[:16]
    if after or (simulate and inputs.barred):  # IA-699: and another way of ending it, another one
        model["after"] = hashlib.sha256(repr((sorted(after.items()), sorted(inputs.barred))).encode()).hexdigest()[:16]
    docked = sanctions(conn, league_id, season, inputs.competition_season_id, at)
    return Prepared(league_id, season, at, answer, inputs, tuple(focus), wanted, settings, past.played, new, model, docked, sims, seed,
                    input_hash(answer, inputs.fixtures, inputs.provider, model, sims=sims, seed=seed, focus=focus, docked=docked), simulate, after, ending)


def matches_left(wanted: Mapping[int, sc.ToPlay], kickoffs: Mapping[int, datetime], *, at: datetime) -> list[ss.Left]:
    """IA-696: the matches to play out, each with its day. One that is not on the calendar is put a week after the last of the calendar for the
    first match its clubs are missing, two for the second..., and where nobody knows who is at home nobody has the advantage. Pure."""
    last = max((kickoffs[i] for i in wanted if i >= 0), default=at)
    missing: Counter[int] = Counter()
    out: list[ss.Left] = []
    for i, m in sorted(wanted.items(), key=lambda kv: -kv[0]):
        home, away = m.fixture.home, m.fixture.away
        if i >= 0:
            out.append(ss.Left(i, kickoffs[i], home, away))
            continue
        nth = max(missing[home], missing[away]) + 1
        missing[home] = missing[away] = nth
        out.append(ss.Left(i, max(last, at) + ss.WEEK * nth, home, away, neutral=not m.venue))
    return out


def compute(p: Prepared) -> dict[str, Any]:
    """The reading of what ``prepare`` read: the strengths fitted, the matches left played out and what is decided - and, in ``outlook``, how
    the season ends (IA-696), with what comes after its tables (IA-699). Pure."""
    drawn: dict[int, ss.Goals] | None = None
    seasons: ss.Seasons | None = None
    model, kickoffs = dict(p.model), dict(p.inputs.kickoffs)
    if p.wanted or p.finishing:
        left = matches_left(p.wanted, p.inputs.kickoffs, at=p.at)
        strengths = ss.fit(p.train, p.finishing | {t for m in left for t in (m.home, m.away)}, p.new, at=p.at, settings=p.settings)
        if strengths is None:
            model["error"] = f"fewer than {ss.MIN_TRAIN} results in the window, or the fit did not converge"
        else:
            seasons = ss.Seasons(strengths, sims=p.sims, seed=p.seed)
            drawn = ss.play(seasons, left)
            kickoffs |= {m.fixture_id: m.kickoff_at for m in left}
    reads: list[sc.TableRead] = []
    reading = sc.evaluate(p.answer, p.inputs.fixtures, at=p.at, drawn=drawn if drawn is not None else {} if p.wanted else None,
                          provider=p.inputs.provider, sims=p.sims if drawn else 0, seed=p.seed, focus=p.focus, sanctions=p.docked,
                          unlisted=p.inputs.unlisted, each=reads.append, over=reads.append if p.played_out else None)
    reading["competition_season_id"] = p.inputs.competition_season_id
    reading["seed"] = p.seed
    reading["model"] = model
    reading["input_hash"] = p.hash
    reading["certified_from"] = p.proofs  # IA-517
    if p.played_out:
        beyond = so.Beyond(p.after, seasons, begun(p.answer, p.inputs.fixtures), p.inputs.barred)
        reading["outlook"] = {"sims": 0 if seasons is None else p.sims, "content": so.content_of(reads, reading["skipped"], kickoffs, beyond)}
    return reading


def read_season(conn: psycopg.Connection[Any], league_id: int, season: int, *, at: datetime, sims: int = sc.DEFAULT_SIMS,
                seed: int = sc.DEFAULT_SEED, simulate: bool = True, focus: Sequence[int] | None = None) -> dict[str, Any] | None:
    """The reading of a competition season at ``at`` (read-only). None when the season is not in the database."""
    prepared = prepare(conn, league_id, season, at=at, sims=sims, seed=seed, simulate=simulate, focus=focus)
    return None if prepared is None else compute(prepared)


def prepare_proofs(conn: psycopg.Connection[Any], league_id: int, season: int, *, at: datetime) -> Prepared | None:
    """IA-639: a season with what its proofs are made from and nothing else (read-only). Without a simulation its ``input_hash`` is never
    that of the engine's own step, which reads the season again when it comes."""
    return prepare(conn, league_id, season, at=at, sims=0, simulate=False, ahead=PROOFS_AHEAD)


def in_a_table(p: Prepared, fixture_id: int) -> bool:
    """IA-639: whether the proofs of a season say something of a match - one of its next days, in the table of a phase of its regulation. A
    knock-out match is in none. Pure."""
    if fixture_id not in p.focus or not isinstance(p.answer, rl.Coded):
        return False
    return any(spec.kind == "phase" and any(f.id == fixture_id for f in spec.fixtures)
               for spec in sc.tables_of(p.answer.rules, p.inputs.fixtures, provider=p.inputs.provider)[0])


def proofs_now(conn: psycopg.Connection[Any], p: Prepared, *, code_version: str | None = None) -> int | None:
    """IA-639: the proofs of the season ``prepare_proofs`` read, computed and appended. The caller commits."""
    return write(conn, {**compute(p), PROOFS_ONLY: True}, code_version=code_version)


def newest_proofs(conn: psycopg.Connection[Any], competition_season_id: int, at: datetime) -> str | None:
    """IA-639: what the newest reading of a season taken by ``at`` was made from (``proofs``), whichever kind it is."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(NEWEST_PROOFS_SQL, {"cs": competition_season_id, "at": at})
        row = cur.fetchone()
    return None if row is None or row[0] is None else str(row[0])


def newest_hash(conn: psycopg.Connection[Any], competition_season_id: int) -> str | None:
    """The inputs of the newest reading kept of a season."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(NEWEST_SQL, {"cs": competition_season_id})
        row = cur.fetchone()
    return None if row is None else str(row[0])


def write(conn: psycopg.Connection[Any], reading: Mapping[str, Any], *, code_version: str | None = None) -> int | None:
    """Append the reading unless the newest one of its season had the same inputs, and how the season ends with it (IA-696: in a table of its
    own, ``intel.season_outlooks``). The caller commits."""
    cs = int(reading["competition_season_id"])
    if newest_hash(conn, cs) == reading["input_hash"]:
        return None
    outlook = reading.get("outlook")
    reading = {k: v for k, v in reading.items() if k != "outlook"}
    at, sims = datetime.fromisoformat(str(reading["at"])), max((int(t["simulation"]["sims"]) for t in reading.get("tables", [])), default=0)
    with conn.cursor(row_factory=tuple_row) as cur:
        rules = reading.get("rules") or {}
        model = reading.get("model") or {}
        cur.execute(INSERT_SQL, {
            "at": at, "league": int(reading["league_id"]), "season": int(reading["season"]),
            "cs": cs, "status": str(reading["status"]), "engine": str(reading["version"]),
            "rules_version": rules.get("version"), "rules_sha": rules.get("sha256"),
            "model": None if not model.get("model") else f"{model['model']}:{model.get('spec')}",
            "sims": sims,
            "seed": int(reading.get("seed", sc.DEFAULT_SEED)),
            "hash": str(reading["input_hash"]), "contradictions": int(reading.get("contradicciones", 0)),
            "reading": Jsonb(reading), "code": code_version})
        out = cur.fetchone()
    if outlook is not None:
        so.write(conn, competition_season_id=cs, league_id=int(reading["league_id"]), season=int(reading["season"]), at=at,
                 input_hash=str(reading["input_hash"]), code_version=code_version, **outlook)
    return None if out is None else int(out[0])


def last_word(conn: psycopg.Connection[Any], *, at: datetime, sims: int = sc.DEFAULT_SIMS, code_version: str | None = None) -> dict[str, Any]:
    """IA-699: how the seasons that have no match left on their calendar ended - or, between the last match of a table and the day its next phase is
    listed, how they go on -, written once. Without it the last figures of a season would be the ones of the eve of its last match. Each on its own."""
    out: dict[str, Any] = {"seasons": 0, "written": 0, "errors": []}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(ENDED_SQL, {"at": at, "since": at - ENDED_WITHIN})
        ended = [(int(league), int(season), int(cs)) for league, season, cs in cur.fetchall()]
    for league, season, cs in ended:
        out["seasons"] += 1
        try:
            with conn.transaction():
                prepared, kept = prepare(conn, league, season, at=at, sims=sims, focus=()), so.newest(conn, cs)
                if prepared is None or (kept is not None and kept["input_hash"] == prepared.hash):
                    continue
                made = so.write(conn, competition_season_id=cs, league_id=league, season=season, at=at, input_hash=prepared.hash, code_version=code_version,
                                **compute(prepared)["outlook"])
                out["written"] += made is not None
        except (psycopg.Error, ValueError, KeyError) as exc:
            out["errors"].append(f"{league}/{season}: {type(exc).__name__}: {exc}"[:300])
    return out


def rebuild(conn: psycopg.Connection[Any], league_id: int, season: int, *, now: datetime, sims: int = sc.DEFAULT_SIMS, limit: int | None = None,
            code_version: str | None = None) -> dict[str, Any]:
    """IA-696: the line of a season before its first reading: how it ended as of each match day gone by (``season_outlook.moments``), each worked
    out now with the results of that day and nothing after. A day that already has its figures is left as it is. Each row is a transaction."""
    out: dict[str, Any] = {"league_id": league_id, "season": season, "moments": 0, "there": 0, "written": 0, "without": 0}
    inputs = season_inputs(conn, league_id, season, now)
    if inputs is None:
        return {**out, "skipped": "season_not_in_the_database"}
    kept = {r["day"] for r in so.line(conn, inputs.competition_season_id)}
    for at in so.moments((inputs.kickoffs[f.id] for f in inputs.fixtures if f.played), until=now):
        out["moments"] += 1
        if at.astimezone(so.BOGOTA).date() in kept:
            out["there"] += 1
            continue
        if limit is not None and out["written"] + out["without"] >= limit:
            break
        with conn.transaction():
            prepared = prepare(conn, league_id, season, at=at, sims=sims, focus=(), rebuilt=True)
            reading = None if prepared is None else compute(prepared)
            made = None if reading is None else so.write(
                conn, competition_season_id=inputs.competition_season_id, league_id=league_id, season=season, at=at,
                input_hash=str(reading["input_hash"]), rebuilt=True, code_version=code_version, **reading["outlook"])
        out["without" if made is None else "written"] += 1
    return out


def live_seasons(conn: psycopg.Connection[Any], lib: rl.Library, at: datetime) -> list[tuple[int, int]]:
    """(league, season) of every coded competition with a season being played around ``at``."""
    out: list[tuple[int, int]] = []
    coded = sorted({f.rules.league_id for f in lib.files if f.rules.state == "coded"})
    with conn.cursor(row_factory=tuple_row) as cur:
        for league in coded:
            cur.execute(LIVE_SQL, {"league": league, "at": at, "lo": at - LIVE_WINDOW, "hi": at + LIVE_WINDOW})
            out.extend((league, int(r[0])) for r in cur.fetchall())
    return out


def run_shadow(conn: psycopg.Connection[Any], *, at: datetime, code_version: str | None = None,
               sims: int = sc.DEFAULT_SIMS) -> dict[str, Any]:
    """The worker's step: nothing unless ``FBI_SCENARIOS=shadow``; then one reading per live coded season, each committed on its own
    (a season that fails does not stop the others). IA-501: a season whose inputs are those of its newest reading is not computed again.
    On 22-dec-2026, with 109 seasons, 86 were: the step took 6 minutes of the worker, and 19 beside a restore test, to write 23."""
    if mode() != "shadow":
        return {"skipped": "switch_off"}
    report: dict[str, Any] = {"at": at.isoformat(), "seasons": 0, "written": 0, "unchanged": 0, "errors": []}
    for league, season in live_seasons(conn, rl.library(), at):
        report["seasons"] += 1
        try:
            with conn.transaction():
                prepared = prepare(conn, league, season, at=at, sims=sims)
                if prepared is None:
                    continue
                if newest_hash(conn, prepared.inputs.competition_season_id) == prepared.hash:
                    report["unchanged"] += 1
                    continue
                write(conn, compute(prepared), code_version=code_version)
                report["written"] += 1
        except (psycopg.Error, ValueError, KeyError) as exc:
            report["errors"].append(f"{league}/{season}: {type(exc).__name__}: {exc}"[:300])
    ended = last_word(conn, at=at, sims=sims, code_version=code_version)
    report["errors"] += ended.pop("errors")
    report["ended"] = ended
    return report
