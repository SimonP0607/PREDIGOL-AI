"""The short «why» of a pick (IA-270, second audit C-01, C-02 and C-18): ``why-short-v1``. Pure, over the explanation as it is kept.

Here and not in ``fbi.chronicle`` so that the API (the cards of Picks and Inicio) and the explanations (the pick's and each leg of a parlay's)
read ONE function without the API importing the chronicle package (``tests/unit/test_architecture.py``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

SIN_RESPALDO: Final = "sin_respaldo"
"""The verdict of an explanation nothing backs (``fbi.chronicle.pick_explanation.SIN_RESPALDO``, the same word)."""

WHY_VERSION: Final = "why-short-v1"


def why_short_of(explanation: Mapping[str, Any]) -> dict[str, Any] | None:
    """The pick's «why» in at most two sentences per language: the strongest football fact in its favour (the first of ``fundamento``, with
    its sample) and, when the plan holds one, the contrary fact of most weight (``en_contra``). Never the price, the market or the distance to
    it: a difference with the market is not a reason. ``None`` when nothing backs the selection (``sin_respaldo``): there is no why, and
    without a why there is no pick (C-18). Reads the explanation as stored (``Explanation.as_json`` or a row of ``ai.pick_explanations``), so
    an old row gives the same why as a new one: one source for Picks, Inicio and every leg of a parlay."""
    parts = {str(p.get("code")): p for p in explanation.get("parts") or [] if isinstance(p, Mapping)}
    favour = [s for s in (parts.get("fundamento") or {}).get("statements") or [] if s.get("code") == "hecho_a_favor"]
    if not favour:
        return None
    against = [s for s in (parts.get("en_contra") or {}).get("statements") or [] if s.get("code") == "hecho_en_contra"]
    first = favour[0]
    es, en, facts = str(first["es"]), str(first["en"]), [str(f) for f in first.get("facts") or []]
    if against:
        es += f" En contra: {against[0]['es']}"
        en += f" Against it: {against[0]['en']}"
        facts += [str(f) for f in against[0].get("facts") or []]
    return {"version": WHY_VERSION, "es": es, "en": en, "facts": facts, "against": bool(against)}


__all__ = ["SIN_RESPALDO", "WHY_VERSION", "why_short_of"]
