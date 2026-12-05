"""Inicio's two lines written by Intelligence (IA-280, second audit C-05 and C-06): ``home-lines-v1``. Templates over facts; no model.

``highlight`` - «Últimos resultados»: ONE line per result by rules, the first that applies, from what the result itself and the market
before kick-off say: a comeback (losing at half-time, won), an upset (the market gave the outcome less than ``UPSET_BELOW`` before kick-off,
from three houses or more), a rout (three goals or more of margin), red cards (two or more), many goals (five or more), a shoot-out. A
result no rule fits gets no line - never a filler.

``analysis`` - «Partidos relevantes»: up to two sentences: the live state (score and minute, as the live board has them) and the first
sentence of the reading PrediGol wrote BEFORE the kick-off (the readers' chronicle, validated sentence by sentence; IA-261 keeps it after
the start). Nothing new is claimed about the match in play.

SWITCH ``FBI_HOME_LINES``: ``off`` (default, and any other word) - neither line; ``shadow`` - only the owner's preview of Inicio; ``on`` -
readers. Spanish in ``highlight`` / ``analysis`` (the page's default), English in ``highlight_en`` / ``analysis_en``.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from decimal import Decimal
from typing import Any, Final, Literal

VERSION: Final = "home-lines-v1"
SWITCH: Final = "FBI_HOME_LINES"
UPSET_BELOW: Final = Decimal("0.25")
MIN_HOUSES: Final = 3
ROUT_MARGIN: Final = 3
MANY_GOALS: Final = 5
REDS: Final = 2
Mode = Literal["off", "shadow", "on"]


def mode(env: Mapping[str, str] | None = None) -> Mode:
    word = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return word if word in ("shadow", "on") else "off"  # type: ignore[return-value]


def shown(include_shadow: bool, env: Mapping[str, str] | None = None) -> bool:
    word = mode(env)
    return word == "on" or (word == "shadow" and include_shadow)


def _pct(p: Decimal) -> int:
    return int((p * 100).quantize(Decimal(1)))


def highlight(r: Mapping[str, Any], *, market: Mapping[str, tuple[Decimal, int]], reds: int) -> tuple[str, str] | None:
    """The line of one result (see the module), or None. ``r``: the result's row (names, goals, half-time goals, status, shoot-out);
    ``market``: the outcome (Home, Draw, Away) -> (fair probability near the close, houses). Pure."""
    gh, ga = int(r["goals_home"]), int(r["goals_away"])
    home, away = str(r["home_name"]), str(r["away_name"])
    outcome = "Home" if gh > ga else "Away" if ga > gh else "Draw"
    winner = home if outcome == "Home" else away if outcome == "Away" else None
    hth, hta = r.get("ht_goals_home"), r.get("ht_goals_away")
    # IA-287: every score is told from the side the line is about, its goals first («perdía 0-2», never «perdía 2-0» for the away side),
    # and the rival is named; no ground is claimed (a cup final or a national team may play on neutral ground)
    own, theirs = (gh, ga) if outcome == "Home" else (ga, gh)
    loser = away if outcome == "Home" else home
    if winner and isinstance(hth, int) and isinstance(hta, int) and ((outcome == "Home" and hth < hta) or (outcome == "Away" and hta < hth)):
        ht_own, ht_theirs = (hth, hta) if outcome == "Home" else (hta, hth)
        return (f"Remontada: {winner} perdía {ht_own}-{ht_theirs} ante {loser} al descanso y ganó {own}-{theirs}.",
                f"Comeback: {winner} trailed {loser} {ht_own}-{ht_theirs} at half-time and won {own}-{theirs}.")
    p, houses = market.get(outcome, (None, 0))
    if p is not None and houses >= MIN_HOUSES and p < UPSET_BELOW:
        if winner:
            return (f"Sorpresa: ganó {winner}, al que el mercado daba un {_pct(p)} % antes del partido.",
                    f"Upset: {winner} won, given {_pct(p)}% by the market before kick-off.")
        return (f"Sorpresa: empate, que el mercado daba en un {_pct(p)} % antes del partido.",
                f"Upset: a draw, given {_pct(p)}% by the market before kick-off.")
    if winner and abs(gh - ga) >= ROUT_MARGIN:
        return (f"Goleada de {winner} ante {loser}: {own}-{theirs}.", f"A rout by {winner} against {loser}: {own}-{theirs}.")
    if reds >= REDS:
        return (f"Partido con {reds} expulsiones.", f"A match with {reds} red cards.")
    if gh + ga >= MANY_GOALS:
        n = gh + ga
        article = "An" if str(n).startswith("8") or n in (11, 18) else "A"  # «an 8-goal match», «an 11-goal match»
        return (f"Partido de {n} goles.", f"{article} {n}-goal match.")
    if r.get("status") == "PEN" and r.get("pen_home") is not None and r.get("pen_away") is not None:
        return (f"Se decidió en los penaltis ({r['pen_home']}-{r['pen_away']}).", f"Decided on penalties ({r['pen_home']}-{r['pen_away']}).")
    return None


def analysis(*, home: str, away: str, goals: tuple[int | None, int | None], minute: int | None,
             before: tuple[str, str] | None) -> tuple[str, str] | None:
    """The paragraph of a match in play (see the module), or None when there is nothing to say beyond the score. Pure."""
    if before is None:
        return None
    gh, ga = goals
    if gh is None or ga is None:
        return (f"Antes del partido, PrediGol escribió: {before[0]}", f"Before kick-off, PrediGol wrote: {before[1]}")
    when_es = f" (minuto {minute})" if minute else ""
    when_en = f" (minute {minute})" if minute else ""
    return (f"{home} {gh}-{ga} {away}{when_es}. Antes del partido, PrediGol escribió: {before[0]}",
            f"{home} {gh}-{ga} {away}{when_en}. Before kick-off, PrediGol wrote: {before[1]}")


__all__ = ["SWITCH", "VERSION", "analysis", "highlight", "mode", "shown"]
