"""What each player did in one match, for his card in the line-ups (lámina J05; UX-345).

The provider leaves empty, instead of writing 0, what a player did not do: in some leagues a defender who played ninety minutes without
a shot arrives without his shots (Liga I of Romania, 20-dic-2026: 19 of the 32 men who played). PrediGol reads that NULL as the 0 it is
with one rule for every reader of a sheet (``fbi.people.player_sheet``, BE-125): on a detailed sheet, for a counter the provider
records. Here the evidence is the match itself, not its season: the counter is recorded when someone in this match has a value of it. It
is the strict side of the rule - what it fills, the season's reading fills too - and it asks the database for nothing.

The goals a goalkeeper let in are not one of those (``fbi.people.player_sheet``, UX-355): the provider leaves them empty also when his
team lost. Where it does, they are the rival's in the score, when the goal was his the whole match, and not measured otherwise.

Never filled: the rating and the minutes; the extras (offsides, penalties), which the provider sends apart; the line of a man who did
not play; a team sheet without detail (nobody has passes); and a counter nobody in the match has.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from fbi.api.contracts.center import PlayerLine
from fbi.people import player_sheet as ps

COUNTERS: Final[Mapping[str, str]] = {
    "goals": "goals", "assists": "assists", "shots": "shots_total", "shots_on": "shots_on", "passes": "passes_total",
    "key_passes": "passes_key", "tackles": "tackles", "yellow_cards": "yellow_cards", "red_cards": "red_cards", "saves": "saves",
    "duels_total": "duels_total", "duels_won": "duels_won", "dribbles_attempts": "dribbles_attempts",
    "dribbles_success": "dribbles_success", "fouls_drawn": "fouls_drawn", "goals_conceded": "goals_conceded",
}
"""The counters of ``PlayerLine`` and their name in ``core.fixture_player_stats``, the one ``ps.ZERO_COUNTS`` uses."""


@dataclass(frozen=True, slots=True)
class _Sheet:
    fixture_id: int
    team_side: str
    kickoff_at: datetime
    counts: Mapping[str, float | None]


def _let_in(rows: Sequence[Mapping[str, Any]], score: tuple[int, int] | None) -> dict[int, int | None]:
    """What each goalkeeper who played let in by the score (home, away), by his provider id; None: not measured."""
    on = [r for r in rows if (r["minutes"] or 0) > 0]
    out: dict[int, int | None] = {}
    for side, rival in (("home", 1), ("away", 0)):
        mine = [r for r in on if r["side"] == side]
        keepers = [r for r in mine if ps.keeps_goal(r["position_played"])]
        for r in keepers:
            out[int(r["provider_player_id"])] = ps.let_in(score[rival] if score else None, minutes=int(r["minutes"]), keepers=len(keepers),
                                                          longest=max(int(x["minutes"]) for x in mine), started=not r["substitute"],
                                                          sent_off=(r["red_cards"] or 0) > 0)
    return out


def player_lines(rows: Sequence[Mapping[str, Any]], *, fixture_id: int, kickoff_at: datetime,
                 score: tuple[int, int] | None = None) -> list[PlayerLine]:
    """The rows of ``repositories.center.PLAYER_STATS`` as the contract's lines, with the empty counters that are a 0 filled and, from
    ``score`` (home, away), the goals a goalkeeper let in. Pure."""
    sheets = [_Sheet(fixture_id, str(r["side"]), kickoff_at, {stored: r[name] for name, stored in COUNTERS.items()}) for r in rows]
    detailed = ps.detailed_sides(sheets)
    recorded = ps.first_matches(sheets, detailed)
    kept = _let_in(rows, score)
    out: list[PlayerLine] = []
    for r, sheet in zip(rows, sheets, strict=True):
        pid = int(r["provider_player_id"])
        zeros = ps.zeros(sheet, detailed, recorded, keeper=pid in kept) if (r["minutes"] or 0) > 0 else {}
        filled: dict[str, int | None] = {name: 0 for name, stored in COUNTERS.items() if stored in zeros}
        if pid in kept and r["goals_conceded"] is None:
            filled["goals_conceded"] = kept[pid]
        out.append(PlayerLine(**{**r, **filled}))
    return out
