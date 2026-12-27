"""One pass of the families with their level re-adjusted, and its switch (IA-564, ``family-level-v1``). SHADOW.

``FBI_FAMILY_LEVEL`` = ``off`` (the default; anything not understood is ``off``) or ``shadow``. Off, nothing here runs. In the shadow, the
worker runs one pass right after each pass of the families (``apps/worker/scheduler.py``), with the same moment:

1. For each family, the week's level (``fbi.familylevel.level``). The first pass of a week measures it and RECORDS it - the model
   ``<family model>-level`` gets a version for that week, and the factors, the matches they were measured on and the window are its
   hyper-parameters, where a version is immutable. Every other pass of the week - and a worker that starts again - reads the record:
   the level of a week is one, and each row names the version, so each row says which level it was stated with.
2. For each upcoming match the family can state, the family's own fit (same history, same moment, same hyper-parameters, same referee's
   multiplier), its means multiplied by the week's factor of each side, and the family's own dispersion - the one it measured that day,
   out of the memory the two passes share. With a factor of one the numbers are the family's, to the last digit: a test holds it.
3. The markets the family builds from those distributions, written in the forecast table under ``family-level-v1`` when they say
   something new (the writer's own rule: a new market, another version, an outcome that moved by half a point) - and only BESIDE a
   market the family has stated: a levelled row never exists where the family's does not.

Reads: the finished matches and their counts (the families' door), the upcoming fixtures, the catalogue of market keys, the referee of
a match, what the two versions have stored. Writes: the forecast table under its own version, and one model version a week and family.
Database only: no provider, no language model, no price. Nothing it writes is read by a page, a packet, a pick, a parlay or a decision.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.families import forecast as family
from fbi.families import history, referee, versioning
from fbi.families import job as family_job
from fbi.families.fit import (
    NO_DISPERSION,
    Dispersion,
    Fitted,
    Match,
    NotEnoughHistoryError,
    Prediction,
    fit_family,
    known_at,
    prediction,
)
from fbi.familylevel.level import (
    LEVEL_DAYS,
    MIN_PAST,
    STEP_DAYS,
    VERSION,
    WeekLevel,
    block_start,
    measure_week,
    model_of,
)
from fbi.forecasting.match_forecast import (
    STORED_SQL,
    Stored,
    fit_fixtures,
    says_something_new,
    store,
)
from fbi.predictions.forecast import HORIZON, upcoming

log = structlog.get_logger(__name__)

SWITCH: Final = "FBI_FAMILY_LEVEL"
DESCRIPTION: Final = ("The family {family} with the mean of each side multiplied by what was observed over what it predicted in the "
                      "{days} days before the week (IA-564, family-level-v1). Shadow: kept beside the family, read by no one.")
RECORD_SQL: Final = """
SELECT v.id, v.hyperparameters
  FROM models.model_versions v JOIN models.model_registry r ON r.id = v.model_id
 WHERE r.name = %(model)s AND v.version = %(version)s
"""
"""The record of a week: the version of the levelled model whose name says the week, and the factors it holds."""

Key = tuple[int, str, Decimal]
"""A stored market: the match, the key of the catalogue and the line."""
Loaded = dict[str, dict[int, list[Match]]]
"""The history of a family as its door gives it: by count, by competition."""


def mode(env: Mapping[str, str] | None = None) -> str:
    e = os.environ if env is None else env
    return "shadow" if e.get(SWITCH, "off").strip().lower() == "shadow" else "off"


def spec_of(spec: family.Spec, block: datetime) -> str:
    """What the version of a week is named after: the family's own spec, the memory of the level and the Monday the week begins."""
    return f"{spec.spec},level={LEVEL_DAYS}d@{block:%Y-%m-%d}"


def hyper_of(spec: family.Spec, week: WeekLevel) -> dict[str, Any]:
    """What a week's version holds: the family it levels, how the level is measured and the factors of the week."""
    return {"family_model": spec.model, "measures": list(spec.measures), "xi": spec.xi, "penalty": spec.penalty,
            "history_days": family.HISTORY_DAYS, "over_dispersed": spec.over_dispersed,
            "dispersion_days": family.DISPERSION_DAYS if spec.over_dispersed else None, "referee_kappa": spec.referee_kappa or None,
            "level_version": VERSION, "level_days": LEVEL_DAYS, "level_step_days": STEP_DAYS, "level_min_matches": MIN_PAST,
            "level_block": week.block.isoformat(), "level": week.as_json()}


def recorded(conn: psycopg.Connection[Any], spec: family.Spec, block: datetime) -> tuple[int, WeekLevel] | None:
    """The level of the week that begins at ``block`` as it was recorded (the id of its version and its factors), or None when no pass
    has measured it yet with the code the family runs today."""
    with conn.cursor() as cur:
        cur.execute(RECORD_SQL, {"model": model_of(spec), "version": versioning.version_string(spec_of(spec, block))})
        row = cur.fetchone()
    if row is None:
        return None
    return int(row[0]), WeekLevel.from_json(block, dict(row[1])["level"])


def record(conn: psycopg.Connection[Any], spec: family.Spec, week: WeekLevel, *, code_version: str) -> int:
    """Write the record of a week and return the id of its version. The window and the matches of the version are those of the level."""
    return versioning.ensure_version(
        conn, model=model_of(spec), description=DESCRIPTION.format(family=spec.key, days=LEVEL_DAYS), spec=spec_of(spec, week.block),
        hyper=hyper_of(spec, week),
        feature_names=["team attack", "team defence", *(["referee"] if spec.referee_kappa else []), "weekly level"],
        train_from=(week.block - timedelta(days=LEVEL_DAYS)).date(), train_to=week.block.date(), n_train=week.matches,
        repo_commit=code_version)


def week_of(conn: psycopg.Connection[Any], spec: family.Spec, loaded: Loaded, *, block: datetime,
            code_version: str) -> tuple[int, WeekLevel, bool]:
    """The version and the level of the week: read from its record, or measured and recorded by this pass (the flag says which). Two
    passes that measure the same week at once end with one record: the second reads the first's."""
    found = recorded(conn, spec, block)
    if found is not None:
        return found[0], found[1], False
    week = measure_week(spec, loaded, block=block)
    try:
        with conn.transaction():
            return record(conn, spec, week, code_version=code_version), week, True
    except (versioning.VersionConflictError, psycopg.errors.UniqueViolation):
        found = recorded(conn, spec, block)
        if found is None:
            raise
        return found[0], found[1], False


def dispersion_of(spec: family.Spec, loaded: Loaded, at: datetime, cache: family.DispersionCache) -> tuple[Dispersion, int]:
    """The dispersion the FAMILY states with that day, and the matches it was measured on: out of the memory the family's pass filled
    (``fbi.families.job.DISPERSIONS``) or, when this pass is the first to need it, measured the family's way and left there for it."""
    key = (spec.spec, at.date())
    if key not in cache:
        cache[key] = family.out_of_sample(loaded[spec.measures[0]], measure=spec.measures[0], at=at, xi=spec.xi, penalty=spec.penalty,
                                          referee_kappa=spec.referee_kappa)
    return cache[key]


def levelled(fits: Sequence[Fitted], week: WeekLevel, home_id: int, away_id: int, *, factor: float = 1.0) -> list[Prediction] | None:
    """The distributions of one match for each count of the family, the means of each side multiplied by the week's factor; None when the
    family does not know either team well enough. ``factor`` is the referee's multiplier, as the family applies it."""
    out: list[Prediction] = []
    for f in fits:
        if not f.knows(home_id, away_id):
            return None
        mean_home, mean_away = f.means(home_id, away_id)
        level_home, level_away = week.of(f.measure)
        out.append(prediction(mean_home * factor * level_home, mean_away * factor * level_away, f.dispersion))
    return out


def digest_of(family_digest: str, week: WeekLevel, *, league: float | None = None, pair: float | None = None) -> str:
    """What the numbers of one match were computed from: what the family's were, the week and its factors and, when it has them, the
    factor of its competition (IA-575) and that of the past meetings of its teams (IA-580)."""
    parts: list[Any] = [VERSION, family_digest, week.block.isoformat(), [[m, f.home, f.away] for m, f in sorted(week.factors.items())]]
    if league is not None:
        parts.append(["league", league])
    if pair is not None:
        parts.append(["pair", round(pair, 6)])
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:32]


def stored(conn: psycopg.Connection[Any], ids: list[int], at: datetime, version: str) -> dict[Key, Stored]:
    """What ``version`` has last stored for these matches by ``at``, by market."""
    grouped: dict[Key, list[dict[str, Any]]] = defaultdict(list)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(STORED_SQL, {"ids": ids, "at": at, "version": version})
        for r in cur.fetchall():
            grouped[(int(r["fixture_id"]), str(r["market_key"]), Decimal(r["line"]))].append(r)
    return {k: Stored(str(v[0]["model_name"]), int(v[0]["model_version_id"]), str(v[0]["calibration"]),
                      None if v[0]["calibrator_id"] is None else int(v[0]["calibrator_id"]),
                      {str(r["selection"]): Decimal(r["p"]) for r in v})
            for k, v in grouped.items()}


def referees_of(conn: psycopg.Connection[Any], ids: list[int], at: datetime) -> dict[int, int]:
    """The referee of each match that has one by ``at`` (the families' own statement)."""
    with conn.cursor() as cur:
        cur.execute(family.REFEREES_SQL, {"ids": ids, "at": at})
        return {int(r[0]): int(r[1]) for r in cur.fetchall()}


@dataclass
class SpecReport:
    competitions_fitted: int = 0
    competitions_skipped: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    fixtures: int = 0
    markets_written: int = 0
    rows_written: int = 0
    unchanged: int = 0
    without_family: int = 0
    """Markets the family has not stated: nothing is written beside nothing."""
    level: dict[str, Any] = field(default_factory=dict)
    dispersion: dict[str, Any] = field(default_factory=dict)
    """The dispersion the week states with, when the week holds its own (the counts no family states, IA-567): a levelled family
    states with the family's and leaves this empty."""
    leagues: dict[int, float] = field(default_factory=dict)
    """The factor of each competition on top of the week's, when it is stated with one (IA-575)."""
    measured: bool = False
    """This pass measured the week's level and recorded it (the first of the week, or the first with a new code of the families)."""
    note: str = ""
    error: str = ""


@dataclass
class PassReport:
    at: datetime
    block: datetime
    targets: int = 0
    not_fit: int = 0
    specs: dict[str, SpecReport] = field(default_factory=dict)
    version: str = VERSION
    """The version the pass writes under: the levelled families', ``family-own-v1`` for the counts no family states (IA-567) or
    ``family-league-v2`` for those with the level of each competition (IA-575, IA-580)."""

    @property
    def rows_written(self) -> int:
        return sum(r.rows_written for r in self.specs.values())

    @property
    def failed(self) -> list[str]:
        return [f"{key}: {r.error}" for key, r in self.specs.items() if r.error]

    def as_log(self) -> dict[str, Any]:
        """The pass in one line of the worker's log: what it wrote, family by family, and the factors of the week."""
        out: dict[str, Any] = {"version": self.version, "block": self.block.date().isoformat(), "targets": self.targets, "not_fit": self.not_fit,
                               "rows": self.rows_written, "failed": len(self.failed)}
        for key, r in self.specs.items():
            out[f"{key}_markets"] = r.markets_written
            out[f"{key}_unchanged"] = r.unchanged
            out[f"{key}_without_family"] = r.without_family
            out[f"{key}_level"] = {m: [f["home"], f["away"], f["matches"]] for m, f in r.level.items()}
            if r.dispersion:
                out[f"{key}_dispersion"] = [r.dispersion.get(k) for k in ("home", "away", "total", "matches")]
            if r.leagues:
                out[f"{key}_leagues"] = [len(r.leagues), min(r.leagues.values()), max(r.leagues.values())]
            if r.measured:
                out[f"{key}_measured"] = True
            if r.note:
                out[f"{key}_note"] = r.note
            if r.error:
                out[f"{key}_error"] = r.error
        return out

    def summary(self) -> str:
        parts = []
        for key, r in self.specs.items():
            skipped = ", ".join(f"{k} {v}" for k, v in sorted(r.competitions_skipped.items()))
            levels = "; ".join(f"{m} home x{f['home']:.4f} away x{f['away']:.4f} on {f['matches']} matches" + (f" ({f['why']})" if f["why"] else "")
                               for m, f in r.level.items())
            parts.append(f"{key}: {r.markets_written} markets written ({r.rows_written} rows)/{r.unchanged} unchanged for {r.fixtures} fixtures"
                         f" [{r.competitions_fitted} competitions fitted{', skipped: ' + skipped if skipped else ''}]"
                         f"{f', {r.without_family} without the family' if r.without_family else ''}"
                         f"{' - level' + (' measured' if r.measured else '') + ': ' + levels if levels else ''}"
                         f"{f' - {len(r.leagues)} competitions, x{min(r.leagues.values()):.4f} to x{max(r.leagues.values()):.4f}' if r.leagues else ''}"
                         f"{' - ' + r.note if r.note else ''}{' - FAILED: ' + r.error if r.error else ''}")
        return (f"{self.version}, week of {self.block:%Y-%m-%d} ({self.targets} targets, {self.not_fit} not fit): " + "; ".join(parts))


def _run_spec(conn: psycopg.Connection[Any], spec: family.Spec, targets: Mapping[int, Sequence[tuple[int, int, int]]], *, at: datetime,
              block: datetime, code_version: str, available: frozenset[str], beside: Mapping[Key, Stored], mine: Mapping[Key, Stored],
              report: SpecReport, cache: family.DispersionCache, referees: Mapping[int, int]) -> None:
    since = at - timedelta(days=family.HISTORY_DAYS)
    loaded: Loaded = {m: history.load(conn, m, since=since, cutoff=at, with_referee=bool(spec.referee_kappa)) for m in spec.measures}
    dispersion = NO_DISPERSION
    if spec.over_dispersed:
        dispersion, n = dispersion_of(spec, loaded, at, cache)
        if n < family.MIN_DISPERSION_MATCHES:
            report.note = f"only {n} out-of-sample matches for the dispersion ({family.MIN_DISPERSION_MATCHES} needed): nothing stated"
            return
    version_id, week, report.measured = week_of(conn, spec, loaded, block=block, code_version=code_version)
    report.level = week.as_json()
    for competition_id, fixtures in sorted(targets.items()):
        fits: list[Fitted] = []
        for measure in spec.measures:
            matches = loaded[measure].get(competition_id, [])
            if family.teams(matches) > family.MAX_TEAMS:
                report.competitions_skipped["too many sides"] += 1
                break
            try:
                fits.append(fit_family(matches, measure=measure, at=at, xi=spec.xi, penalty=spec.penalty,
                                       dispersion=dispersion if spec.over_dispersed else NO_DISPERSION))
            except NotEnoughHistoryError:
                report.competitions_skipped["short history"] += 1
                break
        else:
            report.competitions_fitted += 1
            multipliers = (referee.factors([m for m in loaded[spec.measures[0]].get(competition_id, []) if known_at(m) <= at], fits[0],
                                           kappa=spec.referee_kappa) if spec.referee_kappa else {})
            for fixture_id, home_id, away_id in fixtures:
                referee_id = referees.get(fixture_id)
                factor = None if referee_id is None else multipliers.get(referee_id)
                predictions = levelled(fits, week, home_id, away_id, factor=1.0 if factor is None else factor)
                if predictions is None:
                    report.competitions_skipped["team not known"] += 1
                    continue
                markets = spec.build(predictions, available)
                if not markets:
                    continue
                report.fixtures += 1
                digest = digest_of(family.input_hash(spec, fits, dispersion, home_id, away_id, referee_id=referee_id, factor=factor), week)
                for probs in markets:
                    key = (fixture_id, probs.market_key, Decimal(str(probs.line)))
                    if key not in beside:
                        report.without_family += 1
                        continue
                    forecast = family.market_forecast(fixture_id, probs, model=model_of(spec), model_version_id=version_id, at=at,
                                                      digest=digest)
                    if not says_something_new(mine.get(key), forecast):
                        report.unchanged += 1
                        continue
                    written = store(conn, forecast, at=at, code_version=code_version, version=VERSION, family=spec.family)
                    if written == 0:
                        report.unchanged += 1
                        continue
                    report.rows_written += written
                    report.markets_written += 1


def run_pass(conn: psycopg.Connection[Any], *, now: datetime, code_version: str, commit: bool = True, horizon: timedelta = HORIZON,
             fixture_ids: list[int] | None = None, specs: Sequence[family.Spec] = family.SPECS,
             dispersions: family.DispersionCache | None = None) -> PassReport:
    """One pass: every upcoming match the families can state, levelled, and what is new written. Never raises for a family (it is written
    whole or not at all, and the others go on); what can raise is the database. ``dispersions`` is the memory the family's pass fills
    (the worker's own when none is given). With ``commit`` each family is committed as it ends."""
    cache = family_job.DISPERSIONS if dispersions is None else dispersions
    report = PassReport(at=now, block=block_start(now))
    ids = fixture_ids if fixture_ids is not None else upcoming(conn, now, horizon)
    report.targets = len(ids)
    if ids:
        fit = fit_fixtures(conn, ids, now)
        report.not_fit = len(ids) - len(fit)
        ids = [i for i in ids if i in fit]
    if not ids:
        if commit:
            conn.commit()
        return report
    targets: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(family.FIXTURES_SQL, {"ids": ids})
        for r in cur.fetchall():
            targets[int(r["competition_id"])].append((int(r["id"]), int(r["home_team_id"]), int(r["away_team_id"])))
    available = family.available_keys(conn)
    beside = stored(conn, ids, now, family.VERSION)
    mine = stored(conn, ids, now, VERSION)
    referees = referees_of(conn, ids, now) if any(s.referee_kappa for s in specs) else {}
    if commit:
        conn.commit()
    for spec in specs:
        sub = SpecReport()
        report.specs[spec.key] = sub
        try:
            with conn.transaction():  # a family is written whole or not at all
                _run_spec(conn, spec, targets, at=now, block=report.block, code_version=code_version, available=available, beside=beside,
                          mine=mine, report=sub, cache=cache, referees=referees)
        except Exception as exc:  # recorded on the report and logged; the other families go on
            report.specs[spec.key] = SpecReport(error=f"{type(exc).__name__}: {exc}"[:300])
            log.error("family_level.failed", family=spec.key, error=type(exc).__name__, detail=str(exc)[:300])
        if commit:
            conn.commit()
    return report


__all__ = [
    "DESCRIPTION",
    "SWITCH",
    "PassReport",
    "SpecReport",
    "digest_of",
    "dispersion_of",
    "hyper_of",
    "levelled",
    "mode",
    "record",
    "recorded",
    "referees_of",
    "run_pass",
    "spec_of",
    "stored",
    "week_of",
]
