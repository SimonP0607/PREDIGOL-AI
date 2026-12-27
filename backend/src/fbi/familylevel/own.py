"""The shots, the shots on target and the fouls of a match, stated in shadow (sixth axis, IA-567 and IA-568): ``family-own-v1``.

WHAT IT IS. The owner asked (25-dec-2026) for the probability of everything that has a total - «también lo mismo para córners, tiros,
todos los mercados los cuales tienen que ver con un total» - with a price or without one. No family of ``fbi.families`` states the
shots. Measured on twelve months of matches (IA-567: 84,707 matches of 134 competitions exported, 18,720 graded week by week), a count
of the families' own kind - an attack and a defence per team and competition, a negative binomial per side - knows more of the shots of
a match than the competition's average does (+0.097 a match for the home side's, +0.085 for the away side's), but its level sits 3 %
low: as it is, the total lines are off by up to 5.5 points. With the mean of each side multiplied by the week's level
(``fbi.familylevel.level``) and the dispersion measured with it, no line of the total is off by more than 1.5, and none of the shots
on target by more than 1.7 (3.4 as it is). So these two are born levelled: there is no «as it is» version of them to keep beside.
The fouls (IA-568) are the same kind of count: 18,231 matches of 96 competitions graded over the same twelve months, no line off by more than
1.0 point with the week's level nor without it.

* ``SPECS``     the three counts, with the time decay and the penalty tuned on a window BEFORE the one they were graded on
                (``fbi.families.evaluate.tune``), and the lines they state: every half line the measurement graded.
* ``measure``   what a week states with, from ONE walk-forward of the count over the 22 weeks before it, refitted every week on what
                was known then: the LEVEL of each side (what was observed over what it predicted in the last 28 days) and the
                DISPERSION left by the predictions of the last ``DISPERSION_DAYS`` once each is multiplied by the level of ITS week.
                It is the research variant ``recent-level:28`` itself (``fbi.families.variants``), the one the twelve months were
                graded with. The families measure their dispersion with one fit made ``DISPERSION_DAYS`` ago, which predicts today's
                match with strengths four months old: on the shots that leaves a dispersion 15 % (each side) to 30 % (the total)
                larger than the weekly refits do, and the lines away from the middle come out a point off (measured, 26-dec-2026).
* ``run_pass``  one pass, after the families' and the level's (``apps/worker/scheduler.py``), with the same moment: the first pass of
                a week measures it and RECORDS it (a version of the model ``family-<count>-level``, immutable, as the levelled
                families record theirs), every other reads the record; then the fit of each upcoming match, its means multiplied
                by the week's level, the week's dispersion and the markets the catalogue has a key for, written in the forecast
                table under ``family-own-v1``.

No house of ours prices a market of fouls: they are stated because the owner asked for the probability of everything that can be counted, with a
price or without one (their keys come from the provider's own bets 170, 171 and 173). Nothing of this is a price, an edge or a pick, and nothing a packet, a
pick, a parlay or a decision reads: the board of prices (``fbi.api.services.reader_lines``, IA-571) gives a reader the lines of them that
passed their measurement, and the owner's sheet of a match (``fbi.api.services.market_sheet``) says the same of those (IA-576) and shows
the rest as «con datos», the class no pick comes from.

``FBI_FAMILY_OWN`` = ``off`` (the default; anything not understood is ``off``) or ``shadow``.

``Edition``: the same week, record and pass under another name and with more in it - the level of each competition on top of the week's
and, in the cards, the past meetings of the two teams - state the cards, the yellow cards and the shots for ``fbi.familylevel.league``
(IA-575, IA-580).
"""

from __future__ import annotations

import os
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.families import evaluate, history, referee, rows, score, variants, versioning
from fbi.families import forecast as family
from fbi.families.fit import (
    Dispersion,
    Fitted,
    Match,
    NotEnoughHistoryError,
    Prediction,
    fit_family,
    known_at,
)
from fbi.familylevel import job, pairs
from fbi.familylevel.level import (
    LEAGUE_DAYS,
    LEAGUE_HALF_LIFE,
    LEAGUE_HOLD,
    LEVEL_DAYS,
    MODEL_SUFFIX,
    STEP_DAYS,
    League,
    WeekLevel,
    block_start,
    factor_of,
    leagues_at,
)
from fbi.forecasting.match_forecast import fit_fixtures, says_something_new, store
from fbi.predictions.forecast import HORIZON, upcoming

log = structlog.get_logger(__name__)

VERSION: Final = "family-own-v1"
"""The ``version`` of the rows in the forecast table: the owner's sheet of a match and the measured lines of the board ask for it."""
SWITCH: Final = "FBI_FAMILY_OWN"
DESCRIPTION: Final = ("{what} of the match: a negative binomial per team with an attack and a defence strength, the mean of each side "
                      "multiplied by what was observed over what it predicted in the {days} days before the week (IA-567, family-own-v1). "
                      "Shadow: only the owner's sheet of a match reads it.")

SHOTS_TOTAL_LINES: Final = rows.half_lines(17.5, 33.5)
SHOTS_SIDE_LINES: Final = rows.half_lines(7.5, 18.5)
SOT_TOTAL_LINES: Final = rows.half_lines(4.5, 13.5)
SOT_SIDE_LINES: Final = rows.half_lines(1.5, 7.5)
FOULS_TOTAL_LINES: Final = rows.half_lines(14.5, 34.5)
FOULS_SIDE_LINES: Final = rows.half_lines(6.5, 17.5)
"""The lines that were graded one by one on twelve months of matches: a line outside them has no measured error and is not stated."""

VARIANT: Final = variants.Variant(f"{variants.RECENT_LEVEL}:{LEVEL_DAYS}", LEVEL_DAYS)
"""The research variant the twelve months were graded with: each week's means multiplied by the level of the ``LEVEL_DAYS`` before it."""
WEEKS: Final = -(-(family.DISPERSION_DAYS + LEVEL_DAYS) // STEP_DAYS)
"""How many weeks before a week its walk-forward begins: the days of the dispersion and, before them, those the level of their first
week is measured on (22 with 120 and 28 days) - whole weeks, so every refit falls on a Monday as the week's own does."""
NOT_ENOUGH: Final = "only {n} matches predicted before they were played in the {days} days before the week ({minimum} needed): nothing stated"
MEASURE_WITHIN: Final = 600.0
"""Seconds. Measuring a week is some 2,000 fits of a count (minutes on the server, once a week); the worker's pass runs after the
families' and the level's inside ONE job with a deadline of 30 minutes, so a week is measured only when what ran before it left at
least two thirds of that: otherwise the pass says ``WAITS`` and the next one (three hours later) measures it."""
WAITS: Final = "the week is not measured yet and this pass came too late to measure it: the next one does, and until then nothing new is stated"


def _shots(p: Sequence[Prediction], available: frozenset[str]) -> list[rows.MarketProbs]:
    return rows.count_markets(p[0], prefix="SHOTS", total_lines=SHOTS_TOTAL_LINES, side_lines=SHOTS_SIDE_LINES, available=available)


def _on_target(p: Sequence[Prediction], available: frozenset[str]) -> list[rows.MarketProbs]:
    return rows.count_markets(p[0], prefix="SOT", total_lines=SOT_TOTAL_LINES, side_lines=SOT_SIDE_LINES, available=available)


def _fouls(p: Sequence[Prediction], available: frozenset[str]) -> list[rows.MarketProbs]:
    return rows.count_markets(p[0], prefix="FOULS", total_lines=FOULS_TOTAL_LINES, side_lines=FOULS_SIDE_LINES, available=available)


SPECS: Final = (
    family.Spec("shots_ft", "family-shots_ft", "Shots", ("shots_ft",), "SHOTS", 0.004, 32.0, True, _shots),
    family.Spec("shots_on_target_ft", "family-shots_on_target_ft", "Shots on target", ("shots_on_target_ft",), "SOT", 0.004, 8.0, True,
                _on_target),
    family.Spec("fouls_ft", "family-fouls_ft", "Fouls", ("fouls_ft",), "FOULS", 0.004, 32.0, True, _fouls),
)
"""``xi`` and ``penalty`` are the ones the tuning chose on the 180 days before the graded year (0.004 and 32 for the shots and the fouls, 0.004 and
8 for the shots on target); the description is what the registry says of each (``DESCRIPTION``). No model ``family-shots_ft`` is ever
registered: the count is never stated without its level, and the registered model is ``family-shots_ft-level``."""


@dataclass(frozen=True, slots=True)
class Edition:
    """Under what name a count is stated with a week measured on its own walk-forward, and what goes in that week."""

    version: str
    """The ``version`` of its rows in the forecast table."""
    suffix: str
    """What the name of its model ends with, after the count's."""
    description: str
    leagues: bool = False
    """Whether the level of each competition goes on top of the week's (``fbi.familylevel.level.leagues_at``)."""
    pairs: bool = False
    """Whether the counts the past meetings of the two teams move are stated with them (``fbi.familylevel.pairs``, IA-580)."""

    def model(self, spec: family.Spec) -> str:
        return f"{spec.model}{self.suffix}"

    def slope(self, spec: family.Spec) -> float | None:
        """How much of the excess of the past meetings comes back in the count, or None when they do not move it."""
        return pairs.SLOPE.get(spec.measures[0]) if self.pairs else None

    def spec(self, spec: family.Spec, block: datetime) -> str:
        """What the version of a week is named after: the level's own words and, in a count with them, the past meetings."""
        slope = self.slope(spec)
        return job.spec_of(spec, block) + ("" if slope is None else f",pairs={slope}")


OWN: Final = Edition(VERSION, MODEL_SUFFIX, DESCRIPTION)


def mode(env: Mapping[str, str] | None = None, switch: str = SWITCH) -> str:
    e = os.environ if env is None else env
    return "shadow" if e.get(switch, "off").strip().lower() == "shadow" else "off"


# ── what a week states with ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Week:
    """What a count states with during a week: the level of each side and the dispersion measured with the levels (None: fewer matches
    than a dispersion can be measured on, and the week states nothing), with the matches it was measured on."""

    level: WeekLevel
    dispersion: Dispersion | None
    matches: int
    leagues: Mapping[int, League] = field(default_factory=dict)
    """The level of each competition on top of the week's, in the editions that carry it."""

    @property
    def block(self) -> datetime:
        return self.level.block

    def dispersion_json(self) -> dict[str, Any]:
        d = self.dispersion
        return {"home": None if d is None else d.home, "away": None if d is None else d.away, "total": None if d is None else d.total,
                "matches": self.matches, "days": family.DISPERSION_DAYS}

    @classmethod
    def from_json(cls, block: datetime, hyper: Mapping[str, Any]) -> Week:
        d = dict(hyper["dispersion"])
        measured = None if d["home"] is None else Dispersion(float(d["home"]), float(d["away"]), float(d["total"]))
        return cls(WeekLevel.from_json(block, dict(hyper["level"])), measured, int(d["matches"]),
                   {int(c): League.from_json(x) for c, x in dict(hyper.get("leagues") or {}).items()})


def measure(spec: family.Spec, by_competition: Mapping[int, Sequence[Match]], *, block: datetime, edition: Edition = OWN) -> Week:
    """What the week that begins at ``block`` states with (see the module): one walk-forward of the count over the ``WEEKS`` weeks
    before it, the level from its last ``LEVEL_DAYS`` and the dispersion from its last ``DISPERSION_DAYS``, each week's means
    multiplied by the level of that week; from those same matches, in an edition that carries it, the level of each competition. A
    competition with more sides than the count fits is left out. Pure: no database."""
    name = spec.measures[0]
    usable = {c: ms for c, ms in by_competition.items() if family.teams(ms) <= family.MAX_TEAMS}
    first = block - timedelta(days=WEEKS * STEP_DAYS)
    walked = evaluate.walk_forward(usable, measure=name, start=first, end=block, step_days=STEP_DAYS, xi=spec.xi, penalty=spec.penalty,
                                   referee_kappa=spec.referee_kappa or None)
    window = variants.Window(first, block - timedelta(days=family.DISPERSION_DAYS), block, STEP_DAYS)
    levelled, _ = variants.corrected(walked.rows, VARIANT, window)
    spread = variants.spread_at(levelled, at=block, days=family.DISPERSION_DAYS, minimum=family.MIN_DISPERSION_MATCHES)
    since = block - timedelta(days=family.DISPERSION_DAYS)
    matches = spread.matches if spread is not None else sum(1 for r in levelled if since <= r.kickoff_at and variants.known(r) <= block)
    return Week(WeekLevel(block, {name: factor_of(walked.rows, block=block)}), None if spread is None else spread.dispersion, matches,
                leagues_at(levelled, block=block) if edition.leagues else {})


def hyper_of(spec: family.Spec, week: Week, edition: Edition = OWN) -> dict[str, Any]:
    """What a week's version holds: what the levelled families' hold (``fbi.familylevel.job.hyper_of``), the dispersion of the week and,
    in an edition that carries it, the level of each competition."""
    out = {**job.hyper_of(spec, week.level), "own_version": edition.version, "walk_weeks": WEEKS, "dispersion": week.dispersion_json()}
    if edition.leagues:
        out |= {"league_days": LEAGUE_DAYS, "league_half_life": LEAGUE_HALF_LIFE, "league_hold": LEAGUE_HOLD,
                "leagues": {str(c): x.as_json() for c, x in sorted(week.leagues.items())}}
    slope = edition.slope(spec)
    if slope is not None:
        out |= {"pair_slope": slope, "pair_half_life_days": pairs.HALF_LIFE.days, "pair_hold": pairs.HOLD, "pair_history_days": pairs.HISTORY.days,
                "pair_around_days": pairs.AROUND.days}
    return out


def recorded(conn: psycopg.Connection[Any], spec: family.Spec, block: datetime, edition: Edition = OWN) -> tuple[int, Week] | None:
    """The week that begins at ``block`` as it was recorded (the id of its version and what it states with), or None when no pass has
    measured it yet with the code the counts run today."""
    with conn.cursor() as cur:
        cur.execute(job.RECORD_SQL, {"model": edition.model(spec), "version": versioning.version_string(edition.spec(spec, block))})
        row = cur.fetchone()
    return None if row is None else (int(row[0]), Week.from_json(block, dict(row[1])))


def record(conn: psycopg.Connection[Any], spec: family.Spec, week: Week, *, code_version: str, edition: Edition = OWN) -> int:
    """Write the record of a week and return the id of its version. The window is the walk-forward's and the matches the dispersion's."""
    return versioning.ensure_version(
        conn, model=edition.model(spec), description=edition.description.format(what=spec.description, days=LEVEL_DAYS),
        spec=edition.spec(spec, week.block), hyper=hyper_of(spec, week, edition),
        feature_names=["team attack", "team defence", *(["referee"] if spec.referee_kappa else []), "weekly level",
                       *(["competition level"] if edition.leagues else []), *(["past meetings"] if edition.slope(spec) is not None else [])],
        train_from=(week.block - timedelta(days=WEEKS * STEP_DAYS)).date(), train_to=week.block.date(),
        n_train=max(week.matches, week.level.matches), repo_commit=code_version)


def week_of(conn: psycopg.Connection[Any], spec: family.Spec, measured: Week | None, *, block: datetime,
            code_version: str, edition: Edition = OWN) -> tuple[int, Week, bool]:
    """The version and the week to state with: its record or, when there is none, ``measured`` recorded now (the flag says which). Two
    passes that measure the same week at once end with one record: the second reads the first's."""
    found = recorded(conn, spec, block, edition)
    if found is not None:
        return found[0], found[1], False
    if measured is None:
        raise LookupError(f"the week of {block:%Y-%m-%d} of {spec.key} is neither recorded nor measured")
    try:
        with conn.transaction():
            return record(conn, spec, measured, code_version=code_version, edition=edition), measured, True
    except (versioning.VersionConflictError, psycopg.errors.UniqueViolation):
        found = recorded(conn, spec, block, edition)
        if found is None:
            raise
        return found[0], found[1], False


# ── what is stated of a match ────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Stated:
    """What one count says of one match: its markets, the two means it rests on and what they were computed from."""

    fixture_id: int
    markets: tuple[rows.MarketProbs, ...]
    mean_home: float
    mean_away: float
    digest: str


def stated(spec: family.Spec, loaded: job.Loaded, targets: Mapping[int, Sequence[tuple[int, int, int]]], *, at: datetime,
           week: WeekLevel, dispersion: Dispersion, available: frozenset[str], report: job.SpecReport,
           leagues: Mapping[int, League] | None = None, referees: Mapping[int, int] | None = None,
           meetings: pairs.Meetings | None = None) -> Iterator[Stated]:
    """What ``spec`` states of each match of ``targets`` (by competition: match, home, away) as of ``at``: the fit of the competition,
    the means of each side multiplied by the week's level and the markets the catalogue has a key for. Writes nothing. With ``leagues``
    they are multiplied by the competition's own level too, a count the referee moves (``referee_kappa``) by the multiplier of the
    match's (``referees``), as its family does, and with ``meetings`` by what the past ones of the two teams say of the total."""
    for competition_id, fixtures in sorted(targets.items()):
        fits: list[Fitted] = []
        for name in spec.measures:
            matches = loaded[name].get(competition_id, [])
            if family.teams(matches) > family.MAX_TEAMS:
                report.competitions_skipped["too many sides"] += 1
                break
            try:
                fits.append(fit_family(matches, measure=name, at=at, xi=spec.xi, penalty=spec.penalty, dispersion=dispersion))
            except NotEnoughHistoryError:
                report.competitions_skipped["short history"] += 1
                break
        else:
            report.competitions_fitted += 1
            multipliers = (referee.factors([m for m in loaded[spec.measures[0]].get(competition_id, []) if known_at(m) <= at], fits[0],
                                           kappa=spec.referee_kappa) if spec.referee_kappa else {})
            league = (leagues or {}).get(competition_id)
            for fixture_id, home_id, away_id in fixtures:
                referee_id = (referees or {}).get(fixture_id) if spec.referee_kappa else None
                factor = None if referee_id is None else multipliers.get(referee_id)
                on_top = (1.0 if factor is None else factor) * (1.0 if league is None else league.factor)
                predictions = job.levelled(fits, week, home_id, away_id, factor=on_top)
                if predictions is None:
                    report.competitions_skipped["team not known"] += 1
                    continue
                pair = None if meetings is None else meetings.factor(spec.measures[0], home_id, away_id, predictions[0].mean_home + predictions[0].mean_away)
                if pair is not None and pair != 1.0:
                    predictions = job.levelled(fits, week, home_id, away_id, factor=on_top * pair) or predictions
                markets = spec.build(predictions, available)
                if not markets:
                    continue
                report.fixtures += 1
                yield Stated(fixture_id, tuple(markets), predictions[0].mean_home, predictions[0].mean_away,
                             job.digest_of(family.input_hash(spec, fits, dispersion, home_id, away_id, referee_id=referee_id, factor=factor), week,
                                           league=None if league is None else league.factor, pair=pair))


def history_of(conn: psycopg.Connection[Any], spec: family.Spec, at: datetime) -> job.Loaded:
    """The finished matches a count is fitted on, through the families' door: the last ``HISTORY_DAYS`` days known by ``at``."""
    since = at - timedelta(days=family.HISTORY_DAYS)
    return {m: history.load(conn, m, since=since, cutoff=at, with_referee=bool(spec.referee_kappa)) for m in spec.measures}


def targets_of(conn: psycopg.Connection[Any], ids: Sequence[int]) -> dict[int, list[tuple[int, int, int]]]:
    """The matches by competition: (match, home, away)."""
    targets: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(family.FIXTURES_SQL, {"ids": list(ids)})
        for r in cur.fetchall():
            targets[int(r["competition_id"])].append((int(r["id"]), int(r["home_team_id"]), int(r["away_team_id"])))
    return targets


# ── the pass ────────────────────────────────────────────────────────────────────────────

def _write(conn: psycopg.Connection[Any], spec: family.Spec, targets: Mapping[int, Sequence[tuple[int, int, int]]], loaded: job.Loaded,
           measured: Week | None, *, at: datetime, block: datetime, code_version: str, available: frozenset[str],
           mine: Mapping[job.Key, Any], report: job.SpecReport, edition: Edition = OWN, referees: Mapping[int, int] | None = None,
           meetings: pairs.Meetings | None = None) -> None:
    version_id, week, report.measured = week_of(conn, spec, measured, block=block, code_version=code_version, edition=edition)
    report.level = week.level.as_json()
    report.leagues = {c: x.factor for c, x in week.leagues.items()}
    report.dispersion = week.dispersion_json()
    if week.dispersion is None:
        report.note = NOT_ENOUGH.format(n=week.matches, days=family.DISPERSION_DAYS, minimum=family.MIN_DISPERSION_MATCHES)
        return
    for one in stated(spec, loaded, targets, at=at, week=week.level, dispersion=week.dispersion, available=available, report=report,
                      leagues=week.leagues, referees=referees, meetings=meetings):
        for probs in one.markets:
            key = (one.fixture_id, probs.market_key, Decimal(str(probs.line)))
            forecast = family.market_forecast(one.fixture_id, probs, model=edition.model(spec), model_version_id=version_id, at=at,
                                              digest=one.digest)
            if not says_something_new(mine.get(key), forecast):
                report.unchanged += 1
                continue
            written = store(conn, forecast, at=at, code_version=code_version, version=edition.version, family=spec.family)
            if written == 0:
                report.unchanged += 1
                continue
            report.rows_written += written
            report.markets_written += 1


def run_pass(conn: psycopg.Connection[Any], *, now: datetime, code_version: str, commit: bool = True, horizon: timedelta = HORIZON,
             fixture_ids: list[int] | None = None, specs: Sequence[family.Spec] = SPECS, may_measure: bool | Callable[[], bool] = True,
             edition: Edition = OWN) -> job.PassReport:
    """One pass: every upcoming match fit for a model, its shots, shots on target and fouls stated with what the week states with, and what
    is new written. Never raises for a count (it is written whole or not at all, and the other goes on); what can raise is the
    database. With ``commit`` nothing is held open while a week is measured, and each count is committed as it ends. Without
    ``may_measure`` (asked again before each count when it is a function) a week that has no record is left for the next pass (``WAITS``)
    and that count states nothing in this one."""
    report = job.PassReport(at=now, block=block_start(now), version=edition.version)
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
    targets = targets_of(conn, ids)
    available = family.available_keys(conn)
    mine = job.stored(conn, ids, now, edition.version)
    referees = job.referees_of(conn, ids, now) if any(s.referee_kappa for s in specs) else {}
    if commit:
        conn.commit()
    for spec in specs:
        sub = job.SpecReport()
        report.specs[spec.key] = sub
        try:
            with conn.transaction():  # the reads: with ``commit`` nothing stays open while the week is measured
                found = recorded(conn, spec, report.block, edition)
                may = found is not None or (may_measure() if callable(may_measure) else may_measure)
                loaded = history_of(conn, spec, now) if may else {}
                met = (pairs.Meetings(history.load(conn, spec.measures[0], since=now - pairs.HISTORY, cutoff=now), at=now)
                       if may and edition.slope(spec) is not None else None)
            if not may:
                sub.note = WAITS
                continue
            measured = None if found is not None else measure(spec, loaded[spec.measures[0]], block=report.block, edition=edition)
            with conn.transaction():  # a count is written whole or not at all
                _write(conn, spec, targets, loaded, measured, at=now, block=report.block, code_version=code_version, available=available,
                       mine=mine, report=sub, edition=edition, referees=referees, meetings=met)
        except Exception as exc:  # recorded on the report and logged; the other counts go on
            report.specs[spec.key] = job.SpecReport(error=f"{type(exc).__name__}: {exc}"[:300])
            log.error("family_own.failed", family=spec.key, error=type(exc).__name__, detail=str(exc)[:300])
        if commit:
            conn.commit()
    return report


# ── the scoreboard ──────────────────────────────────────────────────────────────────────────

def measure_of(key: str) -> str:
    """The count a market key of these is graded on: ``SHOTS_OU_HOME`` on the shots, ``SOT_1X2`` on the shots on target."""
    return {s.family: s.measures[0] for s in SPECS}[key.split("_")[0]]


def came_in(key: str, selection: str, line: Decimal, home: int, away: int) -> int | None:
    """Whether a selection of one of these markets came in (1) or did not (0) once the count of each side is known; None for what
    returns the stake (a whole line the count lands on: none stated here is one) and for a selection or a kind this does not state.
    The arithmetic of the settlement rule of the count (``fbi.picks.count_settlement``, which this package may not import: a test
    holds the two equal on every line and count)."""
    kind, subject = score.key_shape(key)
    if kind == "over_under" and selection in ("Over", "Under"):
        count = {"match": home + away, "home": home, "away": away}[subject]
        return None if count == line else int((count > line) == (selection == "Over"))
    if kind == "one_x_two" and subject == "match" and selection in ("Home", "Draw", "Away"):
        return int(selection == ("Home" if home > away else "Away" if away > home else "Draw"))
    return None


def grade(stored_rows: Sequence[score.Row], counts: Mapping[int, Mapping[str, int | None]]) -> tuple[list[score.Graded], dict[str, int]]:
    """The rows that settled as a win or a loss against the counts of the finished matches and, apart, how many did not: ``pushed``
    and ``ungradable`` (the match has no count yet, or one side's is unknown) - the shape of the families' own grading."""
    graded: list[score.Graded] = []
    left = {"pushed": 0, "ungradable": 0}
    for r in stored_rows:
        home_column, away_column = history.columns_of(measure_of(r.key))
        values = counts.get(r.fixture_id, {})
        home, away = values.get(home_column), values.get(away_column)
        if home is None or away is None:
            left["ungradable"] += 1
            continue
        result = came_in(r.key, r.selection, r.line, int(home), int(away))
        if result is None:
            left["pushed"] += 1
        else:
            graded.append(score.Graded(r, result))
    return graded, left


def scoreboard(conn: psycopg.Connection[Any], *, now: datetime, days: int = 14, wait_hours: float = 30.0) -> dict[str, Any]:
    """What was said against what happened, count by count and line by line, for the matches that kicked off in the last ``days`` days
    (leaving out the last ``wait_hours`` hours, as the families' scoreboard does): the last row stored before each kick-off, graded on
    the count the settlement rule reads and summed the families' way (``fbi.families.score.summarise``). There is no price to set
    these against - one house prices a few lines - so this reads calibration and the gain over the constant, never a market."""
    until = now - timedelta(hours=wait_hours)
    since = now - timedelta(days=days)
    stored_rows = score.load_forecasts(conn, since=since, until=until, version=VERSION)
    counts = score.load_counts(conn, sorted({measure_of(r.key) for r in stored_rows}), since=since, until=until) if stored_rows else {}
    graded, left = grade(stored_rows, counts)
    report = score.summarise(graded, left)
    report["version"] = VERSION
    report["window"] = {"since": since.isoformat(), "until": until.isoformat(), "days": days, "wait_hours": wait_hours,
                        "forecast_rows": len(stored_rows)}
    return report


__all__ = [
    "DESCRIPTION",
    "FOULS_SIDE_LINES",
    "FOULS_TOTAL_LINES",
    "MEASURE_WITHIN",
    "NOT_ENOUGH",
    "OWN",
    "SHOTS_SIDE_LINES",
    "SHOTS_TOTAL_LINES",
    "SOT_SIDE_LINES",
    "SOT_TOTAL_LINES",
    "SPECS",
    "SWITCH",
    "VARIANT",
    "VERSION",
    "WAITS",
    "WEEKS",
    "Edition",
    "Stated",
    "Week",
    "came_in",
    "grade",
    "history_of",
    "hyper_of",
    "measure",
    "measure_of",
    "mode",
    "record",
    "recorded",
    "run_pass",
    "scoreboard",
    "stated",
    "targets_of",
    "week_of",
]
