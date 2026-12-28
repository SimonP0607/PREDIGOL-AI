"""what each player did in every season of his career (BE-152), and the player sheets that only had zeros (BE-155)

WHY THIS EXISTS
---------------
PrediGol knows the clubs of 36,502 players season by season (``core.player_team_seasons``), and what they did only in the competitions and seasons it follows: on
28 Dec 2026 the figures of 314,746 (player, club, season) were missing. The owner asked to use the requests the source leaves every day («si hazlo», 28 Dec 2026), and
these are the ones with most in them.

core.player_career_stats
------------------------
What the source says a player did in one season, for one club, in one competition: matches, minutes, goals, assists, cards, his mark. One row each, written over by a
later reading. Finished seasons only, and only the players whose clubs we know. Apart from ``core.player_season_stats`` on purpose: that one is the weekly reading of the
seasons in play, append-only, and a research protocol already signed reads its newest row of each player and club without asking for the season.

raw.backfill_tasks
------------------
Its kinds accept ``player_careers``: a club's season, page by page, or a player's when he is alone in his (``fbi.ingestion.careers``). Wider, never narrower.

The sheets with zeros
---------------------
In some leagues without player statistics the source writes a 0 in every counter instead of leaving it empty: 272 matches were stored like that, and their players had 0
passes in 90 minutes. The writer no longer does it (``fbi.ingestion.details.zero_sheet_columns``); this puts the stored ones as the writer would leave them now. A side counts
as one of these when its passes were written and nobody has one, and there a counter that nobody of the side has above 0 becomes NULL. The minutes, the mark, the goals, the
assists and the cards stay as they are. ``audit.settled_detail_changes`` keeps each row as it was (the trigger of 0061).

Downgrade drops the table only while it is empty and narrows the kinds only while no task has the new one; the sheets stay as they are (their old rows are in the audit).

Revision ID: 0209
Revises: 0208
"""

from __future__ import annotations

from alembic import op

revision = "0209"
down_revision = "0208"
branch_labels = None
depends_on = None

TASKS = "raw.backfill_tasks"
KIND_CHECK = "backfill_tasks_kind_check"
KINDS = ("fixtures_season", "fixture_details", "standings_season", "injuries_season", "teams_season", "players_season", "league_coverage", "player_profiles", "team_squad")
NEW_KIND = "player_careers"

COUNTERS = ("shots_total", "shots_on", "goals_conceded", "saves", "passes_total", "passes_key", "passes_accuracy_pct", "tackles", "blocks", "interceptions", "duels_total",
            "duels_won", "dribbles_attempts", "dribbles_success", "fouls_drawn", "fouls_committed", "penalties_scored", "penalties_missed")
"""``PLAYER_STAT_COLUMNS`` without ``TOLD_ALWAYS`` (fbi.ingestion.details), as they were on 28 Dec 2026."""
EXTRAS = ("offsides", "dribbled_past", "penalties_won", "penalties_committed", "penalties_saved")


def _kinds(kinds: tuple[str, ...]) -> None:
    listed = ", ".join(f"'{k}'" for k in kinds)
    op.execute(f"ALTER TABLE {TASKS} DROP CONSTRAINT IF EXISTS {KIND_CHECK}")
    op.execute(f"ALTER TABLE {TASKS} ADD CONSTRAINT {KIND_CHECK} CHECK (kind IN ({listed})) NOT VALID")
    op.execute(f"ALTER TABLE {TASKS} VALIDATE CONSTRAINT {KIND_CHECK}")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE core.player_career_stats (
            provider_player_id  INTEGER      NOT NULL,
            season              INTEGER      NOT NULL CHECK (season BETWEEN 1950 AND 2100),
            provider_team_id    INTEGER      NOT NULL,
            provider_league_id  INTEGER      NOT NULL,
            appearances         SMALLINT     CHECK (appearances >= 0),
            lineups             SMALLINT     CHECK (lineups >= 0),
            minutes             INTEGER      CHECK (minutes >= 0),
            goals               SMALLINT     CHECK (goals >= 0),
            assists             SMALLINT     CHECK (assists >= 0),
            yellow_cards        SMALLINT     CHECK (yellow_cards >= 0),
            red_cards           SMALLINT     CHECK (red_cards >= 0),
            penalties_scored    SMALLINT     CHECK (penalties_scored >= 0),
            goals_conceded      SMALLINT     CHECK (goals_conceded >= 0),
            saves               SMALLINT     CHECK (saves >= 0),
            rating              NUMERIC(4,2) CHECK (rating BETWEEN 0 AND 10),
            fetched_at          TIMESTAMPTZ  NOT NULL,
            payload_hash        TEXT         NOT NULL REFERENCES raw.ingestion_payloads(hash),
            normalizer_version  TEXT         NOT NULL,
            PRIMARY KEY (provider_player_id, season, provider_team_id, provider_league_id)
        );
        COMMENT ON TABLE core.player_career_stats IS
          'BE-152: what the source says a player did in one finished season, for one club, in one competition (/players?team&season, /players?id&season). One row each, '
          'written over by a later reading (fbi.ingestion.careers). The seasons in play are in core.player_season_stats.';
    """)
    for statement in zero_sheets():
        op.execute(statement)
    _kinds((*KINDS, NEW_KIND))  # last: it locks the queue until the end


def zero_sheets() -> tuple[str, ...]:
    """The stored sheets of the sides in which nobody has a pass, as the writer leaves them now. Run again, it finds nothing."""
    tops = ", ".join(f"max({c}) AS {c}" for c in COUNTERS)
    sets = ", ".join(f"{c} = CASE WHEN z.{c} > 0 THEN s.{c} END" for c in COUNTERS)
    extras = ", ".join(f"{c} = NULLIF(x.{c}, 0)" for c in EXTRAS)
    a_zero = " OR ".join(f"x.{c} = 0" for c in EXTRAS)
    return (
        f"CREATE TEMP TABLE zero_sheets ON COMMIT DROP AS SELECT fixture_id, team_side, {tops} FROM core.fixture_player_stats "
        "GROUP BY fixture_id, team_side HAVING max(passes_total) = 0",
        f"UPDATE core.fixture_player_extras x SET {extras} FROM zero_sheets z WHERE x.fixture_id = z.fixture_id AND x.team_side = z.team_side AND ({a_zero})",
        f"UPDATE core.fixture_player_stats s SET {sets} FROM zero_sheets z WHERE s.fixture_id = z.fixture_id AND s.team_side = z.team_side",
    )


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was gathered: with rows, the downgrade stops (the code goes back, the table and the queue stay).
    op.execute(
        "DO $refuse$\nBEGIN\n"
        "  IF EXISTS (SELECT 1 FROM core.player_career_stats) THEN\n"
        "    RAISE EXCEPTION '0209 downgrade refused: core.player_career_stats holds the seasons of players (BE-152); the table stays';\n"
        "  END IF;\n"
        f"  IF EXISTS (SELECT 1 FROM {TASKS} WHERE kind = '{NEW_KIND}') THEN\n"
        f"    RAISE EXCEPTION '0209 downgrade refused: {TASKS} holds tasks of the kind {NEW_KIND} (BE-152); they stay';\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute("DROP TABLE core.player_career_stats")
    _kinds(KINDS)
