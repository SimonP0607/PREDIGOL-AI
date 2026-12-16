"""outcome-cal-v1 in production, in shadow (IA-408): the daily fit of the calibrators AD-B11 passed, and the owner's signature.

``intel.outcome_calibrators`` and ``intel.outcome_calibrator_signatures`` (revision 0194), append-only.

* ``TARGETS``   the markets and lines whose AD-B11 verdict was PASA on 16-dec-2026 (03:15 UTC): total goals at 2.5 and both teams to
                score with no price (branch A, fitted on the readings of ``forecast-v1`` 48 hours before each match), and the highest scoring
                half of the match and of the away team (branch B, the readings of ``family-v1`` 12 hours before). Only these are fitted: a
                market and line that did not pass has nothing to sign.
* ``fit_day``   one fit per target for a Bogotá day, with the protocol's rules (``fbi.research.outcome_cal``: 28 days, only matches that
                kicked off at least 3 hours before the day began, at least 500 matches in 3 days). Written by the worker (``outcome_cal_fit``,
                every day at 05:15 UTC, a quarter of an hour after the Bogotá day begins) while ``FBI_OUTCOME_CAL`` is ``shadow`` (the
                default); ``off`` stops it. One row per target and day: a second run the same day writes nothing.
* ``sign``      the owner's CHAMPION or RETIRED on a market and line; a CHAMPION needs a PASA fit, and the database refuses one too.
* ``champion``  the fit a market and line may use at a moment: the newest fit known by then, if the newest signature by then is CHAMPION.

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
CHAMPION: Final = "CHAMPION"
RETIRED: Final = "RETIRED"
PASA: Final = "PASA"
MEASURED_AT: Final = "2026-12-16T03:15:11+00:00"
"""When AD-B11 was measured (its report's ``measured_at``): the verdict every target carries."""


def mode() -> str:
    """``shadow`` (the default) lets the worker write the day's fits; ``off`` stops it."""
    return "off" if os.environ.get(SWITCH, "shadow").strip().lower() == "off" else "shadow"


class NotPassedError(ValueError):
    """A market and line with no PASA fit cannot be signed CHAMPION."""


@dataclass(frozen=True, slots=True)
class Target:
    """A market and line AD-B11 passed: which readings it calibrates and how far before the kick-off they are read."""

    branch: str
    source: str
    market: str
    line: float
    hours: int
    since: datetime

    @property
    def spec(self) -> oc.Market:
        return oc.BRANCH_A[self.market] if self.branch == "A" else oc.BRANCH_B[self.market]

    @property
    def method(self) -> str:
        return "platt" if self.spec.binary else "platt-ovr"


TARGETS: Final[tuple[Target, ...]] = (
    Target("A", oc.FORECAST, "OU", 2.5, oc.TRAIN_HOURS_A, oc.FROM_FORECAST),
    Target("A", oc.FORECAST, "BTTS", 0.0, oc.TRAIN_HOURS_A, oc.FROM_FORECAST),
    Target("B", oc.FAMILY, "HSH", 0.0, oc.HOURS_B, oc.FROM_FAMILY),
    Target("B", oc.FAMILY, "HSH_AWAY", 0.0, oc.HOURS_B, oc.FROM_FAMILY),
)
"""AD-B11's PASA of 16-dec-2026: A:OU, A:BTTS, B:HSH@0 and B:HSH_AWAY@0 (``docs/owner/IA_407_CALIBRADOR_CON_TODOS_LOS_RESULTADOS.md``)."""


def target(market: str, line: float) -> Target:
    for t in TARGETS:
        if t.market == market and t.line == line:
            return t
    raise KeyError(f"{market}@{line:g} is not a market and line AD-B11 passed")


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


def train_hash(obs: Iterable[oc.Obs]) -> str:
    return hashlib.sha256(",".join(str(i) for i in sorted(o.fixture_id for o in obs)).encode()).hexdigest()


def training(conn: psycopg.Connection[Any], t: Target, *, known_at: datetime) -> list[oc.Obs]:
    """The training observations of a fit known at ``known_at`` (reading only): the protocol's unit, kicked off in
    ``[known_at - 28 days, known_at - 3 hours)``."""
    since = max(t.since, known_at - oc.WINDOW)
    rows = oc.read_readings(conn, version=t.source, market=t.market, hours=t.hours, since=since, until=known_at - oc.SETTLE,
                            line=t.line if t.branch == "A" and t.market == "OU" else None)
    return [o for o in oc.from_readings(rows, t.spec, hours=t.hours) if o.line == t.line]


def fit_one(t: Target, obs: Sequence[oc.Obs], *, known_at: datetime) -> Fitted:
    """One target's fit from its training observations (pure)."""
    days = sorted({o.day for o in obs})
    return Fitted(t, known_at, oc.fit(obs, t.spec), days[0] if days else None, days[-1] if days else None, train_hash(obs))


def fit_day(conn: psycopg.Connection[Any], *, at: datetime) -> list[Fitted]:
    """Every target's fit for ``at``'s Bogotá day (reading only)."""
    known_at = known_at_of(at)
    return [fit_one(t, training(conn, t, known_at=known_at), known_at=known_at) for t in TARGETS]


INSERT_SQL: Final = """
INSERT INTO intel.outcome_calibrators (version, branch, source_version, market_key, line, method, params, known_at, fitted_at, train_from,
    train_to, n_train, days_train, train_hash, verdict, protocol, code_version)
VALUES (%(version)s, %(branch)s, %(source)s, %(market)s, %(line)s, %(method)s, %(params)s, %(known_at)s, %(fitted_at)s, %(train_from)s,
    %(train_to)s, %(n_train)s, %(days_train)s, %(train_hash)s, %(verdict)s, %(protocol)s, %(code_version)s)
ON CONFLICT (version, market_key, line, known_at) DO NOTHING
RETURNING id
"""


def save(conn: psycopg.Connection[Any], fitted: Sequence[Fitted], *, fitted_at: datetime, code_version: str | None) -> int:
    """Write the fits that exist (a target below its minimum writes nothing); returns how many rows were written. The caller commits."""
    stamp = {**protocol.stamp(oc.PROTOCOL), "verdict": PASA, "measured_at": MEASURED_AT}
    written = 0
    with conn.cursor() as cur:
        for f in fitted:
            if f.fit is None:
                continue
            cur.execute(INSERT_SQL, {
                "version": VERSION, "branch": f.target.branch, "source": f.target.source, "market": f.target.market,
                "line": Decimal(str(f.target.line)), "method": f.target.method, "params": json.dumps(f.params()),
                "known_at": f.known_at, "fitted_at": max(fitted_at, f.known_at), "train_from": f.train_from, "train_to": f.train_to,
                "n_train": f.fit.n, "days_train": f.fit.days, "train_hash": f.train_hash, "verdict": PASA, "protocol": json.dumps(stamp),
                "code_version": code_version})
            written += cur.fetchone() is not None
    return written


SIGN_SQL: Final = """
INSERT INTO intel.outcome_calibrator_signatures (version, market_key, line, role, protocol, signed_by, signature, at)
VALUES (%(version)s, %(market)s, %(line)s, %(role)s, %(protocol)s, %(signed_by)s, %(signature)s, %(at)s)
RETURNING id
"""

PASSED_SQL: Final = """
SELECT EXISTS (SELECT 1 FROM intel.outcome_calibrators
                WHERE version = %(version)s AND market_key = %(market)s AND line = %(line)s AND verdict = 'PASA')
"""


def sign(conn: psycopg.Connection[Any], *, market: str, line: float, role: str, signed_by: str, signature: str, at: datetime) -> int:
    """The owner's word on a market and line. A CHAMPION needs a PASA fit already written. The caller commits."""
    if role not in (CHAMPION, RETIRED):
        raise ValueError(f"role {role!r}: CHAMPION or RETIRED")
    t = target(market, line)
    with conn.cursor() as cur:
        if role == CHAMPION:
            cur.execute(PASSED_SQL, {"version": VERSION, "market": t.market, "line": Decimal(str(t.line))})
            row = cur.fetchone()
            if not row or not row[0]:
                raise NotPassedError(f"{market}@{line:g}: no fit with the verdict PASA has been written yet")
        cur.execute(SIGN_SQL, {"version": VERSION, "market": t.market, "line": Decimal(str(t.line)), "role": role,
                               "protocol": json.dumps({**protocol.stamp(oc.PROTOCOL), "verdict": PASA, "measured_at": MEASURED_AT}),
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


def champion(conn: psycopg.Connection[Any], *, market: str, line: float, at: datetime) -> Stored | None:
    """The fit ``market``@``line`` may use at ``at``: the newest one known by then, when the newest signature by then is CHAMPION."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CHAMPION_SQL, {"version": VERSION, "market": market, "line": Decimal(str(line)), "at": at})
        r = cur.fetchone()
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


def status(conn: psycopg.Connection[Any]) -> list[dict[str, Any]]:
    """Per target: its newest fit and its role (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(STATUS_SQL, {"version": VERSION})
        fits = {(r["market_key"], float(r["line"])): dict(r) for r in cur.fetchall()}
        cur.execute(ROLES_SQL, {"version": VERSION})
        roles = {(r["market_key"], float(r["line"])): dict(r) for r in cur.fetchall()}
    out = []
    for t in TARGETS:
        f, r = fits.get((t.market, t.line)), roles.get((t.market, t.line))
        out.append({"target": f"{t.branch}:{t.market}@{t.line:g}", "last_fit": None if f is None else f["known_at"],
                    "n_train": None if f is None else f["n_train"], "role": None if r is None else r["role"],
                    "role_at": None if r is None else r["at"]})
    return out


__all__ = ["CHAMPION", "MEASURED_AT", "PASA", "RETIRED", "SWITCH", "TARGETS", "VERSION", "Fitted", "NotPassedError", "Stored", "Target",
           "champion", "fit_day", "fit_one", "known_at_of", "mode", "save", "sign", "status", "target", "train_hash", "training"]
