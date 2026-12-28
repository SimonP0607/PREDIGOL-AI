"""outcome-cal-v2 (IA-617, AD-B15): the figures with no price, corrected with the level of each league.

``outcome-cal-v1`` corrects every league with one slope: it is right for all of them together and off where a league has many goals or few (Tunisia:
41 matches in 100 said to pass 2.5 goals, 29 did). This one has two: how much of the LEVEL of the league counts, and how much of what the model says
of the match beyond that level. ``fbi.research.protocol.B15`` asks for the proof; the year before the one its shape was chosen on gave it on
28-dic-2026 for total goals at 2.5, both teams to score and who wins.

* the level of a league   how often each outcome happened in its matches of the last ``DAYS`` days, with ``PRIOR`` matches of every league added, so that
                          a league with few matches stays near the rest.
* the fit                 ``shift + level * L + Σ weight_m * (x_m - L)`` on the log-odds against a reference outcome (under, no, the draw), over the
                          matches of the last 28 days of every league together: the window, the minimum and the settling time of ``outcome-cal-v1``.
* the models              goals: ``poisson``, as the page's own reading of 48 hours before. Who wins: ``elo_ologit`` and ``poisson``, which know different
                          things; a match that lacks one of them has no figure (in cups the Elo alone did not pass).

``fit_day`` runs with the daily fit of ``outcome-cal-v1`` and writes under ``VERSION``; ``champion`` is what the owner signed, as there; ``bind`` ties
it to one match. A league whose last twelve months are off what is said there (``leagues.json``, ``quiet``) gets no figure, of either version, until it
passes, and who wins is said only in the matches of a league (``LEAGUES_ONLY``). The weights are numbers of numpy; applying them needs none: the API
reads this module.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, LiteralString

import numpy as np
import psycopg
from numpy.typing import NDArray
from psycopg.rows import dict_row, tuple_row

from fbi.competitions import sheet
from fbi.outcomecal import store
from fbi.research import outcome_cal as oc

VERSION: Final = store.VERSION_LEVELS
DAYS: Final = 730
PRIOR: Final = 60.0
L2: Final = 1.0
FILE: Final = Path(__file__).with_name("leagues.json")
REFERENCE: Final[Mapping[str, str]] = {"OU": "Under", "BTTS": "No", "1X2": "Draw"}
MODELS: Final[Mapping[str, tuple[str, ...]]] = {"OU": ("poisson",), "BTTS": ("poisson",), "1X2": ("elo_ologit", "poisson")}
"""The models each market is said with, the one of the page's own reading first."""
LEAGUES_ONLY: Final = frozenset({"1X2"})
"""The markets said only in the matches of a league (IA-619). In a cup, a continental tournament or a friendly the figure of who wins is right for all of
them together and off for what a reader knows of the two clubs. The Elo starts every club at the same number, so it does not know what a league is worth:
in 443 cup ties between clubs of different divisions (the year to 27-dec-2026) the one of the higher division was said to win 52 in 100 and won 63; in
those between two clubs of one league, a home side said above one half was said 61 in 100 and won 40. In the 37,416 matches of a league the
favourite was said 50.6 and won 50.3."""
_CLIP: Final = 1e-6
_P_CLIP: Final = 1e-4
Vector = tuple[float, ...]


def told(market: str) -> tuple[str, ...]:
    """The outcomes of a market beside its reference, in the order of its weights."""
    return tuple(s for s in store.target(market, _line(market), VERSION).spec.selections if s != REFERENCE[market])


def _line(market: str) -> float:
    return next(t.line for t in store.TARGETS_LEVELS if t.market == market)


def log_odds(market: str, p: Mapping[str, float]) -> Vector:
    """The log-odds of each outcome of a market against its reference."""
    base = max(p[REFERENCE[market]], _CLIP)
    return tuple(math.log(max(p[s], _CLIP) / base) for s in told(market))


@dataclass(frozen=True, slots=True)
class Weights:
    """What a day's fit says of a market: a shift per outcome, how much the level of the league counts, and each model beyond it."""

    shift: Vector
    level: float
    models: Vector


@dataclass(frozen=True, slots=True)
class Levels:
    """The level of each competition in a market, as log-odds, and the one of a competition with no match."""

    by_competition: Mapping[int, Vector]
    every: Vector

    def of(self, competition: int) -> Vector:
        return self.by_competition.get(competition, self.every)


def levels_of(market: str, seen: Mapping[int, Mapping[str, int]]) -> Levels:
    """The level of each competition from how often each outcome happened in it (pure)."""
    names = (*told(market), REFERENCE[market])
    total = {s: sum(c.get(s, 0) for c in seen.values()) for s in names}
    n = sum(total.values())
    if not n or any(total[s] == 0 for s in names):
        raise ValueError(f"{market}: an outcome that never happened has no level")
    every = {s: total[s] / n for s in names}
    out: dict[int, Vector] = {}
    for competition, c in seen.items():
        k = sum(c.get(s, 0) for s in names)
        out[competition] = log_odds(market, {s: (c.get(s, 0) + PRIOR * every[s]) / (k + PRIOR) for s in names})
    return Levels(out, log_odds(market, every))


def fit_weights(level: NDArray[np.float64], models: Sequence[NDArray[np.float64]], happened: NDArray[np.int64], *, max_iter: int = 60,
                tol: float = 1e-9) -> Weights:
    """Newton-Raphson on the penalised log likelihood (pure). ``level`` and each of ``models``: matches x outcomes beside the reference, as log-odds;
    ``happened``: 0 the reference, 1.. the outcomes in their order. The slopes are pulled towards one, which leaves the model as it is."""
    n, m = level.shape
    x = np.stack([level, *(own - level for own in models)], axis=2)
    k = x.shape[2]
    design = np.concatenate([np.broadcast_to(np.eye(m), (n, m, m)), x], axis=2)
    seen = (happened[:, None] == np.arange(1, m + 1)[None, :]).astype(np.float64)
    pull = np.concatenate([np.zeros(m), np.full(k, L2)])
    theta = np.concatenate([np.zeros(m), np.ones(k)])
    for _ in range(max_iter):
        s = np.clip(design @ theta, -40.0, 40.0)
        e = np.exp(s)
        q = e / (1.0 + e.sum(axis=1, keepdims=True))
        grad = np.einsum("nm,nmj->j", q - seen, design) + pull * (theta - 1.0)
        w = np.einsum("nm,mj->nmj", q, np.eye(m)) - np.einsum("nm,nj->nmj", q, q)
        hess = np.einsum("nmi,nmp,npj->ij", design, w, design) + np.diag(pull)
        step = np.linalg.solve(hess + 1e-12 * np.eye(m + k), grad)
        theta = theta - step
        if float(np.max(np.abs(step))) < tol:
            break
    values = [float(v) for v in theta]
    return Weights(tuple(values[:m]), values[m], tuple(values[m + 1:]))


def say(market: str, weights: Weights, level: Vector, models: Sequence[Vector]) -> dict[str, float]:
    """The corrected figure of a whole market (pure): it adds up to one."""
    scores = [shift + weights.level * at + sum(w * (own[i] - at) for w, own in zip(weights.models, models, strict=True))
              for i, (shift, at) in enumerate(zip(weights.shift, level, strict=True))]
    top = max(0.0, *scores)
    raw = {REFERENCE[market]: math.exp(-top), **{s: math.exp(v - top) for s, v in zip(told(market), scores, strict=True)}}
    total = sum(raw.values())
    kept = {s: min(max(v / total, _P_CLIP), 1.0 - _P_CLIP) for s, v in raw.items()}
    whole = sum(kept.values())
    return {s: kept[s] / whole for s in store.target(market, _line(market), VERSION).spec.selections}


# -- the day's fit (the worker) ---------------------------------------------------------------------------------------------------------------------

SEEN_SQL: Final = """
WITH f AS (
    SELECT cs.competition_id AS c, COALESCE(r.reg_goals_home, r.goals_home) AS h, COALESCE(r.reg_goals_away, r.goals_away) AS a
      FROM core.fixtures fx JOIN core.fixture_results r ON r.fixture_id = fx.id JOIN core.competition_seasons cs ON cs.id = fx.competition_season_id
     WHERE fx.status_group = 'finished' AND fx.kickoff_at >= %(since)s AND fx.kickoff_at < %(until)s
)
SELECT c, count(*) FILTER (WHERE h + a > 2) AS over, count(*) FILTER (WHERE h + a <= 2) AS under,
       count(*) FILTER (WHERE h > 0 AND a > 0) AS yes, count(*) FILTER (WHERE h = 0 OR a = 0) AS no,
       count(*) FILTER (WHERE h > a) AS home, count(*) FILTER (WHERE h = a) AS draw, count(*) FILTER (WHERE h < a) AS away
  FROM f WHERE h IS NOT NULL AND a IS NOT NULL GROUP BY c
"""
"""How often each outcome happened in each competition, at ninety minutes."""
_COLUMNS: Final[Mapping[str, Mapping[str, str]]] = {
    "OU": {"Over": "over", "Under": "under"}, "BTTS": {"Yes": "yes", "No": "no"}, "1X2": {"Home": "home", "Draw": "draw", "Away": "away"}}

COMPETITION_SQL: Final = """
SELECT f.id, cs.competition_id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE f.id = ANY(%(ids)s)
"""

PAIRS_SQL: Final = """
WITH f AS (
    SELECT fx.id, fx.kickoff_at, cs.competition_id, COALESCE(r.reg_goals_home, r.goals_home) AS h, COALESCE(r.reg_goals_away, r.goals_away) AS a
      FROM core.fixtures fx JOIN core.fixture_results r ON r.fixture_id = fx.id JOIN core.competition_seasons cs ON cs.id = fx.competition_season_id
     WHERE fx.status_group = 'finished' AND fx.kickoff_at >= %(since)s AND fx.kickoff_at < %(until)s
),
newest AS (
    SELECT DISTINCT ON (f.id, g.name) f.id, g.name, p.model_version_id, p.data_cutoff_ts
      FROM f JOIN models.predictions p ON p.fixture_id = f.id AND p.market_key = '1X2' AND p.backtest_session_id IS NULL
                                      AND p.data_cutoff_ts <= f.kickoff_at - make_interval(hours => %(hours)s)
      JOIN models.model_versions v ON v.id = p.model_version_id JOIN models.model_registry g ON g.id = v.model_id
     WHERE g.name = ANY(%(models)s)
     ORDER BY f.id, g.name, p.data_cutoff_ts DESC, p.model_version_id DESC
)
SELECT f.id, f.kickoff_at, f.competition_id, f.h, f.a, n.name AS model,
       max(p.p_raw::float8) FILTER (WHERE p.selection = 'Home') AS home, max(p.p_raw::float8) FILTER (WHERE p.selection = 'Draw') AS draw,
       max(p.p_raw::float8) FILTER (WHERE p.selection = 'Away') AS away
  FROM newest n JOIN f ON f.id = n.id
  JOIN models.predictions p ON p.fixture_id = n.id AND p.model_version_id = n.model_version_id AND p.data_cutoff_ts = n.data_cutoff_ts
                           AND p.market_key = '1X2' AND p.backtest_session_id IS NULL
 GROUP BY f.id, f.kickoff_at, f.competition_id, f.h, f.a, n.name
 ORDER BY f.kickoff_at, f.id, n.name
"""
"""Who wins, as each model said it ``hours`` before each finished match: the page keeps only the model it states, and this fit needs the two."""


@dataclass(frozen=True, slots=True)
class Match:
    """One match of the training window: what each model said and what happened."""

    fixture_id: int
    competition: int
    day: Any
    models: tuple[Vector, ...]
    outcome: str


@dataclass(frozen=True, slots=True)
class Fitted:
    """One market's fit for one Bogotá day (``weights`` ``None`` below the minimum of ``outcome-cal-v1``)."""

    target: store.Target
    known_at: datetime
    weights: Weights | None
    levels: Levels
    matches: tuple[Match, ...]

    def params(self) -> dict[str, Any]:
        if self.weights is None:
            return {}
        w = self.weights
        return {"shift": [round(v, 6) for v in w.shift], "level": round(w.level, 6),
                "models": {m: round(v, 6) for m, v in zip(MODELS[self.target.market], w.models, strict=True)},
                "every": [round(v, 5) for v in self.levels.every],
                "levels": {str(c): [round(v, 5) for v in at] for c, at in sorted(self.levels.by_competition.items())}}


def seen_in(conn: psycopg.Connection[Any], *, known_at: datetime) -> dict[str, dict[int, dict[str, int]]]:
    """By market and competition, how often each outcome happened in the ``DAYS`` days before a fit known at ``known_at`` (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SEEN_SQL, {"since": known_at - timedelta(days=DAYS), "until": known_at - oc.SETTLE})
        rows = cur.fetchall()
    return {market: {int(r["c"]): {s: int(r[column]) for s, column in columns.items()} for r in rows} for market, columns in _COLUMNS.items()}


def _tuples(conn: psycopg.Connection[Any], query: LiteralString, params: Mapping[str, Any]) -> list[tuple[Any, ...]]:
    """The rows of a question as tuples, whatever the rows of the connection are: who asks may read in dictionaries (IA-625)."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(query, params)
        return cur.fetchall()


def competitions(conn: psycopg.Connection[Any], ids: Sequence[int]) -> dict[int, int]:
    """The competition of each match (reading only)."""
    return {int(i): int(c) for i, c in _tuples(conn, COMPETITION_SQL, {"ids": list(ids)})} if ids else {}


def training(conn: psycopg.Connection[Any], t: store.Target, *, known_at: datetime) -> list[Match]:
    """The matches a fit known at ``known_at`` learns from (reading only): the window and the reading of ``outcome-cal-v1``. Goals: the page's own
    reading, whose model must be the one this version corrects. Who wins: the two models, as each said it by then."""
    if t.market != "1X2":
        obs = [o for o in store.training(conn, t, known_at=known_at) if o.model == MODELS[t.market][0]]
        where = competitions(conn, [o.fixture_id for o in obs])
        return [Match(o.fixture_id, where[o.fixture_id], o.day, (log_odds(t.market, o.p_model),), o.outcome) for o in obs if o.fixture_id in where]
    said: dict[int, dict[str, Vector]] = {}
    about: dict[int, Mapping[str, Any]] = {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PAIRS_SQL, {"since": max(t.since, known_at - oc.WINDOW), "until": known_at - oc.SETTLE, "hours": t.hours,
                                "models": list(MODELS["1X2"])})
        for r in cur.fetchall():
            p = {"Home": r["home"], "Draw": r["draw"], "Away": r["away"]}
            if r["h"] is None or r["a"] is None or any(v is None or not 0 < float(v) < 1 for v in p.values()):
                continue
            said.setdefault(int(r["id"]), {})[str(r["model"])] = log_odds("1X2", {s: float(v) for s, v in p.items()})
            about[int(r["id"])] = r
    out = []
    for fid, models in said.items():
        if set(models) != set(MODELS["1X2"]):
            continue
        seen = about[fid]
        outcome = "Home" if seen["h"] > seen["a"] else "Draw" if seen["h"] == seen["a"] else "Away"
        out.append(Match(fid, int(seen["competition_id"]), seen["kickoff_at"].astimezone(store.DAY_TZ).date(), tuple(models[m] for m in MODELS["1X2"]), outcome))
    return out


def fit_one(t: store.Target, matches: Sequence[Match], levels: Levels, *, known_at: datetime) -> Fitted:
    """One market's fit from its training matches and the levels of that day (pure)."""
    if len(matches) < oc.MIN_TRAIN or len({m.day for m in matches}) < oc.MIN_TRAIN_DAYS:
        return Fitted(t, known_at, None, levels, tuple(matches))
    names = (REFERENCE[t.market], *told(t.market))
    level = np.array([levels.of(m.competition) for m in matches], dtype=np.float64)
    models = [np.array([m.models[i] for m in matches], dtype=np.float64) for i in range(len(MODELS[t.market]))]
    happened = np.array([names.index(m.outcome) for m in matches], dtype=np.int64)
    return Fitted(t, known_at, fit_weights(level, models, happened), levels, tuple(matches))


def fit_day(conn: psycopg.Connection[Any], *, at: datetime) -> list[Fitted]:
    """Each market's fit for ``at``'s Bogotá day (reading only); none for a market with an outcome that has not happened in those years."""
    known_at = store.known_at_of(at)
    seen = seen_in(conn, known_at=known_at)
    out = []
    for t in store.TARGETS_LEVELS:
        if all(any(c.get(s, 0) for c in seen[t.market].values()) for s in t.spec.selections):
            out.append(fit_one(t, training(conn, t, known_at=known_at), levels_of(t.market, seen[t.market]), known_at=known_at))
        else:
            out.append(Fitted(t, known_at, None, Levels({}, (0.0,) * len(told(t.market))), ()))
    return out


def save(conn: psycopg.Connection[Any], fitted: Sequence[Fitted], *, fitted_at: datetime, code_version: str | None) -> int:
    """Write the fits that exist, under ``VERSION``; returns how many rows were written. The caller commits."""
    written = 0
    for f in fitted:
        if f.weights is None:
            continue
        days = sorted({m.day for m in f.matches})
        written += store.insert(conn, f.target, version=VERSION, method="platt", params=f.params(), known_at=f.known_at, fitted_at=fitted_at,
                                train_from=days[0], train_to=days[-1], n_train=len(f.matches), days_train=len(days),
                                train_hash=store.hash_of(m.fixture_id for m in f.matches), code_version=code_version)
    return written


# -- what a reader is told (the API) ----------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Stored:
    """A written fit of a market: its weights and the level of every league that day."""

    id: int
    market: str
    line: float
    weights: Weights
    levels: Levels
    known_at: datetime


@dataclass(frozen=True, slots=True)
class Bound:
    """A fit tied to one match: with its league's level and, in who wins, with what the other model says of it."""

    stored: Stored
    competition: int
    others: tuple[Vector, ...] = ()

    @property
    def model(self) -> str:
        """The model whose reading it corrects."""
        return MODELS[self.stored.market][0]

    def selections(self) -> tuple[str, ...]:
        return store.target(self.stored.market, self.stored.line, VERSION).spec.selections

    def apply(self, p_model: Mapping[str, float]) -> dict[str, float]:
        return say(self.stored.market, self.stored.weights, self.stored.levels.of(self.competition),
                   (log_odds(self.stored.market, p_model), *self.others))


def champion(conn: psycopg.Connection[Any], *, market: str, line: float, at: datetime) -> Stored | None:
    """The fit a market may use at ``at``: the newest one known by then, when the newest signature of ``VERSION`` by then is CHAMPION."""
    r = store.champion_row(conn, market=market, line=line, at=at, version=VERSION)
    if r is None:
        return None
    p = r["params"]
    weights = Weights(tuple(float(v) for v in p["shift"]), float(p["level"]), tuple(float(p["models"][m]) for m in MODELS[market]))
    levels = Levels({int(c): tuple(float(v) for v in at_) for c, at_ in p["levels"].items()}, tuple(float(v) for v in p["every"]))
    return Stored(int(r["id"]), market, line, weights, levels, r["known_at"])


OTHERS_SQL: Final = """
WITH newest AS (
    SELECT DISTINCT ON (p.fixture_id) p.fixture_id, p.model_version_id, p.data_cutoff_ts
      FROM models.predictions p JOIN models.model_versions v ON v.id = p.model_version_id JOIN models.model_registry g ON g.id = v.model_id
     WHERE p.fixture_id = ANY(%(ids)s) AND p.market_key = '1X2' AND p.backtest_session_id IS NULL AND p.data_cutoff_ts <= %(at)s AND g.name = %(model)s
     ORDER BY p.fixture_id, p.data_cutoff_ts DESC, p.model_version_id DESC
)
SELECT p.fixture_id, p.selection, p.p_raw::float8 AS p
  FROM newest n JOIN models.predictions p ON p.fixture_id = n.fixture_id AND p.model_version_id = n.model_version_id
                                         AND p.data_cutoff_ts = n.data_cutoff_ts AND p.market_key = '1X2' AND p.backtest_session_id IS NULL
"""


def is_league(provider_league_id: int) -> bool:
    """Whether a competition is a league, by its sheet (``config/competitions/sheets.yaml``). One with no sheet is not taken for one."""
    entry = sheet.loaded().by_id.get(provider_league_id)
    return entry is not None and entry.kind == "league"


kind: Callable[[int], bool] = is_league
"""What ``leagues`` asks. The competitions of the tests are made up and have no sheet."""


def leagues(conn: psycopg.Connection[Any], competitions_: Iterable[int]) -> frozenset[int]:
    """The ones of these competitions that are leagues (reading only)."""
    rows = _tuples(conn, "SELECT id, provider_league_id FROM core.competitions WHERE id = ANY(%(ids)s)", {"ids": sorted(set(competitions_))})
    return frozenset(int(i) for i, league in rows if kind(int(league)))


def bind(conn: psycopg.Connection[Any], stored: Stored, ids: Sequence[int], *, at: datetime) -> dict[int, Bound]:
    """The fit tied to each match (reading only). Without the matches of a league that is off (``quiet``) and, in who wins, without the ones that are
    not of a league (``LEAGUES_ONLY``) and the ones the goals model says nothing of."""
    where = competitions(conn, ids)
    loud = {fid: c for fid, c in where.items() if not quiet(VERSION, stored.market, stored.line, c)}
    if loud and stored.market in LEAGUES_ONLY:
        known = leagues(conn, loud.values())
        loud = {fid: c for fid, c in loud.items() if c in known}
    if len(MODELS[stored.market]) == 1:
        return {fid: Bound(stored, c) for fid, c in loud.items()}
    said: dict[int, dict[str, float]] = {}
    if loud:
        for fid, selection, p in _tuples(conn, OTHERS_SQL, {"ids": list(loud), "at": at, "model": MODELS[stored.market][1]}):
            said.setdefault(int(fid), {})[str(selection)] = float(p)
    whole = set(store.target(stored.market, stored.line, VERSION).spec.selections)
    return {fid: Bound(stored, c, (log_odds(stored.market, said[fid]),)) for fid, c in loud.items() if set(said.get(fid, ())) == whole}


Off = frozenset[tuple[str, str, float, int]]


@lru_cache(maxsize=1)
def measured_off() -> Off:
    """``leagues.json``: (version, market, line, competition) of each figure that is off in a league."""
    found = json.loads(FILE.read_text(encoding="utf-8"))
    return frozenset((str(q["version"]), str(q["market"]), float(q["line"]), int(q["competition"])) for q in found["quiet"])


off: Callable[[], Off] = measured_off
"""What ``quiet`` reads. A made-up league of the tests may take the number of a real one: ``tests/conftest.py`` keeps none of them quiet."""


def quiet(version: str, market: str, line: float, competition: int) -> bool:
    """Whether a market is not said in a competition: what happened there in twelve months is off what that version says by more than a twentieth and
    by more than two and a half errors of chance (``fbi.market.reader_lines.LEAGUE_LIMITS``), measured by ``scripts.ia_league_levels``."""
    return (version, market, float(line), competition) in off()


__all__ = ["DAYS", "FILE", "LEAGUES_ONLY", "MODELS", "PRIOR", "REFERENCE", "VERSION", "Bound", "Fitted", "Levels", "Match", "Stored", "Weights",
           "bind", "champion", "competitions", "fit_day", "fit_one", "fit_weights", "is_league", "kind", "leagues", "levels_of", "log_odds",
           "measured_off", "off", "quiet", "save", "say", "seen_in", "told", "training"]
