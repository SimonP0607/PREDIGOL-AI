"""outcome-cal-v1 in production, in shadow (IA-408, IA-475): the daily fit of the calibrators AD-B11 and AD-B14 passed, and the owner's
signature.

``intel.outcome_calibrators`` and ``intel.outcome_calibrator_signatures`` (revisions 0194 and 0195), append-only.

* ``TARGETS``   the markets and lines whose AD-B11 verdict was PASA on 16-dec-2026 (03:15 UTC): total goals at 2.5 and both teams to
                score with no price (branch A, fitted on the readings of ``forecast-v1`` 48 hours before each match), and the highest scoring
                half of the match and of the away team (branch B, the readings of ``family-v1`` 12 hours before); and, since IA-475, the two
                lines AD-B14 passed with the calibrator on 16-dec-2026 (05:04 UTC, «PASA (calibrada)»): the total corners at 9.5 and the
                away team's yellow cards at 2.5 (branch D, the readings of ``family-v1`` 12 hours before, settled by the match's count). Only
                these are fitted: a market and line that did not pass has nothing to sign.
* ``fit_day``   one fit per target for a Bogotá day, with the protocol's rules (``fbi.research.outcome_cal``: 28 days, only matches that
                kicked off at least 3 hours before the day began, at least 500 matches in 3 days). Written by the worker (``outcome_cal_fit``,
                every day at 05:15 UTC, a quarter of an hour after the Bogotá day begins) while ``FBI_OUTCOME_CAL`` is ``shadow`` (the
                default); ``off`` stops it. One row per target and day: a second run the same day writes nothing. The caller hands in the
                counts that settle branch D (``counts``, by settlement measure: ``scripts.ia_outcome_cal_fit.day_counts`` reads them through
                the families' door), because the API imports this module and nothing it imports may import ``fbi.families``.
* ``sign``      the owner's CHAMPION or RETIRED on a market and line; a CHAMPION needs a PASA fit, and the database refuses one too.
* ``champion``  the fit a market and line may use at a moment: the newest fit known by then, if the newest signature by then is CHAMPION.

``outcome-cal-v2`` (IA-617, AD-B15) keeps its fits and its signatures in the same two tables, under its own version: ``TARGETS_LEVELS`` are its markets
and ``fbi.outcomecal.levels`` its method - the level of each league, and who wins with no price.

Nothing here shows a reader anything: that comes in its own change, behind its own switch, once the owner signs.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.research import outcome_cal as oc
from fbi.research import protocol
from fbi.research.seal_b03 import DAY_TZ

SWITCH: Final = "FBI_OUTCOME_CAL"
VERSION: Final = oc.VERSION
VERSION_LEVELS: Final = "outcome-cal-v2"
"""IA-617: the same figures, corrected with the level of each league (``fbi.outcomecal.levels``)."""
PROTOCOL_LEVELS: Final = "AD-B15"
CHAMPION: Final = "CHAMPION"
RETIRED: Final = "RETIRED"
PASA: Final = "PASA"
MEASURED_AT: Final = "2026-12-16T03:15:11+00:00"
"""When AD-B11 was measured (its report's ``measured_at``): the verdict its targets carry."""
MEASURED_AT_COUNTS: Final = "2026-12-16T05:04:06+00:00"
"""When AD-B14 was measured (its report's ``measured_at``, ``/root/b14.json``): the verdict the targets of branch D carry."""
MEASURED_AT_LEVELS: Final = "2026-12-28T03:10:51+00:00"
"""When AD-B15 was measured on the year that judges it: the verdict of its three markets."""


def mode() -> str:
    """``shadow`` (the default) lets the worker write the day's fits; ``off`` stops it."""
    return "off" if os.environ.get(SWITCH, "shadow").strip().lower() == "off" else "shadow"


class NotPassedError(ValueError):
    """A market and line with no PASA fit cannot be signed CHAMPION."""


@dataclass(frozen=True, slots=True)
class Target:
    """A market and line a protocol passed with the calibrator: which readings it calibrates, how far before the kick-off they are read,
    and the protocol, verdict and moment of the measurement that passed it (the stamp of its fits and of its signatures)."""

    branch: str
    source: str
    market: str
    line: float
    hours: int
    since: datetime
    protocol_key: str = oc.PROTOCOL
    verdict: str = PASA
    measured_at: str = MEASURED_AT

    @property
    def spec(self) -> oc.Market:
        return BRANCHES[self.branch][self.market]

    @property
    def method(self) -> str:
        return "platt" if self.spec.binary else "platt-ovr"

    @property
    def stamp(self) -> dict[str, Any]:
        """What a fit or a signature of this target carries in ``protocol``: the protocol's stamp, its verdict and when it was measured."""
        return {**protocol.stamp(self.protocol_key), "verdict": self.verdict, "measured_at": self.measured_at}

    @property
    def counted(self) -> bool:
        """Branch D: settled by the match's count (``fbi.research.outcome_cal.measure_of``), which the caller hands in."""
        return self.branch == "D"


BRANCHES: Final[Mapping[str, Mapping[str, oc.Market]]] = {"A": oc.BRANCH_A, "B": oc.BRANCH_B, "D": oc.BRANCH_D}

TARGETS: Final[tuple[Target, ...]] = (
    Target("A", oc.FORECAST, "OU", 2.5, oc.TRAIN_HOURS_A, oc.FROM_FORECAST),
    Target("A", oc.FORECAST, "BTTS", 0.0, oc.TRAIN_HOURS_A, oc.FROM_FORECAST),
    Target("B", oc.FAMILY, "HSH", 0.0, oc.HOURS_B, oc.FROM_FAMILY),
    Target("B", oc.FAMILY, "HSH_AWAY", 0.0, oc.HOURS_B, oc.FROM_FAMILY),
    Target("D", oc.FAMILY, "CORNERS_OU", 9.5, oc.HOURS_B, oc.FROM_FAMILY, oc.PROTOCOL_COUNTS, oc.PASA_CALIBRATED, MEASURED_AT_COUNTS),
    Target("D", oc.FAMILY, "YELLOW_OU_AWAY", 2.5, oc.HOURS_B, oc.FROM_FAMILY, oc.PROTOCOL_COUNTS, oc.PASA_CALIBRATED, MEASURED_AT_COUNTS),
)
"""AD-B11's PASA of 16-dec-2026: A:OU, A:BTTS, B:HSH@0 and B:HSH_AWAY@0 (``docs/owner/IA_407_CALIBRADOR_CON_TODOS_LOS_RESULTADOS.md``);
and AD-B14's «PASA (calibrada)» of the same day: D:CORNERS_OU@9.5 and D:YELLOW_OU_AWAY@2.5
(``docs/owner/IA_410_CORNERS_Y_AMARILLAS_CON_TODOS_LOS_RESULTADOS.md``). AD-B14's «PASA (sin ajuste)» lines have no calibrator to fit."""


TARGETS_LEVELS: Final[tuple[Target, ...]] = (
    Target("A", oc.FORECAST, "OU", 2.5, oc.TRAIN_HOURS_A, oc.FROM_FORECAST, PROTOCOL_LEVELS, PASA, MEASURED_AT_LEVELS),
    Target("A", oc.FORECAST, "BTTS", 0.0, oc.TRAIN_HOURS_A, oc.FROM_FORECAST, PROTOCOL_LEVELS, PASA, MEASURED_AT_LEVELS),
    Target("A", oc.FORECAST, "1X2", 0.0, oc.TRAIN_HOURS_A, oc.FROM_FORECAST, PROTOCOL_LEVELS, PASA, MEASURED_AT_LEVELS),
)
"""AD-B15's PASA of 28-dic-2026 (``docs/owner/IA_617_LA_CORRECCION_POR_LIGA.md``): total goals at 2.5, both teams to score and who wins, with no price."""
BY_VERSION: Final[Mapping[str, tuple[Target, ...]]] = {VERSION: TARGETS, VERSION_LEVELS: TARGETS_LEVELS}


def target(market: str, line: float, version: str = VERSION) -> Target:
    for t in BY_VERSION[version]:
        if t.market == market and t.line == line:
            return t
    raise KeyError(f"{market}@{line:g} is not a market and line {version} passed its protocol with")


def count_measures() -> tuple[str, ...]:
    """The settlement measures the targets of branch D need (``fbi.research.outcome_cal.measure_of``), in order."""
    return tuple(sorted({oc.measure_of(t.market) for t in TARGETS if t.counted}))


def counts_since(known_at: datetime) -> datetime:
    """From when a fit known at ``known_at`` needs the counts of branch D: the start of its training window (``training``)."""
    return max(min(t.since for t in TARGETS if t.counted), known_at - oc.WINDOW)


@dataclass(frozen=True, slots=True)
class Fitted:
    """One target's fit for one Bogotá day (``fit`` ``None`` below the training minimum)."""

    target: Target
    known_at: datetime
    fit: oc.Fit | None
    train_from: date | None
    train_to: date | None
    train_hash: str

    def params(self) -> dict[str, dict[str, float]]:
        if self.fit is None:
            return {}
        return {s: {"a": round(a, 6), "b": round(b, 6)} for s, (a, b) in self.fit.params.items()}


def known_at_of(at: datetime) -> datetime:
    """The moment a fit made at ``at`` knows: the start of ``at``'s Bogotá day (what AD-B11 applied to a figure read that day)."""
    return oc.cutoff_of(at.astimezone(DAY_TZ).date())


def hash_of(ids: Iterable[int]) -> str:
    return hashlib.sha256(",".join(str(i) for i in sorted(ids)).encode()).hexdigest()


def train_hash(obs: Iterable[oc.Obs]) -> str:
    return hash_of(o.fixture_id for o in obs)


def training(conn: psycopg.Connection[Any], t: Target, *, known_at: datetime,
             counts: Mapping[int, oc.Counts] | None = None) -> list[oc.Obs]:
    """The training observations of a fit known at ``known_at`` (reading only): the protocol's unit, kicked off in
    ``[known_at - 28 days, known_at - 3 hours)``. A target of branch D is settled by ``counts`` (the match's count of its measure, as
    known at ``known_at``): a match without one does not count, never as zero, as in AD-B14."""
    if t.counted and counts is None:
        raise ValueError(f"{t.market}@{t.line:g} is settled by the match's count: hand in the counts of {oc.measure_of(t.market)}")
    since = max(t.since, known_at - oc.WINDOW)
    rows = oc.read_readings(conn, version=t.source, market=t.market, hours=t.hours, since=since, until=known_at - oc.SETTLE,
                            line=t.line if t.counted or (t.branch == "A" and t.market == "OU") else None)
    return [o for o in oc.from_readings(rows, t.spec, hours=t.hours, counts=counts if t.counted else None) if o.line == t.line]


def fit_one(t: Target, obs: Sequence[oc.Obs], *, known_at: datetime) -> Fitted:
    """One target's fit from its training observations (pure)."""
    days = sorted({o.day for o in obs})
    return Fitted(t, known_at, oc.fit(obs, t.spec), days[0] if days else None, days[-1] if days else None, train_hash(obs))


def fit_day(conn: psycopg.Connection[Any], *, at: datetime, counts: Mapping[str, Mapping[int, oc.Counts]]) -> list[Fitted]:
    """Every target's fit for ``at``'s Bogotá day (reading only). ``counts`` holds, by settlement measure (``count_measures``), the
    counts of the finished matches from ``counts_since`` as known at the start of the day; a measure it lacks leaves its targets of
    branch D with nothing to fit."""
    known_at = known_at_of(at)
    return [fit_one(t, training(conn, t, known_at=known_at, counts=counts.get(oc.measure_of(t.market), {}) if t.counted else None),
                    known_at=known_at) for t in TARGETS]


INSERT_SQL: Final = """
INSERT INTO intel.outcome_calibrators (version, branch, source_version, market_key, line, method, params, known_at, fitted_at, train_from,
    train_to, n_train, days_train, train_hash, verdict, protocol, code_version)
VALUES (%(version)s, %(branch)s, %(source)s, %(market)s, %(line)s, %(method)s, %(params)s, %(known_at)s, %(fitted_at)s, %(train_from)s,
    %(train_to)s, %(n_train)s, %(days_train)s, %(train_hash)s, %(verdict)s, %(protocol)s, %(code_version)s)
ON CONFLICT (version, market_key, line, known_at) DO NOTHING
RETURNING id
"""


def insert(conn: psycopg.Connection[Any], t: Target, *, version: str, method: str, params: Mapping[str, Any], known_at: datetime, fitted_at: datetime,
           train_from: date | None, train_to: date | None, n_train: int, days_train: int, train_hash: str, code_version: str | None) -> bool:
    """Write one fit of a version; false when that day already has one. The caller commits."""
    with conn.cursor() as cur:
        cur.execute(INSERT_SQL, {
            "version": version, "branch": t.branch, "source": t.source, "market": t.market, "line": Decimal(str(t.line)), "method": method,
            "params": json.dumps(params), "known_at": known_at, "fitted_at": max(fitted_at, known_at), "train_from": train_from, "train_to": train_to,
            "n_train": n_train, "days_train": days_train, "train_hash": train_hash, "verdict": PASA, "protocol": json.dumps(t.stamp),
            "code_version": code_version})
        return cur.fetchone() is not None


def save(conn: psycopg.Connection[Any], fitted: Sequence[Fitted], *, fitted_at: datetime, code_version: str | None) -> int:
    """Write the fits that exist (a target below its minimum writes nothing); returns how many rows were written. The caller commits."""
    return sum(insert(conn, f.target, version=VERSION, method=f.target.method, params=f.params(), known_at=f.known_at, fitted_at=fitted_at,
                      train_from=f.train_from, train_to=f.train_to, n_train=f.fit.n, days_train=f.fit.days, train_hash=f.train_hash,
                      code_version=code_version) for f in fitted if f.fit is not None)


SIGN_SQL: Final = """
INSERT INTO intel.outcome_calibrator_signatures (version, market_key, line, role, protocol, signed_by, signature, at)
VALUES (%(version)s, %(market)s, %(line)s, %(role)s, %(protocol)s, %(signed_by)s, %(signature)s, %(at)s)
RETURNING id
"""

PASSED_SQL: Final = """
SELECT EXISTS (SELECT 1 FROM intel.outcome_calibrators
                WHERE version = %(version)s AND market_key = %(market)s AND line = %(line)s AND verdict = 'PASA')
"""


def sign(conn: psycopg.Connection[Any], *, market: str, line: float, role: str, signed_by: str, signature: str, at: datetime,
         version: str = VERSION) -> int:
    """The owner's word on a market and line of a version. A CHAMPION needs a PASA fit already written. The caller commits."""
    if role not in (CHAMPION, RETIRED):
        raise ValueError(f"role {role!r}: CHAMPION or RETIRED")
    t = target(market, line, version)
    with conn.cursor() as cur:
        if role == CHAMPION:
            cur.execute(PASSED_SQL, {"version": version, "market": t.market, "line": Decimal(str(t.line))})
            row = cur.fetchone()
            if not row or not row[0]:
                raise NotPassedError(f"{market}@{line:g}: no fit with the verdict PASA has been written yet")
        cur.execute(SIGN_SQL, {"version": version, "market": t.market, "line": Decimal(str(t.line)), "role": role,
                               "protocol": json.dumps(t.stamp),
                               "signed_by": signed_by, "signature": signature, "at": at})
        out = cur.fetchone()
    if out is None:
        raise RuntimeError("the signature was not written")
    return int(out[0])


@dataclass(frozen=True, slots=True)
class Stored:
    """A written fit of a market and line."""

    id: int
    market: str
    line: float
    params: Mapping[str, tuple[float, float]]
    known_at: datetime

    @property
    def model(self) -> str | None:
        """The model whose reading it corrects: this version corrects whichever the page states."""
        return None

    def selections(self) -> tuple[str, ...]:
        """The outcomes of its market, in the order of the protocol."""
        return target(self.market, self.line).spec.selections

    def apply(self, p_model: Mapping[str, float]) -> dict[str, float]:
        """The calibrated figure of the whole market (``fbi.research.outcome_cal.apply``)."""
        t = target(self.market, self.line)
        return oc.apply(oc.Fit(self.params, 0, 0), t.spec, p_model)


CHAMPION_SQL: Final = """
WITH role AS (
    SELECT s.role FROM intel.outcome_calibrator_signatures s
     WHERE s.version = %(version)s AND s.market_key = %(market)s AND s.line = %(line)s AND s.at <= %(at)s
     ORDER BY s.at DESC, s.id DESC LIMIT 1
)
SELECT c.id, c.market_key, c.line::float8 AS line, c.params, c.known_at
  FROM intel.outcome_calibrators c
 WHERE c.version = %(version)s AND c.market_key = %(market)s AND c.line = %(line)s AND c.known_at <= %(at)s AND c.verdict = 'PASA'
   AND (SELECT role FROM role) = 'CHAMPION'
 ORDER BY c.known_at DESC, c.id DESC LIMIT 1
"""


def champion_row(conn: psycopg.Connection[Any], *, market: str, line: float, at: datetime, version: str = VERSION) -> dict[str, Any] | None:
    """The row of the fit ``market``@``line`` of a version may use at ``at``: the newest one known by then, when the newest signature by then is
    CHAMPION."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CHAMPION_SQL, {"version": version, "market": market, "line": Decimal(str(line)), "at": at})
        return cur.fetchone()


def champion(conn: psycopg.Connection[Any], *, market: str, line: float, at: datetime) -> Stored | None:
    """The fit ``market``@``line`` may use at ``at``: the newest one known by then, when the newest signature by then is CHAMPION."""
    r = champion_row(conn, market=market, line=line, at=at)
    if r is None:
        return None
    params = {s: (float(v["a"]), float(v["b"])) for s, v in dict(r["params"]).items()}
    return Stored(int(r["id"]), str(r["market_key"]), float(r["line"]), params, r["known_at"])


STATUS_SQL: Final = """
SELECT DISTINCT ON (market_key, line) market_key, line::float8 AS line, known_at, n_train, days_train, params
  FROM intel.outcome_calibrators WHERE version = %(version)s
 ORDER BY market_key, line, known_at DESC, id DESC
"""

ROLES_SQL: Final = """
SELECT DISTINCT ON (market_key, line) market_key, line::float8 AS line, role, at, signed_by
  FROM intel.outcome_calibrator_signatures WHERE version = %(version)s
 ORDER BY market_key, line, at DESC, id DESC
"""


def status(conn: psycopg.Connection[Any], *, version: str = VERSION) -> list[dict[str, Any]]:
    """Per target of a version: its newest fit and its role (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(STATUS_SQL, {"version": version})
        fits = {(r["market_key"], float(r["line"])): dict(r) for r in cur.fetchall()}
        cur.execute(ROLES_SQL, {"version": version})
        roles = {(r["market_key"], float(r["line"])): dict(r) for r in cur.fetchall()}
    out = []
    for t in BY_VERSION[version]:
        f, r = fits.get((t.market, t.line)), roles.get((t.market, t.line))
        out.append({"target": f"{t.branch}:{t.market}@{t.line:g}", "last_fit": None if f is None else f["known_at"],
                    "n_train": None if f is None else f["n_train"], "role": None if r is None else r["role"],
                    "role_at": None if r is None else r["at"]})
    return out


__all__ = ["BRANCHES", "BY_VERSION", "CHAMPION", "DAY_TZ", "MEASURED_AT", "MEASURED_AT_COUNTS", "MEASURED_AT_LEVELS", "PASA", "RETIRED", "SWITCH",
           "TARGETS", "TARGETS_LEVELS", "VERSION", "VERSION_LEVELS", "Fitted", "NotPassedError", "Stored", "Target", "champion", "champion_row",
           "count_measures", "counts_since", "fit_day", "fit_one", "hash_of", "insert", "known_at_of", "mode", "save", "sign", "status", "target",
           "train_hash", "training"]
