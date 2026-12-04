"""The battery of contradictions between modules (IA-273, second audit C-20): ``coherence-v1``. Pure.

WHY. The audit saw a match where Picks showed «gana el local» and a parlay of the day held the rival's double chance: two selections of the
same match that cannot both win, each in a module of its own. A reader shown both is told two opposite things.

WHAT A CONTRADICTION IS. Two selections of the same match that CANNOT BOTH WIN on any score: settled with the one settlement rule the
product uses (``fbi.picks.settlement.market_outcome``) over every score up to ``MAX_GOALS`` a side, there is no score where both win (a
half win counts as a win). «Home» and «X2», «Over 2.5» and «Under 1.5», «Yes» and «No»: contradictions. «Over 2.5» and «Under 3.5» (both
win on three goals) or «Home» and «Over 1.5»: not. No market table is written here: a market the settlement does not know is skipped and
counted, never guessed.

WHAT THE BATTERY READS. Rows ``Shown``: which module shows a selection (picks, a parlay of the day, a multi-day parlay), at which level
(``reader``: what a reader may be shown - qualified or published picks, qualified parlays; ``owner``: the evaluation the owner's preview
shows), the match, the selection and a reference. It compares every pair of distinct selections of one match inside a level - across
modules AND inside one module - and lists each contradiction once.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from itertools import combinations
from typing import Any, Final, Literal

from fbi.picks.settlement import Status, market_outcome

VERSION: Final = "coherence-v1"
MAX_GOALS: Final = 9
WINS: Final = frozenset({Status.WIN, Status.HALF_WIN})
Level = Literal["reader", "owner"]


@dataclass(frozen=True, slots=True)
class Shown:
    module: str
    """``picks``, ``parlay_daily`` or ``parlay_multiday``."""
    level: Level
    fixture_id: int
    market_key: str
    selection: str
    line: Decimal
    ref: str
    """What shows it: ``pick:<id>`` or ``parlay:<id>#<leg>``."""

    @property
    def key(self) -> tuple[str, str, Decimal]:
        return (self.market_key, self.selection, self.line)


@lru_cache(maxsize=4096)
def _wins(market_key: str, selection: str, line: Decimal) -> frozenset[tuple[int, int]] | None:
    """The scores on which the selection wins, or None for a selection the settlement does not know."""
    try:
        return frozenset((h, a) for h in range(MAX_GOALS + 1) for a in range(MAX_GOALS + 1)
                         if market_outcome(market_key, selection, line, h, a) in WINS)
    except ValueError:
        return None


def contradict(a: tuple[str, str, Decimal], b: tuple[str, str, Decimal]) -> bool | None:
    """Whether two selections of one match cannot both win; None when either is not one the settlement knows."""
    wa, wb = _wins(*a), _wins(*b)
    if wa is None or wb is None:
        return None
    return not (wa & wb)


@dataclass
class Report:
    version: str = VERSION
    selections: Counter[str] = field(default_factory=Counter)
    """Distinct selections checked, by level."""
    fixtures: Counter[str] = field(default_factory=Counter)
    unknown: Counter[str] = field(default_factory=Counter)
    """Selections of a market the settlement does not know, by market."""
    contradictions: list[dict[str, Any]] = field(default_factory=list)

    def as_json(self, limit: int = 100) -> dict[str, Any]:
        by_level = Counter(str(c["level"]) for c in self.contradictions)
        across = Counter(str(c["level"]) for c in self.contradictions if c["across_modules"])
        return {"version": self.version, "selections": dict(self.selections), "fixtures": dict(self.fixtures),
                "unknown_markets": dict(self.unknown),
                "contradictions": {"reader": by_level.get("reader", 0), "owner": by_level.get("owner", 0),
                                   "reader_across_modules": across.get("reader", 0), "owner_across_modules": across.get("owner", 0)},
                "items": self.contradictions[:limit]}


def _side(key: tuple[str, str, Decimal], modules: list[str], shown: list[Shown]) -> dict[str, Any]:
    return {"market_key": key[0], "selection": key[1], "line": str(key[2]), "modules": modules, "refs": sorted({s.ref for s in shown})[:5]}


def battery(rows: Iterable[Shown]) -> Report:
    """Every contradiction among the rows (see the module), reader level first. Pure; the same rows give the same report."""
    report = Report()
    groups: dict[tuple[str, int], dict[tuple[str, str, Decimal], list[Shown]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[(r.level, r.fixture_id)][r.key].append(r)
    for (level, fixture_id), by_key in sorted(groups.items(), key=lambda kv: (kv[0][0] != "reader", kv[0][1])):
        report.fixtures[level] += 1
        report.selections[level] += len(by_key)
        for key in by_key:
            if _wins(*key) is None:
                report.unknown[key[0]] += 1
        for a, b in combinations(sorted(by_key, key=lambda k: (k[0], k[1], k[2])), 2):
            if contradict(a, b):
                modules_a = sorted({s.module for s in by_key[a]})
                modules_b = sorted({s.module for s in by_key[b]})
                report.contradictions.append({
                    "level": level, "fixture_id": fixture_id, "across_modules": len(set(modules_a) | set(modules_b)) > 1,
                    "a": _side(a, modules_a, by_key[a]), "b": _side(b, modules_b, by_key[b])})
    return report


__all__ = ["MAX_GOALS", "VERSION", "Report", "Shown", "battery", "contradict"]
