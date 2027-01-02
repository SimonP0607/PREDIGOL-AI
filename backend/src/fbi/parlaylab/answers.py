"""The questions of the parlay laboratory, asked of combinations that share no match (``parlay-lab-answers-v1``, IA-727). Pure.

WHY IT EXISTS
-------------
``patterns`` asks for 200 independent groups on each side of a question and calls one group all the combinations tied by a selection in common. The laboratory draws some 2,700 combinations a
day out of some eighty matches: one shares a selection with another, that one with a third, and in a month all the long ones are ONE group. On 1 January 2027, with 31 days drawn, fourteen of
the sixteen questions had 25 groups or fewer on their smaller side; and the daily report read the last 50,000 combinations, nineteen days, when it asks for 28. It could answer none of them,
whatever happened in the matches, this year or the next.

WHAT IS KEPT AND WHAT CHANGES
-----------------------------
The sixteen questions, the moment each was registered, its metric and the side its answer was expected on are the same, and nothing of before that moment counts. So are the 200 on each side and
the 28 days. What changes is which combinations are counted. Day by day, in an order drawn from their ids and never from how they ended, one of each side in turn is taken as long as it shares
no match with any taken before: each is then a bet of its own, and the 200 are 200.

And where a question asks how often they are won, or how far that is from what was said, only the ones that could be won or lost and nothing else are counted (``plain``). A handicap of one goal
or a total of three gives the stake back when it ends on the line, and one of a quarter gives half: a combination with one of those counts as won without it having been, and what was said of it
was said of the times it does not end there. With them, in the first 31 days, two selections seemed to come in 19.9 times of a hundred where the houses expected 17.6; without them, 18.0 and
18.0. The questions of money count them all: there what is given back is already in the sum.

ONE LOOK
--------
A question is answered with the first whole days that hold 200 on each side in 28 days or more; no day after them counts, whenever it is asked. A day is whole when it is ``WAIT`` old: a
combination reaches two days ahead and a match without a result is void after three, so by then all of it is known. The interval and the p value come from drawing whole days again, and the bar
is 0.05 shared out among all the questions registered: it holds in whatever order they are answered.

    sustentada      the difference is on the side it was expected on, and under the bar
    al_reves        under the bar, on the other side
    no_sustentada   neither: with this sample there is no telling it from nothing
    sin_un_lado     after 28 whole days one of its sides has nothing: the laboratory does not draw what it asks for

An answer says something of this sample. It changes no model, no decision and nothing a reader sees: that is the owner's.

``optimism`` is counted in points, as it was registered: saying 3 % of what comes in 1 % of the time is two points, saying 24 % of what comes in 18 % is six. A long combination can be two points
off and three times too sure, so an answer keeps, of each side, what was said of it and what came (``said_group``, ``said_baseline``).

THE TABLE
---------
``table`` says beside it how each kind of combination of matches apart went - how many selections, what they pay, which markets, one day or several - against what the houses expected and what the odds
announced, each kind over combinations of its own that share no match, and only the ones that could be won or lost and nothing else. It compares nothing with anything and ranks nothing.
"""

from __future__ import annotations

import hashlib
import zlib
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, timedelta
from typing import Any, Final

import numpy as np

from fbi.parlaylab.patterns import (
    MIN_CLUSTERS_TEST,
    MIN_DAYS,
    SEED,
    Hypothesis,
    matches,
    value,
)

VERSION: Final = "parlay-lab-answers-v1"
WAIT: Final = timedelta(days=6)
ALPHA: Final = 0.05
DRAWS: Final = 20_000
ANSWERED: Final = ("sustentada", "al_reves", "no_sustentada")
CLOSED: Final = (*ANSWERED, "sin_un_lado")
"""A question that is here is not asked again."""

TOLD_BY_HOW_OFTEN: Final = ("hit_rate", "optimism")
"""The metrics that ask whether a combination was won: only the ``plain`` ones answer them."""

Row = Mapping[str, Any]
Kind = tuple[str, str, Callable[[Row], bool]]
"""(what it is told by, its name, which combinations are of it)."""


def legs(low: int, high: int) -> Callable[[Row], bool]:
    return lambda r: low <= int(r["n_legs"]) <= high


def is_(column: str, word: str) -> Callable[[Row], bool]:
    return lambda r: bool(r[column] == word)


def holds(market: str) -> Callable[[Row], bool]:
    return lambda r: market in (r.get("markets") or ())


DISTINCT: Final = "distinct"
KINDS: Final[tuple[Kind, ...]] = (
    *(("selecciones", name, legs(low, high)) for name, low, high in (("1", 1, 1), ("2", 2, 2), ("3", 3, 3), ("4-5", 4, 5), ("6-9", 6, 9), ("10-20", 10, 20))),
    *(("cuota", band, is_("band", band)) for band in ("lt2_5", "2_5_to_5", "5_to_10", "10_to_25", "ge25")),
    *(("mercado", market, holds(market)) for market in ("1X2", "DC", "OU", "BTTS", "AH")),
    *(("dias", scope, is_("scope", scope)) for scope in ("same_day", "multiday")))
"""Of matches apart, all of them: of two things of one match what the houses expect is not the product of the two (``fbi.parlays.together``), which is what is kept of a combination."""


def _order(word: str, row: Row) -> bytes:
    return hashlib.md5(f"{word}:{row['id']}".encode(), usedforsecurity=False).digest()


def _whole(rows: Iterable[Row], *, until: date) -> dict[date, list[Row]]:
    by_day: dict[date, list[Row]] = defaultdict(list)
    for r in rows:
        if r["day"] <= until:
            by_day[r["day"]].append(r)
    return dict(sorted(by_day.items()))


def apart(sides: Sequence[Sequence[Row]], *, word: str, used: set[int], have: Sequence[int] = (0, 0)) -> list[list[Row]]:
    """One more of the side that has fewer, in an order of their ids, none with a match of ``used``, which grows with the ones taken; until neither has another. ``have``: how many each side had."""
    queues = [iter(sorted(side, key=lambda r: _order(word, r))) for side in sides]
    taken: list[list[Row]] = [[] for _ in sides]
    left = set(range(len(sides)))
    while left:
        side = min(left, key=lambda s: (have[s] + len(taken[s]), s))
        found = next((r for r in queues[side] if used.isdisjoint(r["fixture_ids"])), None)
        if found is None:
            left.discard(side)
            continue
        used.update(found["fixture_ids"])
        taken[side].append(found)
    return taken


def sample(h: Hypothesis, rows: Iterable[Row], *, until: date) -> tuple[list[tuple[date, list[Row], list[Row]]], bool]:
    """The first whole days that answer a question, each with the combinations of its two sides, and whether they are enough. ``until``: the last day that is whole."""
    counted = (r for r in rows if r["known_at"] >= h.registered_at and (r["plain"] or h.metric not in TOLD_BY_HOW_OFTEN) and value(r, h.metric) is not None)
    used: set[int] = set()
    days: list[tuple[date, list[Row], list[Row]]] = []
    have = [0, 0]
    for day, of in _whole(counted, until=until).items():
        group = [r for r in of if matches(r, h.group)]
        rest = [r for r in of if matches(r, h.baseline) and not matches(r, h.group)]
        mine, other = apart((group, rest), word=h.key, used=used, have=have)
        if not mine and not other:
            continue
        days.append((day, mine, other))
        have = [have[0] + len(mine), have[1] + len(other)]
        if min(have) >= MIN_CLUSTERS_TEST and len(days) >= MIN_DAYS:
            return days, True
    return days, False


def _again(sums: np.ndarray, *, word: str) -> np.ndarray:
    """The totals of ``sums`` (a row a day) with whole days drawn again."""
    rng = np.random.default_rng(SEED + zlib.crc32(word.encode()))
    return sums[rng.integers(0, len(sums), (DRAWS, len(sums)))].sum(axis=1)


def _sum(rows: Iterable[Row], metric: str) -> float:
    return sum(v for r in rows if (v := value(r, metric)) is not None)


def _said(rows: Sequence[Row]) -> float:
    return round(sum(float(r["p_joint"]) for r in rows) / len(rows), 4)


def answer(h: Hypothesis, rows: Iterable[Row], *, until: date, among: int) -> dict[str, Any]:
    """Where a question stands, and its answer once its days are there. ``among``: how many questions share out the bar."""
    days, enough = sample(h, rows, until=until)
    group, rest = sum(len(g) for _, g, _ in days), sum(len(b) for _, _, b in days)
    out: dict[str, Any] = {"key": h.key, "title": h.title, "metric": h.metric, "direction": h.direction, "registered_at": h.registered_at.isoformat(), "state": "en_marcha", "group": group,
                           "baseline": rest, "days": len(days), "asked": MIN_CLUSTERS_TEST, "asked_days": MIN_DAYS}
    if not enough:
        return {**out, "state": "sin_un_lado"} if len(days) >= MIN_DAYS and not min(group, rest) else out
    sums = np.array([(_sum(g, h.metric), len(g), _sum(b, h.metric), len(b)) for _, g, b in days], dtype=float)
    total = sums.sum(axis=0)
    found = float(total[0] / total[1] - total[2] / total[3])
    drawn = _again(sums, word=h.key)
    there = drawn[(drawn[:, 1] > 0) & (drawn[:, 3] > 0)]
    diffs = there[:, 0] / there[:, 1] - there[:, 2] / there[:, 3]
    p = min(1.0, 2 * (min(int((diffs <= 0).sum()), int((diffs >= 0).sum())) + 1) / (len(diffs) + 1))
    under = p < ALPHA / among
    as_expected = found != 0 and (h.direction == "different" or (found > 0) == (h.direction == "greater"))
    said = {} if h.metric != "optimism" else {"said_group": _said([r for _, g, _ in days for r in g]), "said_baseline": _said([r for _, _, b in days for r in b])}
    return {**out, "state": "no_sustentada" if not under else "sustentada" if as_expected else "al_reves", "answered_with": days[-1][0].isoformat(), "mean_group": round(float(total[0] / total[1]), 4),
            "mean_baseline": round(float(total[2] / total[3]), 4), "difference": round(found, 4), "ci95": [round(float(x), 4) for x in np.percentile(diffs, (2.5, 97.5))], "p_value": round(p, 5),
            "bar": round(ALPHA / among, 5), **said}


def still_open(questions: Iterable[Hypothesis], kept: Mapping[str, Mapping[str, Any]]) -> list[Hypothesis]:
    return [h for h in questions if kept.get(h.key, {}).get("state") not in CLOSED]


def answers(questions: Sequence[Hypothesis], rows: Sequence[Row], *, until: date, kept: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Every question, in the order they were registered. ``kept``: where each was the last time it was asked; one that is closed stays as it was."""
    asking = {h.key for h in still_open(questions, kept)}
    return [answer(h, rows, until=until, among=len(questions)) if h.key in asking else dict(kept[h.key]) for h in questions]


def table(rows: Iterable[Row], *, until: date) -> list[dict[str, Any]]:
    """How each kind of combination went, over the ones of it that share no match: what the houses expected, what came in, what was lost of each hundred staked and what the odds announced."""
    decided = [r for r in rows if r["plain"] and r["structure"] == DISTINCT and r.get("profit_units") is not None and r.get("p_market_joint") is not None]
    by_day = _whole(decided, until=until)
    out: list[dict[str, Any]] = []
    for dimension, name, of in KINDS:
        used: set[int] = set()
        sums: list[tuple[float, ...]] = []
        for day_rows in by_day.values():
            (mine,) = apart(([r for r in day_rows if of(r)],), word=f"{dimension}:{name}", used=used)
            if mine:
                sums.append((len(mine), sum(float(r["p_market_joint"]) for r in mine), sum(float(r["profit_units"]) > 0 for r in mine), sum(float(r["profit_units"]) for r in mine),
                             sum(float(r["combined_odds"]) * float(r["p_market_joint"]) - 1 for r in mine)))
        if not sums:
            continue
        days = np.array(sums, dtype=float)
        n, houses, came, left, said = days.sum(axis=0)
        drawn = _again(days[:, (0, 3)], word=f"{dimension}:{name}")
        low, high = np.percentile(drawn[:, 1] / drawn[:, 0], (2.5, 97.5))
        out.append({"by": dimension, "kind": name, "combinations": int(n), "days": len(sums), "enough": bool(n >= MIN_CLUSTERS_TEST and len(sums) >= MIN_DAYS), "houses": round(houses / n, 4),
                    "came_in": round(came / n, 4), "left": round(left / n, 4), "left_ci95": [round(float(low), 4), round(float(high), 4)], "announced": round(said / n, 4)})
    return out


__all__ = ["ALPHA", "ANSWERED", "CLOSED", "DRAWS", "KINDS", "MIN_CLUSTERS_TEST", "MIN_DAYS", "VERSION", "WAIT", "answer", "answers", "apart", "sample", "still_open", "table"]
