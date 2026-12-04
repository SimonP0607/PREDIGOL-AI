"""The short «why» of a pick on its card, and the rule «without a why there is no pick» (IA-270, second audit C-01 and C-18). Reading only.

WHY. The audit read the reasons Picks and Inicio give: figures of the model against the market. A difference with the market is not a reason
(the same audit measured that above 20 points the market was right and the model wrong, IA-270 part one). The reason of a pick is a football
fact with its sample, and what weighs against it: ``fbi.picks.why.why_short_of`` over the explanation kept BEFORE the match
(``ai.pick_explanations``, IA-254). One source: the same sentence on the card, on Inicio and on each leg of a parlay.

SWITCH ``FBI_PICK_WHY``: ``off`` (default, and any other word) - nothing is read; ``shadow`` - each card carries ``why`` (the sentence, or
none, with the verdict of its explanation) and the board counts the picks that would fall; ``on`` - a pick whose explanation says
``sin_respaldo`` (no football fact in its favour) is not shown as a pick, not even in evaluation. A pick whose explanation was not kept yet is
shown with ``why.verdict = null``: the rule judges what it can read, never what it cannot.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from typing import Any, Final, Literal

from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.picks.why import SIN_RESPALDO, why_short_of

SWITCH: Final = "FBI_PICK_WHY"
VERSION: Final = "pick-why-v1"
Mode = Literal["off", "shadow", "on"]

EXISTS_SQL: Final = "SELECT to_regclass('ai.pick_explanations') IS NOT NULL AS ok"
KEPT_SQL: Final = "SELECT pick_id, verdict, explanation FROM ai.pick_explanations WHERE pick_id = ANY(%(ids)s)"


def mode(env: Mapping[str, str] | None = None) -> Mode:
    word = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return word if word in ("shadow", "on") else "off"  # type: ignore[return-value]


def kept(conn: Conn, pick_ids: Iterable[int]) -> dict[int, dict[str, Any]]:
    """For each pick with an explanation kept before its match: ``{verdict, es, en, facts, against}`` (es/en None without a why)."""
    ids = sorted({int(i) for i in pick_ids})
    if not ids:
        return {}
    there = fetch_one(conn, EXISTS_SQL)
    if not (there and there["ok"]):
        return {}
    out: dict[int, dict[str, Any]] = {}
    for r in fetch_all(conn, KEPT_SQL, {"ids": ids}):
        why = why_short_of(r["explanation"] or {})
        out[int(r["pick_id"])] = {"verdict": r["verdict"], "es": None if why is None else why["es"], "en": None if why is None else why["en"],
                                  "facts": [] if why is None else why["facts"], "against": False if why is None else why["against"]}
    return out


def falls(why: Mapping[str, Any] | None) -> bool:
    """Whether the rule «without a why there is no pick» takes this pick out: its kept explanation says nothing backs it."""
    return why is not None and why.get("verdict") == SIN_RESPALDO


__all__ = ["SWITCH", "VERSION", "falls", "kept", "mode"]
