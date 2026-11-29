"""EXP-E4 of the plan (RP-9.4): does sharing information between leagues improve the cards model of today, out of sample?

The protocol is ``fbi.research.exp_protocol.E4`` (registered and fingerprinted on 2026-11-26) and is not touched. It says what is asked (the
hierarchical cards model against the model of today), on which population (the competitions with 200 matches or more with statistics), how time is
split (fit with 2024-25, choose with the second half of 2025, judge ONCE with 2026 up to the signature) and when it counts («improves out of sample in
most competitions, the improvement larger than its error»; abandoned when «the improvement is smaller than the error»). The plan (RP-9.4) leaves to
the registration «up to three preregistered specifications of level and dispersion per league with shrinkage». THE DEFINITIONS THE PROTOCOL LEFT TO THE
CODE are fixed here, before any score of 2026 was computed, as the annex ``exp-e4-def-v1`` (``definition``): its fingerprint is pinned by
``tests/unit/test_exp_e4.py`` and the runner refuses to compute when the definition is not the registered one or the computation is not later than its
registration. Nothing is added or changed afterwards: another definition is another version, with its own date.

* THE COMPARATOR is the model that runs in shadow today, as ``fbi.families.forecast`` states it and with its constants read from there, never copied
  (``SPEC``): every league fitted alone on the three years of matches already known, the multiplier of the referee, ONE dispersion for all the leagues
  measured out of sample on the 120 days before, nothing stated while that measure has fewer than 300 matches.
* THE THREE SPECIFICATIONS (``fbi.families.hier``, ``hier-cards-v1``): S1 shrinks the level of the league towards its type of competition, S2 its
  dispersion, S3 both. Teams and referee are the same numbers in the three. Each one measures its dispersion on the numbers it states.
* TIME. Everything is computed with what was known at the start of each block of 28 days (a match is known 6 hours after its kick-off). The
  specification is CHOSEN on the matches of 1 July to 31 December 2025 (the lowest mean log loss of the total; a tie keeps the one that changes less)
  and JUDGED once on the matches of 1 January 2026 up to the signature; the judging walk computes the chosen one only.
* THE MEASURE is, per match, the log loss of the TOTAL of cards of the chosen specification minus that of the model of today (below zero: the
  hierarchical one is better), on the matches both state - they state the same ones by construction.
* THE VERDICT (``judge``). A competition is evaluated with ``MIN_TEST_ROWS`` predictions or more in the judging window. SUCCESS: the mean difference of
  more than half of the evaluated competitions is below zero AND the interval of 95 % of the mean difference over all the matches (resampling whole
  days, the common rule) lies wholly below zero. ABANDONED: that interval does not lie below zero (the improvement is smaller than its error).
  INSUFFICIENT otherwise (the mean improves beyond its error but not in most competitions), or when fewer than ``MIN_COMPETITIONS`` are evaluated.
  Holm over the competitions says which improve on their own; it informs and does not decide.
* THE TEST IS LOOKED AT ONCE. A verdict that already looked at the judging window with this definition is repeated, never recomputed (``looked``).

It reads finished matches through ``fbi.families.history`` and writes nothing but its verdict (``fbi.research.exp_conditions.run``). 0 provider requests,
0 AI. A success promotes nothing: it enables RP-3.3, which needs its own prospective shadow and the owner's signature; an abandonment closes it.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final, cast

import numpy as np
import psycopg

from fbi.families import fit, forecast, hier, history, referee
from fbi.families.counts import over_under
from fbi.families.fit import (
    NO_DISPERSION,
    Dispersion,
    Fitted,
    Match,
    NotEnoughHistoryError,
    Prediction,
    estimate_dispersion,
    fit_family,
    known_at,
)
from fbi.research import exp_conditions, exp_protocol, verdicts
from fbi.research.exp_protocol import Judgement, ProtocolRefusedError
from fbi.research.protocol import fingerprint
from fbi.stats import sample_map

KEY: Final = "EXP-E4"
MEASURE: Final = "cards_lines_ft"
SPEC: Final = next(s for s in forecast.SPECS if s.key == MEASURE)
"""The cards model of today: the comparator. Its constants are read from here."""
CURRENT: Final = "actual"
SELECT_FROM: Final = datetime(2025, 7, 1, tzinfo=UTC)
JUDGE_FROM: Final = datetime(2026, 1, 1, tzinfo=UTC)
JUDGE_UNTIL: Final = datetime.fromisoformat(exp_protocol.SIGNATURE).replace(tzinfo=UTC)
"""The signature of the protocol: the test is the matches of 2026 that kicked off before it."""
STEP_DAYS: Final = 28
ELIGIBLE_MATCHES: Final = sample_map.MIN_MATCHES
ELIGIBLE_WINDOW_DAYS: Final = sample_map.WINDOW_DAYS
"""Section 8 of the plan: a league has its own level with 200 matches or more WITH THE FIGURE in the window of three years (here: up to the signature)."""
MIN_TEST_ROWS: Final = 30
"""A competition is evaluated with this many predictions in the judging window (the minimum ``hier`` asks to measure a dispersion); with fewer, its
sign is a coin and it counts neither for nor against the majority."""
MIN_COMPETITIONS: Final = 41
"""The protocol registered 81 competitions, whose majority is 41: with fewer than 41 competitions to evaluate nothing is declared."""
REGISTERED_COMPETITIONS: Final = 81
LINES: Final = (3.5, 4.5, 5.5)
"""The lines of the total the cards model states (secondary)."""
SEED: Final = exp_protocol.E4.seed
TIE: Final = 1e-12
FLOOR: Final = 1e-12
"""The least probability a stated distribution is scored with (a count beyond its support): the floor of ``fbi.families.evaluate``."""
TOTAL, HOME, AWAY = 0, 1, 2
SCORES: Final = ("total", "home", "away", *(f"line {line}" for line in LINES))
"""What each prediction is scored on, in the order of ``Scored.loss``: the log loss of the total (the measure), of each side and of each line."""
NAN: Final = float("nan")

DEFINITION_VERSION: Final = "exp-e4-def-v1"
DEFINITION_REGISTERED_ON: Final = "2026-11-29"
DEFINITION_FINGERPRINT: Final = "bf5dd1e5a837d8148b2dd0aa843b632dbd392cc9f26b037bc6cbdde1da047d3c"
"""SHA-256 of the canonical JSON of ``definition()``, pinned here and in ``tests/unit/test_exp_e4.py``."""


def definition() -> dict[str, Any]:
    """The annex of the protocol: everything it left to the code, built from the constants the code runs with (a constant that changes, changes it)."""
    return {
        "version": DEFINITION_VERSION,
        "registered_on": DEFINITION_REGISTERED_ON,
        "protocol": {"key": KEY, "version": exp_protocol.E4.version, "fingerprint": fingerprint(exp_protocol.E4)},
        "comparator": {
            "model": SPEC.model, "spec": SPEC.spec, "measure": MEASURE, "history_days": forecast.HISTORY_DAYS, "dispersion_days": forecast.DISPERSION_DAYS,
            "min_dispersion_matches": forecast.MIN_DISPERSION_MATCHES, "max_teams": forecast.MAX_TEAMS, "min_train": fit.MIN_TRAIN,
            "min_team_matches": fit.MIN_TEAM_MATCHES, "outcome_known_after_hours": fit.OUTCOME_KNOWN_AFTER.total_seconds() / 3600.0,
            "referee_min_matches": referee.MIN_MATCHES, "step_days": STEP_DAYS,
        },
        "hierarchy": {
            "version": hier.VERSION,
            "specs": {hier.LEVEL: "nivel de la liga acercado al de su tipo; dispersión única, como hoy",
                      hier.DISPERSION: "nivel solo el suyo, como hoy; dispersión de la liga acercada a la de su tipo",
                      hier.BOTH: "nivel y dispersión de la liga acercados a los de su tipo"},
            "towards": "core.competitions.competition_type",
            "rule": "contracción empírica en dos niveles (DerSimonian-Laird): peso propio = varianza entre ligas / (varianza entre ligas + varianza propia)",
            "min_type_leagues": hier.MIN_TYPE_LEAGUES,
            "level": "logaritmo de la media decaída de tarjetas por partido; varianza decaída sobre muestra efectiva; valor del grupo = media de "
                     "efectos aleatorios; factor sobre las dos medias",
            "dispersion": "máxima verosimilitud NB2 sobre las predicciones fuera de muestra de la ventana; valor del grupo = la medida de hoy sobre todas "
                          "las predicciones del grupo; varianza = inversa de la información en ese valor",
            "min_dispersion_rows": hier.MIN_DISPERSION_ROWS,
            "unchanged": ["fuerzas de equipo", "multiplicador de árbitro"],
        },
        "windows": {"choose": [SELECT_FROM.isoformat(), JUDGE_FROM.isoformat()], "judge": [JUDGE_FROM.isoformat(), JUDGE_UNTIL.isoformat()]},
        "population": {"min_matches": ELIGIBLE_MATCHES, "window_days": ELIGIBLE_WINDOW_DAYS, "counted_until": JUDGE_UNTIL.isoformat(),
                       "min_test_rows": MIN_TEST_ROWS, "min_competitions": MIN_COMPETITIONS, "registered_competitions": REGISTERED_COMPETITIONS},
        "metric": "pérdida logarítmica del total de tarjetas del partido: especificación elegida menos modelo actual, por partido (menor que cero = mejora)",
        "score_floor": FLOOR,
        "choice": "la especificación de menor pérdida logarítmica media del total en la ventana de elección; en empate, S1 antes que S2 y S2 antes que S3",
        "verdict": {
            "exito": "la diferencia media es menor que cero en más de la mitad de las competiciones evaluadas Y el intervalo del 95 % de la diferencia "
                     "media sobre todos los partidos queda entero por debajo de cero",
            "abandono": "ese intervalo no queda entero por debajo de cero: la mejora es menor que su error",
            "insuficiente": "el intervalo queda por debajo de cero pero no mejora en más de la mitad, o hay menos competiciones evaluadas que el mínimo",
            "looks_at_the_test": 1,
        },
        "statistics": {"interval": "remuestreo de días enteros", "draws": exp_protocol.BOOTSTRAP, "level": 0.95, "seed": SEED, "alpha": exp_protocol.ALPHA,
                       "multiple_comparisons": "Holm entre competiciones evaluadas (informa, no decide)"},
        "secondary": ["local y visitante por separado", *(f"línea {line}" for line in LINES), "las tres especificaciones en la ventana de elección",
                      "cuánto se movió cada liga", "mismo signo en las dos mitades del periodo"],
    }


def definition_fingerprint() -> str:
    return hashlib.sha256(json.dumps(definition(), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def admit_definition(at: datetime) -> None:
    """Refuse to compute unless the definition is the registered one and the computation is later than its registration."""
    if definition_fingerprint() != DEFINITION_FINGERPRINT:
        raise ProtocolRefusedError(f"{KEY}: la definición del código no es la registrada ({DEFINITION_VERSION}); una definición distinta es una versión nueva")
    if at.date().isoformat() <= DEFINITION_REGISTERED_ON:
        raise ProtocolRefusedError(f"{KEY}: el cálculo no es posterior al registro de la definición ({DEFINITION_REGISTERED_ON})")


# ── the walk ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Scored:
    """One out-of-sample prediction of a match, scored for the model of today and for each specification: the log loss of each of ``SCORES``."""

    fixture_id: int
    competition_id: int
    kickoff_at: datetime
    loss: Mapping[str, tuple[float, ...]]


@dataclass
class Walk:
    rows: list[Scored] = field(default_factory=list)
    moves: dict[int, list[dict[str, tuple[float, float]]]] = field(default_factory=dict)
    """For each league and block it was predicted in: model -> (the level factor, the dispersion of the total it was stated with)."""
    blocks: int = 0
    silent_blocks: int = 0
    """Blocks in which the engine states nothing (fewer out-of-sample matches for its dispersion than it asks): neither model is scored there."""
    failed_fits: int = 0


def _nll(pmf: Any, k: int) -> float:
    return -math.log(max(float(pmf[k]) if 0 <= k < pmf.size else 0.0, FLOOR))


def losses(p: Prediction, y_home: int, y_away: int) -> tuple[float, ...]:
    """The log loss of a stated prediction on what happened, in the order of ``SCORES``."""
    total = y_home + y_away
    out = [_nll(p.pmf_total, total), _nll(p.pmf_home, y_home), _nll(p.pmf_away, y_away)]
    for line in LINES:
        over = min(max(over_under(p.pmf_total, line).over, 1e-6), 1.0 - 1e-6)
        out.append(-math.log(over if total > line else 1.0 - over))
    return tuple(out)


def _fit(train: Sequence[Match], at: datetime, out: Walk) -> Fitted | None:
    try:
        return fit_family(train, measure=MEASURE, at=at, xi=SPEC.xi, penalty=SPEC.penalty, dispersion=NO_DISPERSION)
    except NotEnoughHistoryError:
        return None
    except ValueError:
        out.failed_fits += 1
        return None


def _means(fitted: Fitted, multipliers: Mapping[int, float], m: Match) -> tuple[float, float]:
    """The means the model of today states for a match: the strengths of the two teams, scaled by the referee when he has a multiplier."""
    mu_home, mu_away = fitted.means(m.home_id, m.away_id, neutral=m.neutral)
    factor = None if m.referee_id is None else multipliers.get(m.referee_id)
    return (mu_home, mu_away) if factor is None else (mu_home * factor, mu_away * factor)


def _pooled(rows: Mapping[int, hier.Oos]) -> tuple[Dispersion, int]:
    """One dispersion for all the leagues, as the engine measures it (``forecast.out_of_sample``), and the matches it was measured on."""
    keys = sorted(rows)
    n = sum(len(rows[c]) for c in keys)
    if n == 0:
        return NO_DISPERSION, 0
    return estimate_dispersion(np.concatenate([rows[c].y_home for c in keys]), np.concatenate([rows[c].mu_home for c in keys]),
                               np.concatenate([rows[c].y_away for c in keys]), np.concatenate([rows[c].mu_away for c in keys])), n


def _block(by_competition: Mapping[int, Sequence[Match]], types: Mapping[int, str], eligible: Collection[int], start: datetime, end: datetime,
           specs: Sequence[str], out: Walk) -> None:
    """Predict the matches of ``[start, end)`` of the eligible leagues with what was known at ``start``, for the model of today and each specification."""
    out.blocks += 1
    since = start - timedelta(days=forecast.HISTORY_DAYS)
    past = start - timedelta(days=forecast.DISPERSION_DAYS)
    with_level = any(s in hier.WITH_LEVEL for s in specs)
    fits: dict[int, tuple[Fitted, dict[int, float]]] = {}
    trains_now: dict[int, list[Match]] = {}
    trains_past: dict[int, list[Match]] = {}
    rows: dict[int, hier.Oos] = {}
    for c in sorted(by_competition):
        known = [m for m in by_competition[c] if m.kickoff_at >= since and known_at(m) <= start]
        if not known or forecast.teams(known) > forecast.MAX_TEAMS:
            continue
        before = [m for m in known if known_at(m) <= past]
        fitted_past = _fit(before, past, out)
        if fitted_past is not None:
            trains_past[c] = before
            multipliers = referee.factors(before, fitted_past, kappa=SPEC.referee_kappa)
            since_then = [m for m in known if known_at(m) > past and fitted_past.knows(m.home_id, m.away_id)]
            if since_then:
                means = [_means(fitted_past, multipliers, m) for m in since_then]
                rows[c] = hier.oos([m.home for m in since_then], [m.away for m in since_then], [x[0] for x in means], [x[1] for x in means])
        fitted = _fit(known, start, out)
        if fitted is not None:
            trains_now[c] = known
            fits[c] = (fitted, referee.factors(known, fitted, kappa=SPEC.referee_kappa))
    pooled, n = _pooled(rows)
    if n < forecast.MIN_DISPERSION_MATCHES:
        out.silent_blocks += 1
        return
    members = [c for c in sorted(fits) if c in eligible]
    level_now = hier.level_factors(trains_now, types, at=start, xi=SPEC.xi) if with_level else {}
    level_past = hier.level_factors(trains_past, types, at=past, xi=SPEC.xi) if with_level else {}
    scaled = {c: r.scaled(level_past.get(c, 1.0)) for c, r in rows.items()} if with_level else {}
    pooled_scaled = _pooled(scaled)[0] if hier.LEVEL in specs or hier.BOTH in specs else pooled
    own = hier.league_dispersions(rows, types, members) if hier.DISPERSION in specs else {}
    own_scaled = hier.league_dispersions(scaled, types, members) if hier.BOTH in specs else {}
    for c in members:
        fitted, multipliers = fits[c]
        stated: dict[str, tuple[float, Dispersion]] = {CURRENT: (1.0, pooled)}
        for s in specs:
            level = level_now.get(c, 1.0) if s in hier.WITH_LEVEL else 1.0
            if s == hier.LEVEL:
                stated[s] = (level, pooled_scaled)
            elif s == hier.DISPERSION:
                stated[s] = (level, own.get(c, pooled))
            else:
                stated[s] = (level, own_scaled.get(c, pooled_scaled))
        predicted = False
        for m in by_competition[c]:
            if not (start <= m.kickoff_at < end) or not fitted.knows(m.home_id, m.away_id):
                continue
            mu_home, mu_away = _means(fitted, multipliers, m)
            out.rows.append(Scored(m.fixture_id, c, m.kickoff_at, {
                name: losses(fit.prediction(mu_home * level, mu_away * level, dispersion), m.home, m.away) for name, (level, dispersion) in stated.items()}))
            predicted = True
        if predicted:
            out.moves.setdefault(c, []).append({name: (level, dispersion.total) for name, (level, dispersion) in stated.items()})


def walk(by_competition: Mapping[int, Sequence[Match]], types: Mapping[int, str], eligible: Collection[int], *, start: datetime, end: datetime,
         specs: Sequence[str] = hier.SPECS, step_days: int = STEP_DAYS) -> Walk:
    """Every match of the eligible leagues with a kick-off in ``[start, end)``, predicted from what was known at the start of its block of ``step_days``
    by the model of today and by each of ``specs``. Nothing is ever predicted by a fit, a level or a dispersion that has seen the match."""
    out = Walk()
    t = start
    while t < end:
        block_end = min(t + timedelta(days=step_days), end)
        _block(by_competition, types, eligible, t, block_end, specs, out)
        t = block_end
    return out


# ── the population, the choice and the verdict ──────────────────────────────────────────────────────────────────────────────────────────────


def eligible(by_competition: Mapping[int, Sequence[Match]], *, until: datetime = JUDGE_UNTIL, minimum: int = ELIGIBLE_MATCHES,
             window_days: int = ELIGIBLE_WINDOW_DAYS) -> frozenset[int]:
    """The competitions of the experiment: ``minimum`` matches or more with the cards complete in the ``window_days`` up to ``until``."""
    since = until - timedelta(days=window_days)
    return frozenset(c for c, matches in by_competition.items() if sum(1 for m in matches if since <= m.kickoff_at <= until) >= minimum)


def with_test(by_competition: Mapping[int, Sequence[Match]], population: Collection[int], *, start: datetime = JUDGE_FROM, end: datetime = JUDGE_UNTIL,
              minimum: int = MIN_TEST_ROWS) -> frozenset[int]:
    """The competitions of the population with ``minimum`` matches or more in the judging window: the ones that can be evaluated at all."""
    return frozenset(c for c in population if sum(1 for m in by_competition.get(c, ()) if start <= m.kickoff_at <= end) >= minimum)


def choose(rows: Sequence[Scored], specs: Sequence[str] = hier.SPECS) -> tuple[str, dict[str, float]]:
    """The specification with the lowest mean log loss of the total over ``rows`` (the choosing window), and the mean of each model. A tie keeps the
    one that comes first in ``specs`` (the one that changes less)."""
    if not rows:
        raise ValueError("nothing to choose on")
    means = {name: math.fsum(r.loss[name][TOTAL] for r in rows) / len(rows) for name in (CURRENT, *specs)}
    best = specs[0]
    for s in specs[1:]:
        if means[s] < means[best] - TIE:
            best = s
    return best, means


def _f(x: float | None) -> float | None:
    return None if x is None or not math.isfinite(x) else round(float(x), 6)


def _interval(values: Sequence[float], days: Sequence[date], seed: int) -> dict[str, float | None]:
    mean, low, high = exp_protocol.day_bootstrap_ci(values, days, seed=seed)
    return {"mean": _f(mean), "low": _f(low), "high": _f(high)}


def differences(rows: Sequence[Scored], spec: str, score: int = TOTAL) -> tuple[list[float], list[date]]:
    """Per match, the log loss of ``spec`` minus that of the model of today on one of ``SCORES``, with the day of the match."""
    return [r.loss[spec][score] - r.loss[CURRENT][score] for r in rows], [r.kickoff_at.date() for r in rows]


def judge(rows: Sequence[Scored], spec: str, population: Collection[int], *, min_test_rows: int = MIN_TEST_ROWS, min_competitions: int = MIN_COMPETITIONS,
          seed: int = SEED) -> tuple[Judgement, dict[str, Any]]:
    """The verdict of the chosen specification on the judging window, and its figures (see the module's docstring for the rule)."""
    rows = [r for r in rows if r.competition_id in population]
    n = len(rows)
    figures: dict[str, Any] = {"n": n, "population": len(population), "min_test_rows": min_test_rows, "min_competitions": min_competitions}
    if n == 0:
        figures.update({"evaluated": 0, "improved": 0})
        return Judgement("insuficiente", "ninguna predicción en la ventana de juicio: no hay nada que juzgar", NAN, NAN, NAN, 0), figures
    values, days = differences(rows, spec)
    mean, low, high = exp_protocol.day_bootstrap_ci(values, days, seed=seed)
    by_competition: dict[int, tuple[list[float], list[date]]] = {}
    for r, v, d in zip(rows, values, days, strict=True):
        got = by_competition.setdefault(r.competition_id, ([], []))
        got[0].append(v)
        got[1].append(d)
    evaluated = {c: v for c, v in by_competition.items() if len(v[0]) >= min_test_rows}
    means = {c: math.fsum(v[0]) / len(v[0]) for c, v in evaluated.items()}
    improved = sorted(c for c, m in means.items() if m < 0.0)
    raw = {str(c): exp_protocol.one_sided_p(v[0], v[1], below=0.0, seed=seed) for c, v in sorted(evaluated.items())}
    adjusted = exp_protocol.holm(raw) if raw else {}
    figures.update({
        "evaluated": len(evaluated), "improved": len(improved), "needed": len(evaluated) // 2 + 1,
        "few_predictions": sorted(c for c in population if c not in evaluated),
        "improve_on_their_own": sorted(int(c) for c, p in adjusted.items() if p < exp_protocol.ALPHA and means[int(c)] < 0.0),
        "same_sign_in_halves": exp_protocol.same_sign_in_halves(values, days),
        "secondary": {name: _interval(*differences(rows, spec, i), seed) for i, name in enumerate(SCORES) if i != TOTAL},
        "competitions": [{"competition_id": c, "n": len(evaluated[c][0]), "mean": _f(means[c]), "p": _f(raw[str(c)]), "adjusted_p": _f(adjusted[str(c)])}
                         for c in sorted(evaluated)],
    })
    share = f"{len(improved)} de {len(evaluated)} competiciones evaluadas"
    if len(evaluated) < min_competitions:
        return Judgement("insuficiente", f"solo {len(evaluated)} competiciones evaluadas de las {min_competitions} que exige la mayoría registrada: no se declara nada",
                         mean, low, high, n), figures
    if not high < 0.0:
        return Judgement("abandono", f"la mejora es menor que su error: el intervalo de la diferencia media no queda por debajo de cero (mejora en {share})",
                         mean, low, high, n), figures
    if len(improved) > len(evaluated) / 2:
        return Judgement("exito", f"mejora en {share} y el intervalo de la diferencia media queda entero por debajo de cero", mean, low, high, n), figures
    return Judgement("insuficiente", f"la diferencia media queda por debajo de cero con su intervalo, pero solo mejora en {share}: no es la mayoría",
                     mean, low, high, n), figures


def _moved(walked: Walk, spec: str) -> list[dict[str, Any]]:
    """How much the chosen specification moved each league, on average over the blocks it was predicted in: its level factor, the dispersion of the
    total it was stated with, and the one the model of today stated."""
    out: list[dict[str, Any]] = []
    for c in sorted(walked.moves):
        blocks = walked.moves[c]
        out.append({"competition_id": c, "blocks": len(blocks), "level_factor": _f(math.fsum(b[spec][0] for b in blocks) / len(blocks)),
                    "dispersion_total": _f(math.fsum(b[spec][1] for b in blocks) / len(blocks)),
                    "dispersion_total_today": _f(math.fsum(b[CURRENT][1] for b in blocks) / len(blocks))})
    return out


def experiment(by_competition: Mapping[int, Sequence[Match]], types: Mapping[int, str], *, select_from: datetime = SELECT_FROM, judge_from: datetime = JUDGE_FROM,
               judge_until: datetime = JUDGE_UNTIL, minimum: int = ELIGIBLE_MATCHES, min_test_rows: int = MIN_TEST_ROWS,
               min_competitions: int = MIN_COMPETITIONS, step_days: int = STEP_DAYS, seed: int = SEED) -> tuple[Judgement, dict[str, Any]]:
    """The whole experiment on a history already read: the population, the choice on the choosing window and ONE look at the judging window. Pure."""
    population = eligible(by_competition, until=judge_until, minimum=minimum)
    ready = with_test(by_competition, population, start=judge_from, end=judge_until, minimum=min_test_rows)
    out: dict[str, Any] = {"definition": DEFINITION_VERSION, "definition_fingerprint": DEFINITION_FINGERPRINT, "hierarchy": hier.VERSION, "test_looked": False,
                           "eligible": len(population), "with_test": len(ready), "registered_competitions": REGISTERED_COMPETITIONS,
                           "windows": {"choose": [select_from.isoformat(), judge_from.isoformat()], "judge": [judge_from.isoformat(), judge_until.isoformat()]}}
    if len(ready) < min_competitions:
        return Judgement("insuficiente", f"población: {len(ready)} competiciones con partidos de prueba de las {min_competitions} que exige la mayoría registrada; "
                                         "no se mira la prueba", NAN, NAN, NAN, 0), out
    chosen_on = walk(by_competition, types, population, start=select_from, end=judge_from, step_days=step_days)
    if not chosen_on.rows:
        return Judgement("insuficiente", "ninguna predicción en la ventana de elección: no se elige especificación ni se mira la prueba", NAN, NAN, NAN, 0), out
    spec, means = choose(chosen_on.rows)
    out["spec"] = spec
    out["choice"] = {"n": len(chosen_on.rows), "log_loss": {k: _f(v) for k, v in means.items()},
                     "difference": {s: _interval(*differences(chosen_on.rows, s), seed) for s in hier.SPECS},
                     "blocks": chosen_on.blocks, "silent_blocks": chosen_on.silent_blocks, "failed_fits": chosen_on.failed_fits}
    judged_on = walk(by_competition, types, population, start=judge_from, end=judge_until, specs=(spec,), step_days=step_days)
    judgement, figures = judge(judged_on.rows, spec, population, min_test_rows=min_test_rows, min_competitions=min_competitions, seed=seed)
    out["test_looked"] = True
    out["evaluated"], out["improved"] = figures["evaluated"], figures["improved"]
    out["judge"] = {**figures, "blocks": judged_on.blocks, "silent_blocks": judged_on.silent_blocks, "failed_fits": judged_on.failed_fits}
    out["moved"] = _moved(judged_on, spec)
    return judgement, out


# ── reading, and the condition of the launcher ──────────────────────────────────────────────────────────────────────────────────────────────


def competition_types(conn: psycopg.Connection[Any]) -> dict[int, str]:
    with conn.cursor() as cur:
        cur.execute("SELECT id, competition_type FROM core.competitions")
        return {int(r[0]): str(r[1]) for r in cur.fetchall() if r[1] is not None}


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The competitions the experiment can evaluate: 200 matches or more with the cards complete in the three years up to the signature, and enough of
    them in the judging window. The test is historical (the protocol asks for no prospective sample), so this does not depend on the day given."""
    del since
    latest = JUDGE_UNTIL + fit.OUTCOME_KNOWN_AFTER
    whole = history.counts(conn, MEASURE, since=JUDGE_UNTIL - timedelta(days=ELIGIBLE_WINDOW_DAYS), cutoff=latest)
    test = history.counts(conn, MEASURE, since=JUDGE_FROM, cutoff=latest)
    return sum(1 for c, n in whole.items() if n >= ELIGIBLE_MATCHES and test.get(c, 0) >= MIN_TEST_ROWS)


def looked(conn: psycopg.Connection[Any]) -> verdicts.Stored | None:
    """The newest verdict that already looked at the judging window with this definition, if there is one."""
    for v in verdicts.history(conn, KEY):
        if v.population.get("definition_fingerprint") == DEFINITION_FINGERPRINT and v.population.get("test_looked") is True:
            return v
    return None


def repeated(v: verdicts.Stored) -> tuple[Judgement, dict[str, Any]]:
    """The verdict already given, said again without recomputing anything: the test is looked at once."""
    figure = [NAN if x is None else float(x) for x in (v.mean, v.low, v.high)]
    judgement = Judgement(cast(exp_protocol.Verdict, v.verdict), f"la prueba ya se miró el {v.computed_at:%Y-%m-%d} con esta definición (veredicto {v.id}): "
                          "se repite sin recalcular", figure[0], figure[1], figure[2], v.n, v.adjusted_p)
    return judgement, {"definition": DEFINITION_VERSION, "definition_fingerprint": DEFINITION_FINGERPRINT, "hierarchy": hier.VERSION, "test_looked": True,
                       "repeats": v.id, **{k: v.population[k] for k in ("spec", "eligible", "evaluated", "improved") if k in v.population}}


def run(conn: psycopg.Connection[Any], at: datetime) -> tuple[Judgement, dict[str, Any]]:
    admit_definition(at)
    seen = looked(conn)
    if seen is not None:
        return repeated(seen)
    by_competition = history.load(conn, MEASURE, since=SELECT_FROM - timedelta(days=forecast.HISTORY_DAYS), cutoff=JUDGE_UNTIL + fit.OUTCOME_KNOWN_AFTER,
                                  with_referee=True)
    return experiment(by_competition, competition_types(conn))


def register() -> exp_conditions.Spec:
    """Say how the experiment counts and runs (``scripts.exp_run`` calls it for each module of its ``PLUGINS``)."""
    return exp_conditions.register(KEY, count=count, required=MIN_COMPETITIONS, run=run)


__all__ = ["CURRENT", "DEFINITION_FINGERPRINT", "DEFINITION_REGISTERED_ON", "DEFINITION_VERSION", "JUDGE_FROM", "JUDGE_UNTIL", "KEY", "MIN_COMPETITIONS",
           "MIN_TEST_ROWS", "SCORES", "SELECT_FROM", "SPEC", "Scored", "Walk", "admit_definition", "choose", "competition_types", "count", "definition",
           "definition_fingerprint", "differences", "eligible", "experiment", "judge", "looked", "losses", "register", "repeated", "run", "walk", "with_test"]
