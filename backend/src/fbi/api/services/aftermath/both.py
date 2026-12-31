"""Whether both teams to score is still said with more confidence than it comes in, and whether the correction found in the matches of November and December puts it right (IA-682;
protocol ``SA-IA682-AMBOS``, registered on 31 December 2026, before the first of its matches was played). Pure.

The page reads both teams to score off the goals that say its result and its total. Over 5,437 matches (26 Oct - 31 Dec 2026) what it said over 65 % came in 63 times in a hundred, not 68:
a line through what was said and what happened has a slope of 0.70 with an error of 0.08, where a figure that keeps its word has 1. But refitted week by week on what was known then the
correction did no better than the page (3,773 matches), and in December the slope was 0.87: what looked proven was not. So nothing was published, and the question is asked again of
matches nobody has seen, with the pair of numbers fixed beforehand (``PAIR``).

    se_propone      the page still exaggerates, the corrected figure does not, and it does not say the matches worse: it goes to the owner
    no_la_arregla   the page still exaggerates and this pair is not what puts it right
    se_queda        twice asked, the page does not exaggerate by two errors: its figure stays as it is
    sin_respuesta   at the first look, the same: it is asked once more

IT IS LOOKED AT TWICE AND NO MORE (``LOOKS``), by the report of the first Monday that has the matches. It changes no figure by itself.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final, Literal

import numpy as np
from numpy.typing import NDArray

from fbi.api.services.aftermath import lines
from fbi.api.services.aftermath.facts import Read

VERSION: Final = "both-score-v1"
PROTOCOL: Final = "SA-IA682-AMBOS"
SINCE: Final = datetime(2027, 1, 1, 5, tzinfo=UTC)
"""The first kick-off it reads."""
PAIR: Final = (0.045, 0.747)
"""logit(p') = a + b logit(p), learnt once on the 5,437 matches with a calibrated result and total up to 31 Dec 2026 (``scripts.ia_reader_lines.fit_shape``)."""
LOOKS: Final = (2000, 5000)
"""The matches at which it is looked at."""
ERRORS: Final = 2.0
HIGH: Final = 0.65
"""What is told of it: the matches the page gave this much or more."""
Answer = Literal["se_propone", "no_la_arregla", "se_queda", "sin_respuesta"]
Array = NDArray[np.float64]


def said(a: Read) -> tuple[float, float] | None:
    """What the page gave to both of them scoring and whether they did; None without its calibrated figure, without a result or of a match of before the protocol."""
    if a.seal is None or a.kickoff < SINCE:
        return None
    p = lines.stated(a.seal).get("BTTS", {}).get("Yes")
    result = (a.content.get("happened") or {}).get("result")
    if p is None or not 0.0 < p < 1.0 or not result or result.get("home") is None or result.get("away") is None:
        return None
    return p, float(result["home"] > 0 and result["away"] > 0)


def matches(accounts: Iterable[Read]) -> int:
    """How many matches can be asked."""
    return sum(1 for a in accounts if said(a) is not None)


def looked(earlier: Iterable[Mapping[str, Any]]) -> tuple[int, bool]:
    """How many looks the reports of before made, and whether the question is closed."""
    given = [r["both"] for r in earlier if r.get("both")]
    return len(given), len(given) >= len(LOOKS) or any(g["answer"] != "sin_respuesta" for g in given)


def _logit(p: Array) -> Array:
    return np.asarray(np.log(p / (1.0 - p)))


def corrected(p: Array) -> Array:
    return np.asarray(1.0 / (1.0 + np.exp(-(PAIR[0] + PAIR[1] * _logit(p)))))


def slope(p: Array, y: Array) -> tuple[float, float]:
    """The slope of the line (logistic) through what was said and what happened, and its error: 1 is a figure that keeps its word, under 1 one that exaggerates."""
    x = _logit(p)
    a, b = 0.0, 1.0
    for _ in range(50):
        q = 1.0 / (1.0 + np.exp(-(a + b * x)))
        w = q * (1.0 - q)
        ga, gb, haa, hab, hbb = float((q - y).sum()), float(((q - y) * x).sum()), float(w.sum()), float((w * x).sum()), float((w * x * x).sum())
        det = haa * hbb - hab * hab
        if det <= 0.0:
            return 1.0, math.inf
        da, db = (hbb * ga - hab * gb) / det, (haa * gb - hab * ga) / det
        a, b = a - da, b - db
        if abs(da) + abs(db) < 1e-10:
            break
    return b, math.sqrt(haa / det)


def _loss(p: Array, y: Array) -> Array:
    return np.asarray(-(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def look(accounts: Sequence[Read], earlier: Iterable[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The look of this Monday, when its matches are there and the question is open; None otherwise."""
    done, closed = looked(earlier)
    found = [] if closed else [s for a in accounts if (s := said(a)) is not None]
    if closed or len(found) < LOOKS[done]:
        return None
    p, y = np.array([s[0] for s in found]), np.array([s[1] for s in found])
    q = corrected(p)
    (page, page_error), (after, after_error) = slope(p, y), slope(q, y)
    better = _loss(p, y) - _loss(q, y)
    gain, gain_error = float(better.mean()), float(better.std() / math.sqrt(y.size))
    high = p >= HIGH
    answer: Answer = "se_queda" if done + 1 == len(LOOKS) else "sin_respuesta"
    if (1.0 - page) >= ERRORS * page_error:
        answer = "se_propone" if abs(1.0 - after) <= ERRORS * after_error and gain >= -gain_error else "no_la_arregla"
    return {"version": VERSION, "protocol": PROTOCOL, "look": done + 1, "matches": len(found), "answer": answer, "page": [round(page, 3), round(page_error, 3)],
            "corrected": [round(after, 3), round(after_error, 3)], "gain": [round(gain, 6), round(gain_error, 6)],
            "high": {"matches": int(high.sum()), "said": round(float(p[high].mean()), 4), "corrected": round(float(q[high].mean()), 4), "happened": round(float(y[high].mean()), 4)} if high.any() else None}


__all__ = ["HIGH", "LOOKS", "PAIR", "PROTOCOL", "SINCE", "VERSION", "Answer", "corrected", "look", "looked", "matches", "said", "slope"]
