"""RP-2.2: the verdict of ``LAD-P1`` over the shadow of the ladder and the settled results. Pure (the query and the printing are in ``scripts/ia_ladder_verdict.py``).

The shadow (``intel.ladder_shadow``, revision 0185) keeps, for each match, the stored figure of every line and its projection under the two readings. This module gives
each figure its outcome once the match is over (won, returned or lost, on the regulation score and, for the halves, the score of each half) and hands the rows to
``fbi.forecasting.ladder_eval.judge_window``. What the protocol leaves out stays out: quarter lines (their figure is the average of the two neighbours, which do enter),
lines the ladder could not complete (``kept`` or ``none``), and matches that went to extra time.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

from fbi.forecasting import ladder, ladder_eval
from fbi.picks.settlement import Status, market_outcome

MARKETS: Final = ("OU", "OU_HOME", "OU_AWAY", "OU_1H", "OU_2H", "AH")
SCORED_KINDS: Final = ("half", "derived")
"""The lines whose projection was really computed from the ladder; ``kept`` and ``none`` are not scored."""
REFUSING_TESTS: Final = ("3", "7")
"""The tests of the battery that refuse a match for contradicting itself between lines."""
STATE: Final = {Status.WIN: "win", Status.PUSH: "push", Status.LOSS: "lose"}


def is_quarter(line: Decimal) -> bool:
    return int(abs(line) * 4) % 2 == 1


def state_of(market: str, selection: str, line: Decimal, goals: Mapping[str, int | None]) -> str | None:
    """``win``, ``push`` or ``lose`` of a figure given the goals (``home``, ``away``, ``h1_home``, ``h1_away``, ``h2_home``, ``h2_away``), or None when it cannot be told
    (a quarter line, a market that is not scored, or a goal count that is missing)."""
    if market not in MARKETS or is_quarter(line):
        return None
    if market in ("OU", "AH"):
        pair = (goals.get("home"), goals.get("away"))
    elif market == "OU_HOME":
        pair = (goals.get("home"), 0)
    elif market == "OU_AWAY":
        pair = (goals.get("away"), 0)
    elif market == "OU_1H":
        pair = (goals.get("h1_home"), goals.get("h1_away"))
    else:
        pair = (goals.get("h2_home"), goals.get("h2_away"))
    if pair[0] is None or pair[1] is None:
        return None
    base = "OU" if market != "AH" else "AH"
    return STATE.get(market_outcome(base, selection, line, int(pair[0]), int(pair[1])))


def figure_rows(
    shadow: Iterable[Mapping[str, Any]], goals_by_fixture: Mapping[int, Mapping[str, int | None]], *, variant: str
) -> list[dict[str, Any]]:
    """The rows ``judge_window`` reads, for one variant: stored figure, projected figure, outcome and day. ``shadow`` rows carry ``fixture_id``, ``market``, ``selection``,
    ``line``, ``kickoff_at``, ``win``, ``push`` and ``<variant>_win``, ``<variant>_push``, ``<variant>_kind``."""
    rows = []
    for r in shadow:
        goals = goals_by_fixture.get(int(r["fixture_id"]))
        if goals is None or r[f"{variant}_kind"] not in SCORED_KINDS:
            continue
        state = state_of(r["market"], r["selection"], Decimal(str(r["line"])), goals)
        if state is None:
            continue
        kickoff = r["kickoff_at"]
        day = kickoff.date() if isinstance(kickoff, datetime) else kickoff
        rows.append({"day": day, "state": state, "win": float(r["win"]), "push": float(r["push"]), "p_win": float(r[f"{variant}_win"]), "p_push": float(r[f"{variant}_push"]),
                     "market": r["market"]})
    return rows


def refused(violations: Mapping[str, int]) -> bool:
    return any(int(violations.get(t, 0)) > 0 for t in REFUSING_TESTS)


def publishable_share(matches: Iterable[Mapping[str, Any]], *, variant: str) -> tuple[float | None, int]:
    """Of the matches the stored set refuses by tests 3 and 7, the share whose projection under ``variant`` has no violation at all. Returns (share, refused matches)."""
    before = [m for m in matches if refused(m["stored_violations"])]
    if not before:
        return None, 0
    fixed = sum(1 for m in before if sum(int(n) for n in m[f"{variant}_violations"].values()) == 0)
    return fixed / len(before), len(before)


def by_market(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, float | int]]:
    """Mean difference of log loss (projected minus stored) and figure count by market: secondary, decides nothing."""
    acc: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        acc[r["market"]].append(ladder_eval.log_loss(r["p_win"], r["p_push"], r["state"]) - ladder_eval.log_loss(r["win"], r["push"], r["state"]))
    return {m: {"figures": len(v), "mean_difference": sum(v) / len(v)} for m, v in sorted(acc.items())}


def verdict(
    shadow: Sequence[Mapping[str, Any]],
    matches: Sequence[Mapping[str, Any]],
    goals_by_fixture: Mapping[int, Mapping[str, int | None]],
    *,
    since: date = ladder_eval.FROZEN_ON,
) -> dict[str, Any]:
    """The criterion for both variants. ``pooled`` decides (``ladder_eval.VARIANT``); ``half`` is reported next to it. ``matches`` must be limited to the settled ones."""
    settled = {int(m["fixture_id"]) for m in matches if int(m["fixture_id"]) in goals_by_fixture}
    kept_matches = [m for m in matches if int(m["fixture_id"]) in settled]
    out: dict[str, Any] = {"version": ladder_eval.VERSION, "protocol": ladder_eval.PROTOCOL.key, "since": since.isoformat(), "matches": len(kept_matches), "variants": {}}
    for variant in ladder.MODES:
        rows = figure_rows((r for r in shadow if int(r["fixture_id"]) in settled), goals_by_fixture, variant=variant)
        share, n_refused = publishable_share(kept_matches, variant=variant)
        reading = ladder_eval.judge_window(rows, publishable_share=share, variant=variant, since=since)
        out["variants"][variant] = {**reading.as_json(), "refused_matches": n_refused, "by_market": by_market(rows), "decides": variant == ladder_eval.VARIANT}
    out["verdict"] = out["variants"][ladder_eval.VARIANT]["verdict"]
    return out


__all__ = ["MARKETS", "REFUSING_TESTS", "SCORED_KINDS", "by_market", "figure_rows", "is_quarter", "publishable_share", "refused", "state_of", "verdict"]
