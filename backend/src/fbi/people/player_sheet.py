"""A player's match sheet as API-Football writes it, read the way PrediGol reads it (BE-125): the NULL it leaves for what the player did
not do is a 0.

The provider writes NULL, not 0, for a goal not scored, a shot not taken, a dribble not tried. On a detailed sheet (a team's sheet in a
match where at least one of its players has ``DETAIL_MARK``, the passes) a NULL counter of ``ZERO_COUNTS`` is a 0 from the first match of
the competition season in which the provider records that counter (``first_matches``); before that match, and on a sheet without detail
(a league without player statistics), it stays None: not measured. A counter the season never records is never filled, a percentage
(``passes_accuracy_pct``) never, and an extra (offsides, dribbled past, penalties) only where the provider sent the player's extras: its
key is there.

The first match matters: in the Europa League 2026 the detailed sheets start on 23-jul and the goals conceded on 16-sep; in the Thai League
1, sheets from 4-sep and goals from 20-sep. Measured on 18-dic-2026 over 101 competitions (the matches of the last 200 days, 21,121 team
sheets, 21,117 of them detailed): counting the NULLs as 0, the players' sum gives the team's figure on 99.2 % of the sheets with a NULL in
shots on target (8,167 of 8,235), 98.6 % in fouls, 99.3 % in saves, 97.9 % in passes and 99.1 % in offsides - more than on the sheets
without any NULL - and of the 118,268 NULL goals only 35 have a goal of that player in the events (0.03 %; written zeros: 22).

One rule for every reader of a sheet: the statistics pass (``fbi.stats.data.zero_filled``, C-13) and the API. Pure, and a leaf like the
rest of ``fbi.people``.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from datetime import datetime
from typing import Final, Protocol

ZERO_COUNTS: Final[tuple[str, ...]] = (
    "goals", "assists", "shots_total", "shots_on", "passes_total", "passes_key", "tackles", "blocks", "interceptions", "duels_total",
    "duels_won", "dribbles_attempts", "dribbles_success", "fouls_drawn", "fouls_committed", "yellow_cards", "red_cards", "saves",
    "goals_conceded", "penalties_scored", "penalties_missed", "offsides", "dribbled_past", "penalties_won", "penalties_committed",
    "penalties_saved",
)
"""Every count of ``core.fixture_player_stats`` (revision 0022) and of the extras (``core.fixture_player_extras``); never a percentage
(``passes_accuracy_pct``), the rating or the minutes. A test keeps them in step with ``fbi.stats.data``'s columns."""
DETAIL_MARK: Final = "passes_total"
"""With player statistics, every side passes: a sheet with nobody's passes has no detail."""


class Sheet(Protocol):
    """One player's line of one match: what ``fbi.stats.data.PlayerLine`` is."""

    @property
    def fixture_id(self) -> int: ...

    @property
    def team_side(self) -> str: ...

    @property
    def kickoff_at(self) -> datetime: ...

    @property
    def counts(self) -> Mapping[str, float | None]: ...


def detailed_sides(sheets: Iterable[Sheet]) -> set[tuple[int, str]]:
    """(fixture, side) of every team sheet in which at least one player has passes."""
    return {(s.fixture_id, s.team_side) for s in sheets if s.counts.get(DETAIL_MARK) is not None}


def first_matches(sheets: Iterable[Sheet], detailed: Collection[tuple[int, str]]) -> dict[str, datetime]:
    """Each counter's first kickoff, among the detailed sheets of the season, with a value (a written 0 included)."""
    first: dict[str, datetime] = {}
    for s in sheets:
        if (s.fixture_id, s.team_side) not in detailed:
            continue
        for c in ZERO_COUNTS:
            if s.counts.get(c) is not None and (c not in first or s.kickoff_at < first[c]):
                first[c] = s.kickoff_at
    return first


def zeros(sheet: Sheet, detailed: Collection[tuple[int, str]], first: Mapping[str, datetime]) -> dict[str, float]:
    """The counters of this sheet whose NULL is a 0, as ``{counter: 0.0}``; empty when there is none."""
    if (sheet.fixture_id, sheet.team_side) not in detailed:
        return {}
    return {c: 0.0 for c, at in first.items() if c in sheet.counts and sheet.counts[c] is None and sheet.kickoff_at >= at}
