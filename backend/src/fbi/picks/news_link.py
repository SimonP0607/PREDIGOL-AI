"""The news of a pick: what confirms it and what is a risk (IA-276, second audit C-21): ``pick-news-v1``. Pure.

The audit found the news that bear on a pick were not linked to it. A piece of news about a player who will not play, or may not, weakens his
side: for a selection that backs that side it is a RISK, for one that backs the other side it CONFIRMS. Anything else (a line-up, a coach's
words, the weather) or a selection that backs no side (a draw, goals, both teams to score) is CONTEXT: shown, never read as for or against.
Each link carries the item's level (its status) and nothing is inferred beyond the side and the kind the item already has.
"""

from __future__ import annotations

from typing import Final, Literal

VERSION: Final = "pick-news-v1"
Relation = Literal["confirma", "riesgo", "contexto"]
WEAKENS: Final = frozenset({"injury", "suspension", "doubtful", "rotation"})
LEVEL: Final[dict[str, str]] = {"CONFIRMED": "confirmada", "PROBABLE": "probable", "RUMOR": "rumor", "CONTRADICTORY": "contradictoria"}
"""The levels a reader may be told; an OUTDATED item is never linked."""
_SIDE: Final[dict[tuple[str, str], str]] = {("1X2", "Home"): "home", ("1X2", "Away"): "away", ("DC", "1X"): "home", ("DC", "X2"): "away",
                                            ("AH", "Home"): "home", ("AH", "Away"): "away"}


def backed_side(market_key: str, selection: str) -> str | None:
    """The side a selection backs, or None (a draw, «12», goals, both teams to score)."""
    return _SIDE.get((market_key, selection))


def relation(market_key: str, selection: str, *, news_side: str | None, kind: str) -> Relation:
    side = backed_side(market_key, selection)
    if side is None or news_side not in ("home", "away") or kind not in WEAKENS:
        return "contexto"
    return "riesgo" if news_side == side else "confirma"


__all__ = ["LEVEL", "VERSION", "WEAKENS", "backed_side", "relation"]
