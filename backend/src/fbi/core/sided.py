"""The four lists of a match with the side right, as a reader needs them (IA-634; ``sides-v2``, BE-136, migration 0199).

WHY
---
The provider sometimes gives each team of a match the players of the other - in the squad sheets, the player statistics, the goals, the cards, the
substitutions or the video reviews. ``core.side_corrections`` says which lists of which matches (``fbi.people.side_corrections`` writes it), and the
four views ``core.<table>_sided`` are those tables with the side already right. Until IA-634 the readers of Intelligence read the tables, and each
corrected what it could by itself, or nothing.

WHAT A READER TAKES
-------------------
* One that asks what is true - a page, a chronicle, what happened in a match that is over - reads the view: ``today(table)``.
* One that asks what was known at a moment - a packet or a dossier built as of ``at``, which is now in production and a past moment when it is built
  again - reads ``as_of(table, "at")``: the table, with the side turned only by the corrections that could be known by then
  (``known_from <= %(at)s``). A correction is found in the matches the same men played later; applying it before that would be reading the future.
* One the side does not matter to - whether a list exists, when it came, how many rows it has - keeps reading the table.

``as_of`` gives the same columns as the view, in the same order (``COLUMNS``; a test holds them equal to the views'), as a relation to write where
the table's name was: ``FROM {sided.as_of("core.fixture_lineups", "at")} l``. The events' ``provider_team_id`` is in neither: it says the side again
and would contradict it.

Pure: text. Nothing here reads or writes.
"""

from __future__ import annotations

from typing import Final

LINEUPS: Final = "core.fixture_lineups"
PLAYERS: Final = "core.fixture_lineup_players"
STATISTICS: Final = "core.fixture_player_stats"
EVENTS: Final = "core.fixture_events"

COLUMNS: Final[dict[str, tuple[str, ...]]] = {
    EVENTS: ("fixture_id", "source", "seq", "minute", "extra_minute", "team_side", "provider_player_id", "player_name", "provider_assist_id",
             "assist_name", "event_type", "detail", "comments", "payload_hash", "fetched_at"),
    LINEUPS: ("fixture_id", "source", "team_side", "formation", "provider_coach_id", "coach_name", "coach_id", "payload_hash", "fetched_at",
              "first_seen_at"),
    PLAYERS: ("fixture_id", "source", "team_side", "provider_player_id", "player_name", "shirt_number", "position", "grid", "is_starter"),
    STATISTICS: ("fixture_id", "source", "provider_player_id", "team_side", "player_name", "minutes", "rating", "is_captain", "is_substitute",
                 "shots_total", "shots_on", "goals", "goals_conceded", "assists", "saves", "passes_total", "passes_key", "passes_accuracy_pct",
                 "tackles", "blocks", "interceptions", "duels_total", "duels_won", "dribbles_attempts", "dribbles_success", "fouls_drawn",
                 "fouls_committed", "yellow_cards", "red_cards", "penalties_scored", "penalties_missed", "payload_hash", "fetched_at"),
}
"""What each view gives, in its order (migration 0199)."""
BLOCK: Final[dict[str, str]] = {
    EVENTS: "CASE x.event_type WHEN 'Goal' THEN 'goals' WHEN 'Card' THEN 'cards' WHEN 'subst' THEN 'substitutions' WHEN 'Var' THEN 'reviews' END",
    PLAYERS: "'lineups'",
    STATISTICS: "'statistics'",
}
"""The list a row belongs to, as ``core.side_corrections.block`` names it. Each kind of event comes whole on one side or the other."""
_SIDE: Final = "CASE WHEN c.fixture_id IS NULL THEN x.team_side WHEN x.team_side = 'home' THEN 'away' WHEN x.team_side = 'away' THEN 'home' END AS team_side"
_STAYS: Final = "(c.fixture_id IS NULL) = (k.fixture_id IS NULL)"
"""A sheet's coach goes where its players go: neither is the other way round, or both are. When only one is, he is the one of the other row."""


def today(table: str) -> str:
    """The view of a table: the side as it is known now."""
    if table not in COLUMNS:
        raise ValueError(f"{table} is not one of the four lists of a match")
    return f"{table}_sided"


def as_of(table: str, at: str) -> str:
    """The relation to read in place of ``table`` by a reader of a moment: the columns of the view, the side turned only by what could be known by
    ``at`` - the NAME of a psycopg parameter of the statement (``"at"`` for ``%(at)s``), never a value."""
    if table not in COLUMNS:
        raise ValueError(f"{table} is not one of the four lists of a match")
    if not at.isidentifier():
        raise ValueError(f"{at!r} is not the name of a parameter")
    known = f"known_from <= %({at})s"
    if table == LINEUPS:
        return (f"(SELECT x.fixture_id, x.source, {_SIDE}, x.formation, "
                f"CASE WHEN {_STAYS} THEN x.provider_coach_id ELSE o.provider_coach_id END AS provider_coach_id, "
                f"CASE WHEN {_STAYS} THEN x.coach_name ELSE o.coach_name END AS coach_name, "
                f"CASE WHEN {_STAYS} THEN x.coach_id ELSE o.coach_id END AS coach_id, x.payload_hash, x.fetched_at, x.first_seen_at "
                f"FROM {LINEUPS} x "
                f"LEFT JOIN core.side_corrections c ON c.fixture_id = x.fixture_id AND c.source = x.source AND c.block = 'lineups' AND c.{known} "
                f"LEFT JOIN core.side_corrections k ON k.fixture_id = x.fixture_id AND k.source = x.source AND k.block = 'coaches' AND k.{known} "
                f"LEFT JOIN {LINEUPS} o ON NOT ({_STAYS}) AND o.fixture_id = x.fixture_id AND o.source = x.source AND o.team_side <> x.team_side)")
    picked = ", ".join(_SIDE if name == "team_side" else f"x.{name}" for name in COLUMNS[table])
    return (f"(SELECT {picked} FROM {table} x LEFT JOIN core.side_corrections c ON c.fixture_id = x.fixture_id AND c.source = x.source "
            f"AND c.block = {BLOCK[table]} AND c.{known})")
