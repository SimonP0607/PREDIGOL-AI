"""Does a circumstance of the match make the model that reads it score better? - the measurement the owner's second axis asks for
(step 11; protocol ``context-ab-v3``).

THE QUESTION
------------
The chronicle now tells what each side's calendar, its line-ups and its table say of a match (IA-519, IA-520, IA-521, IA-524): the rest
each side comes with, how far from its own ground it plays and has just played, its matches of the week, its run at home or away, its next match in another competition, what its line-ups did after
a short rest, a formation that is not its usual one, what it has done against the clubs of its rival's third of the table, two sides
that are rivals for the same line. The owner's instruction (22-dic-2026, 5.2): «No conviertas estas circunstancias automáticamente en
una ventaja predictiva: mide si realmente aportan información». This module measures it the way plan F4.4 measured the real rest
(``fbi.research.rest_ab``): the same model, the same matches, ONE more input. Nothing in production changes by asking: throwaway models
are trained on a sample, scored and a verdict is written.

THE CIRCUMSTANCES (``CIRCUMSTANCES``; each is exactly what the chronicle tells, made by the chronicle's own code from data as of kick-off)
----------------------------------------------------------------------------------------------------------------------------------------
One input each. For what is of one side, the input is the home side's flag minus the away side's (-1, 0 or +1):

  short_rest   the side is the one the sentence of the rest is told of: it comes with less rest than its rival (``calendar_rest``)
  busy         the match is at least its third in a week, or its fifth in two (``calendar_busy``)
  run          at least its third match in a row on its side of the fixture list (``calendar_run``)
  next         it plays again within four days in another competition (``calendar_next``)
  rotation     it comes on four days of rest or fewer and its line-ups of six months show it repeats fewer starters then
               (``calendar_rotation``)
  formation    its last match sheet has another formation than the one it uses most (``tactics_formation``)
  record       points a match against the clubs of its rival's third of the table, minus its points a match in the whole table -
               the home side's minus the away side's; known only when both have five such matches (``table_record``)
  trip         the side plays a thousand kilometres or more from its own ground, in a straight line (``calendar_trip``; v3)
  came         it played its previous match that far from its own ground, four days before or fewer (``calendar_came``; v3)
  rivals       1 when the two sides are told as rivals of the table (``table_rivals``: either side of a line, or within three points
               of the same one), 0 otherwise - of the match, not of a side; the model has a coefficient per result, so a
               circumstance of the match can move the draw

THE ARMS
--------
``production``: the stored feature set as production's multinomial logit reads it (``fbi.models.families.mnlogit_row``, eight inputs).
One arm per circumstance: the same eight and that one input. The same fit (``fbi.models.logistic``, production's penalty) on the same
matches; an input not known for a match is filled with the training mean, as production fills any other.

THE VERDICT IS ARITHMETIC AND FIXED BEFORE THE RUN
--------------------------------------------------
As ``rest-ab-v1``: walk-forward (a block of ``step_days`` is predicted by models fitted on the matches whose result was known before it
began), the score is the log loss of the 1X2 probabilities, the uncertainty is a bootstrap that resamples whole match DAYS. TEN
circumstances are asked at once (eight until v3), so the interval that decides is the family's - ``1 - 0.05 / 10`` (Bonferroni) - and the
plain 95 % one is reported beside it. For each circumstance:

  promising     the family interval of (arm - production) in log loss per match lies wholly below zero and its mean is at least
                ``min_gain`` better: worth a full gate of its own (the seventh axis);
  harmful       the family interval lies wholly above zero: the input makes the model worse;
  inconclusive  anything else - and always while fewer than ``min_test`` matches were predicted, or fewer than ``min_flagged`` of them
                carry the circumstance (a circumstance of twenty matches cannot show anything, and the verdict says so).

``promising`` promotes nothing and no verdict changes a chronicle: the sentences are facts, told whether or not they predict.

A MODEL IS ASKED ONLY OF WHAT IT HAS SEEN (v2)
----------------------------------------------
A circumstance's arm predicts a block only when at least ``min_flagged`` of the matches it was fitted on carry the circumstance; the
blocks before that are not that arm's, and its matches predicted are the ones of the blocks that are. ``context-ab-v1`` asked every
arm of every block, and its first run (23-dic-2026, 13,568 matches since 1-jul, 12,059 predicted) showed why that is not a
measurement: the tables, the results behind them and the match sheets AS OF KICK-OFF exist only for the later part of the window
(see ``docs/owner/IA_504_SEGUNDO_EJE_QUE_SE_JUEGA.md``), so the arms of ``record`` and ``rivals`` were fitted on a handful of
matches that carried them - an input the fit standardises by a deviation next to nothing - and then asked of hundreds: they «lost»
0.056 and 0.043 nats a match, which no single input can honestly cost, while in the very matches that carried them the sides took
the points production expected. The rule was written from that fault, not from any result it would give.

BESIDE THE VERDICT, NEVER ONE: WHAT HAPPENED IN THE MATCHES THAT CARRY IT
-------------------------------------------------------------------------
For each circumstance, over the predicted matches where it is on one side only: the points that side took, a match, minus the points
production's own out-of-sample probabilities expected of it (3 a win, 1 a draw), with the 95 % interval of the same bootstrap. For
``rivals``: the share of draws minus the draw production expected. For ``record``: the side with the better figure by ``RECORD_EDGE``
points a match or more. A description of what happened - it tests nothing and is never a verdict.

WHAT IT DOES NOT SHOW
---------------------
The sample is the finished matches with a stored feature set whose two calendars are whole looking back (``rest-v1``): the current
seasons of the teams the feed reads. Tables, results and line-ups are read as of kick-off; a calendar is read as it stands now, so a
side's next match is the one it finally played. A circumstance most matches do not carry moves the average log loss very little: the
minimum detectable difference is reported to say what the sample could have seen, and ``inconclusive`` means «not enough evidence»,
not «no effect». Nothing here is a cause: a side on a short rest is also a side that plays in Europe.

Pure: observations in, a result out. No database, no clock, no network.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import numpy as np
from numpy.typing import NDArray
from scipy import stats

from fbi.features.engine import RESULT_AVAILABLE_AFTER
from fbi.models.families import MNLOGIT_FEATURES, mnlogit_row
from fbi.models.logistic import LogisticModel, fit_logistic
from fbi.models.metrics import (
    block_bootstrap_ci,
    log_loss,
    minimum_detectable_difference,
    per_match_log_loss,
)

PROTOCOL: Final = "context-ab-v3"
CIRCUMSTANCES: Final = ("short_rest", "busy", "run", "next", "rotation", "formation", "record", "trip", "came", "rivals")
"""The circumstances asked, each one input (see the module). A change to the list, or to what one means, is a new protocol version."""
OF_THE_MATCH: Final = frozenset({"rivals"})
"""The circumstances that are of the match and not of a side: 1 or 0."""
RECORD_EDGE: Final = 0.5
"""Points a match: the difference of the two sides' ``record`` from which one of them is «the side with the better record» in the
description beside the verdict."""
REFERENCE: Final = "production"
ARMS: Final = (REFERENCE, *CIRCUMSTANCES)

Verdict = Literal["promising", "harmful", "inconclusive"]


@dataclass(frozen=True, slots=True)
class Observation:
    """A finished match with the stored feature set production read for it and its circumstances as of kick-off."""

    fixture_id: int
    kickoff_at: datetime
    outcome: int
    """0 home win, 1 draw, 2 away win (regulation time)."""
    values: Mapping[str, float | None]
    """The stored feature set (``features.fixture_features``)."""
    inputs: Mapping[str, float | None]
    """Circumstance -> its input; None (or absent) when it is not known for this match."""


@dataclass(frozen=True, slots=True)
class Protocol:
    """Everything the verdicts depend on, fixed before the run. A change is a new protocol version."""

    step_days: int = 14
    min_train: int = 1500
    min_test: int = 2000
    min_flagged: int = 200
    """Matches that must carry a circumstance, among those an arm is fitted on, for it to predict a block (v2); and among those it
    predicted, for its verdict to be anything but inconclusive."""
    l2: float = 1.0
    """As production's multinomial logit."""
    min_gain: float = 0.0005
    """Log loss per match an input must win by, besides its family interval lying wholly below zero."""
    draws: int = 2000
    seed: int = 11
    level: float = 0.95

    @property
    def family_level(self) -> float:
        """The level of the interval that decides: every circumstance is asked at once (Bonferroni)."""
        return 1 - (1 - self.level) / len(CIRCUMSTANCES)

    def as_dict(self) -> dict[str, Any]:
        return {"protocol": PROTOCOL, "step_days": self.step_days, "min_train": self.min_train, "min_test": self.min_test,
                "min_flagged": self.min_flagged, "l2": self.l2, "min_gain": self.min_gain, "draws": self.draws, "seed": self.seed,
                "level": self.level, "family_level": round(self.family_level, 6), "circumstances": list(CIRCUMSTANCES),
                "record_edge": RECORD_EDGE}


# --------------------------------------------------------------------------------------------------------- the inputs


def arm_features(arm: str) -> tuple[str, ...]:
    if arm == REFERENCE:
        return MNLOGIT_FEATURES
    if arm not in CIRCUMSTANCES:
        raise ValueError(f"unknown arm {arm!r}")
    return (*MNLOGIT_FEATURES, arm)


def arm_row(arm: str, o: Observation) -> list[float | None]:
    """The model's inputs for one match in one arm: production's eight and, in a circumstance's arm, its one input."""
    row = mnlogit_row(dict(o.values))
    if arm != REFERENCE:
        if arm not in CIRCUMSTANCES:
            raise ValueError(f"unknown arm {arm!r}")
        value = o.inputs.get(arm)
        row.append(None if value is None else float(value))
    return row


def carries(circumstance: str, value: float | None) -> bool:
    """Whether a match carries a circumstance: its input is known and says something of one side (or, for ``rivals``, of the match)."""
    if value is None:
        return False
    return abs(value) >= RECORD_EDGE if circumstance == "record" else value != 0


# ------------------------------------------------------------------------------------------------------- the scores


@dataclass(frozen=True, slots=True)
class Pair:
    """A circumstance's arm against production over the same matches. ``diff`` is arm - production in mean log loss: negative means the
    input makes the model better. ``lo`` and ``hi``: the family interval, which decides; ``lo95`` and ``hi95``: the plain one."""

    arm: str
    n: int
    days: int
    loss_arm: float
    loss_reference: float
    diff: float
    lo: float
    hi: float
    lo95: float
    hi95: float
    minimum_detectable: float
    """The smallest true difference this sample would have shown with 80% power at the family level: a smaller one goes unseen."""

    def as_dict(self) -> dict[str, Any]:
        return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in
                ((f, getattr(self, f)) for f in self.__dataclass_fields__)}


def pair(arm: str, p_arm: NDArray[np.float64], p_ref: NDArray[np.float64], y: NDArray[np.int64], days: Sequence[object],
         protocol: Protocol) -> Pair:
    d = per_match_log_loss(p_arm, y) - per_match_log_loss(p_ref, y)
    family = protocol.family_level
    mean, lo, hi, blocks = block_bootstrap_ci(d, list(days), draws=protocol.draws, level=family, seed=protocol.seed)
    _, lo95, hi95, _ = block_bootstrap_ci(d, list(days), draws=protocol.draws, level=protocol.level, seed=protocol.seed)
    se = (hi - lo) / (2 * float(stats.norm.ppf(1 - (1 - family) / 2)))
    return Pair(arm=arm, n=len(y), days=blocks, loss_arm=log_loss(p_arm, y), loss_reference=log_loss(p_ref, y), diff=mean, lo=lo,
                hi=hi, lo95=lo95, hi95=hi95, minimum_detectable=minimum_detectable_difference(d, level=family, se=se))


@dataclass(frozen=True, slots=True)
class Carried:
    """What happened in the predicted matches that carry a circumstance, beside the verdict and never one: the points the side that
    carries it took a match (for ``rivals``, the share of draws) against what production's own probabilities expected."""

    n: int
    actual: float
    expected: float
    diff: float
    lo95: float
    hi95: float

    def as_dict(self) -> dict[str, Any]:
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in
                ((f, getattr(self, f)) for f in self.__dataclass_fields__)}


def carried(circumstance: str, values: Sequence[float | None], p_ref: NDArray[np.float64], y: NDArray[np.int64],
            days: Sequence[object], protocol: Protocol) -> Carried | None:
    """The description of the matches that carry ``circumstance`` (``values``: its input in each predicted match), or None with none."""
    actual: list[float] = []
    expected: list[float] = []
    kept: list[object] = []
    for i, value in enumerate(values):
        if not carries(circumstance, value):
            continue
        assert value is not None
        home, draw, away = (float(x) for x in p_ref[i])
        if circumstance in OF_THE_MATCH:
            actual.append(1.0 if y[i] == 1 else 0.0)
            expected.append(draw)
        elif value > 0:  # the home side carries it
            actual.append(3.0 if y[i] == 0 else 1.0 if y[i] == 1 else 0.0)
            expected.append(3 * home + draw)
        else:
            actual.append(3.0 if y[i] == 2 else 1.0 if y[i] == 1 else 0.0)
            expected.append(3 * away + draw)
        kept.append(days[i])
    if not actual:
        return None
    d = np.asarray(actual, dtype=np.float64) - np.asarray(expected, dtype=np.float64)
    mean, lo, hi, _ = block_bootstrap_ci(d, kept, draws=protocol.draws, level=protocol.level, seed=protocol.seed)
    return Carried(len(actual), float(np.mean(actual)), float(np.mean(expected)), mean, lo, hi)


NEVER_ASKED: Final = "no block was fitted on enough matches that carry it: a model that has not seen it cannot be asked"


def verdict_of(found: Pair | None, flagged: int, protocol: Protocol, *, tested: int = 0) -> tuple[Verdict, str]:
    """The arithmetic of one circumstance: (verdict, why). ``tested``: the matches production predicted, when the circumstance's own
    arm predicted none of them (``found`` is None)."""
    if found is None:
        if tested:
            return "inconclusive", f"{NEVER_ASKED} ({protocol.min_flagged} in the matches of a fit)"
        return "inconclusive", "no match was predicted: the sample is too small to fit and test"
    if found.n < protocol.min_test:
        return "inconclusive", f"{found.n} matches predicted, {protocol.min_test} needed: not enough evidence yet"
    if flagged < protocol.min_flagged:
        return "inconclusive", (f"{flagged} of the {found.n} matches predicted carry it, {protocol.min_flagged} needed: too few to "
                                f"show anything")
    if found.lo > 0:
        return "harmful", "the family interval of the change in log loss lies wholly above zero: the input makes the model worse"
    if found.hi < 0 and -found.diff >= protocol.min_gain:
        return "promising", (f"the family interval lies wholly below zero and the gain is {-found.diff:.5f} nats per match "
                             f"(at least {protocol.min_gain}): worth a full gate of its own")
    if found.hi < 0:
        return "inconclusive", f"better, but by {-found.diff:.5f} nats per match, less than the {protocol.min_gain} the protocol asks"
    return "inconclusive", "the family interval of the change in log loss includes zero"


@dataclass(frozen=True, slots=True)
class Finding:
    """One circumstance: how many matches of the sample and of the predicted ones carry it, its arm against production, the verdict
    and what happened in the matches that carry it."""

    circumstance: str
    in_sample: int
    asked: int
    """The matches its arm predicted: those of the blocks fitted on enough matches that carry it."""
    flagged: int
    """Of those, the ones that carry it."""
    verdict: Verdict
    why: str
    pair: Pair | None
    carried: Carried | None

    def as_dict(self) -> dict[str, Any]:
        return {"circumstance": self.circumstance, "in_sample": self.in_sample, "asked": self.asked, "flagged": self.flagged,
                "verdict": self.verdict, "why": self.why, "pair": None if self.pair is None else self.pair.as_dict(),
                "carried": None if self.carried is None else self.carried.as_dict()}


@dataclass(frozen=True, slots=True)
class Result:
    protocol: dict[str, Any]
    n_sample: int
    n_tested: int
    blocks: int
    first_kickoff: datetime | None
    last_kickoff: datetime | None
    loss_reference: float | None
    findings: tuple[Finding, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"protocol": self.protocol, "n_sample": self.n_sample, "n_tested": self.n_tested, "blocks": self.blocks,
                "first_kickoff": None if self.first_kickoff is None else self.first_kickoff.isoformat(),
                "last_kickoff": None if self.last_kickoff is None else self.last_kickoff.isoformat(),
                "loss_reference": None if self.loss_reference is None else round(self.loss_reference, 6),
                "findings": [f.as_dict() for f in self.findings]}


# -------------------------------------------------------------------------------------------------------- the test


def blocks_of(observations: Sequence[Observation], step: timedelta) -> list[tuple[datetime, list[Observation], list[Observation]]]:
    """(block start, the matches known before it, the matches in it) for every block after the first - as ``rest_ab.blocks_of``."""
    if not observations:
        return []
    first, last = observations[0].kickoff_at, observations[-1].kickoff_at
    out: list[tuple[datetime, list[Observation], list[Observation]]] = []
    start = first + step
    while start <= last:
        train = [o for o in observations if o.kickoff_at + RESULT_AVAILABLE_AFTER <= start]
        test = [o for o in observations if start <= o.kickoff_at < start + step]
        if test:
            out.append((start, train, test))
        start += step
    return out


def fit_arm(arm: str, train: Sequence[Observation], protocol: Protocol) -> LogisticModel:
    return fit_logistic([arm_row(arm, o) for o in train], [o.outcome for o in train], features=arm_features(arm), l2=protocol.l2)


def run(observations: Sequence[Observation], protocol: Protocol | None = None) -> Result:
    """The walk-forward test of every circumstance on the sample, each with its verdict and with what happened in its matches."""
    protocol = protocol or Protocol()
    sample = sorted(observations, key=lambda o: (o.kickoff_at, o.fixture_id))
    in_sample = {c: sum(1 for o in sample if carries(c, o.inputs.get(c))) for c in CIRCUMSTANCES}
    reference: list[tuple[float, float, float]] = []
    arms: dict[str, list[tuple[float, float, float] | None]] = {c: [] for c in CIRCUMSTANCES}
    tested: list[Observation] = []
    used = 0
    for _start, train, test in blocks_of(sample, timedelta(days=protocol.step_days)):
        if len(train) < protocol.min_train:
            continue
        used += 1
        production = fit_arm(REFERENCE, train, protocol)
        # v2: an arm is asked of a block only when the matches it is fitted on carry its circumstance ``min_flagged`` times
        models = {c: fit_arm(c, train, protocol) for c in CIRCUMSTANCES
                  if sum(1 for o in train if carries(c, o.inputs.get(c))) >= protocol.min_flagged}
        for o in test:
            reference.append(production.predict(arm_row(REFERENCE, o)))
            for c in CIRCUMSTANCES:
                arms[c].append(models[c].predict(arm_row(c, o)) if c in models else None)
            tested.append(o)
    first = sample[0].kickoff_at if sample else None
    last = sample[-1].kickoff_at if sample else None
    if not tested:
        findings = tuple(Finding(c, in_sample[c], 0, 0, *verdict_of(None, 0, protocol), None, None) for c in CIRCUMSTANCES)
        return Result(protocol.as_dict(), len(sample), 0, 0, first, last, None, findings)
    y = np.asarray([o.outcome for o in tested], dtype=np.int64)
    days: list[object] = [o.kickoff_at.date() for o in tested]
    p_ref = np.asarray(reference, dtype=np.float64)
    out: list[Finding] = []
    for c in CIRCUMSTANCES:
        values = [o.inputs.get(c) for o in tested]
        told = carried(c, values, p_ref, y, days, protocol)  # of every match production predicted: it needs no arm
        mine = [i for i, row in enumerate(arms[c]) if row is not None]
        if not mine:
            out.append(Finding(c, in_sample[c], 0, 0, *verdict_of(None, 0, protocol, tested=len(tested)), None, told))
            continue
        p_arm = np.asarray([arms[c][i] for i in mine], dtype=np.float64)
        flagged = sum(1 for i in mine if carries(c, values[i]))
        found = pair(c, p_arm, p_ref[mine], y[mine], [days[i] for i in mine], protocol)
        out.append(Finding(c, in_sample[c], len(mine), flagged, *verdict_of(found, flagged, protocol), found, told))
    return Result(protocol.as_dict(), len(sample), len(y), used, first, last, log_loss(p_ref, y), tuple(out))


__all__ = ["ARMS", "CIRCUMSTANCES", "NEVER_ASKED", "OF_THE_MATCH", "PROTOCOL", "RECORD_EDGE", "REFERENCE", "Carried", "Finding", "Observation", "Pair",
           "Protocol", "Result", "arm_features", "arm_row", "blocks_of", "carried", "carries", "fit_arm", "pair", "run", "verdict_of"]
