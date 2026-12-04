"""One eligibility rule for every module (IA-279, second audit C-20, second part): ``eligibility-v1``. Pure.

WHY. Picks, Inicio, the parlays of the day and the builder each chose from the same candidates with rules of their own, so one match could
show «gana el local» as a pick and the rival's double chance as a leg (the battery of IA-273 measures it). The rule here is the one they
all apply BEFORE choosing: among the selections of ONE match that passed nothing yet, two that cannot both win (``fbi.picks.coherence``,
the product's own settlement) are never both eligible - the one PrediGol values more (its expected value at the best price now, then its
probability) stays, the other is out for every module alike. Selections that can win together (a home win and over 1.5) are untouched.

SWITCH ``FBI_SHARED_ELIGIBILITY``: ``off`` (default, and any other word) - nothing; ``shadow`` - the rule is computed and the selections it
would leave out are counted in the log (``eligibility.shadow``), nothing changes; ``on`` - every module reads the screened candidates.
"""

from __future__ import annotations

import os
from collections import defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, Final, Literal

import structlog

from fbi.picks.coherence import contradict

VERSION: Final = "eligibility-v1"
SWITCH: Final = "FBI_SHARED_ELIGIBILITY"
Mode = Literal["off", "shadow", "on"]
log = structlog.get_logger(__name__)
Key = tuple[str, str, Decimal]


def mode(env: Mapping[str, str] | None = None) -> Mode:
    word = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return word if word in ("shadow", "on") else "off"  # type: ignore[return-value]


def _score(r: Mapping[str, Any]) -> tuple[float, float, int]:
    p = float(r.get("p_model") or 0)
    odds = r.get("best_odds")
    ev = p * float(odds) - 1 if odds is not None else float("-inf")
    return (ev, p, int(r.get("pick_id") or 0))


def excluded(rows: Sequence[Mapping[str, Any]]) -> set[tuple[int, Key]]:
    """(match, selection) pairs the rule leaves out: per match, selections by their best score, each kept only if it can win together with
    every one kept before it. A selection the settlement does not know is never judged (kept)."""
    best: dict[int, dict[Key, tuple[float, float, int]]] = defaultdict(dict)
    for r in rows:
        key = (str(r["market_key"]), str(r["selection"]), Decimal(r["line"]))
        fid = int(r["fixture_id"])
        s = _score(r)
        if key not in best[fid] or s > best[fid][key]:
            best[fid][key] = s
    out: set[tuple[int, Key]] = set()
    for fid, keys in best.items():
        kept: list[Key] = []
        for key in sorted(keys, key=lambda k: keys[k], reverse=True):
            if any(contradict(key, k) for k in kept):
                out.add((fid, key))
            else:
                kept.append(key)
    return out


def screen(rows: list[dict[str, Any]], *, where: str, mode_word: Mode | None = None) -> list[dict[str, Any]]:
    """The candidates every module chooses from: unchanged with the switch off or in shadow (shadow logs what it would leave out), screened
    with it on."""
    word = mode() if mode_word is None else mode_word
    if word == "off" or not rows:
        return rows
    out = excluded(rows)
    if not out:
        return rows
    if word == "shadow":
        log.info("eligibility.shadow", where=where, would_exclude=len(out), version=VERSION)
        return rows
    return [r for r in rows if (int(r["fixture_id"]), (str(r["market_key"]), str(r["selection"]), Decimal(r["line"]))) not in out]


__all__ = ["SWITCH", "VERSION", "excluded", "mode", "screen"]
