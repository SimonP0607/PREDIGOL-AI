"""Whether what is told as a probability keeps its word, told apart from chance (IA-669, ``calib-watch-v1``). Pure.

WHY. The owner's seventh decision (31-dic-2026): «Reparar la prueba que retira un calibrador. Sí, con la medición de antes y después y con versión nueva.» The rule before this
one averaged the calibration error of EACH DAY over fourteen days and retired a champion above 0.05. The error of one day of forty matches is far above that with a perfect
forecast - ten bands of a dozen selections are never exactly right -, and averaging days does not take it away. It measured noise:

    of 74 champions it retired from 18 October to 30 December 2026, none was further from its word than its own matches explain, and none worse than the model it corrected;
    of a hundred GOOD calibrators it retires 96 within fourteen days, and every one within forty-two (simulated on the real matches of 130 days).

WHAT IT ASKS NOW, of all the selections of the window together:

    off      the calibration error (ten bands, ``stats.ece``) is ``LEAST`` or more AND above what a forecast that keeps its word would show on these very matches 995 times in
             a thousand. That noise is worked out on the matches themselves: what each one left over or short, whole, changes sign at random (``DRAWS`` times). A match is one
             piece of evidence and not as many as selections it has: over 1.5, over 2.5 and over 3.5 are the same goals counted three times.
    worse    its log loss is above the one of what it corrects by more than ``WORSE`` errors, the error counted by matches too.

Measured on the same matches with faults put in on purpose, how many of a hundred are caught within 14, 28 and 42 days (``alarma_2.py``; 31-dic-2026):

    a good calibrator (false alarms)             2     3     4
    three points too high                       20    50    69
    five points too high                        59    94    99
    five points too low                         59    94    99
    eight points too high                       93   100   100
    half as sure again as it should be          70    84    88
    no better than the model it corrects        93   100   100

And on the champions as they were in force in November and December 2026, day by day (97,740 selections of 11 series, 9 of them with sample): none would have been retired. The
nearest showed an error of 3.0 points, on 27 November, where a perfect one shows up to 3.2.

The same question is asked of the figures of the page, by band of probability and by league (``by_group``), where asking many things at once is paid for: Holm's correction.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, Final

import numpy as np

from fbi.intel import stats
from fbi.intel.stats import Arr

VERSION: Final = "calib-watch-v1"
MIN_N: Final = 500
"""Selections in the window: fewer say nothing."""
LEAST: Final = 0.02
"""An error under two points is not worth retiring anybody for, however sure it is."""
NOISE: Final = 0.995
WORSE: Final = 2.58
DRAWS: Final = 4000
CHUNK: Final = 500
BINS: Final = 10
SEED: Final = 20261231


@dataclass(frozen=True, slots=True)
class Watch:
    """What was said and what happened over some matches, with the noise those matches carry."""

    n: int
    matches: int
    said: float
    happened: float
    ece: float
    noise: float
    """What a forecast that keeps its word would show, at most, 995 times in a thousand."""
    p_value: float
    """How often a forecast that keeps its word would show an error as large as this one."""
    logloss: float
    logloss_other: float | None = None
    """Of what it corrects - the model's own figure -, over the same selections."""
    worse_by: float | None = None
    """How many errors its log loss is above the other's; negative: it is better."""

    @property
    def off(self) -> bool:
        return self.ece >= LEAST and self.ece > self.noise

    @property
    def worse(self) -> bool:
        return self.worse_by is not None and self.worse_by > WORSE

    @property
    def fails(self) -> bool:
        return self.n >= MIN_N and (self.off or self.worse)

    def as_json(self) -> dict[str, Any]:
        return {"version": VERSION, **{k: round(v, 6) if isinstance(v, float) else v for k, v in asdict(self).items()}, "off": self.off, "worse": self.worse}

    def reason(self) -> str:
        """In a line, for the record of the promotions."""
        why = " and ".join(w for w, yes in ((f"calibration error {self.ece:.4f} against a noise of {self.noise:.4f}", self.off),
                                            (f"log loss {self.logloss:.4f} against {self.logloss_other or 0:.4f} of the model it corrects, {self.worse_by or 0:.1f} errors above", self.worse)) if yes)
        return f"n={self.n} over {self.matches} matches, said {self.said:.4f} and {self.happened:.4f} happened: {why or 'keeps its word'}"


def _by_match(match: Sequence[Hashable]) -> tuple[int, np.ndarray[Any, np.dtype[np.intp]]]:
    place: dict[Hashable, int] = {}
    where = np.array([place.setdefault(m, len(place)) for m in match], dtype=np.intp)
    return len(place), where


def _noise(left: Arr, draws: int, seed: int) -> Arr:
    """The calibration errors, before dividing by the sample, of ``draws`` forecasts that keep their word on these matches. ``left``: a row a match, a column a band - what
    happened less what was said."""
    rng = np.random.default_rng(seed)
    out: list[Arr] = []
    for start in range(0, draws, CHUNK):
        signs = rng.integers(0, 2, size=(min(CHUNK, draws - start), left.shape[0]), dtype=np.int8) * 2.0 - 1.0
        out.append(np.abs(signs @ left).sum(axis=1))
    return np.concatenate(out)


def watch(said: Sequence[float] | Arr, happened: Sequence[float] | Arr, match: Sequence[Hashable], other: Sequence[float] | Arr | None = None, *, draws: int = DRAWS,
          seed: int = SEED) -> Watch | None:
    """``said``: the probability told of each selection; ``happened``: 1 or 0; ``match``: whose selection it is; ``other``: what it is compared with. None without selections. The
    same selections give the same answer: the draws are seeded."""
    p, y = np.asarray(said, dtype=np.float64), np.asarray(happened, dtype=np.float64)
    if p.size == 0:
        return None
    matches, where = _by_match(match)
    band = np.minimum((p * BINS).astype(np.intp), BINS - 1)
    left = np.zeros((matches, BINS))
    np.add.at(left, (where, band), y - p)
    ece = float(np.abs(left.sum(axis=0)).sum() / p.size)
    null = _noise(left, draws, seed) / p.size
    loss = stats.logloss(y, p)
    loss_other: float | None = None
    worse_by: float | None = None
    if other is not None:
        q = np.asarray(other, dtype=np.float64)
        loss_other = stats.logloss(y, q)
        lp, lq = np.clip(p, stats.EPS, 1 - stats.EPS), np.clip(q, stats.EPS, 1 - stats.EPS)
        more = -(y * np.log(lp) + (1 - y) * np.log(1 - lp)) + (y * np.log(lq) + (1 - y) * np.log(1 - lq))
        error = float(np.sqrt((np.bincount(where, weights=more - more.mean(), minlength=matches) ** 2).sum()) / p.size)
        worse_by = float(more.mean()) / error if error > 0 else 0.0
    return Watch(int(p.size), matches, float(p.mean()), float(y.mean()), ece, float(np.quantile(null, NOISE)), float((null >= ece).mean()), loss, loss_other, worse_by)


@dataclass(frozen=True, slots=True)
class Told:
    """One probability told and what became of it, with the group it is read in: a league, a band."""

    group: Hashable
    match: Hashable
    said: float
    happened: float


@dataclass(frozen=True, slots=True)
class Group:
    group: Hashable
    n: int
    matches: int
    said: float
    happened: float
    error: float
    """The error of the difference, counted by matches."""
    z: float
    away: bool
    """Whether what happened is away from what was said by more than chance, once paid for how many groups were looked at."""


def by_group(rows: Iterable[Told], *, least: int, level: float = 0.05) -> list[Group]:
    """Group by group, what was said and what happened; ``least``: the matches a group needs. Which ones are ``away``: Holm's correction over all the groups looked at, so that of
    sixty leagues that keep their word one is not named every week."""
    held: dict[Hashable, list[Told]] = {}
    for r in rows:
        held.setdefault(r.group, []).append(r)
    found: list[Group] = []
    for group, rs in held.items():
        matches, where = _by_match([r.match for r in rs])
        if matches < least:
            continue
        p, y = np.array([r.said for r in rs]), np.array([r.happened for r in rs])
        left = y - p
        error = float(np.sqrt((np.bincount(where, weights=left, minlength=matches) ** 2).sum()) / p.size)
        found.append(Group(group, int(p.size), matches, float(p.mean()), float(y.mean()), error, float(left.mean()) / error if error > 0 else 0.0, False))
    away = _holm({g.group: _two_sided(g.z) for g in found}, level)
    return sorted((Group(g.group, g.n, g.matches, g.said, g.happened, g.error, g.z, g.group in away) for g in found), key=lambda g: (-abs(g.z), str(g.group)))


def _two_sided(z: float) -> float:
    from math import erfc, sqrt

    return erfc(abs(z) / sqrt(2))


def _holm(p_values: Mapping[Hashable, float], level: float) -> frozenset[Hashable]:
    out: list[Hashable] = []
    ranked = sorted(p_values.items(), key=lambda kv: (kv[1], str(kv[0])))
    for i, (key, p) in enumerate(ranked):
        if p > level / (len(ranked) - i):
            break
        out.append(key)
    return frozenset(out)


__all__ = ["DRAWS", "LEAST", "MIN_N", "NOISE", "SEED", "VERSION", "WORSE", "Group", "Told", "Watch", "by_group", "watch"]
