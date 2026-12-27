"""The model's figures of one market made comparable with the implied probability and the history (plan EA, EA-202; decision of
19-nov-2026). Pure.

A price's implied probability is the margin-free consensus of the pair it belongs to, and the history counts only the matches the
bet won or lost; both leave the refunded matches out. The model's figure is a probability of winning that keeps them in: on a line
that can be refunded (a whole goal line, a draw-no-bet, an Asian handicap on a whole number) the two sides of the pair add up to less
than 1. Three rules put the three marks on the same footing:

* a pair that can be refunded is shown on the same terms: each side's figure divided by the pair's sum (the probability of winning
  if the bet is not refunded) - the pair's own sides, both present, or none;
* a quarter line (half won, half refunded) has no single figure that compares: none is shown;
* a double chance is two outcomes of three: its three figures add up to 2. Read from a model that answers the three outcomes
  (``one_x_two``), each one is the sum of its two outcomes; a figure stored otherwise is not shown.

IA-557 (25 Dec 2026, the owner's sixth axis: «analizar todos los mercados y líneas»). «Stored otherwise» was every double chance of the
families: ``fbi.families.rows`` passed the three through the function that scales the outcomes of a market to add up to one, so each
was stored at HALF its value (read in production that day, 30 days of ``family-v1``: «12» of the corners said 44.9 % and happened
91.6 %). No reader was shown one - none is signed - and no decision was taken on one (a consensus is built only for outcomes that
exclude each other); the owner's preview, the scoreboard of the families and the package of the agents in shadow read them. The families
now state the three as they are (``double_chances``). The forecast table is append-only, so the rows written before stay as they were
written: whoever grades or shows a stored double chance reads it through ``double_chance_whole`` - a set that adds up to one was
scaled, and what it stated before the scaling is exactly twice what it says. A whole set adds up to two; nothing lies between.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal
from typing import Final, TypeVar

from fbi.market.score_events import NOT_EXCLUSIVE

PUSH_KINDS: Final = frozenset({"over_under", "asian_handicap", "draw_no_bet"})
OPEN_KINDS: Final = frozenset({"exact_score", "exact_count", "count_band", "winning_margin", *NOT_EXCLUSIVE})
"""The kinds whose prices do not cover every outcome once and only once, so that a house's margin cannot be told from them and no probability is
implied (IA-574, IA-577): the exact scores a house wants, with no «any other»; the numbers of goals, cut where each house likes («6 or more», «7 or
more»); and to win to nil or a half, which neither side may do, or both."""
DOUBLE_CHANCE: Final = {"1X": ("Home", "Draw"), "12": ("Home", "Away"), "X2": ("Draw", "Away"),
                        "Home/Draw": ("Home", "Draw"), "Home/Away": ("Home", "Away"), "Draw/Away": ("Draw", "Away")}
DC_SUM_TOLERANCE: Final = 0.05
DC_SELECTIONS: Final = ("1X", "12", "X2")
"""The outcomes of a double chance in the words of the price tables (``fbi.odds.quote_parse``), in the order the families state them."""
DC_HALVED_BELOW: Final = 1.5
"""IA-557: three double-chance figures that add up to less than this were stored scaled to add up to one. A whole set adds up to two."""
DC_CLIP: Final = 1e-6
"""A stated probability is never 0 or 1 (``fbi.families.rows.CLIP``: the forecast table refuses them)."""

T = TypeVar("T")


def quarter(line: Decimal | float) -> bool:
    return abs(Decimal(str(line)) * 4) % 2 == 1


def pair_key(kind: str, selection: str, line: Decimal | float) -> tuple[str, Decimal]:
    """The two sides of one refundable bet share this key: a total's line, a handicap's home line (the away side at its negation)."""
    v = Decimal(str(line))
    if kind == "asian_handicap" and selection == "Away":
        v = -v
    return kind, v + 0  # -0 is 0


def conditional(kind: str, figures: Mapping[tuple[str, Decimal], float]) -> dict[tuple[str, Decimal], float | None]:
    """(selection, line) -> the figure on the terms of the implied probability, or None when it must not be shown."""
    out: dict[tuple[str, Decimal], float | None] = {}
    if kind not in PUSH_KINDS:
        return dict(figures)
    pairs: dict[tuple[str, Decimal], list[tuple[str, Decimal]]] = {}
    for sel, line in figures:
        pairs.setdefault(pair_key(kind, sel, line), []).append((sel, line))
    for members in pairs.values():
        if any(quarter(line) for _, line in members):
            out.update(dict.fromkeys(members))
            continue
        if len(members) != 2:
            out.update(dict.fromkeys(members))
            continue
        total = sum(figures[m] for m in members)
        if total <= 0:
            out.update(dict.fromkeys(members))
            continue
        for m in members:
            out[m] = figures[m] / total
    return out


def double_chance(selection: str, outcome: Callable[[str], float | None]) -> float | None:
    """A double chance from the three outcomes of the same model (``outcome("Home")`` ...), or None."""
    parts = DOUBLE_CHANCE.get(selection)
    if parts is None:
        return None
    values = [outcome(p) for p in parts]
    if any(v is None for v in values):
        return None
    return min(1.0, sum(v for v in values if v is not None))


def double_chance_ok(figures: Sequence[float]) -> bool:
    """Three double-chance figures of one model add up to 2."""
    return len(figures) == 3 and abs(sum(figures) - 2.0) <= DC_SUM_TOLERANCE


def is_double_chance(market_key: str) -> bool:
    """Whether a market key of the catalogue is a double chance: the match's (``DC``), a half's (``DC_1H``) or a count's (``CORNERS_DC``)."""
    return market_key == "DC" or market_key.startswith("DC_") or market_key.endswith("_DC")


def double_chances(home: float, draw: float, away: float) -> dict[str, float]:
    """IA-557: the three double chances of a result whose outcomes add up to one - each the sum of its two outcomes, never 0 or 1."""
    result = {"Home": home, "Draw": draw, "Away": away}
    return {sel: min(max(sum(result[o] for o in DOUBLE_CHANCE[sel]), DC_CLIP), 1.0 - DC_CLIP) for sel in DC_SELECTIONS}


def double_chance_halved(figures: Sequence[float]) -> bool:
    """IA-557: whether the three figures of a stored double chance were scaled to add up to one - each of them HALF of what was stated."""
    return len(figures) == len(DC_SELECTIONS) and sum(figures) < DC_HALVED_BELOW


def double_chance_whole(figures: Mapping[str, float]) -> dict[str, float]:
    """IA-557: the figures of a stored double chance as they were stated: a set scaled to add up to one is read at twice what it says, a
    set that adds up to two comes back as it is - and so does anything that is not the three outcomes of a double chance."""
    if set(figures) != set(DC_SELECTIONS) or not double_chance_halved(list(figures.values())):
        return dict(figures)
    return {sel: min(max(2.0 * p, DC_CLIP), 1.0 - DC_CLIP) for sel, p in figures.items()}
