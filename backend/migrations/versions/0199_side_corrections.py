"""Which lists of a match the provider gave the other way round, and those lists the right way round (``sides-v2``, BE-136)

WHY THIS EXISTS
---------------
The provider sometimes gives each team of a match the players of the other: in the squad sheets, in the player statistics, in the substitutions, in the
cards or in several of them (decision 9 of plan F3; the owner, 18-dic-2026: «la idea es tomar todo para que no suceda este tipo de errores»). Until now each
reader corrected what it could by itself - the sheets the statistics of the same match contradict - or nothing. What no single match can say, the other
matches of the same men do (``fbi.people.sides``), and that is worth finding once and keeping.

WHAT CHANGES
------------
- ``core.side_corrections``: one row per list of a match - the player statistics, the squad sheets, their coaches, and each kind of its events: goals, cards,
  substitutions, video reviews - that is the other way round, with the reason, how many men said so and since when it could be known (``known_from``: a
  reader of a past moment leaves out what was not known then). Written by the ``player_history`` job (``fbi.people.side_corrections``); a list the provider
  sends again the right way round loses its row.
- ``core.fixture_player_stats_sided``, ``core.fixture_lineups_sided``, ``core.fixture_lineup_players_sided``, ``core.fixture_events_sided``: the four tables with
  the same columns and the side already right (all but the events' ``provider_team_id``, which says the side again and would contradict it). In a turned
  sheet the formation goes with its players; the coach goes with them only when his own row says so, because the provider gets him right in nearly
  all (measured in production on 24-dic-2026: of 391 matches with the sheets turned, 5 have the coaches swapped too).

The provider's rows are not touched. Empty at first: the views then say what the tables say. Only new relations; the foreign key takes a brief lock on
``core.fixtures``, under a ``lock_timeout`` of 10 s. Downgrade drops them: the code of before reads the tables.

Revision ID: 0199
Revises: 0198
"""

from __future__ import annotations

from alembic import op

revision = "0199"
down_revision = "0198"
branch_labels = None
depends_on = None

STATISTICS = """provider_player_id, team_side, player_name, minutes, rating, is_captain, is_substitute, shots_total, shots_on, goals, goals_conceded, assists,
 saves, passes_total, passes_key, passes_accuracy_pct, tackles, blocks, interceptions, duels_total, duels_won, dribbles_attempts, dribbles_success,
 fouls_drawn, fouls_committed, yellow_cards, red_cards, penalties_scored, penalties_missed, payload_hash, fetched_at"""
PLAYERS = "team_side, provider_player_id, player_name, shirt_number, position, grid, is_starter"
KIND = "CASE x.event_type WHEN 'Goal' THEN 'goals' WHEN 'Card' THEN 'cards' WHEN 'subst' THEN 'substitutions' WHEN 'Var' THEN 'reviews' END"
"""The list an event belongs to: each kind of them comes whole on one side or the other."""
EVENTS = """seq, minute, extra_minute, team_side, provider_player_id, player_name, provider_assist_id, assist_name, event_type, detail, comments,
 payload_hash, fetched_at"""
SIDE = "CASE WHEN c.fixture_id IS NULL THEN x.team_side WHEN x.team_side = 'home' THEN 'away' WHEN x.team_side = 'away' THEN 'home' END AS team_side"
"""The side of a row, right: the other one when its list is in ``core.side_corrections``."""
STAYS = "(c.fixture_id IS NULL) = (k.fixture_id IS NULL)"
"""The coach of a row goes where its players go: neither is the other way round, or both are. When only one of the two is, he is the one of the other row."""


def _sided(table: str, columns: str, block: str) -> str:
    """The view of a table: its columns, with the side right. ``block``: the list of each row, in SQL."""
    names = [name.strip() for name in columns.split(",")]
    picked = ", ".join(SIDE if name == "team_side" else f"x.{name}" for name in names)
    return (f"CREATE VIEW {table}_sided AS SELECT x.fixture_id, x.source, {picked} FROM {table} x "
            f"LEFT JOIN core.side_corrections c ON c.fixture_id = x.fixture_id AND c.source = x.source AND c.block = {block}")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE core.side_corrections (
            fixture_id BIGINT      NOT NULL REFERENCES core.fixtures(id) ON DELETE CASCADE,
            source     TEXT        NOT NULL,
            block      TEXT        NOT NULL,
            reason     TEXT        NOT NULL,
            men        SMALLINT    NOT NULL,
            apart      SMALLINT    NOT NULL,
            known_from TIMESTAMPTZ NOT NULL,
            version    TEXT        NOT NULL,
            built_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (fixture_id, source, block),
            CONSTRAINT side_corrections_source_check CHECK (source = 'api-football'),
            CONSTRAINT side_corrections_block_check CHECK (block IN ('statistics', 'lineups', 'coaches', 'goals', 'cards', 'substitutions', 'reviews')),
            CONSTRAINT side_corrections_reason_check CHECK (reason IN ('matches', 'statistics', 'lists')),
            CONSTRAINT side_corrections_men_check CHECK (apart > 0 AND men >= apart),
            CONSTRAINT side_corrections_version_check CHECK (length(btrim(version)) > 0)
        )""")
    op.execute("""
        COMMENT ON TABLE core.side_corrections IS
        'The lists of a match in which the provider gave each team the men of the other (sides-v2, BE-136): one row per list that is the other way
         round. block: statistics, lineups, coaches, or a kind of events (goals, cards, substitutions, reviews). reason: what says it (matches: the
         other matches of its men; statistics: the statistics of the same match; lists: the other lists of the match); men, apart: how many could say
         it and how many did; known_from: since when it could be known. Written by the player_history job (fbi.people.side_corrections) and never by
         hand. The views core.fixture_*_sided apply it.'""")
    op.execute(_sided("core.fixture_player_stats", STATISTICS, "'statistics'"))
    op.execute(_sided("core.fixture_lineup_players", PLAYERS, "'lineups'"))
    op.execute(_sided("core.fixture_events", EVENTS, KIND))
    op.execute(f"""
        CREATE VIEW core.fixture_lineups_sided AS
        SELECT x.fixture_id, x.source, {SIDE}, x.formation,
               CASE WHEN {STAYS} THEN x.provider_coach_id ELSE o.provider_coach_id END AS provider_coach_id,
               CASE WHEN {STAYS} THEN x.coach_name ELSE o.coach_name END AS coach_name,
               CASE WHEN {STAYS} THEN x.coach_id ELSE o.coach_id END AS coach_id,
               x.payload_hash, x.fetched_at, x.first_seen_at
          FROM core.fixture_lineups x
          LEFT JOIN core.side_corrections c ON c.fixture_id = x.fixture_id AND c.source = x.source AND c.block = 'lineups'
          LEFT JOIN core.side_corrections k ON k.fixture_id = x.fixture_id AND k.source = x.source AND k.block = 'coaches'
          LEFT JOIN core.fixture_lineups o ON NOT ({STAYS}) AND o.fixture_id = x.fixture_id AND o.source = x.source AND o.team_side <> x.team_side""")
    for view, what in (("fixture_player_stats", "player statistics"), ("fixture_lineup_players", "men of the squad sheets"), ("fixture_events", "events"),
                       ("fixture_lineups", "squad sheets (the formation goes with its players; the coach, only when his own row says so)")):
        op.execute(f"COMMENT ON VIEW core.{view}_sided IS 'core.{view}, the {what} of each match with the side right: the other one than the provider gave "
                   "in the matches of core.side_corrections (sides-v2, BE-136). What a reader of today reads.'")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    for view in ("fixture_lineups", "fixture_events", "fixture_lineup_players", "fixture_player_stats"):
        op.execute(f"DROP VIEW IF EXISTS core.{view}_sided")
    op.execute("DROP TABLE IF EXISTS core.side_corrections")
