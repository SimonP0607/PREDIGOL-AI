"""EXP-E10 (IA-399, its runner IA-688): «unreported absences of regular starters», the second protocol of the owner's triage of 15-dec-2026.

The protocol is ``fbi.research.exp_protocol.E10`` (registered and fingerprinted on 16-dec-2026). It asks whether counting, per team, the regular starters missing from
the official line-up without an absence reported before it lowers the 1X2 log loss of the model, judged on the matches where such an absence happens. This module
COUNTS the sample and RUNS the comparison; the thresholds, the interval by days and the verdict are the ones of ``exp_protocol``. It lives here and not in
``fbi.research`` because it reads what was said of who plays (``fbi.ai.absence_word``), which the research does not import.

THE DEFINITIONS THE PROTOCOL LEFT TO THE CODE, fixed on 31-dec-2026, before any loss was computed and before the sample was there (only the rate of matches had been
looked at, to fix it):

* THE MATCHES: finished in 90 minutes, not quarantined by the historical validation, with the official line-up seen before kick-off
  (``core.fixture_lineups.first_seen_at``) and a 1X2 of the forecast the page states (``forecast-v1``, the last one before kick-off). The ones from the signature on
  are the test; the ones before it, since the absences are kept with their hour, are what the two arms are adjusted with.
* A REGULAR STARTER started at least two of the last three league matches of his team with an official line-up (a national league; ``BACK`` days at most).
* HE IS MISSING when he is not in the official list of his team for the match, neither in the eleven nor on the bench: that is what the study the hypothesis came
  from calls an unreported absence (``fbi.intel.match_review``). It is asked only of a list seen before kick-off and whole (``WHOLE_LIST``): of a shorter one nobody
  can tell who was left out, and that side counts zero. A man the provider lists under another number, or under none, is in the list
  (``fbi.people.two_numbers``: by his name inside that list, only if nobody else of it goes by it).
* IT WAS REPORTED when an absence or a doubt of his was stored for the match before the list was seen: by the provider's report or by the press, by his number or by
  his name. Whether it was later denied is not asked: it is not known at that moment.
* THE VARIABLE is, of each match, the men missing of the away side minus the ones of the home side.
* THE TWO ARMS are the same adjustment of the model's three probabilities (``p_model``, before the calibrator): a multinomial logit on their logarithm, with a slope
  and a constant for each team; the arm with the variable has one coefficient more, which adds it to the home side and takes it from the away side. Both are fitted by
  maximum likelihood with the same matches from before the signature, and none after it is used to choose anything.

THE VERDICT (1.500 matches from the signature on, 300 of them with an absence like that): success if in those 300 or more the difference of log loss (with the variable
minus without it) and its interval by days stay below -0,002, both halves of the period too, and over ALL the test matches the mean difference is not above +0,001;
abandonment if the interval of the matches with an absence stays at 0 or above; insufficient otherwise. A success proposes and changes nothing.

DESCRIBED, NEVER JUDGED: the same difference with the consensus of the houses before the line-up in the place of the model, and whether the variable takes the model
nearer to the real close. It writes nothing and calls no provider."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any, Final

import numpy as np
import psycopg
from numpy.typing import NDArray
from psycopg.rows import dict_row

from fbi.ai import absence_word
from fbi.ai.evidence import WHOLE_LIST
from fbi.people import two_numbers
from fbi.research import exp_conditions, exp_protocol
from fbi.research.exp_protocol import Judgement

KEY: Final = "EXP-E10"
REQUIRED: Final = 1500
"""Test matches with a line-up and a forecast (the protocol's figure)."""
WITH_ABSENCE: Final = 300
"""Of them, the matches with at least one unreported absence the verdict needs (``exp_protocol.THRESHOLDS``)."""
CONTROL: Final = 0.001
"""Over all the test matches the variable may not make the model worse than this (the protocol's figure)."""
MIN_FIT: Final = 1000
"""With fewer matches before the signature the two arms are not adjusted, and nothing is said."""
FORECAST: Final = "forecast-v1"
"""The forecast the worker writes and the API reads (``fbi.forecasting.match_forecast.VERSION``; a test holds the two equal)."""
LAST: Final = 3
STARTS: Final = 2
BACK: Final = timedelta(days=200)
"""How far back the last three league matches of a team are looked for: a long winter or summer break, and never a season that was over a year ago."""
BOOKS_BEFORE: Final = 3
BOOKS_CLOSE: Final = 2
AT_ONCE: Final = 400
TZ: Final = "America/Bogota"
CLIP: Final = 1e-9
HOME, DRAW, AWAY = 0, 1, 2

Triplet = tuple[float, float, float]
Array = NDArray[np.float64]

MATCHES_SQL: Final = """
SELECT count(*)
  FROM core.fixtures f
 WHERE f.status_group = 'finished' AND f.kickoff_at >= (%(since)s::timestamp AT TIME ZONE %(tz)s)
   AND EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = f.id AND l.first_seen_at IS NOT NULL AND l.first_seen_at < f.kickoff_at)
   AND EXISTS (SELECT 1 FROM models.match_forecasts m WHERE m.fixture_id = f.id AND m.market_key = '1X2' AND m.known_at < f.kickoff_at)
"""
"""The finished matches, from the signature on, with the official line-up seen and a 1X2 forecast, both before kick-off."""
HOURS_SQL: Final = "SELECT min(observed_at) FROM core.player_availability_obs WHERE source = 'api-football'"
"""Since when the absences are kept with their hour."""
ROWS_SQL: Final = """
SELECT f.id, (f.kickoff_at AT TIME ZONE %(tz)s)::date AS day, f.kickoff_at, f.home_team_id AS home, f.away_team_id AS away, r.reg_goals_home AS h, r.reg_goals_away AS a,
       m.model_name, m.p AS model, b.p AS before, c.p AS close
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN LATERAL (SELECT min(l.first_seen_at) AS at FROM core.fixture_lineups l WHERE l.fixture_id = f.id) s ON s.at < f.kickoff_at
  JOIN LATERAL (SELECT x.model_name, jsonb_object_agg(x.selection, x.p_model) AS p FROM models.match_forecasts x
                 WHERE x.fixture_id = f.id AND x.version = %(forecast)s AND x.market_key = '1X2'
                   AND x.known_at = (SELECT max(y.known_at) FROM models.match_forecasts y
                                      WHERE y.fixture_id = f.id AND y.version = %(forecast)s AND y.market_key = '1X2' AND y.known_at < f.kickoff_at)
                 GROUP BY x.model_name) m ON true
  LEFT JOIN LATERAL (SELECT jsonb_object_agg(q.selection, q.p_fair) AS p FROM market.market_consensus q
                      WHERE q.fixture_id = f.id AND q.market_key = '1X2' AND q.line = 0 AND q.devig_method = 'shin' AND q.n_bookmakers >= %(books_before)s
                        AND q.as_of = (SELECT max(y.as_of) FROM market.market_consensus y WHERE y.fixture_id = f.id AND y.market_key = '1X2' AND y.line = 0
                                          AND y.devig_method = 'shin' AND y.n_bookmakers >= %(books_before)s AND y.as_of < s.at)) b ON true
  LEFT JOIN LATERAL (SELECT jsonb_object_agg(q.selection, q.p_fair) AS p FROM market.near_close_consensus q
                      WHERE q.fixture_id = f.id AND q.market_key = '1X2' AND q.line = 0 AND q.devig_method = 'shin' AND q.n_bookmakers >= %(books_close)s) c ON true
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM analytics.fixture_validation v WHERE v.fixture_id = f.id AND v.state IN ('QUARANTINED', 'INGESTED'))
 ORDER BY f.kickoff_at, f.id
"""
"""Each match of the experiment, its score in 90 minutes, the model's three probabilities, the houses' before the line-up was seen and the houses' at the real close."""
LEAGUE_SQL: Final = """
SELECT f.id, f.kickoff_at, f.home_team_id AS home, f.away_team_id AS away
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.competition_type = 'domestic_league' AND f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
   AND (f.home_team_id = ANY(%(teams)s) OR f.away_team_id = ANY(%(teams)s))
   AND EXISTS (SELECT 1 FROM core.fixture_lineup_players x WHERE x.fixture_id = f.id AND x.source = 'api-football' AND x.is_starter)
 ORDER BY f.kickoff_at, f.id
"""
"""The league matches of some teams that have an official line-up."""
LISTS_SQL: Final = """
SELECT p.fixture_id, p.team_side AS side, p.provider_player_id AS man, p.player_name AS name, p.is_starter, l.first_seen_at AS seen_at
  FROM core.fixture_lineup_players_sided p
  LEFT JOIN core.fixture_lineups_sided l ON l.fixture_id = p.fixture_id AND l.team_side = p.team_side AND l.source = p.source
 WHERE p.fixture_id = ANY(%(fixtures)s) AND p.source = 'api-football' ORDER BY p.fixture_id, p.team_side, p.provider_player_id
"""


@dataclass(frozen=True, slots=True)
class List:
    """The official list of a side: its men by their numbers, who starts, and when it was seen. A man without a number is under one of his own, below zero."""

    men: Mapping[int, str | None]
    eleven: frozenset[int]
    seen_at: datetime | None


@dataclass(frozen=True, slots=True)
class Said:
    """A man said to be out of a match or in doubt for it: by whom does not matter, when does."""

    man: int | None
    name: str | None
    at: datetime


@dataclass(frozen=True, slots=True)
class Match:
    """A match of the experiment: what happened, what the model said, and how many regular starters each side was missing without anybody having said so."""

    fixture: int
    day: date
    outcome: int
    model: Triplet
    missing: tuple[int, int] = (0, 0)
    before: Triplet | None = None
    close: Triplet | None = None
    named: str = ""
    known: tuple[bool, bool] = (True, True)
    """Of each side, whether its list says who was left out: seen before kick-off and whole."""

    @property
    def variable(self) -> int:
        return self.missing[1] - self.missing[0]

    @property
    def absence(self) -> bool:
        return self.missing != (0, 0)


# ── who was missing ───────────────────────────────────────────────────────────────────────────────────────────

def regulars(lists: Sequence[List]) -> dict[int, str | None]:
    """The regular starters of a side, by the lists of its last league matches (three at most, two at least): his number and his name in the newest."""
    if len(lists) < STARTS:
        return {}
    starts = Counter(man for one in lists for man in one.eleven if man > 0)
    names: dict[int, str | None] = {}
    for one in lists:
        names |= {man: name for man, name in one.men.items() if name}
    return {man: names.get(man) for man, n in starts.items() if n >= STARTS}


def unreported(usual: Mapping[int, str | None], listed: List | None, said: Iterable[Said], *, kickoff: datetime) -> list[int] | None:
    """The regular starters who are not in the official list and of whom nothing had been said when it was seen; None when the list does not say who was left out."""
    if listed is None or listed.seen_at is None or listed.seen_at >= kickoff or len(listed.men) < WHOLE_LIST:
        return None
    before = [s for s in said if s.at < listed.seen_at]
    numbers = {s.man for s in before if s.man}
    return [man for man, name in usual.items() if two_numbers.number_in(listed.men, man, name) is None and man not in numbers
            and not any(two_numbers.same_name(name, s.name) for s in before)]


# ── the two arms ──────────────────────────────────────────────────────────────────────────────────────────────

def design(bases: Sequence[Triplet], variable: Sequence[int] | None) -> Array:
    """What multiplies each coefficient in the score of each of the three results: the constants of the two teams, the slope and, with the variable, its own."""
    logs = np.log(np.clip(np.array(bases, dtype=np.float64), CLIP, 1.0))
    z = np.zeros((len(bases), 3, 3 if variable is None else 4))
    z[:, HOME, 0] = 1.0
    z[:, AWAY, 1] = 1.0
    z[:, :, 2] = logs
    if variable is not None:
        x = np.array(variable, dtype=np.float64)
        z[:, HOME, 3], z[:, AWAY, 3] = x, -x
    return z


def chances(z: Array, theta: Array) -> Array:
    score = z @ theta
    score -= score.max(axis=1, keepdims=True)
    e = np.exp(score)
    return np.asarray(e / e.sum(axis=1, keepdims=True), dtype=np.float64)


def fit(z: Array, outcomes: Sequence[int]) -> Array:
    """The coefficients of maximum likelihood (Newton; the function is concave), from the model as it is: no constant, slope one, no variable."""
    y = np.eye(3)[np.array(outcomes, dtype=np.int64)]
    theta = np.zeros(z.shape[2])
    theta[2] = 1.0

    def likelihood(t: Array) -> float:
        return float(np.log(np.clip((chances(z, t) * y).sum(axis=1), CLIP, 1.0)).sum())

    now = likelihood(theta)
    for _ in range(60):
        p = chances(z, theta)
        slope = np.einsum("nk,nkd->d", y - p, z)
        mean = np.einsum("nk,nkd->nd", p, z)
        curve = np.einsum("nk,nkd,nke->de", p, z, z) - mean.T @ mean + 1e-9 * np.eye(z.shape[2])
        step = np.linalg.solve(curve, slope)
        size = 1.0
        while size > 1e-6 and likelihood(theta + size * step) < now:
            size /= 2
        theta = theta + size * step
        after = likelihood(theta)
        if after - now < 1e-10:
            break
        now = after
    return np.asarray(theta, dtype=np.float64)


@dataclass(frozen=True, slots=True)
class Arms:
    """What the two arms say of each test match, and the coefficient of the variable."""

    without: Array
    with_it: Array
    coefficient: float
    fitted: int


def arms(train: Sequence[Match], test: Sequence[Match], base: Mapping[int, Triplet]) -> Arms:
    """The two arms fitted with ``train`` and asked about ``test``; ``base``: the three probabilities each match starts from."""
    outcomes = [m.outcome for m in train]
    said: list[Array] = []
    coefficient = 0.0
    for with_it in (False, True):
        z, asked = (design([base[m.fixture] for m in ms], [m.variable for m in ms] if with_it else None) for ms in (train, test))
        theta = fit(z, outcomes)
        coefficient = float(theta[-1]) if with_it else 0.0
        said.append(chances(asked, theta))
    return Arms(said[0], said[1], coefficient, len(train))


def losses(p: Array, matches: Sequence[Match]) -> Array:
    return np.asarray(-np.log(np.clip(p[np.arange(len(matches)), [m.outcome for m in matches]], CLIP, 1.0)), dtype=np.float64)


def _told(values: Sequence[float], days: Sequence[date], seed: int) -> dict[str, Any]:
    if not values:
        return {"n": 0, "mean": None, "low": None, "high": None}
    mean, low, high = exp_protocol.day_bootstrap_ci(values, days, seed=seed)
    return {"n": len(values), "mean": mean, "low": low, "high": high}


def judge(matches: Sequence[Match], *, signed: date, seed: int, required: int = REQUIRED, with_absence: int = WITH_ABSENCE, min_fit: int = MIN_FIT) -> tuple[Judgement, dict[str, Any]]:
    """The verdict and what it was judged on. The sample it keeps is of test matches, the one the condition of the experiment counts."""
    thresholds = exp_protocol.THRESHOLDS[KEY]
    train, test = [m for m in matches if m.day < signed], [m for m in matches if m.day >= signed]
    absent = [i for i, m in enumerate(test) if m.absence]
    figures: dict[str, Any] = {
        "looked": False, "test": len(test), "fitted_with": len(train), "with_absence": len(absent), "men_missing": sum(sum(m.missing) for m in test),
        "sides_whose_list_says": sum(sum(m.known) for m in test), "models": dict(sorted(Counter(m.named for m in test).items())), "definitions": "2026-12-31"}

    def not_yet(reason: str) -> tuple[Judgement, dict[str, Any]]:
        return Judgement("insuficiente", reason, float("nan"), float("nan"), float("nan"), len(test)), figures

    if len(test) < required:
        return not_yet(f"muestra {len(test)} de {required}")
    if len(absent) < with_absence:
        return not_yet(f"solo {len(absent)} partidos con una ausencia no avisada, de los {with_absence} que hacen falta")
    if len(train) < min_fit:
        return not_yet(f"solo {len(train)} partidos anteriores a la firma para ajustar: hacen falta {min_fit}")
    a = arms(train, test, {m.fixture: m.model for m in matches})
    difference = losses(a.with_it, test) - losses(a.without, test)
    days = [m.day for m in test]
    values, of = [float(difference[i]) for i in absent], [days[i] for i in absent]
    figures |= {"looked": True, "coefficient": a.coefficient, "all_the_matches": _told([float(d) for d in difference], days, seed), "houses_before_the_line_up": _houses(train, test, seed),
                "nearer_to_the_close": _nearer(a, test, seed)}
    j = exp_protocol.difference_verdict(values, of, success_below=float(thresholds["success_below"]), n_required=with_absence, seed=seed,
                                        abandon_at_or_above=float(thresholds["abandon_at_or_above"]))
    if j.verdict == "exito" and float(difference.mean()) > CONTROL:
        j = replace(j, verdict="insuficiente", reason="mejora donde falta alguien, y en todos los partidos empeora más de lo admitido")
    return replace(j, n=len(test)), figures


def _houses(train: Sequence[Match], test: Sequence[Match], seed: int) -> dict[str, Any]:
    """The same difference, in the matches with an absence, with the houses' price of before the line-up in the place of the model."""
    base = {m.fixture: m.before for m in (*train, *test) if m.before is not None}
    before, after = [m for m in train if m.fixture in base], [m for m in test if m.fixture in base]
    if len(before) < len(train) / 2 or not after:
        return {"n": 0, "mean": None, "low": None, "high": None}
    a = arms(before, after, base)
    difference = losses(a.with_it, after) - losses(a.without, after)
    absent = [i for i, m in enumerate(after) if m.absence]
    return _told([float(difference[i]) for i in absent], [after[i].day for i in absent], seed) | {"coefficient": a.coefficient}


def _nearer(a: Arms, test: Sequence[Match], seed: int) -> dict[str, Any]:
    """In the matches with an absence, how much further from the houses' close the model is with the variable than without it (below zero: nearer)."""
    values, days = [], []
    for i, m in enumerate(test):
        if m.absence and m.close is not None:
            close = np.array(m.close)
            values.append(float((close * (np.log(np.clip(a.without[i], CLIP, 1.0)) - np.log(np.clip(a.with_it[i], CLIP, 1.0)))).sum()))
            days.append(m.day)
    return _told(values, days, seed)


# ── the reads ─────────────────────────────────────────────────────────────────────────────────────────────────

def _triplet(p: Mapping[str, Any] | None) -> Triplet | None:
    if p is None or any(p.get(s) is None for s in ("Home", "Draw", "Away")):
        return None
    x = [float(p["Home"]), float(p["Draw"]), float(p["Away"])]
    total = sum(x)
    return (x[0] / total, x[1] / total, x[2] / total) if total > 0 else None


def _some(fixtures: Iterable[int]) -> Iterator[list[int]]:
    every = sorted(set(fixtures))
    for i in range(0, len(every), AT_ONCE):
        yield every[i:i + AT_ONCE]


def lists_of(conn: psycopg.Connection[Any], fixtures: Iterable[int]) -> dict[tuple[int, str], List]:
    """The official lists of some matches, by match and side."""
    men: dict[tuple[int, str], dict[int, str | None]] = defaultdict(dict)
    eleven: dict[tuple[int, str], set[int]] = defaultdict(set)
    seen: dict[tuple[int, str], datetime | None] = {}
    for some in _some(fixtures):
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(LISTS_SQL, {"fixtures": some})
            for r in cur.fetchall():
                key = (int(r["fixture_id"]), str(r["side"]))
                man = int(r["man"]) if r["man"] and int(r["man"]) > 0 else -1 - sum(1 for n in men[key] if n < 0)
                men[key][man] = r["name"]
                seen[key] = r["seen_at"]
                if r["is_starter"]:
                    eleven[key].add(man)
    return {key: List(men[key], frozenset(eleven[key]), seen[key]) for key in men}


def load(conn: psycopg.Connection[Any], *, until: datetime) -> list[Match]:
    """Every match of the experiment kicked off before ``until``, the ones the arms are adjusted with and the ones of the test. Reads only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(HOURS_SQL)
        first = (cur.fetchone() or {}).get("min")
        if first is None:
            return []
        cur.execute(ROWS_SQL, {"since": first + timedelta(days=1), "until": until, "tz": TZ, "forecast": FORECAST, "books_before": BOOKS_BEFORE, "books_close": BOOKS_CLOSE})
        rows = [dict(r) for r in cur.fetchall()]
        teams = sorted({int(r[side]) for r in rows for side in ("home", "away")})
        cur.execute(LEAGUE_SQL, {"since": first - BACK, "until": until, "teams": teams})
        league: dict[int, list[tuple[datetime, int, str]]] = defaultdict(list)
        for m in cur.fetchall():
            for side in ("home", "away"):
                league[int(m[side])].append((m["kickoff_at"], int(m["id"]), side))
    recent = {(int(r["id"]), side): [(f, s) for at, f, s in league[int(r[side])] if r["kickoff_at"] - BACK <= at < r["kickoff_at"]][-LAST:]
              for r in rows for side in ("home", "away")}
    lists = lists_of(conn, [*(int(r["id"]) for r in rows), *(f for games in recent.values() for f, _ in games)])
    said: dict[tuple[int, str | None], list[Said]] = defaultdict(list)
    for some in _some(int(r["id"]) for r in rows):
        for fixture, of, man, name, at in absence_word.said_out(conn, some):
            said[(fixture, of)].append(Said(man, name, at))
    out: list[Match] = []
    for r in rows:
        model, fid = _triplet(r["model"]), int(r["id"])
        if model is None:
            continue
        found = [unreported(regulars([lists[g] for g in recent[(fid, side)] if g in lists]), lists.get((fid, side)), [*said[(fid, side)], *said[(fid, None)]],
                            kickoff=r["kickoff_at"]) for side in ("home", "away")]
        out.append(Match(fid, r["day"], HOME if r["h"] > r["a"] else DRAW if r["h"] == r["a"] else AWAY, model, (len(found[0] or ()), len(found[1] or ())),
                         _triplet(r["before"]), _triplet(r["close"]), str(r["model_name"]), (found[0] is not None, found[1] is not None)))
    return out


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The matches of the population from ``since`` (the protocol's signature, a Bogotá day) on."""
    with conn.cursor() as cur:
        cur.execute(MATCHES_SQL, {"tz": TZ, "since": since})
        row = cur.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def run(conn: psycopg.Connection[Any], at: datetime) -> tuple[Judgement, dict[str, Any]]:
    """The runner the launcher calls once the sample is there."""
    return judge(load(conn, until=at), signed=exp_conditions.signed_on(KEY), seed=exp_protocol.EXPERIMENTS[KEY].seed)


def register() -> exp_conditions.Spec:
    """Say how the experiment counts and runs (``scripts.exp_run`` calls it for each module of its ``PLUGINS``). It is looked at once."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=run, one_look=True)


__all__ = ["BACK", "CONTROL", "FORECAST", "KEY", "LEAGUE_SQL", "LISTS_SQL", "MATCHES_SQL", "MIN_FIT", "REQUIRED", "ROWS_SQL", "TZ", "WITH_ABSENCE", "Arms", "List", "Match", "Said", "arms", "chances",
           "count", "design", "fit", "judge", "lists_of", "load", "losses", "register", "regulars", "run", "unreported"]
