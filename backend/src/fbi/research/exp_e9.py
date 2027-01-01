"""EXP-E9 (IA-399, its runner IA-688): «signals of the review as a filter», the first protocol of the owner's triage of 15-dec-2026.

The protocol (``fbi.research.exp_protocol.E9``, registered on ``SIGNATURE_TRIAGE``) answers six accepted hypotheses at once, one segment per signal of the rules
reviewer (rumour against, data not model-ready, nothing to play for, rotation risk, market strongly against, market dispersion), and through two of those
segments the hypothesis that the reviewer over-penalizes with a rumour or the market against. This module COUNTS the sample and RUNS the measurement; the
thresholds, the interval by days, the Holm correction and the verdict are the ones of ``exp_protocol``. It is looked at ONCE, eight weeks after its signature:

* THE SAMPLE is the number of Bogotá days, from the signature on, with at least one selection of the population (evaluated by ``eval-sel-v1`` in the layer
  ``decision-v2``, with its closing price, reviewed by the rules before kick-off). The protocol fixes 56 of them; at that look each signal needs 200 selections
  of its own, and one below that stays insufficient.
* A SELECTION HAS A SIGNAL when the last review of the rules before kick-off gives its code against it, as an uncertainty or as a contradiction: the three places
  the pattern the hypotheses came from read (``fbi.intel.match_review``).
* THE MEASURE of a selection with a signal is its value against the close (``clv``) minus the mean value of the selections without that signal of the same Bogotá
  day. On a day when every selection has it there is nothing to compare it with, and it is left out.
* THE VERDICT of each signal: success if the mean difference, its interval by days and both halves of the period are below 0 and its p-value, corrected by Holm
  over the signals judged, is under 0,05; abandonment if the interval stays at -0,005 or above. The verdict of the experiment is the one of ``judge_segments``.

DESCRIBED, NEVER JUDGED: of each signal, what a unit on each selection would have given and how often it happened beside what the market expected; and, of the
selections with a rumour or the market strongly against, the value of the ones the combined reviewer let through and of the ones it did not (hypothesis 114).
It writes nothing and calls no provider."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.research import exp_conditions, exp_protocol
from fbi.research.exp_common import judge_segments
from fbi.research.exp_protocol import Judgement

KEY: Final = "EXP-E9"
REQUIRED: Final = 56
"""Eight weeks of Bogotá days with selections (the protocol's look)."""
PER_SIGNAL: Final = 200
"""The selections each signal needs at that look (``exp_protocol.THRESHOLDS``)."""
EVALUATION: Final = "eval-sel-v1"
LAYER: Final = "decision-v2"
TZ: Final = "America/Bogota"
SIGNALS: Final[tuple[str, ...]] = ("rumour_against", "data_not_model_ready", "nothing_to_play_for", "rotation_risk", "market_against_strong",
                                   "market_dispersion")
"""The six segments, in the order of the protocol."""
OVER_PENALIZED: Final = ("rumour_against", "market_against_strong")
"""The two signals hypothesis 114 says the reviewer penalizes too much."""
RETURNS: Final = {"win": 1.0, "half_win": 0.5, "push": 0.0, "void": 0.0, "half_loss": -0.5, "loss": -1.0}

_POPULATION: Final = """ev.version = %(evaluation)s AND ev.layer = %(layer)s AND ev.clv IS NOT NULL
   AND ev.kickoff_at >= (%(since)s::timestamp AT TIME ZONE %(tz)s)"""
_REVIEWED: Final = """r.fixture_id = ev.fixture_id AND r.market_key = ev.market_key AND r.selection = ev.selection AND r.line = ev.line AND r.reviewed_at < ev.kickoff_at"""

DAYS_SQL: Final = f"""
SELECT count(DISTINCT (ev.kickoff_at AT TIME ZONE %(tz)s)::date)
  FROM intel.selection_evaluations ev
 WHERE {_POPULATION}
   AND EXISTS (SELECT 1 FROM ai.pick_reviews r WHERE {_REVIEWED} AND r.engine = 'rules')
"""
"""The Bogotá days, from the signature on, with a selection of the population."""
ROWS_SQL: Final = f"""
SELECT ev.fixture_id, (ev.kickoff_at AT TIME ZONE %(tz)s)::date AS day, ev.clv::float8 AS clv, ev.odds::float8 AS odds, ev.result, ev.hit, ev.p_market::float8 AS p_market,
       u.output, c.decision
  FROM intel.selection_evaluations ev
  JOIN LATERAL (SELECT jsonb_build_array(r.output->'negative_evidence', r.output->'uncertainties', r.output->'contradictions') AS output FROM ai.pick_reviews r
                 WHERE {_REVIEWED} AND r.engine = 'rules' ORDER BY r.reviewed_at DESC, r.id DESC LIMIT 1) u ON true
  LEFT JOIN LATERAL (SELECT r.decision FROM ai.pick_reviews r WHERE {_REVIEWED} AND r.engine = 'combined' ORDER BY r.reviewed_at DESC, r.id DESC LIMIT 1) c ON true
 WHERE {_POPULATION} AND ev.kickoff_at < %(until)s
 ORDER BY ev.kickoff_at, ev.id
"""
"""Each selection of the population with its value against the close, what its last review by the rules gave against it and what the combined reviewer decided."""


@dataclass(frozen=True, slots=True)
class Selection:
    """A selection of the experiment, with the signals it had."""

    fixture: int
    day: date
    clv: float
    signals: frozenset[str]
    odds: float | None = None
    result: str = ""
    hit: int | None = None
    p_market: float | None = None
    decision: str | None = None


def signals_of(groups: Any) -> frozenset[str]:
    """The codes of the signals in the three places a review writes them. Pure."""
    found = (c for group in groups or () if isinstance(group, list) for c in group)
    return frozenset(str(c["code"]) for c in found if isinstance(c, dict) and c.get("code"))


def load(conn: psycopg.Connection[Any], *, since: date, until: datetime) -> list[Selection]:
    """The selections of the experiment. Reads only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"tz": TZ, "evaluation": EVALUATION, "layer": LAYER, "since": since, "until": until})
        return [Selection(int(r["fixture_id"]), r["day"], r["clv"], signals_of(r["output"]), r["odds"], str(r["result"]), r["hit"], r["p_market"], r["decision"]) for r in cur.fetchall()]


def differences(found: Sequence[Selection], signal: str) -> tuple[list[float], list[date]]:
    """Of each selection with the signal, its value minus the mean value of the ones without it of its day."""
    without: dict[date, list[float]] = defaultdict(list)
    for s in found:
        if signal not in s.signals:
            without[s.day].append(s.clv)
    mean = {day: sum(v) / len(v) for day, v in without.items()}
    mine = [s for s in found if signal in s.signals and s.day in mean]
    return [s.clv - mean[s.day] for s in mine], [s.day for s in mine]


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _described(found: Sequence[Selection], signal: str) -> dict[str, Any]:
    """What is told of a signal beside its verdict."""
    mine = [s for s in found if signal in s.signals]
    settled = [s for s in mine if s.odds is not None and s.result in RETURNS]
    seen = [s for s in mine if s.hit is not None and s.p_market is not None]
    out: dict[str, Any] = {"matches": len({s.fixture for s in mine}), "return_per_unit": _mean([_gain(s) for s in settled]),
                           "happened": _mean([float(s.hit or 0) for s in seen]), "market_expected": _mean([float(s.p_market or 0.0) for s in seen])}
    if signal in OVER_PENALIZED:
        for name, decisions in (("let_through", ("APPROVE",)), ("held_back", ("DOWNGRADE", "REJECT"))):
            some = [s.clv for s in mine if s.decision in decisions]
            out[name] = {"n": len(some), "clv": _mean(some)}
    return out


def _gain(s: Selection) -> float:
    share = RETURNS[s.result]
    return share * ((s.odds or 1.0) - 1.0) if share > 0 else share


def judge(found: Sequence[Selection], *, seed: int, required: int = REQUIRED, per_signal: int = PER_SIGNAL) -> tuple[Judgement, dict[str, Any]]:
    """The verdict and the figures of each signal. The sample it keeps is of days, the one the condition of the experiment counts; before it is there nothing is computed."""
    days, matches = len({s.day for s in found}), len({s.fixture for s in found})
    if days < required:
        return Judgement("insuficiente", f"muestra {days} de {required} días", float("nan"), float("nan"), float("nan"), days), {"looked": False, "matches_judged": matches, "selections": len(found)}
    names = dict(zip(SIGNALS, exp_protocol.E9.segments, strict=True))
    j, figures = judge_segments({names[s]: differences(found, s) for s in SIGNALS}, names=exp_protocol.E9.segments, required=per_signal, thresholds=exp_protocol.THRESHOLDS[KEY], seed=seed,
                                abandon_reason="con ninguna señal se pierde valor apreciable frente al cierre")
    return replace(j, n=days), {"looked": True, "matches_judged": matches, "selections": len(found), "signals": {s: figures[names[s]] | _described(found, s) for s in SIGNALS}, "best_of": j.n}


def count(conn: psycopg.Connection[Any], since: date) -> int:
    """The days with selections of the population from ``since`` (the protocol's signature, a Bogotá day) on."""
    with conn.cursor() as cur:
        cur.execute(DAYS_SQL, {"tz": TZ, "evaluation": EVALUATION, "layer": LAYER, "since": since})
        row = cur.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def run(conn: psycopg.Connection[Any], at: datetime) -> tuple[Judgement, dict[str, Any]]:
    """The runner the launcher calls once the sample is there."""
    return judge(load(conn, since=exp_conditions.signed_on(KEY), until=at), seed=exp_protocol.EXPERIMENTS[KEY].seed)


def register() -> exp_conditions.Spec:
    """Say how the experiment counts and runs (``scripts.exp_run`` calls it for each module of its ``PLUGINS``). It is looked at once."""
    return exp_conditions.register(KEY, count=count, required=REQUIRED, run=run, one_look=True)


__all__ = ["DAYS_SQL", "EVALUATION", "KEY", "LAYER", "PER_SIGNAL", "REQUIRED", "ROWS_SQL", "SIGNALS", "TZ", "Selection", "count", "differences", "judge", "load", "register", "run", "signals_of"]
