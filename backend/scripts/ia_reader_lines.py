"""What PrediGol would say beside every price, measured against matches already played (IA-571): it writes ``fbi/market/reader_lines.json``.

LAB, on a computer with the exported histories; nothing here reads a database or runs in the server.

    python -m scripts.ia_reader_lines walk MEASURE CSV OUT.pkl
        the walk-forward of one count - refitted every week on what was known then - on a history exported with ``scripts.families export``
    python -m scripts.ia_reader_lines measure --walks DIR --forecasts FILE --halves CSV CSV [--corners FILE] [--shots FILE] [--on-target FILE]
                                              [--out FILE] [--measured-at ISO]
        grades every market and line and writes the file, with the numbers of each beside the answer
    python -m scripts.ia_reader_lines leagues --walks DIR [--names FILE] [--worst N]
        the same counts competition by competition: what was said and what happened at the line in the middle of each, and whether they
        differ by more than chance

WHAT IS GRADED is what production states: the families' predictions with the level of the week on (``recent-level:28``, what
``family-level-v1`` stores) and the dispersion measured before each block, and on the cards, the yellow cards and the shots the level of the
competition and, on the cards, the past meetings of the two teams (``family-league-v2``, IA-575 and IA-580: ``scripts.ia_family_pairs`` first); the corners and the shots of a half as ``fbi.market.half_counts`` reads them
off the match's; the goals of the match and of its halves as ``fbi.api.services.reader_lines.whole_match`` reads them off the calibrated
forecast in force at kick-off. Whole lines, double chances and draw no bet are read off the figures they are made of.

THE HOME SIDE'S WINS. The distribution of the score that says a calibrated forecast has the home side winning by two or more too often
(26 Dec 2026, 4,346 matches: 25.6 % said, 22.6 % happened, alike in November and in December). Two numbers put it right (``home_by``),
fitted on the scores themselves; the earlier part of the matches is judged with what the later one taught and the other way round, and the
file keeps the three pairs.

THE TWO SIDES' COUNTS. The difference of corners, and of cards, needs how much the two sides' counts go together (``together``, IA-577): one number
per count, learnt and judged the same way, in two parts.

THE SHAPE of a market - logit(p') = a + b logit(p) for each of its lines or outcomes - is tried on the last ``SHAPE_DAYS``, in blocks of
``BLOCK_DAYS`` each corrected by what was fitted on the matches before it, and is kept only when it says those matches better - by more
than ``Z`` sampling errors - and misses less by bands. A market with a shape is judged on those days alone, the ones its shape had not seen.

A LINE PASSES with ``fbi.market.reader_lines.LIMITS`` on every one of its outcomes: enough matches, the distance between what was said and
what happened over the whole window, over its last ``RECENT_DAYS`` and by bands of probability. And with its two ends (``TAIL_LIMITS``, IA-683): the tenth of the matches where it says the
most and the one where it says the least. A ladder whose ends do not hold is corrected before any of its lines is taken away: its shape is kept when with it the ends hold and every
line stays inside the limits, as long as it does not say the matches worse by more than ``Z`` errors.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import pickle
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass, fields, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Final, cast

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize
from scipy.stats import norm, poisson

from fbi.api.services import reader_lines as service
from fbi.api.services.market_sheet import HALF_LADDERS
from fbi.families import evaluate, forecast, variants
from fbi.families.counts import nb_pmf, normalised
from fbi.families.fit import NO_DISPERSION, OUTCOME_KNOWN_AFTER, Dispersion, Match, prediction
from fbi.familylevel import cross, league, own, pairs
from fbi.familylevel.level import leagues_at
from fbi.forecasting import score_matrix as sm
from fbi.market import coherence, count_difference, half_counts, score_events
from fbi.market import reader_lines as rl
from fbi.odds.quote_taxonomy import BetSpec
from fbi.picks.count_settlement import score_of
from scripts import families as cli

Array = NDArray[np.float64]

MONTHS: Final = 12
BURN_IN_DAYS: Final = 140
LEVEL_DAYS: Final = 28
SHAPE_DAYS, BLOCK_DAYS, RECENT_DAYS = 180, 30, 60
Z: Final = 1.64
"""Sampling errors a shape has to gain by (one side, five in a hundred)."""
MIN_TRAIN: Final = 2000
"""Matches a shape is fitted on: with fewer a block keeps the figures as they are."""
RIDGE: Final = 25.0
"""What holds a shape to «nothing to put right» (a = 0, b = 1) when there is little to learn from."""
BANDS, MIN_BAND = 10, 200
CELLS: Final = 60
"""The corners, cards or shots of one side that are added up; twice as many for the total."""
RESULTS: Final = ("Home", "Draw", "Away")
SCORES: Final[Mapping[str, tuple[str, ...]]] = {
    "FT": tuple(f"{h}:{a}" for h in range(6) for a in range(6)), **{p: tuple(f"{h}:{a}" for h in range(4) for a in range(4)) for p in ("1H", "2H")}}
"""The exact scores that are measured, each on its own: up to five goals a side in the match and three in a half."""
EUROPEAN: Final[Mapping[str, tuple[int, ...]]] = {"FT": (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5), "1H": (-3, -2, -1, 1, 2, 3), "2H": (-3, -2, -1, 1, 2, 3)}
"""The home side's lines of a European handicap."""
COUNTED: Final = {"match": 8, "home": 5, "away": 5, "1H": 5, "2H": 5}
"""Up to how many goals an exact number is asked for, and «that many or more»."""


def asked(spec: BetSpec) -> tuple[str, ...]:
    """The outcomes that are measured of a bet that is a condition of its own on the goals (``score_events``)."""
    if spec.kind == "result_and_btts":
        return tuple(f"{r}/{b}" for r in RESULTS for b in ("Yes", "No"))
    if spec.kind == "result_and_total":
        return tuple(f"{r}/{s}" for r in RESULTS for s in ("Over", "Under"))
    if spec.kind == "total_and_btts":
        return tuple(f"{s}/{b}" for s in ("Over", "Under") for b in ("Yes", "No"))
    if spec.kind == "exact_count":
        top = COUNTED[spec.period if spec.period != "FT" else spec.subject]
        return (*(str(n) for n in range(top)), *(f"{n}+" for n in range(2, top + 1)))
    if spec.kind == "count_band":
        return (*(f"{a}-{b}" for a in range(5) for b in range(a + 1, 7)), *(f"{n}+" for n in range(2, 8)))
    if spec.kind == "winning_margin":
        return (*(f"{t} by {n}" for t in ("1", "2") for n in ("1", "2", "3", "4+")), "Score Draw", "No goal")
    return ("Home", "Away") if spec.kind in score_events.NOT_EXCLUSIVE else ("Yes",)


def lines_of(spec: BetSpec) -> tuple[Decimal, ...]:
    return tuple(Decimal(x) for x in ("1.5", "2.5", "3.5", "4.5")) if spec.kind in score_events.LINED else (Decimal(0),)


DOUBLE: Final = {s: coherence.DOUBLE_CHANCE[s] for s in coherence.DC_SELECTIONS}
COUNTS: Final[Mapping[str, str]] = {"corners_ft": "CORNERS", "cards_lines_ft": "CARDS", "yellow_ft": "YELLOW", "shots_ft": "SHOTS",
                                    "shots_on_target_ft": "SOT", "fouls_ft": "FOULS"}


# -- a market and its outcomes ----------------------------------------------------------------------------------------------------------------

@dataclass
class Market:
    """What is said of one market in many matches and what happened: a line of a total or a handicap on its own (``lines``), or outcomes
    that exclude each other. ``y`` is 1 or 0, and nan where the stake is given back."""

    unit: str
    ago: Array
    """Days between the match and the end of the window."""
    p: dict[Any, Array]
    y: dict[Any, Array]
    lines: bool

    def corrected(self, shapes: Mapping[Any, tuple[float, float]], keep: NDArray[np.bool_]) -> dict[Any, Array]:
        out = {k: shaped(p[keep], *shapes[k]) for k, p in self.p.items()}
        if not self.lines and len(out) > 1:
            total = np.sum(list(out.values()), axis=0)
            out = {k: q / total for k, q in out.items()}
        return out

    def loss(self, q: Mapping[Any, Array], keep: NDArray[np.bool_]) -> Array:
        """The log loss of each match: the mean over the lines, or the one of the outcome that happened."""
        if self.lines or len(self.p) == 1:
            each = [log_loss(q[k], self.y[k][keep]) for k in self.p]
            return np.nanmean(np.vstack(each), axis=0)
        return cast(Array, -np.sum([self.y[k][keep] * np.log(clipped(q[k])) for k in self.p], axis=0))


def clipped(p: Array) -> Array:
    return np.clip(p, rl.CLIP, 1 - rl.CLIP)


def logit(p: Array) -> Array:
    x = clipped(p)
    return cast(Array, np.log(x / (1 - x)))


def shaped(p: Array, a: float, b: float) -> Array:
    return p if (a, b) == (0.0, 1.0) else cast(Array, 1 / (1 + np.exp(-(a + b * logit(p)))))


def log_loss(p: Array, y: Array) -> Array:
    x = clipped(p)
    return -(y * np.log(x) + (1 - y) * np.log(1 - x))


def fit_shape(p: Array, y: Array) -> tuple[float, float]:
    """The logistic regression of what happened on the logit of what was said, held to (0, 1) by ``RIDGE`` (Newton's steps)."""
    known = ~np.isnan(y)
    x, y = logit(p[known]), y[known]
    a, b = 0.0, 1.0
    for _ in range(50):
        q = 1 / (1 + np.exp(-(a + b * x)))
        w = q * (1 - q)
        ga, gb = float((q - y).sum()) + RIDGE * a, float(((q - y) * x).sum()) + RIDGE * (b - 1)
        haa, hab, hbb = float(w.sum()) + RIDGE, float((w * x).sum()), float((w * x * x).sum()) + RIDGE
        det = haa * hbb - hab * hab
        da, db = (hbb * ga - hab * gb) / det, (haa * gb - hab * ga) / det
        a, b = a - da, b - db
        if abs(da) + abs(db) < 1e-10:
            break
    return a, b


# -- the numbers of a line --------------------------------------------------------------------------------------------------------------------

def by_bands(p: Array, y: Array) -> float:
    """The mean distance by tenths of probability, each weighing its matches."""
    which = np.clip((p * BANDS).astype(int), 0, BANDS - 1)
    far = matches = 0.0
    for k in range(BANDS):
        m = which == k
        n = int(m.sum())
        if n >= MIN_BAND:
            far += n * abs(float(p[m].mean()) - float(y[m].mean()))
            matches += n
    return far / matches if matches else 0.0


NORMAL: Final = 30.0
"""The times something rare is expected to happen from which its error of chance is the normal curve's; under it, Poisson's."""


def _further_than_chance(said: float, came: float, n: int, spread: float) -> bool:
    """Whether what happened at an end is as far from what was said as chance takes it once in a hundred, on either side."""
    rare, seen = (said * n, came * n) if said < 0.5 else ((1.0 - said) * n, (1.0 - came) * n)
    if rare >= NORMAL:
        return abs(said - came) > float(norm.isf(rl.TAIL_LIMITS["chance"] / 2)) * spread / n
    k = round(seen)
    return 2 * min(float(poisson.sf(k - 1, rare)), float(poisson.cdf(k, rare))) < rl.TAIL_LIMITS["chance"]


def ends_of(p: Array, y: Array) -> dict[str, list[float | int | bool]]:
    """The tenth of the matches where the most is said and the one where the least is, among the ones the page says (1 % - 99 %): how many, what was said, what happened and whether that is
    further than chance gives. Empty with too few matches."""
    told = (p >= 0.01) & (p < 0.99)
    p, y = p[told], y[told]
    n = int(p.size * rl.TAIL_LIMITS["tenth"])
    if n < rl.TAIL_LIMITS["matches"]:
        return {}
    order = np.argsort(p, kind="stable")
    out: dict[str, list[float | int | bool]] = {}
    for end, which in (("high", order[-n:]), ("low", order[:n])):
        said, came = float(p[which].mean()), float(y[which].mean())
        spread = math.sqrt(max(float((p[which] * (1.0 - p[which])).sum()), 0.0))
        out[end] = [n, round(said, 4), round(came, 4), _further_than_chance(said, came, n, spread)]
    return out


def tails(p: Array, y: Array, ago: Array) -> dict[str, dict[str, list[float | int | bool]]] | None:
    """The two ends of an outcome, over all its matches and over the most recent half of them; None with too few."""
    whole = ends_of(p, y)
    if not whole:
        return None
    late = ago <= float(np.median(ago))
    return {"all": whole, "recent": ends_of(p[late], y[late])}


def numbers(p: Array, y: Array, ago: Array) -> dict[str, Any]:
    known = ~np.isnan(y)
    p, y, ago = p[known], y[known], ago[known]
    late = ago < RECENT_DAYS
    return {"matches": int(p.size), "said": round(float(p.mean()), 4), "happened": round(float(y.mean()), 4),
            "recent_matches": int(late.sum()), "recent": round(float(p[late].mean() - y[late].mean()), 4) if late.any() else None,
            "bands": round(by_bands(p, y), 4), "tails": tails(p, y, ago)}


class AtTheEnds:
    """What happened to the figures said under half a point and over 99.5, market by market (IA-597): how many were said, what they add up to and how
    many came in, in the bands of ``rl.ENDS`` and match by match - several lines of one match come in together, and the error of chance has to know it.
    What is said over 99.5 is counted as the same said of the other side."""

    def __init__(self) -> None:
        self.of: dict[str, tuple[Array, Array, Array]] = {}

    def add(self, unit: str, p: Array, y: Array) -> None:
        """One outcome of a market over its matches, or several of them (one column each)."""
        p, y = p.reshape(len(p), -1), y.reshape(len(y), -1)
        said, came = np.concatenate([p, 1 - p], axis=1), np.concatenate([y, 1 - y], axis=1)
        figures, told, hits = self.of.setdefault(unit, (np.zeros((len(p), 2)), np.zeros((len(p), 2)), np.zeros((len(p), 2))))
        if len(p) != len(figures):
            raise SystemExit(f"{unit} was read on {len(figures)} matches and on {len(p)}")
        for band, (low, high) in enumerate(zip((0.0, *rl.ENDS), rl.ENDS, strict=False)):
            here = (said >= low) & (said < high) & ~np.isnan(came)
            figures[:, band] += here.sum(axis=1)
            told[:, band] += np.where(here, said, 0.0).sum(axis=1)
            hits[:, band] += np.where(here, came, 0.0).sum(axis=1)

    def body(self) -> dict[str, dict[str, Any]]:
        """As the file keeps them; a market that was never at an end is not in it."""
        out = {}
        for unit, (figures, told, hits) in sorted(self.of.items()):
            n = figures.sum(axis=0)
            if n.sum():
                out[unit] = {"matches": len(figures), "bands": [
                    {"figures": int(n[b]), "said": round(float(told[:, b].sum() / max(n[b], 1)), 5), "happened": round(float(hits[:, b].sum() / max(n[b], 1)), 5),
                     "error": round(math.sqrt(float((hits[:, b] ** 2).sum()) + 1) / max(float(n[b]), 1.0), 5)} for b in range(2)]}
        return out


ENDS_SEEN: AtTheEnds | None = None
"""Where ``Judged.row`` leaves the figures at an end while ``measure`` grades what production states; None in every other reading."""


@contextmanager
def _nothing_at_the_ends() -> Iterator[None]:
    """A reading that is not what production states before a match (the halves with the final score known) leaves nothing there."""
    global ENDS_SEEN
    kept, ENDS_SEEN = ENDS_SEEN, None
    try:
        yield
    finally:
        ENDS_SEEN = kept


@dataclass
class Judged:
    """A market after its shape was tried: the matches it is judged on, and what is said of them."""

    market: Market
    keep: NDArray[np.bool_]
    q: dict[Any, Array]
    shapes: dict[Any, tuple[float, float]] | None
    gain: float = 0.0
    error: float = 0.0

    def row(self, line: float, selections: Mapping[str, tuple[Array, Array]], shapes: Mapping[str, tuple[float, float]] | None = None,
            unit: str | None = None) -> dict[str, Any]:
        """One line of the file: ``selections`` are what is said and what happened, over every match of ``keep``."""
        ago = self.market.ago[self.keep]
        found = {}
        for s, (q, y) in selections.items():
            a, b = (shapes or {}).get(s, (0.0, 1.0))
            found[s] = {"a": round(a, 5), "b": round(b, 5), **numbers(q, y, ago)}
            if ENDS_SEEN is not None:
                ENDS_SEEN.add(unit or self.market.unit, q, y)
        return {"unit": unit or self.market.unit, "line": round(float(line), 2), "passes": all(rl.passes(m) for m in found.values()),
                "selections": found}


def judge(m: Market, *, shape: bool = True) -> Judged:
    every = np.ones(m.ago.size, dtype=bool)
    as_is = Judged(m, every, dict(m.p), None)
    late = m.ago < SHAPE_DAYS
    if not shape or (~late).sum() < MIN_TRAIN or not late.any():
        return as_is
    q = {k: p.copy() for k, p in m.p.items()}
    for before in range(SHAPE_DAYS, 0, -BLOCK_DAYS):
        block, known = (m.ago < before) & (m.ago >= before - BLOCK_DAYS), m.ago >= before
        if block.any() and known.sum() >= MIN_TRAIN:
            for k, v in m.corrected({k: fit_shape(p[known], m.y[k][known]) for k, p in m.p.items()}, block).items():
                q[k][block] = v
    q = {k: v[late] for k, v in q.items()}
    old = {k: p[late] for k, p in m.p.items()}
    better = m.loss(old, late) - m.loss(q, late)
    gain, error = float(np.nanmean(better)), float(np.nanstd(better) / math.sqrt(better.size))
    known_late = {k: ~np.isnan(m.y[k][late]) for k in m.p}
    miss = [np.mean([by_bands(v[k][known_late[k]], m.y[k][late][known_late[k]]) for k in m.p]) for v in (old, q)]
    if (gain <= Z * error or miss[1] >= miss[0]) and not (gain > -Z * error and _puts_the_ends_right(m, q, late)):
        as_is.gain, as_is.error = gain, error
        return as_is
    return Judged(m, late, q, {k: fit_shape(p, m.y[k]) for k, p in m.p.items()}, gain, error)


def _puts_the_ends_right(m: Market, q: Mapping[Any, Array], late: NDArray[np.bool_]) -> bool:
    """Whether an end of the market does not hold as it is and all of them do once corrected, with nothing that passed left outside its limits (IA-683)."""
    was = {k: numbers(p, m.y[k], m.ago) for k, p in m.p.items()}
    if all(rl.tails_hold(x) for x in was.values()):
        return False
    now = {k: numbers(v, m.y[k][late], m.ago[late]) for k, v in q.items()}
    return all(rl.tails_hold(x) for x in now.values()) and all(rl.passes(now[k]) for k, x in was.items() if rl.passes({**x, "tails": None}))


# -- the rows a market gives ------------------------------------------------------------------------------------------------------------------

def rows_of_lines(j: Judged, count: Array, *, sign: int = 1, name: str = "Over") -> list[dict[str, Any]]:
    """Every half line of a ladder as it is judged, and every whole line between two of them read off its neighbours. ``count`` is what the
    match gave (goals, corners, or the difference of goals: then a line of the file is the home side's, ``sign`` -1)."""
    out, seen = [], count[j.keep]
    lines = sorted(j.market.p)
    for x in lines:
        out.append(j.row(sign * x + 0.0, {name: (j.q[x], j.market.y[x][j.keep])}, None if j.shapes is None else {name: j.shapes[x]}))
        if x + 1 in j.market.p:
            above, below = j.q[x + 1], j.q[x]
            y = np.where(seen == x + 0.5, np.nan, (seen > x + 0.5).astype(float))
            out.append(j.row(sign * (x + 0.5) + 0.0, {name: (above / np.maximum(1 - (below - above), rl.CLIP), y)}))
    return out


def rows_of_outcomes(j: Judged) -> list[dict[str, Any]]:
    return [j.row(0.0, {k: (j.q[k], j.market.y[k][j.keep]) for k in j.market.p}, j.shapes)]


def rows_of_a_result(j: Judged, *, double: str, no_draw: str | None) -> list[dict[str, Any]]:
    """What is made of the three outcomes of a result: the double chance and draw no bet."""
    q, y = j.q, {k: v[j.keep] for k, v in j.market.y.items()}
    out = [j.row(0.0, {s: (q[a] + q[b], y[a] + y[b]) for s, (a, b) in DOUBLE.items()}, unit=double)]
    if no_draw is not None:
        settled = np.where(y["Draw"] == 1, np.nan, y["Home"])
        out.append(j.row(0.0, {"Home": (q["Home"] / np.maximum(1 - q["Draw"], rl.CLIP), settled)}, unit=no_draw))
    return out


def past(pmf: Array, line: float) -> Array:
    return pmf[:, math.floor(line) + 1:].sum(axis=1)


def outcome(p: Mapping[str, Array], winner: Array) -> tuple[dict[Any, Array], dict[Any, Array]]:
    """The three outcomes of a result from the sign of the difference."""
    signs = {"Home": 1, "Draw": 0, "Away": -1}
    return dict(p), {k: (winner == signs[k]).astype(float) for k in p}


def ladder(unit: str, ago: Array, pmf: Array, count: Array, lines: Iterable[float]) -> Market:
    ln = [float(x) for x in lines]
    return Market(unit, ago, {x: past(pmf, x) for x in ln}, {x: (count > x).astype(float) for x in ln}, True)


# -- the counts: corners, cards, shots --------------------------------------------------------------------------------------------------------

def with_leagues(rows: Sequence[evaluate.Row], window: variants.Window) -> list[evaluate.Row]:
    """The rows with the level of their competition in, as each block would have stated it (``leagues_at``)."""
    known: dict[datetime, Mapping[int, float]] = {}
    out = []
    for r in rows:
        at = variants.block_start(r.kickoff_at, window)
        if at not in known:
            known[at] = {c: x.factor for c, x in leagues_at(rows, block=at).items()}
        k = known[at].get(r.competition_id, 1.0)
        out.append(replace(r, mu_home=r.mu_home * k, mu_away=r.mu_away * k))
    return out


def with_meetings(rows: Sequence[evaluate.Row], excess: Mapping[str, float], slope: float) -> list[evaluate.Row]:
    """The rows with what the past meetings of the two teams say of their total (``pairs.Meetings.factor``)."""
    out = []
    for r in rows:
        total = r.mu_home + r.mu_away
        k = min(max((total + slope * excess.get(str(r.fixture_id), 0.0)) / total, pairs.LIMITS[0]), pairs.LIMITS[1])
        out.append(replace(r, mu_home=r.mu_home * k, mu_away=r.mu_away * k))
    return out


def with_the_match(rows: Sequence[evaluate.Row], factors: Mapping[str, Sequence[float]]) -> list[evaluate.Row]:
    """The rows with what the match itself says of the count in (``fbi.familylevel.cross``), as ``scripts.ia_family_cross`` left it."""
    out = []
    for r in rows:
        home, away = factors.get(str(r.fixture_id), (1.0, 1.0))
        out.append(replace(r, mu_home=r.mu_home * home, mu_away=r.mu_away * away))
    return out


@dataclass
class Walk:
    """The walk-forward of a count with the level of the week on: what each match was said to give before it was played. ``levelled`` are the
    rows before the level of the competition goes in, which is what production measures the dispersion on."""

    measure: str
    rows: list[evaluate.Row]
    window: variants.Window
    levelled: list[evaluate.Row]
    crossed: frozenset[int] = frozenset()
    """The matches stated with what the match itself says of the count (IA-582)."""
    left: tuple[float, float, float] = (1.0, 1.0, 1.0)
    """What is left of the dispersion of each side and of the total in those."""

    def inside(self, r: evaluate.Row) -> bool:
        return self.window.start <= r.kickoff_at < self.window.end

    def ago(self, r: evaluate.Row) -> float:
        return (self.window.end - r.kickoff_at) / timedelta(days=1)

    @classmethod
    def read(cls, path: Path, *, with_pairs: bool = True, with_cross: bool = True) -> Walk:
        """The walk of a count as production states it. ``with_pairs``: the count of a measure the past meetings of the two teams move (IA-580) with what
        ``scripts.ia_family_pairs`` left beside it; ``with_cross``: one the match itself moves (IA-582) with what ``scripts.ia_family_cross`` left. Both have
        to be there."""
        kept = pickle.loads(path.read_bytes())  # written by ``walk`` below, on this computer
        window, measure = kept["window"], kept["measure"]
        rows, _ = variants.corrected(kept["rows"], variants.Variant(f"{variants.RECENT_LEVEL}:{LEVEL_DAYS}", LEVEL_DAYS), window)
        stated = with_leagues(rows, window) if measure in league.COUNTS else rows
        if with_pairs and measure in pairs.SLOPE:
            stated = with_meetings(stated, json.loads(path.with_name(f"pairs_{measure}.json").read_text(encoding="utf-8")), pairs.SLOPE[measure])
        if not with_cross or measure not in cross.OTHER:
            return cls(measure, stated, window, rows)
        said = json.loads(path.with_name(f"cross_{measure}.json").read_text(encoding="utf-8"))
        home, away, total = said["spread"]
        return cls(measure, with_the_match(stated, said["factors"]), window, rows, frozenset(int(f) for f in said["factors"]), (home, away, total))


def spec_of(measure: str) -> forecast.Spec:
    return next(s for s in (*forecast.SPECS, *own.SPECS) if measure in s.measures)


def dispersed(w: Walk) -> list[tuple[evaluate.Row, Any]]:
    """Each match with the dispersion known before its block; one whose block has none is left out."""
    spec = spec_of(w.measure)
    known: dict[datetime, Any] = {}
    out = []
    for r in w.rows:
        if not w.inside(r):
            continue
        at = variants.block_start(r.kickoff_at, w.window)
        if spec.over_dispersed and at not in known:
            known[at] = variants.spread_at(w.levelled, at=at, days=forecast.DISPERSION_DAYS, minimum=forecast.MIN_DISPERSION_MATCHES)
        spread = known.get(at)
        if spec.over_dispersed and spread is None:
            continue
        d = spread.dispersion if spread is not None else NO_DISPERSION
        out.append((r, Dispersion(d.home * w.left[0], d.away * w.left[1], d.total * w.left[2]) if r.fixture_id in w.crossed else d))
    return out


def _padded(pmf: Array, size: int) -> Array:
    return np.pad(pmf, (0, max(0, size - pmf.size)))[:size]


def count_rows(w: Walk, lines: Mapping[str, Sequence[float]], learnt: dict[str, Together] | None = None) -> list[dict[str, Any]]:
    """The total, each side's and who takes more, of one count of the match; how much its two sides go together is left in ``learnt``."""
    prefix = COUNTS[w.measure]
    said = [(r, prediction(r.mu_home, r.mu_away, d)) for r, d in dispersed(w)]
    home, away = (np.array([_padded(getattr(p, f), CELLS) for _, p in said]) for f in ("pmf_home", "pmf_away"))
    total = np.array([_padded(p.pmf_total, 2 * CELLS) for _, p in said])
    yh, ya = np.array([float(r.y_home) for r, _ in said]), np.array([float(r.y_away) for r, _ in said])
    ago = np.array([w.ago(r) for r, _ in said])
    out: list[dict[str, Any]] = []
    for side, pmf, seen in (("", total, yh + ya), ("_HOME", home, yh), ("_AWAY", away, ya)):
        out += rows_of_lines(judge(ladder(f"{prefix}_OU{side}", ago, pmf, seen, lines["total" if not side else "side"])), seen)
    if f"{prefix}_1X2" in service.COUNT_RESULTS:
        difference = Difference(home, away, yh - ya, ago)
        t = difference.learn()
        out += rows_of_a_difference(prefix, difference, t)
        if learnt is not None:
            learnt[prefix] = t
    else:
        win, draw = (home[:, 1:] * np.cumsum(away, axis=1)[:, :-1]).sum(1), (home * away).sum(1)
        j = judge(Market(f"{prefix}_1X2", ago, *outcome({"Home": win, "Draw": draw, "Away": 1 - win - draw}, np.sign(yh - ya)), False))
        out += rows_of_outcomes(j) + rows_of_a_result(j, double=f"{prefix}_DC", no_draw=None)
    if prefix == "CORNERS":  # the only count our houses ask odd or even of, and price exactly
        out += rows_of_outcomes(judge(Market(f"{prefix}_OE", ago, {"Odd": total[:, 1::2].sum(1)}, {"Odd": ((yh + ya) % 2 == 1).astype(float)}, False), shape=False))
        out += _exactly(prefix, judge(ladder(f"{prefix}_OU", ago, total, yh + ya, lines["total"])), yh + ya)
    return out


DIFFERENCES: Final[Mapping[str, tuple[int, int]]] = {"CORNERS": (8, 6), "CARDS": (4, 3)}
"""How far from nought the handicaps of corners and of cards are judged: the Asian one (its half lines) and the European one."""


Pair = tuple[float, float]
"""How much the counts of the two sides go together, and how much likelier than that makes it both end with the same count (``count_difference.told``)."""


@dataclass(frozen=True, slots=True)
class Together:
    """The two numbers of a count, learnt from every match, and from the earlier and the later part of them, which is what the other part is judged
    with."""

    every: Pair
    halves: tuple[Pair, Pair]
    gain: float
    error: float

    def of(self, late: NDArray[np.bool_]) -> tuple[Array, Array]:
        return np.where(late, self.halves[0][0], self.halves[1][0]), np.where(late, self.halves[0][1], self.halves[1][1])


class Difference:
    """The difference between the counts of the two sides of many matches."""

    def __init__(self, home: Array, away: Array, margin: Array, ago: Array) -> None:
        self.apart, self.more = count_difference.apart_and_together(home, away)
        self.seen, self.ago = margin, ago
        self.late = self.ago <= float(np.median(self.ago))
        self.level = self.apart.shape[1] // 2

    def said(self, together: float | Array, level: float | Array) -> Array:
        """What is said of every difference, one match per row."""
        return count_difference.told(self.apart, self.more, together, level)

    def own(self, together: float | Array, level: float | Array) -> Array:
        """What is said of the difference each match ended with."""
        return self.said(together, level)[np.arange(self.seen.size), self.seen.astype(int) + self.level]

    def fit(self, keep: NDArray[np.bool_]) -> Pair:
        """The two numbers at which the differences of the matches of ``keep`` are the likeliest."""
        def loss(x: Array) -> float:
            return -float(np.log(clipped(self.own(float(np.clip(x[0], -1.0, 1.0)), float(x[1]))[keep])).mean())

        found = minimize(loss, np.zeros(2), method="Nelder-Mead", options={"xatol": 1e-3, "fatol": 1e-8, "maxiter": 200})
        return round(float(np.clip(found.x[0], -1.0, 1.0)), 3), round(float(found.x[1]), 3)

    def learn(self) -> Together:
        halves = (self.fit(~self.late), self.fit(self.late))
        found = Together(self.fit(np.ones(self.seen.size, dtype=bool)), halves, 0.0, 0.0)
        better = np.log(clipped(self.own(*found.of(self.late)))) - np.log(clipped(self.own(0.0, 0.0)))
        return replace(found, gain=float(better.mean()), error=float(better.std() / math.sqrt(better.size)))


def rows_of_a_difference(prefix: str, difference: Difference, together: Together) -> list[dict[str, Any]]:
    """Who takes more of a count and, of the corners and the cards, its handicaps: each part of the matches judged with what the other part taught."""
    print(f"{prefix}: the two sides go together {together.every[0]:+.3f} and the same count of both {together.every[1]:+.3f}, from each part {together.halves}: "
          f"{1000 * together.gain:+.2f} thousandths a match, error {1000 * together.error:.2f}", file=sys.stderr)
    seen, ago, said = difference.seen, difference.ago, difference.said(*together.of(difference.late))
    who = judge(Market(f"{prefix}_1X2", ago, *outcome(dict(zip(RESULTS, count_difference.result(said), strict=True)), np.sign(seen)), False), shape=False)
    out = rows_of_outcomes(who) + rows_of_a_result(who, double=f"{prefix}_DC", no_draw=None)
    if f"{prefix}_AH" not in service.COUNT_MARGINS:
        return out
    asian, european = DIFFERENCES[prefix]
    left = np.cumsum(said[:, ::-1], axis=1)[:, ::-1]
    over = {d - difference.level - 0.5: left[:, d] for d in range(left.shape[1])}
    half = [x + 0.5 for x in range(-asian - 1, asian + 1)]
    m = Market(f"{prefix}_AH", ago, {x: over[x] for x in half}, {x: (seen > x).astype(float) for x in half}, True)
    return (out + rows_of_lines(judge(m, shape=False), seen, sign=-1, name="Home")
            + _european(f"{prefix}_EH", over, seen, ago, [x for x in range(-european, european + 1) if x]))


def _exactly(prefix: str, j: Judged, count: Array) -> list[dict[str, Any]]:
    """Over, exactly and under a whole line, off the half lines beside it as they are said."""
    seen, out = count[j.keep], []
    for x in sorted(j.q):
        if x + 1 in j.q:
            above, below = j.q[x + 1], j.q[x]
            sides = {"Over": (above, seen > x + 0.5), "Exactly": (below - above, seen == x + 0.5), "Under": (1 - below, seen < x + 0.5)}
            out.append(j.row(x + 0.5, {k: (p, y.astype(float)) for k, (p, y) in sides.items()}, unit=f"{prefix}_OXU"))
    return out


HALF_SPANS: Final = {**HALF_LADDERS, "CORNERS": {"1H": ((1, 9), (0, 5)), "2H": ((1, 9), (0, 5))}}
"""The half lines each count of a half is judged at, of the total and of a side's: the ones the owner's sheet states and, of the corners, one more."""


def count_half_rows(w: Walk, halves: Mapping[int, tuple[int, int, int, int]]) -> list[dict[str, Any]]:
    """The corners or the shots of each half: the match's count thinned by the share of a half (``half_counts``), on the matches that have both
    halves (home and away of the first, home and away of the second)."""
    said = [(r, d) for r, d in dispersed(w) if r.fixture_id in halves]
    ago = np.array([w.ago(r) for r, _ in said])
    out: list[dict[str, Any]] = []
    for i, period in enumerate(half_counts.HALVES):
        seen = np.array([[halves[r.fixture_id][2 * i], halves[r.fixture_id][2 * i + 1]] for r, _ in said], dtype=float)
        for side, means, spread, count in (
                ("", [r.mu_home + r.mu_away for r, _ in said], [d.total for _, d in said], seen.sum(1)),
                ("_HOME", [r.mu_home for r, _ in said], [d.home for _, d in said], seen[:, 0]),
                ("_AWAY", [r.mu_away for r, _ in said], [d.away for _, d in said], seen[:, 1])):
            half = half_counts.UNITS[f"{COUNTS[w.measure]}_OU{side}_{period}"]
            pmf = np.array([normalised(nb_pmf(half.share * m, phi, CELLS)) for m, phi in zip(means, spread, strict=True)])
            first, last = HALF_SPANS[half.count][period][bool(side)]
            out += rows_of_lines(judge(ladder(half.unit, ago, pmf, count, np.arange(first + 0.5, last + 1))), count)
    return out


# -- the goals of the whole match ----------------------------------------------------------------------------------------------------------------

STATED: Final = tuple((m, s, line) for m, selections, line in service.SAID for s in selections)
"""The figures of a calibrated forecast its goals are read off."""


def _nearest(figures: Mapping[str, float]) -> tuple[float, float, float] | None:
    """The parameters of the matrix nearest to one calibrated forecast."""
    found = sm.nearest({(m, s, line): figures[f"{m}|{s}"] for m, s, line in STATED}, markets=service.SAID)
    return None if found is None or found.params.rho is None else (found.params.lam_home, found.params.lam_away, found.params.rho)


SIDES: Final = {"OU": "total", "OU_HOME": "home", "OU_AWAY": "away", "AH": "margin"}
"""The ladders of the goals, and where the product keeps each."""
PERIODS: Final = ("FT", *service.HALVES)
GOAL_LINES: Final[Mapping[str, Mapping[str, tuple[Decimal, ...]]]] = {
    "FT": {k: service.MARGIN_LINES if k == "AH" else service.TOTAL_LINES for k in SIDES},
    **{h: {"OU": service.TOTAL_LINES[:6], "OU_HOME": service.TOTAL_LINES[:5], "OU_AWAY": service.TOTAL_LINES[:5],
           "AH": tuple(x for x in service.MARGIN_LINES if abs(x) < 5)} for h in service.HALVES}}
"""The half lines each ladder is judged at: those of a half stop where nothing is left to say."""
AT: Final = datetime(2026, 1, 1, tzinfo=UTC)
"""Any time: what is said here is not dated."""
HALF_TIME_FULL_TIME: Final = tuple(f"{a}/{b}" for a in RESULTS for b in RESULTS)
BUSIER: Final = ("1st Half", "Draw", "2nd Half")


Said = Mapping[str, Sequence[float]]
"""What is said of one match: unit -> its lines (``GOAL_LINES``) or its outcomes."""


def _read(w: service.WholeMatch) -> Said:
    """What the product reads of the goals of a match and of its halves off one distribution."""
    out: dict[str, list[float]] = {}
    for period in PERIODS:
        goals, end = w.part(period), "" if period == "FT" else f"_{period}"
        for unit, side in SIDES.items():
            out[unit + end] = [getattr(goals, side).over[x] for x in GOAL_LINES[period][unit]]
        out["1X2" + end] = [goals.result.home, goals.result.draw, goals.result.away]
        out["BTTS" + end], out["OE" + end] = [goals.both_score("Yes") or 0.0], [goals.parity("Odd") or 0.0]
        out["CS" + end] = [goals.exactly(s) or 0.0 for s in SCORES[period]]
    for side in ("HOME", "AWAY"):
        out[f"OE_{side}"] = [w.goals.parity("Odd", side) or 0.0]
    for unit, spec in service.EVENTS.items():
        both = spec.kind in score_events.ON_BOTH_HALVES
        goals = w.goals if both else w.part(spec.period)
        out[unit] = [w.in_both_halves(spec, s) if both else goals.comes_in(spec, s, line) for line in lines_of(spec) for s in asked(spec)]
    halves = w.half_time_full_time()
    out["HTFT"] = [halves[k] for k in HALF_TIME_FULL_TIME]
    for side in ("", "HOME", "AWAY"):
        busier = w.busier_half(side)
        out["HSH" + (f"_{side}" if side else "")] = [busier[k] for k in BUSIER]
    return out


EVERY_SCORE: Final = "every score of "
"""What the distribution over the scores of a period is kept under, beside the ones that are measured one by one."""


def _whole(asked: tuple[Mapping[str, float], tuple[float, float], sm.Split]) -> Said | None:
    """What is said of a match with this calibrated forecast."""
    figures, home_by, split = asked
    w = service.whole_match({(m, s, rl.line_of(line)): (figures[f"{m}|{s}"], AT) for m, s, line in STATED}, home_by=home_by, split=split)
    return None if w is None else {**_read(w), **{EVERY_SCORE + period: w.part(period).score.p.ravel().tolist() for period in PERIODS}}


def _known(home: int, away: int, split: sm.Split) -> Said:
    """What is said of the halves of a match whose final score is known: only how its goals fall in them is left to say."""
    size = max(home, away, 1) + 1
    p = np.zeros((size, size))
    p[home, away] = 1.0
    return _read(service.WholeMatch(service.Goals.of(sm.from_array(p)), split, AT))


class Scores:
    """The distributions of the score of many matches at once, each saying its own calibrated forecast: ``score_matrix.stating`` for all of them
    (a test holds the two equal), to fit what the matches played say of the home side's wins."""

    ROUNDS = 80

    def __init__(self, matrices: Array, figures: Sequence[Mapping[str, float]], home: Array, away: Array) -> None:
        self.n, size, _ = matrices.shape
        i, j = np.indices((size, size))
        self.two, self.more = (i - j == 2).ravel(), (i - j > 2).ravel()
        self.group = (np.sign(j - i) + 1 + 3 * (i + j < 3) + 6 * ((i == 0) | (j == 0))).ravel()
        self.member = np.zeros((size * size, 12))
        self.member[np.arange(size * size), self.group] = 1.0
        self.flat = matrices.reshape(self.n, -1)
        cell = np.arange(12)
        self.parts = [{"1X2": (cell % 3, 3), "OU": (cell // 3 % 2, 2)}[m] for m, _, _ in service.SAID]
        self.targets = [np.array([[f[f"{m}|{s}"] for s in selections] for f in figures]) for m, selections, _ in service.SAID]
        self.targets = [t / t.sum(axis=1, keepdims=True) for t in self.targets]
        self.seen = np.minimum(home, size - 1).astype(int) * size + np.minimum(away, size - 1).astype(int)

    def said(self, home_by: tuple[float, float]) -> Array:
        """What is said of each match's own score."""
        p = self.flat * np.exp(home_by[0] * self.two + home_by[1] * self.more)
        mass = p @ self.member
        now = mass.copy()
        for _ in range(self.ROUNDS):
            for (of, k), target in zip(self.parts, self.targets, strict=True):
                have = np.stack([now[:, of == c].sum(axis=1) for c in range(k)], axis=1)
                now = now * (target / np.maximum(have, 1e-300))[:, of]
        row = np.arange(self.n)
        cell = self.group[self.seen]
        return cast(Array, p[row, self.seen] * now[row, cell] / np.maximum(mass[row, cell], 1e-300))

    def fit(self, keep: NDArray[np.bool_]) -> tuple[float, float]:
        """The two numbers at which the scores of the matches of ``keep`` are the likeliest, held to «as the matrix says» by what one unit of
        the log scale is worth: with thousands of matches that is nothing, with a few it keeps them near nought."""
        def loss(x: Array) -> float:
            said = np.log(clipped(self.said((float(x[0]), float(x[1])))[keep]))
            return float((0.5 * float((x ** 2).sum()) - said.sum()) / said.size)

        found = minimize(loss, np.zeros(2), method="Nelder-Mead", options={"xatol": 1e-3, "fatol": 1e-7, "maxiter": 200})
        return round(float(found.x[0]), 3), round(float(found.x[1]), 3)


@dataclass(frozen=True, slots=True)
class HomeWins:
    """What was learnt of the home side's wins: from every match, and from the earlier and the later part of them, which is what the other part
    is judged with."""

    every: tuple[float, float]
    halves: tuple[tuple[float, float], tuple[float, float]]
    gain: float
    error: float

    def of(self, late: bool) -> tuple[float, float]:
        return self.halves[0] if late else self.halves[1]


def home_wins(scores: Scores, late: NDArray[np.bool_]) -> HomeWins:
    halves = (scores.fit(~late), scores.fit(late))
    judged = np.where(late, scores.said(halves[0]), scores.said(halves[1]))
    better = np.log(clipped(judged)) - np.log(clipped(scores.said((0.0, 0.0))))
    return HomeWins(scores.fit(np.ones(scores.n, dtype=bool)), halves, float(better.mean()), float(better.std() / math.sqrt(scores.n)))


SPLIT_RIDGE: Final = 100.0
"""What holds the halves to «each goal on its own» when there is little to learn from: nothing beside a few thousand matches."""


def fall(first: Mapping[int, Match], second: Mapping[int, Match], *, before: datetime | None = None) -> sm.Split:
    """How the goals of a match fall in its halves (``score_matrix.Split``), over every match with its half-time score: the six numbers at which the
    half times are the likeliest, given how each match ended. Each of them multiplies something that is counted (``ways``), so the likeliest are
    the ones that say each count as often as it was seen, and there is one such set."""
    seen: dict[tuple[int, int], Array] = {}
    for f, one in first.items():
        if f in second and (before is None or one.kickoff_at < before):
            end = (int(one.home + second[f].home), int(one.away + second[f].away))
            seen.setdefault(end, np.zeros((end[0] + 1, end[1] + 1)))[int(one.home), int(one.away)] += 1
    names = [f.name for f in fields(sm.Split)][1:]
    alone = math.log(rl.FIRST_HALF / (1.0 - rl.FIRST_HALF))
    ways: list[tuple[Array, Array, Array]] = []
    for (h, a), times in seen.items():
        i, j = (np.asarray(x) for x in np.indices(times.shape))
        own = np.array([[math.lgamma(h + 1) - math.lgamma(x + 1) - math.lgamma(h - x + 1) + math.lgamma(a + 1) - math.lgamma(y + 1) - math.lgamma(a - y + 1)
                         for y in range(a + 1)] for x in range(h + 1)])
        counted = sm.at_half_time(i, j, np.full_like(i, h), np.full_like(i, a))
        ways.append((own.ravel(), np.stack([(i + j).astype(float), *(counted[name] for name in names)], axis=-1).reshape(-1, 1 + len(names)), times.ravel()))
    matches = max(sum(float(t.sum()) for _, _, t in ways), 1.0)
    start = np.array([alone, *(0.0 for _ in names)])

    def loss(x: Array) -> tuple[float, Array]:
        out, slope = 0.5 * SPLIT_RIDGE * float(((x - start) ** 2).sum()), SPLIT_RIDGE * (x - start)
        for own, counted, times in ways:
            told = own + counted @ x
            total = float(np.logaddexp.reduce(told))
            out -= float(times @ told) - float(times.sum()) * total
            slope = slope - counted.T @ (times - times.sum() * np.exp(told - total))
        return out / matches, slope / matches

    found = minimize(loss, start, jac=True, method="BFGS", options={"gtol": 1e-8})
    return sm.Split(round(1.0 / (1.0 + math.exp(-float(found.x[0]))), 4), **{name: round(float(x), 4) for name, x in zip(names, found.x[1:], strict=True)})


def goal_rows(path: Path, end: datetime, halves: tuple[Mapping[int, Match], Mapping[int, Match]], *, days: int = 31 * MONTHS,
              workers: int = 2) -> tuple[list[dict[str, Any]], HomeWins]:
    """The goals of the match and of its halves as they are read off the last calibrated forecast before kick-off: totals, each side's,
    handicaps, the result and what is made of it, both teams to score, odd or even, half time / full time and the half with more goals. The home
    side's wins of each part of the matches are told apart with what the other part taught, and the goals fall in the halves as in the matches played
    before the window (``fall``). A row of a half also carries how the goals fall in the halves on its own (``split``): said with the
    final score known, on every match of the ``days`` of the window."""
    kept = [d for d in read_lines(path) if all(f"{m}|{s}" in d["p"] for m, s, _ in STATED) and all(
        f"{m}:CALIBRATED" in d["cal"] and f"{m}:UNCALIBRATED" not in d["cal"] for m, _, _ in service.SAID)]
    since = min(end - timedelta(days=days), min(datetime.fromisoformat(d["k"]) for d in kept))
    split = fall(*halves, before=since)
    with ProcessPoolExecutor(workers) as pool:
        near = list(pool.map(_nearest, [d["p"] for d in kept], chunksize=50))
        use = [(d, n) for d, n in zip(kept, near, strict=True) if n is not None]
        ago = np.array([(end - datetime.fromisoformat(d["k"])) / timedelta(days=1) for d, _ in use])
        yh, ya = np.array([float(d["h"]) for d, _ in use]), np.array([float(d["a"]) for d, _ in use])
        late = ago <= float(np.median(ago))
        wins = home_wins(Scores(np.array([sm.build(sm.Params(*n)).p for _, n in use]), [d["p"] for d, _ in use], yh, ya), late)
        found = list(pool.map(_whole, [(d["p"], wins.of(bool(x)), split) for (d, _), x in zip(use, late, strict=True)], chunksize=50))
    said = [w for w in found if w is not None]
    if len(said) != len(use):
        raise SystemExit("a forecast with a matrix near it has no distribution that says it")
    ids = [int(d["f"]) for d, _ in use]
    known = [i for i, f in enumerate(ids) if f in halves[0] and f in halves[1]]
    played = [f for f in halves[0] if f in halves[1] and since <= halves[0][f].kickoff_at <= end]
    print(f"the goals: {len(kept)} matches with the result and the total calibrated, {len(use)} with a score matrix near them; the home side by two and by "
          f"three or more {wins.every}, from each part {wins.halves}: {1000 * wins.gain:+.2f} thousandths a match, error {1000 * wins.error:.2f}; the "
          f"halves as {split}, seen on their own in {len(played)} matches", file=sys.stderr)
    of_the_match = _rows_of_goals("FT", said, (yh, ya), ago)
    finals = [(halves[0][f].home + halves[1][f].home, halves[0][f].away + halves[1][f].away) for f in played]
    by_score = {k: _known(*k, split) for k in set(finals)}
    once_known = [by_score[k] for k in finals]
    when = np.array([(end - halves[0][f].kickoff_at) / timedelta(days=1) for f in played])
    of_the_halves = _rows_of_halves([said[i] for i in known], _scores_of([ids[i] for i in known], halves), ago[known])
    with _nothing_at_the_ends():
        alone = {(r["unit"], r["line"]): r["selections"] for r in _rows_of_halves(once_known, _scores_of(played, halves), when)}
    for r in of_the_halves:
        for s, m in r["selections"].items():
            m["split"] = {k: v for k, v in alone[(r["unit"], r["line"])][s].items() if k not in ("a", "b", "tails")}
        r["passes"] = all(rl.passes(m) for m in r["selections"].values())
    return of_the_match + of_the_halves, wins


def _scores_of(ids: Sequence[int], halves: tuple[Mapping[int, Match], Mapping[int, Match]]) -> list[tuple[Array, Array]]:
    """The goals of each side in each half, match by match."""
    return [(np.array([float(of[f].home) for f in ids]), np.array([float(of[f].away) for f in ids])) for of in halves]


def _rows_of_goals(period: str, said: Sequence[Said], y: tuple[Array, Array], ago: Array) -> list[dict[str, Any]]:
    """Every market of the goals of the match, or of one half. The result and over 2.5 of the MATCH are the forecast's own figures: they are measured
    where it is calibrated, not here."""
    (h, a), suffix = y, "" if period == "FT" else f"_{period}"
    figures = {k: np.array([w[k + suffix] for w in said]) for k in (*SIDES, "1X2", "BTTS", "OE")}
    out: list[dict[str, Any]] = []
    for unit, seen in (("OU", h + a), ("OU_HOME", h), ("OU_AWAY", a), ("AH", h - a)):
        lines = [float(x) for x in GOAL_LINES[period][unit]]
        m = Market(unit + suffix, ago, {x: figures[unit][:, i] for i, x in enumerate(lines)}, {x: (seen > x).astype(float) for x in lines}, True)
        out += rows_of_lines(judge(m, shape=False), seen, sign=-1 if unit == "AH" else 1, name="Home" if unit == "AH" else "Over")
    j = judge(Market("1X2" + suffix, ago, *outcome({k: figures["1X2"][:, i] for i, k in enumerate(RESULTS)}, np.sign(h - a)), False), shape=False)
    out += rows_of_a_result(j, double="DC" + suffix, no_draw="DNB" + suffix)
    yes_or_no = [("OE", "Odd", (h + a) % 2 == 1), ("BTTS", "Yes", (h > 0) & (a > 0))]
    if period != "FT":
        out += rows_of_outcomes(j)
    for unit, name, hit in yes_or_no:
        out += rows_of_outcomes(judge(Market(unit + suffix, ago, {name: figures[unit][:, 0]}, {name: hit.astype(float)}, False), shape=False))
    for side, seen in (("HOME", h), ("AWAY", a)) if period == "FT" else ():
        out += rows_of_outcomes(judge(Market(f"OE_{side}", ago, {"Odd": np.array([w[f"OE_{side}"][0] for w in said])}, {"Odd": (seen % 2 == 1).astype(float)}, False),
                                      shape=False))
    out += _european("EH" + suffix, {x: figures["AH"][:, i] for i, x in enumerate(map(float, GOAL_LINES[period]["AH"]))}, h - a, ago, EUROPEAN[period])
    out += _exact("CS" + suffix, np.array([w["CS" + suffix] for w in said]), h, a, ago, SCORES[period])
    _the_other_scores(period, said, h, a)
    return out + _conditions(period, said, lambda spec, s, line: score_events.on_one_count(spec.kind, spec.subject, s, line, h, a), ago)


def _conditions(period: str, said: Sequence[Said], happened: Callable[[BetSpec, str, Decimal], Any], ago: Array) -> list[dict[str, Any]]:
    """The bets that are a condition of their own on the goals of ``period`` ("both": of the two halves at once), each outcome on its own."""
    out = []
    for unit, spec in service.EVENTS.items():
        if period != ("both" if spec.kind in score_events.ON_BOTH_HALVES else spec.period):
            continue
        p, names = np.array([w[unit] for w in said]), asked(spec)
        for i, line in enumerate(lines_of(spec)):
            one = {s: (p[:, i * len(names) + k], np.asarray(happened(spec, s, line), dtype=float)) for k, s in enumerate(names)}
            out.append(_one_by_one(unit, float(line), one, ago))
    return out


def _european(unit: str, over: Mapping[float, Array], margin: Array, ago: Array, lines: Iterable[int]) -> list[dict[str, Any]]:
    """The result once the home side is given ``line`` goals, corners or cards: it wins by more than -line, and level is by exactly that. ``over``:
    the chance that the difference passes each half line."""
    out = []
    for line in lines:
        up, down = over[-line + 0.5], over[-line - 0.5]
        j = judge(Market(unit, ago, *outcome({"Home": up, "Draw": down - up, "Away": 1 - down}, np.sign(margin + line)), False), shape=False)
        out.append(j.row(line, {k: (j.q[k], j.market.y[k]) for k in RESULTS}))
    return out


def _one_by_one(unit: str, line: float, one: Mapping[str, tuple[Array, Array]], ago: Array) -> dict[str, Any]:
    """Outcomes that are judged each on its own: the row holds them all, and a reader gets the ones that passed (``rl.OPEN_UNITS``)."""
    j = Judged(Market(unit, ago, {s: p for s, (p, _) in one.items()}, {s: y for s, (_, y) in one.items()}, False), np.ones(ago.size, dtype=bool), {}, None)
    return j.row(line, one)


def _exact(unit: str, cells: Array, h: Array, a: Array, ago: Array, scores: Sequence[str]) -> list[dict[str, Any]]:
    """Every exact score on its own."""
    return [_one_by_one(unit, 0.0, {s: (cells[:, i], ((h == x) & (a == y)).astype(float)) for i, (s, (x, y)) in enumerate(
        zip(scores, map(score_of, scores), strict=True))}, ago)]


def _the_other_scores(period: str, said: Sequence[Said], h: Array, a: Array) -> None:
    """The scores that are not measured one by one, for what is told of a figure at an end: the houses list them up to ten goals a side."""
    if ENDS_SEEN is None:
        return
    every = np.array([w[EVERY_SCORE + period] for w in said])
    size = math.isqrt(every.shape[1])
    alone = {score_of(s) for s in SCORES[period]}
    rest = [(x, y) for x in range(size) for y in range(size) if (x, y) not in alone]
    ENDS_SEEN.add("CS" if period == "FT" else f"CS_{period}", every[:, [x * size + y for x, y in rest]],
                  np.stack([((h == x) & (a == y)).astype(float) for x, y in rest], axis=1))


def _rows_of_halves(said: Sequence[Said], y: Sequence[tuple[Array, Array]], ago: Array) -> list[dict[str, Any]]:
    """Every market of each half, half time / full time, and the half with more goals (of the match and of each side)."""
    out = [r for i, period in enumerate(service.HALVES) for r in _rows_of_goals(period, said, y[i], ago)]
    (h1, a1), (h2, a2) = y
    half, full = np.sign(h1 - a1), np.sign(h1 + h2 - a1 - a2)
    signs = {"Home": 1, "Draw": 0, "Away": -1}
    seen = {f"{w1}/{w2}": ((half == s1) & (full == s2)).astype(float) for w1, s1 in signs.items() for w2, s2 in signs.items()}
    p = np.array([w["HTFT"] for w in said])
    out.append(_one_by_one("HTFT", 0.0, {k: (p[:, i], seen[k]) for i, k in enumerate(HALF_TIME_FULL_TIME)}, ago))
    for unit, first, second in (("HSH", h1 + a1, h2 + a2), ("HSH_HOME", h1, h2), ("HSH_AWAY", a1, a2)):
        p = np.array([w[unit] for w in said])
        out += rows_of_outcomes(judge(Market(unit, ago, {k: p[:, i] for i, k in enumerate(BUSIER)}, {
            "1st Half": (first > second).astype(float), "Draw": (first == second).astype(float), "2nd Half": (first < second).astype(float)}, False), shape=False))
    return out + _conditions("both", said, lambda spec, s, _: score_events.on_both_halves(spec.kind, spec.subject, s, (h1, a1), (h2, a2)), ago)


# -- the file ---------------------------------------------------------------------------------------------------------------------------------

LINES: Final[Mapping[str, Mapping[str, Sequence[float]]]] = {
    "corners_ft": {"total": np.arange(0.5, 23).tolist(), "side": np.arange(1.5, 11).tolist()},
    "cards_lines_ft": {"total": np.arange(1.5, 10).tolist(), "side": np.arange(0.5, 5).tolist()},
    "yellow_ft": {"total": np.arange(1.5, 9).tolist(), "side": np.arange(0.5, 5).tolist()},
    "shots_ft": {"total": [float(x) for x in own.SHOTS_TOTAL_LINES], "side": [float(x) for x in own.SHOTS_SIDE_LINES]},
    "shots_on_target_ft": {"total": [float(x) for x in own.SOT_TOTAL_LINES], "side": [float(x) for x in own.SOT_SIDE_LINES]},
    "fouls_ft": {"total": [float(x) for x in own.FOULS_TOTAL_LINES], "side": [float(x) for x in own.FOULS_SIDE_LINES]}}
"""The half lines each count is stored at; the total of the corners, at the ones the houses ask for beyond them too (``service.BEYOND``)."""


def read_lines(path: Path) -> list[dict[str, Any]]:
    """One JSON document per line, gzipped or not."""
    raw = path.read_bytes()
    return [json.loads(x) for x in (gzip.decompress(raw) if path.suffix == ".gz" else raw).decode("utf-8").splitlines() if x]


def read_halves(path: Path) -> dict[int, tuple[int, int, int, int]]:
    return {int(d["f"]): (d["h1"], d["a1"], d["h2"], d["a2"]) for d in read_lines(path)}


def table(rows: Sequence[Mapping[str, Any]]) -> str:
    """One line per market: how many of its lines pass and the worst distances, in points."""
    by: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        by[str(r["unit"])].append(r)
    out = [f"{'market':20} lines pass matches | gap  60d  bands | shape"]
    for unit, rs in by.items():
        ms = [m for r in rs for m in r["selections"].values()]
        out.append(f"{unit:20} {len(rs):5} {sum(r['passes'] for r in rs):4} {min(m['matches'] for m in ms):7} | "
                   f"{100 * max(abs(m['said'] - m['happened']) for m in ms):4.2f} {100 * max(abs(m['recent'] or 0) for m in ms):4.2f} "
                   f"{100 * max(m['bands'] for m in ms):4.2f} | {'yes' if any(m['a'] or m['b'] != 1 for m in ms) else '-'}")
    return "\n".join(out)


def ends_table(ends: Mapping[str, Any], gate: rl.Gate) -> str:
    """One line per market with figures at an end: how many, what they said and what happened, in each band, and whether they can be told."""
    out = [f"{'at the ends':20} told matches | under {rl.ENDS[0]:.2%}: figures said happened | from there to {rl.ENDS[1]:.1%}"]
    for unit, m in ends.items():
        bands = [f"{b['figures']:8} {100 * b['said']:5.2f} {100 * b['happened']:5.2f} ({100 * b['error']:.2f})" for b in m["bands"]]
        out.append(f"{unit:20} {'yes' if unit in gate.ends else '  -'} {m['matches']:7} | {' | '.join(bands)}")
    return "\n".join(out)


def measure(args: argparse.Namespace) -> int:
    global ENDS_SEEN
    ENDS_SEEN = AtTheEnds()
    walks = {p.stem.removeprefix("walk_"): Walk.read(p) for p in sorted(Path(args.walks).glob("walk_*.pkl")) if p.stem.removeprefix("walk_") in COUNTS}
    rows: list[dict[str, Any]] = []
    learnt: dict[str, Together] = {}
    for name in COUNTS:
        if name in walks:
            rows += count_rows(walks[name], LINES[name], learnt)
    for name, path in (("corners_ft", args.corners), ("shots_ft", args.shots), ("shots_on_target_ft", args.on_target)):
        if path:
            rows += count_half_rows(walks[name], read_halves(Path(path)))
    window = walks["corners_ft"].window
    wins, split = None, service.EACH_GOAL_ALONE
    if args.forecasts:
        first, second = ({m.fixture_id: m for ms in cli.read_csv(Path(p)).values() for m in ms} for p in args.halves)
        goals, wins = goal_rows(Path(args.forecasts), window.end, (first, second))
        rows, split = rows + goals, fall(first, second)
    rows.sort(key=lambda r: (r["unit"], r["line"]))
    if len({(r["unit"], r["line"]) for r in rows}) != len(rows):
        raise SystemExit("a line was measured twice")
    ends, ENDS_SEEN = ENDS_SEEN.body(), None
    body = {"version": rl.VERSION, "measured_at": args.measured_at or datetime.now(UTC).isoformat(timespec="minutes"),
            "window": [window.start.isoformat(), window.end.isoformat()], "recent_days": RECENT_DAYS, "shape_days": SHAPE_DAYS,
            "limits": dict(rl.LIMITS), "home_by": list(wins.every) if wins is not None else [0.0, 0.0],
            "home_by_parts": [list(x) for x in wins.halves] if wins is not None else None,
            "first_half": split.share, "halves": {name: x for name, x in asdict(split).items() if name != "share"},
            "together": {count: t.every[0] for count, t in learnt.items()}, "level": {count: t.every[1] for count, t in learnt.items()},
            "together_parts": {count: [list(x) for x in t.halves] for count, t in learnt.items()},
            "league_limits": dict(rl.LEAGUE_LIMITS), "quiet": [q for name in COUNTS if name in walks for q in quiet_leagues(walks[name])],
            "ends": ends, "lines": rows}
    gate = rl.parse(body)
    head = json.dumps({k: v for k, v in body.items() if k != "lines"}, ensure_ascii=False)
    text = head[:-1] + ', "lines": [\n' + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]}\n"
    Path(args.out).write_text(text, encoding="utf-8")
    print(table(rows))
    print(ends_table(ends, gate))
    print(f"{sum(r['passes'] for r in rows)} of {len(rows)} lines pass -> {args.out}", file=sys.stderr)
    return 0


# -- competition by competition (IA-575) ----------------------------------------------------------------------------------------------------------

MIN_LEAGUE: Final = 100
"""The matches of a competition with fewer than these are not read on their own."""


@dataclass(frozen=True, slots=True)
class LeagueLine:
    """What was said and what happened in one competition at the half line nearest its mean, in points, and the error of chance alone."""

    competition: int
    matches: int
    line: float
    said: float
    happened: float
    error: float

    @property
    def gap(self) -> float:
        return self.said - self.happened


def _of_each(rows: Iterable[evaluate.Row], spreads: Mapping[int, float]) -> list[tuple[int, list[evaluate.Row]]]:
    of: dict[int, list[evaluate.Row]] = defaultdict(list)
    for r in rows:
        if r.fixture_id in spreads:
            of[r.competition_id].append(r)
    return sorted(of.items())


def quiet_leagues(w: Walk) -> list[dict[str, Any]]:
    """The competitions where a count, as it is stated, is off by more than chance (``rl.out_of_step``): it is not said there."""
    spreads = {r.fixture_id: d.total for r, d in dispersed(w)}
    out = []
    for competition, rs in _of_each(w.rows, spreads):
        mean = np.array([r.mu_home + r.mu_away for r in rs])
        spread = np.array([spreads[r.fixture_id] for r in rs])
        ratio, error = sum(r.y_home + r.y_away for r in rs) / float(mean.sum()), math.sqrt(float((mean + spread * mean ** 2).sum())) / float(mean.sum())
        ratio, error = round(ratio, 4), round(error, 4)  # as they are kept: whoever reads the file finds the same
        if rl.out_of_step(len(rs), ratio, error):
            out.append({"count": COUNTS[w.measure], "competition": competition, "matches": len(rs), "ratio": ratio, "error": error})
    return out


def by_league(rows: Sequence[evaluate.Row], spreads: Mapping[int, float], lines: Mapping[int, float] | None = None) -> list[LeagueLine]:
    """One line per competition with ``MIN_LEAGUE`` matches or more: the total of the count. ``spreads``: the dispersion of the total each
    match was stated with; ``lines``: the line to read each competition at, when it is not the one nearest its mean."""
    out = []
    for competition, rs in _of_each(rows, spreads):
        if len(rs) >= MIN_LEAGUE:
            line = (lines or {}).get(competition, math.floor(float(np.mean([r.mu_home + r.mu_away for r in rs]))) + 0.5)
            p = [normalised(nb_pmf(r.mu_home + r.mu_away, spreads[r.fixture_id], 2 * CELLS))[int(line + 0.5):].sum() for r in rs]
            y = float(np.mean([r.y_home + r.y_away > line for r in rs]))
            out.append(LeagueLine(competition, len(rs), line, 100 * float(np.mean(p)), 100 * y, 100 * math.sqrt(y * (1 - y) / len(rs))))
    return out


def beyond_chance(found: Sequence[LeagueLine]) -> float:
    """The mean of (gap / error)^2: one when the competitions differ by chance alone."""
    return float(np.mean([(x.gap / x.error) ** 2 for x in found if x.error > 0])) if found else float("nan")


def leagues(args: argparse.Namespace) -> int:
    names = {} if args.names is None else {int(d["id"]): f"{d['name']} ({d['country']})" for d in read_lines(Path(args.names))}
    for name in COUNTS:
        path = Path(args.walks) / f"walk_{name}.pkl"
        if not path.exists():
            continue
        w = Walk.read(path)
        spreads = {r.fixture_id: d.total for r, d in dispersed(w)}
        before = by_league([r for r in w.levelled if w.inside(r)], spreads)
        after = {x.competition: x for x in by_league([r for r in w.rows if w.inside(r)], spreads, {x.competition: x.line for x in before})}
        print(f"{name}: {len(spreads)} matches, {len(before)} competitions with {MIN_LEAGUE} or more; beyond chance {beyond_chance(before):.2f}"
              + (f" with the week's level, {beyond_chance(list(after.values())):.2f} with the competition's too" if name in league.COUNTS else ""))
        for x in sorted(before, key=lambda x: -abs(x.gap))[:args.worst]:
            now = after[x.competition]
            print(f"   {names.get(x.competition, x.competition)}: {x.matches} matches, more than {x.line}: said {x.said:.1f}, happened {x.happened:.1f} "
                  f"(chance {x.error:.1f})" + (f"; now said {now.said:.1f}" if name in league.COUNTS else ""))
        for q in quiet_leagues(w):
            print(f"   NOT SAID in {names.get(q['competition'], q['competition'])}: happened x{q['ratio']} of what was said in {q['matches']} matches "
                  f"(chance {q['error']})")
    return 0


def walk(args: argparse.Namespace) -> int:
    spec = spec_of(args.measure)
    data = cli.read_csv(Path(args.csv))
    end = max(m.kickoff_at for ms in data.values() for m in ms)
    window = variants.plan(end - timedelta(days=31 * MONTHS), end, step_days=variants.STEP_DAYS, burn_in_days=BURN_IN_DAYS)
    usable = {c: ms for c, ms in data.items() if forecast.teams(ms) <= forecast.MAX_TEAMS}
    t0 = time.monotonic()
    ev = evaluate.walk_forward(usable, measure=args.measure, start=window.first, end=window.end, step_days=variants.STEP_DAYS, xi=spec.xi,
                               penalty=spec.penalty, referee_kappa=spec.referee_kappa or None)
    rows = sorted(ev.rows, key=lambda r: (r.kickoff_at, r.fixture_id))
    Path(args.out).write_bytes(pickle.dumps({"measure": args.measure, "rows": rows, "window": window}))
    print(f"{args.measure}: {len(rows)} matches of {len(usable)} competitions said before they were played ({time.monotonic() - t0:.0f} s); known "
          f"{OUTCOME_KNOWN_AFTER} after the kick-off", file=sys.stderr)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    w = commands.add_parser("walk", help="the walk-forward of one count on its exported history")
    w.add_argument("measure")
    w.add_argument("csv")
    w.add_argument("out")
    m = commands.add_parser("measure", help="grade every line and write the file")
    m.add_argument("--walks", required=True, help="the folder of the walk-forwards (walk_<measure>.pkl)")
    m.add_argument("--forecasts", help="the last calibrated forecast before kick-off of each match, one JSON per line (with --halves)")
    m.add_argument("--halves", nargs=2, metavar=("FIRST", "SECOND"), help="the goals of each half, exported with ``scripts.families export``")
    m.add_argument("--corners", help="the corners of each half, one JSON per line")
    m.add_argument("--shots", help="the shots of each half, the same")
    m.add_argument("--on-target", help="the shots on target of each half, the same")
    m.add_argument("--out", default=str(rl.FILE))
    m.add_argument("--measured-at", default=None)
    b = commands.add_parser("leagues", help="the same counts, competition by competition")
    b.add_argument("--walks", required=True, help="the folder of the walk-forwards (walk_<measure>.pkl)")
    b.add_argument("--names", help="the competitions, one JSON per line: id, name, country")
    b.add_argument("--worst", type=int, default=12)
    args = parser.parse_args(argv)
    if args.command == "measure" and bool(args.forecasts) != bool(args.halves):
        parser.error("--forecasts and --halves go together: the goals of the match and the ones of each half")
    return {"walk": walk, "measure": measure, "leagues": leagues}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
