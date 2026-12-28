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

One counter is not like the rest: the goals a goalkeeper let in (UX-355). This season the provider leaves them NULL on most sheets, also
when his team lost. Measured in production on 22-dic-2026 on the 313 whole matches among the last 20 of 16 goalkeepers: read as 0, the NULL
contradicted the score in 147 (108 of 197 in the Premier League). So for who kept goal the NULL is never a 0: it is what the score says he
let in (``let_in``) or not measured.

One rule for every reader of a sheet: the statistics pass (``fbi.stats.data.zero_filled``, C-13) and the API. Pure, and a leaf like the
rest of ``fbi.people``.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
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
CONCEDED: Final = "goals_conceded"
"""The counter whose NULL is not a 0 for who kept goal: see ``let_in``."""
_GOALKEEPER: Final = frozenset({"G", "GOALKEEPER"})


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
    """(fixture, side) of every team sheet in which at least one player has passes: more than none. A side whose players all have a written 0
    did not have its passes counted (BE-155; the writer stores such a sheet without them, ``fbi.ingestion.details.zero_sheet_columns``)."""
    return {(s.fixture_id, s.team_side) for s in sheets if (s.counts.get(DETAIL_MARK) or 0) > 0}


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


def zeros(sheet: Sheet, detailed: Collection[tuple[int, str]], first: Mapping[str, datetime], *, keeper: bool = False) -> dict[str, float]:
    """The counters of this sheet whose NULL is a 0, as ``{counter: 0.0}``; empty when there is none. ``keeper``: he kept goal in this
    match, so the goals he let in are left out (``let_in`` reads them)."""
    if (sheet.fixture_id, sheet.team_side) not in detailed:
        return {}
    return {c: 0.0 for c, at in first.items()
            if c in sheet.counts and sheet.counts[c] is None and sheet.kickoff_at >= at and not (keeper and c == CONCEDED)}


def keeps_goal(position: str | None) -> bool:
    """Whether a position is the goalkeeper's, as a sheet («G») or a player's file («Goalkeeper») writes it."""
    return (position or "").strip().upper() in _GOALKEEPER


def let_in(against: int | None, *, minutes: int, keepers: int, longest: int, started: bool = True, sent_off: bool = False) -> int | None:
    """The goals a goalkeeper let in where the provider leaves them NULL: the rival's in the score, when the goal was his the whole match -
    he started it (``started``), he was not sent off, he is the only goalkeeper of his side to play (``keepers``) and nobody of his side
    played longer than he did (``longest``, in minutes). None when there is no score, when two shared the goal or when he left it: not
    measured, never a 0. The score is the one of the time played: extra time counts, a shoot-out does not."""
    if against is None or keepers != 1 or minutes < longest or not started or sent_off:
        return None
    return against


@dataclass(frozen=True, slots=True)
class SideSheet:
    """A team's sheet in one match folded into one line (BE-126): a counter has a value when any of its players has one. The detailed
    sides and the first matches of a season read from these lines are the ones read from every player's line, with a few hundred rows
    instead of thousands: what a reader of one player asks the database for."""

    fixture_id: int
    team_side: str
    kickoff_at: datetime
    counts: Mapping[str, float | None]


def accurate_passes(accuracy: float | None, passes: float | None) -> float | None:
    """The accurate passes of a sheet. API-Football fills ``passes.accuracy`` with the COUNT of accurate passes (measured in production on
    18-nov-2026: 86 % of the sheets with 20+ passes have it at or below the passes); a value above the passes and at most 100 is a
    percentage; anything else, or no passes, is None. The reading of C-13's pass accuracy (``fbi.stats.player``), kept equal by a test."""
    if accuracy is None or passes is None or passes <= 0:
        return None
    if accuracy <= passes:
        return accuracy
    if accuracy <= 100:
        return accuracy / 100.0 * passes
    return None
