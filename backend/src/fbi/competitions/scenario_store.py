"""The database side of the scenarios engine (plan 2026, AD-B02, IA-082): a competition season as it could be known at a moment, our
goal model's score distribution for every match left, and the append-only record of the readings (``intel.scenario_readings``,
migration 0147). The engine itself is ``fbi.competitions.scenarios`` (pure).

AS OF A MOMENT. A result counts only when it was recorded by then (``settled_at <= at`` and kick-off before it, the convention of
``fbi.competitions.context``), and the calendar is the one that existed (a fixture created later is not on it). The provider's table
is its newest snapshot taken by then; it is used to identify the groups of a group phase and to check the points, never as the source
of the points.

THE MODEL. The same Dixon-Coles model the real-time forecast fits (``fbi.predictions.forecast``): refitted on the competition's results
known three hours after kick-off, over the training window and with the time decay and shrinkage of the spec a person promoted
(``analytics.promoted_forecast_spec``), so the probabilities are ours and change only when that spec changes. A match whose
Dixon-Coles correction is invalid at its expected goals takes the Poisson model's matrix (the same spec); a team the model does not
know (no result in the window) leaves the table without a simulation, said so - nothing is invented for it. Fitting is in memory: no
row is written to ``models``.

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
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import numpy as np
import psycopg
from numpy.typing import NDArray
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb

from fbi.competitions import rules as rl
from fbi.competitions import scenarios as sc
from fbi.competitions.season_tables import DECIDED, load_decisions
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
RESULT_AVAILABLE_AFTER: Final = timedelta(hours=3)
MIN_TRAIN: Final = 100
MODEL: Final = "dixon_coles"
FALLBACK: Final = "poisson"
TABLE: Final = "intel.scenario_readings"
LIVE_WINDOW: Final = timedelta(days=45)
"""A season is live when it has a match left and a match within this window of the moment (either side)."""
LEFT_BEHIND_AFTER: Final = timedelta(days=2)
"""A match with no result this long after its kick-off can be one the provider wrote again (``left_behind``)."""


def mode() -> str:
    """``FBI_SCENARIOS``: ``off`` (the default, and what anything unknown means) or ``shadow``. Read at the start of each run."""
    value = environment().get(SWITCH, "off").strip().lower()
    return value if value in MODES else "off"


# ── the model ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Played:
    """A result of the competition the model trains on: regulation score where there is one."""

    kickoff_at: datetime
    home: int
    away: int
    home_goals: int
    away_goals: int
    neutral: bool = False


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
SELECT s.id, c.id FROM core.competitions c JOIN core.competition_seasons s ON s.competition_id = c.id
 WHERE c.provider_league_id = %(league)s AND s.season = %(season)s
"""

FIXTURES_SQL: Final = """
SELECT f.id, f.round, f.home_team_id, f.away_team_id, f.kickoff_at,
       CASE WHEN f.kickoff_at <= %(at)s AND f.status_short = ANY(%(decided)s) THEN r.goals_home END,
       CASE WHEN f.kickoff_at <= %(at)s AND f.status_short = ANY(%(decided)s) THEN r.goals_away END
  FROM core.fixtures f
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id AND r.settled_at <= %(at)s
 WHERE f.competition_season_id = %(cs)s AND f.created_at <= %(at)s
 ORDER BY f.kickoff_at, f.id
"""
"""The season as known at ``at``: the fixtures that existed, each with the result recorded by then (none otherwise).

IA-518: A STORED SCORE IS A RESULT ONLY OF A MATCH THAT COUNTS (``season_tables.DECIDED``: played to the end, or decided off the pitch).
A match abandoned or interrupted keeps the score it had when it stopped, and it is no result: on 23-dic-2026 the Northern Premier League
had one (Regular Season - 21, 28-nov, abandoned at 2-3) that the provider's table and the table the web computes did not count, and the
engine did - three points and a match more for a club, and every proof of that table made on them. Such a match is one still to be
played, as its league will say; counted so, no proof can rest on a result that never was."""

TEAMS_SQL: Final = """
SELECT DISTINCT t.provider_team_id, t.id FROM core.fixtures f JOIN core.teams t ON t.id IN (f.home_team_id, f.away_team_id)
 WHERE f.competition_season_id = %(cs)s AND t.provider_team_id = ANY(%(teams)s)
"""
"""The clubs of the season's sanctions, which the decisions files name by the provider's id (IA-492)."""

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
       (f.is_neutral OR c.neutral_venue)
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.competitions c ON c.id = s.competition_id
  JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE c.id = %(comp)s AND f.status_group = 'finished' AND r.goals_home IS NOT NULL AND r.goals_away IS NOT NULL
   AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND r.settled_at <= %(at)s
"""
"""The competition's results the model trains on (every season of it, the way the real-time forecast trains per competition)."""

SPEC_SQL: Final = "SELECT spec FROM analytics.promoted_forecast_spec ORDER BY id DESC LIMIT 1"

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


def promoted_spec(conn: psycopg.Connection[Any]) -> GoalSpec | None:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SPEC_SQL)
        row = cur.fetchone()
    if row is None:
        return None
    doc = row[0]
    hyper = (doc.get("goal") or {}).get(MODEL)
    if not hyper:
        return None
    return GoalSpec(float(hyper["xi"]), float(hyper["penalty"]), int(doc.get("history_days", 730)))


@dataclass(frozen=True, slots=True)
class SeasonInputs:
    competition_season_id: int
    competition_id: int
    fixtures: list[sc.Fixture]
    kickoffs: dict[int, datetime]
    provider: dict[str, list[sc.ProviderRow]]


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


def season_inputs(conn: psycopg.Connection[Any], league_id: int, season: int, at: datetime) -> SeasonInputs | None:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SEASON_SQL, {"league": league_id, "season": season})
        row = cur.fetchone()
        if row is None:
            return None
        cs, comp = int(row[0]), int(row[1])
        cur.execute(FIXTURES_SQL, {"cs": cs, "at": at, "decided": sorted(DECIDED)})
        fixtures: list[sc.Fixture] = []
        kickoffs: dict[int, datetime] = {}
        for fid, rd, h, a, ko, gh, ga in cur.fetchall():
            fixtures.append(sc.Fixture(int(fid), None if rd is None else str(rd), int(h), int(a),
                                       None if gh is None or ga is None else int(gh), None if gh is None or ga is None else int(ga)))
            kickoffs[int(fid)] = ko
        gone = left_behind(fixtures, kickoffs, at)
        fixtures = [f for f in fixtures if f.id not in gone]
        cur.execute(PROVIDER_SQL, {"cs": cs, "at": at})
        provider: dict[str, list[sc.ProviderRow]] = {}
        for g, team, pts, played in cur.fetchall():
            provider.setdefault(str(g), []).append(sc.ProviderRow(int(team), int(pts or 0), int(played or 0)))
    return SeasonInputs(cs, comp, fixtures, kickoffs, provider)


def history(conn: psycopg.Connection[Any], competition_id: int, at: datetime, spec: GoalSpec) -> list[Played]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(HISTORY_SQL, {"comp": competition_id, "since": at - timedelta(days=spec.history_days),
                                  "until": at - RESULT_AVAILABLE_AFTER, "at": at})
        return [Played(ko, int(h), int(a), int(gh), int(ga), bool(n)) for ko, h, a, gh, ga, n in cur.fetchall()]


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
           "model": {k: v for k, v in model.items() if k in ("model", "spec", "n_train", "train_hash")}}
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


@dataclass(frozen=True, slots=True)
class Prepared:
    """IA-501: everything a reading is computed from, read from the database, and the hash of it - known before the model is fitted or
    anything is proved. The hash is the reading's own (``input_hash``): what the fit adds to it (the model, its spec, how many results it
    trains on and which) is already decided by the spec and the results."""

    league_id: int
    season: int
    at: datetime
    answer: rl.Answer
    inputs: SeasonInputs
    focus: tuple[int, ...]
    wanted: frozenset[int]
    """The matches whose scores are simulated; none when no table still being played needs them."""
    spec: GoalSpec | None
    train: tuple[Played, ...]
    train_hash: str | None
    docked: Mapping[str, Mapping[int, int]]
    sims: int
    seed: int
    hash: str

    @property
    def proofs(self) -> str:
        """What its proofs are made from (``proofs``)."""
        return proofs(self.answer, self.inputs.fixtures, self.inputs.provider, self.docked)


def prepare(conn: psycopg.Connection[Any], league_id: int, season: int, *, at: datetime, sims: int = sc.DEFAULT_SIMS,
            seed: int = sc.DEFAULT_SEED, simulate: bool = True, focus: Sequence[int] | None = None, ahead: timedelta = FOCUS_AHEAD
            ) -> Prepared | None:
    """What the reading of a competition season at ``at`` is made of (read-only). None when the season is not in the database. The matches
    read one by one are the ones of ``focus`` or, without it, those that kick off within ``ahead``."""
    answer = rl.rules_for(league_id, season, on=at.date())
    inputs = season_inputs(conn, league_id, season, at)
    if inputs is None:
        return None
    if focus is None:
        focus = [f.id for f in inputs.fixtures if not f.played and at < inputs.kickoffs[f.id] <= at + ahead]
    wanted = frozenset(sc.to_simulate(answer, inputs.fixtures, inputs.provider) if simulate else ())
    spec = promoted_spec(conn) if wanted else None
    train: tuple[Played, ...] = ()
    train_hash: str | None = None
    model: dict[str, Any] = {"model": None}
    if spec is not None:
        train = tuple(history(conn, inputs.competition_id, at, spec))
        train_hash = hashlib.sha256(json.dumps(sorted(
            (m.kickoff_at.isoformat(), m.home, m.away, m.home_goals, m.away_goals) for m in train)).encode()).hexdigest()[:16]
        model = {"model": MODEL, "spec": spec.tag, "n_train": len(known_results(train, at=at, spec=spec)), "train_hash": train_hash}
    docked = sanctions(conn, league_id, season, inputs.competition_season_id, at)
    return Prepared(league_id, season, at, answer, inputs, tuple(focus), wanted, spec, train, train_hash, docked, sims, seed,
                    input_hash(answer, inputs.fixtures, inputs.provider, model, sims=sims, seed=seed, focus=focus, docked=docked))


def compute(p: Prepared) -> dict[str, Any]:
    """The reading of what ``prepare`` read: the model fitted, the scores of the matches left and what is decided. Pure."""
    scores: dict[int, NDArray[np.float64]] | None = None
    model: dict[str, Any] = {"model": None}
    if p.wanted and p.spec is None:
        model = {"model": None, "error": "no promoted forecast spec"}
    elif p.wanted and p.spec is not None:
        targets = [Target(f.id, f.home, f.away) for f in p.inputs.fixtures if f.id in p.wanted]
        scores, model = fit_scores(p.train, targets, at=p.at, spec=p.spec)
        model["train_hash"] = p.train_hash
    reading = sc.evaluate(p.answer, p.inputs.fixtures, at=p.at, scores=scores, provider=p.inputs.provider, sims=p.sims if scores else 0,
                          seed=p.seed, focus=p.focus, sanctions=p.docked)
    reading["competition_season_id"] = p.inputs.competition_season_id
    reading["seed"] = p.seed
    reading["model"] = model
    reading["input_hash"] = p.hash
    reading["certified_from"] = p.proofs  # IA-517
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
    """Append the reading unless the newest one of its season had the same inputs. The caller commits."""
    cs = int(reading["competition_season_id"])
    if newest_hash(conn, cs) == reading["input_hash"]:
        return None
    with conn.cursor(row_factory=tuple_row) as cur:
        rules = reading.get("rules") or {}
        model = reading.get("model") or {}
        cur.execute(INSERT_SQL, {
            "at": datetime.fromisoformat(str(reading["at"])), "league": int(reading["league_id"]), "season": int(reading["season"]),
            "cs": cs, "status": str(reading["status"]), "engine": str(reading["version"]),
            "rules_version": rules.get("version"), "rules_sha": rules.get("sha256"),
            "model": None if not model.get("model") else f"{model['model']}:{model.get('spec')}",
            "sims": max((int(t["simulation"]["sims"]) for t in reading.get("tables", [])), default=0),
            "seed": int(reading.get("seed", sc.DEFAULT_SEED)),
            "hash": str(reading["input_hash"]), "contradictions": int(reading.get("contradicciones", 0)),
            "reading": Jsonb(reading), "code": code_version})
        out = cur.fetchone()
    return None if out is None else int(out[0])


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
    return report
